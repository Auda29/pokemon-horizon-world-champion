#!/usr/bin/env python3
"""Verify a GBA battery save across two headless mGBA 0.10.2 processes."""
import argparse
import ctypes
from functools import cache
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
ROM_NAME = "pokeemerald-release.gba"
TEMP_ROOT = Path("/tmp")
TEMP_PREFIX = "gba-save-restart-"
SYMBOLS = frozenset("""
    CB1_Overworld CB2_Overworld CB2_MainMenu CB2_LoadNamingScreen
    Task_DisplayMainMenu Task_ShowStartMenu gTasks gMain
    gSaveBlock1Ptr gSaveBlock2Ptr gSaveFileStatus gSaveCounter sLockFieldControls
    gStringVar4 gText_PlayerSavedGame sSaveDialogCallback
""".split())
SAVE_STATUS_EMPTY = 0
SAVE_STATUS_OK = 1
FLASH_BYTES = 128 * 1024
SECTOR_BYTES = 4096
SECTOR_DATA_BYTES = 3968
SECTORS_PER_SLOT = 14
SECTOR_SIGNATURE = 0x08012025
HZSV_OFFSET = 0x3340  # SaveBlock1.horizonSave in the M1 release layout.
HZSV_BYTES = 1024
A, START, RIGHT, DOWN = 0x001, 0x008, 0x010, 0x080
TRUCK = (25, 40)
LITTLEROOT_HOUSES_1F = {(1, 0), (1, 2)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def select_symbols(entries, required):
    symbols = {}
    for name, address in entries:
        name = name.split(".lto_priv.", 1)[0]
        if name in required:
            require(symbols.setdefault(name, address) == address, f"Ambiguous symbol: {name}")
    missing = required - symbols.keys()
    require(not missing, f"Missing symbols: {', '.join(sorted(missing))}")
    return symbols


def map_symbols(source, required):
    entries = re.findall(r"^[ \t]+(0x[0-9a-fA-F]+)[ \t]+(\w[\w.]*)[ \t]*$", source, re.M)
    return select_symbols(((name, int(addr, 16)) for addr, name in entries), required)


def elf_symbols(data, required):
    # ARM ELF32 little-endian header, section headers, and static symbol table.
    require(data[:7] == b"\x7fELF\x01\x01\x01" and len(data) >= 52
            and struct.unpack_from("<H", data, 18)[0] == 40, "Expected an ARM ELF32 LE file")
    section_offset = struct.unpack_from("<I", data, 32)[0]
    entry_size, count = struct.unpack_from("<HH", data, 46)
    require(entry_size == 40 and section_offset + entry_size * count <= len(data),
            "Invalid ELF section table")
    sections = list(struct.iter_unpack("<10I", data[section_offset:section_offset + entry_size * count]))

    def entries():
        for section in sections:
            if section[1] != 2:  # SHT_SYMTAB
                continue
            offset, size, link = section[4:7]
            require(link < count and section[9] == 16 and size % 16 == 0
                    and offset + size <= len(data),
                    "Invalid ELF symbol table")
            strings, strings_size = sections[link][4:6]
            require(strings + strings_size <= len(data), "Invalid ELF symbol strings")
            names = data[strings:strings + strings_size]
            for index, value, _, info, _, definition in struct.iter_unpack("<IIIBBH", data[offset:offset + size]):
                if definition == 0 or info & 0xf not in (0, 1, 2):  # STT_NOTYPE, STT_OBJECT and STT_FUNC
                    continue
                end = names.find(b"\0", index)
                require(end >= 0, "Invalid ELF symbol name")
                # ARM ELF function values may have the Thumb bit set. GNU maps omit it.
                address = value & ~1 if info & 0xf == 2 else value
                yield names[index:end].decode("ascii"), address

    return select_symbols(entries(), required)


def validate_hzsv(record):
    require(len(record) == HZSV_BYTES, "Expected a 1,024-byte HZSV record")
    magic, version, length, crc = struct.unpack_from("<4sHHI", record)
    require((magic, version, length) == (b"HZSV", 3, HZSV_BYTES),
            "Expected HZSV magic, version 3 and length 1,024")
    require(zlib.crc32(record[:8] + record[12:]) == crc, "HZSV CRC32 mismatch")
    return crc


def flash_hzsv(save, counter):
    require(len(save) == FLASH_BYTES, f"Expected 131,072-byte FLASH1M save, got {len(save):,}")
    slot = counter % 2
    chunks = {}
    for sector in range(slot * SECTORS_PER_SLOT, (slot + 1) * SECTORS_PER_SLOT):
        offset = sector * SECTOR_BYTES
        index, _, signature, generation = struct.unpack_from("<HHII", save, offset + SECTOR_BYTES - 12)
        require(signature == SECTOR_SIGNATURE and generation == counter
                and index < SECTORS_PER_SLOT and index not in chunks,
                f"Invalid sector {sector} in Flash slot {slot}")
        chunks[index] = save[offset:offset + SECTOR_DATA_BYTES]
    block = b"".join(chunks[index] for index in range(1, 5))
    record = block[HZSV_OFFSET:HZSV_OFFSET + HZSV_BYTES]
    validate_hzsv(record)
    return record


@cache
def _mgba_library():
    """Load the optional emulator only when opening a core."""
    lib = ctypes.CDLL("libmgba.so.0.10")
    # Suppress the per-DMA trace. The default logger is process-wide. Keep
    # both the struct and its Python callback alive for the library's lifetime.
    callback = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p)

    class Logger(ctypes.Structure):
        _fields_ = [("log", callback), ("filter", ctypes.c_void_p)]

    lib.logger = Logger(callback(lambda *_: None), None)
    lib.mLogSetDefaultLogger.argtypes = [ctypes.POINTER(Logger)]
    lib.mLogSetDefaultLogger.restype = None
    lib.mLogSetDefaultLogger(ctypes.byref(lib.logger))
    return lib


class MGBA:
    """Read memory and send controller input through the Linux x86-64 mCore ABI."""

    def __init__(self, rom):
        self.lib = _mgba_library()
        self.version = ctypes.c_char_p.in_dll(self.lib, "projectVersion").value.decode()
        require(sys.platform == "linux" and os.uname().machine == "x86_64"
                and self.version == "0.10.2", "This runner requires Linux x86-64 libmGBA 0.10.2")
        pointer, u32 = ctypes.c_void_p, ctypes.c_uint32
        self.lib.mCoreCreate.restype = pointer
        self.lib.mCoreCreate.argtypes = [ctypes.c_int]
        self.lib.mCoreInitConfig.argtypes = [pointer, ctypes.c_char_p]
        self.lib.mCoreInitConfig.restype = None
        self.lib.mCoreConfigDeinit.argtypes = [pointer]
        self.lib.mCoreConfigDeinit.restype = None
        self.lib.mCoreLoadFile.argtypes = [pointer, ctypes.c_char_p]
        self.lib.mCoreLoadFile.restype = ctypes.c_bool
        self.lib.mCoreAutoloadSave.argtypes = [pointer]
        self.lib.mCoreAutoloadSave.restype = ctypes.c_bool
        self.core = self.lib.mCoreCreate(0)  # mPLATFORM_GBA
        require(self.core, "mGBA could not create a GBA core")

        # offsetof(struct mCore, ...) from the installed build's 0.10.2 headers.
        def method(offset, result, *args):
            address = pointer.from_address(self.core + offset).value
            return ctypes.CFUNCTYPE(result, pointer, *args)(address)

        init = method(4848, ctypes.c_bool)
        self.deinit = method(4856, None)
        self.reset = method(5072, None)
        self.run_frame = method(5080, None)
        self.set_keys = method(5128, None, u32)
        self.read8 = method(5208, u32, u32)
        self.read16 = method(5216, u32, u32)
        self.read32 = method(5224, u32, u32)
        self.write8 = method(5232, None, u32, u32)
        require(init(self.core), "mGBA core initialization failed")
        self.lib.mCoreInitConfig(self.core, None)
        try:
            require(self.lib.mCoreLoadFile(self.core, os.fsencode(rom)), "mGBA could not load the ROM")
            require(self.lib.mCoreAutoloadSave(self.core), "mGBA could not open the battery save")
            self.reset(self.core)
        except BaseException:
            self.close()
            raise

    def close(self):
        self.lib.mCoreConfigDeinit(self.core + 4224)
        self.deinit(self.core)

    def step(self, frames=1, keys=0):
        self.set_keys(self.core, keys)
        for _ in range(frames):
            self.run_frame(self.core)

    def press(self, keys, release=1):
        self.step(2, keys)
        self.step(release)

    def read(self, address, length):
        return bytes(self.read8(self.core, address + index) for index in range(length))


class Game:
    def __init__(self, gba, symbols):
        self.gba = gba
        self.symbols = symbols

    def read(self, name, bits=32, offset=0):
        return {8: self.gba.read8, 16: self.gba.read16, 32: self.gba.read32}[bits](
            self.gba.core, self.symbols[name] + offset)

    def callback(self, name, slot=2):
        return self.read("gMain", offset=(slot - 1) * 4) & ~1 == self.symbols[name]

    def task(self, name):
        # struct Task is 40 bytes. Active flag follows its Thumb function pointer.
        for offset in range(0, 16 * 40, 40):
            if (self.read("gTasks", offset=offset) & ~1 == self.symbols[name]
                    and self.read("gTasks", 8, offset + 4)):
                return offset
        return None

    def wait(self, condition, label, frames, keys=0):
        for frame in range(frames):
            if condition():
                return
            self.gba.step(keys=keys if frame % 12 < 2 else 0)
        raise ValueError(f"Timed out waiting for {label} (callback2=0x{self.read('gMain', offset=4):08x})")

    def blocks(self):
        blocks = self.read("gSaveBlock1Ptr"), self.read("gSaveBlock2Ptr")
        block1, block2 = blocks
        require(0x02000000 <= block1 <= 0x02040000 - HZSV_OFFSET - HZSV_BYTES
                and 0x02000000 <= block2 <= 0x02040000 - 8,
                f"Expected live SaveBlocks in EWRAM, got {blocks}")
        return blocks

    def location(self):
        block, _ = self.blocks()
        return struct.unpack("<bb2xhh", self.gba.read(block + 4, 8))

    def field_control(self):
        return (self.callback("CB1_Overworld", slot=1) and self.callback("CB2_Overworld")
                and self.read("sLockFieldControls", 8) == 0)

    def main_menu(self, status):
        self.wait(lambda: self.callback("CB2_MainMenu"), "title to open the main menu", 1800, START)
        self.wait(lambda: self.task("Task_DisplayMainMenu") is not None, "main menu to display", 300)
        offset = self.task("Task_DisplayMainMenu") + 8  # struct Task.data[0]
        menu_type = self.read("gTasks", 16, offset)
        selected_item = self.read("gTasks", 16, offset + 2)
        require(self.read("gSaveFileStatus", 16) == status, "Unexpected title save status")
        # Type 0 starts with NEW GAME. Types 1–3 all start with CONTINUE.
        expected_types = (0,) if status == SAVE_STATUS_EMPTY else (1, 2, 3)
        require(menu_type in expected_types and selected_item == 0, "Wrong main menu or initial selection")
        self.gba.step(60)  # Let the menu draw and install the input handler.

    def new_game(self):
        self.main_menu(SAVE_STATUS_EMPTY)
        self.wait(lambda: self.callback("CB2_LoadNamingScreen"), "Birch intro and naming screen", 3600, A)
        self.gba.step(100)
        self.gba.press(A, 60)  # First letter on the player keyboard: A.
        self.gba.press(START, 10)  # Move the naming cursor to OK.
        self.gba.press(A)
        self.wait(lambda: self.callback("CB2_Overworld") and self.location()[:2] == TRUCK,
                  "moving truck", 3000, A)
        self.wait(self.field_control, "truck door to open", 1800)
        self.gba.step(75, RIGHT)
        self.wait(lambda: self.location()[:2] in LITTLEROOT_HOUSES_1F,
                  "Littleroot house after the truck cutscene", 2400, A)

    def new_game_and_save(self):
        self.new_game()
        return self.save_game(2, A | START)

    def save_game(self, menu_steps, keys=START):
        self.wait(lambda: self.task("Task_ShowStartMenu") is not None, "Start menu to open", 1800, keys)
        self.gba.step(4)  # Install the Start menu's input handler.
        for _ in range(menu_steps):
            self.gba.press(DOWN)
        self.gba.press(A)
        self.wait(lambda: self.read("sSaveDialogCallback") != 0, "save confirmation", 120)
        _, block2 = self.blocks()
        player = self.gba.read(block2, 8).split(b"\xff", 1)[0]
        require(player == b"\xbb", f"Expected player name A, got {player.hex()}")
        template = self.gba.read(self.symbols["gText_PlayerSavedGame"], 64).split(b"\xff", 1)[0]
        require(template.startswith(b"\xfd\x01"), "Unexpected save success text template")
        success = player + template[2:] + b"\xff"
        self.wait(lambda: self.gba.read(self.symbols["gStringVar4"], len(success)) == success,
                  "SAVE_STATUS_OK success message", 900, A)
        # The game has finished writing Flash. Close the file-backed core at this
        # frame, before mGBA's periodic sync adds its separate 16-byte RTC footer.
        require(self.read("gSaveCounter") == 1, "Expected exactly one completed save")
        return self.snapshot()

    def continue_game(self):
        self.main_menu(SAVE_STATUS_OK)
        self.gba.press(A)
        self.wait(self.field_control, "Continue to restore overworld field control", 900)
        require(self.read("gSaveFileStatus", 16) == SAVE_STATUS_OK, "Continue lost SAVE_STATUS_OK")
        return self.snapshot()

    def snapshot(self):
        block1, block2 = self.blocks()
        record = self.gba.read(block1 + HZSV_OFFSET, HZSV_BYTES)
        validate_hzsv(record)
        return {
            "player_name": self.gba.read(block2, 8).hex(),
            "location": self.location(),
            "position": struct.unpack("<hh", self.gba.read(block1, 4)),
            "save_counter": self.read("gSaveCounter"),
            "hzsv": record.hex(),
        }


def worker(phase, starter=None):
    directory = Path.cwd()
    require(phase in ("save", "continue") and directory.parent == TEMP_ROOT
            and directory.name.startswith(TEMP_PREFIX), "Expected an isolated restart worker")
    rom = directory / ROM_NAME
    require(rom.with_suffix(".sav").exists() == (phase == "continue"),
            f"Unexpected battery save presence for {phase}")
    gba = MGBA(rom)
    try:
        symbols = json.load(sys.stdin)
        if starter:
            from gba_m2a_verify import M2aGame
            game = M2aGame(gba, symbols, starter)
        else:
            game = Game(gba, symbols)
        snapshot = game.new_game_and_save() if phase == "save" else game.continue_game()
    finally:
        gba.close()
    snapshot["pid"] = os.getpid()
    snapshot["mgba"] = gba.version
    Path(f"{phase}.json").write_text(json.dumps(snapshot), encoding="utf-8")


def run_worker(directory, phase, symbols, starter=None):
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "--worker", phase]
    if starter:
        command.append(starter)
    result = subprocess.run(
        command,
        cwd=directory, input=json.dumps(symbols), text=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=90,
    )
    require(result.returncode == 0, f"mGBA {phase} worker failed ({result.returncode}):\n"
            f"{result.stderr}".rstrip())
    return json.loads((directory / f"{phase}.json").read_text(encoding="utf-8"))


def verify(rom, symbols, digest, starter=None):
    # Use an OS temp directory even if TMPDIR points inside the repository.
    with tempfile.TemporaryDirectory(prefix=TEMP_PREFIX, dir=TEMP_ROOT) as temporary:
        directory = Path(temporary)
        shutil.copyfile(rom, directory / ROM_NAME)
        require(hashlib.sha256((directory / ROM_NAME).read_bytes()).hexdigest() == digest,
                "ROM changed while copying to the temporary directory")
        saved = run_worker(directory, "save", symbols, starter)
        flash = (directory / ROM_NAME).with_suffix(".sav").read_bytes()
        record = flash_hzsv(flash, saved["save_counter"])
        require(record.hex() == saved["hzsv"], "Flash HZSV differs from live HZSV")

        restored = run_worker(directory, "continue", symbols, starter)
        save_pid, continue_pid = saved.pop("pid"), restored.pop("pid")
        require(save_pid != continue_pid, "Expected separate mGBA processes")
        for field, expected in saved.items():
            require(restored[field] == expected, f"Continue changed {field}")

    group, number, x, y = saved["location"]
    pos_x, pos_y = saved["position"]
    print(f"ROM SHA-256 {digest}")
    milestones = f"{starter.title()} defeats Roxanne -> Route 104 pier" if starter else "New Game -> Littleroot"
    print(f"PASS mGBA {saved['mgba']} process {save_pid}: {milestones} -> SAVE (SAVE_STATUS_OK)")
    print(f"PASS FLASH1M: {len(flash):,} B, save counter {saved['save_counter']}, "
          f"HZSV v3, {len(record):,} B, CRC32 {validate_hzsv(record):08x}")
    print(f"PASS mGBA {restored['mgba']} process {continue_pid}: CONTINUE (SAVE_STATUS_OK) restored "
          f"player A, map group {group}, map {number}, warp ({x}, {y}), "
          f"player tile ({pos_x}, {pos_y}), save counter and all HZSV bytes")
    if starter:
        print("PASS Stone Badge, one TM39, Route 104 pier and Hoenn completion bit 193 persisted. "
              "Roxanne's revisit and the dock's one-badge refusal both passed after Continue.")


def main(m2a_only=False):
    parser = argparse.ArgumentParser(description=(
        "Verify the M2a release ROM from Roxanne through Save and Continue." if m2a_only else __doc__))
    parser.add_argument("--rom", type=Path, help="release ROM (default: latest verified bundle)")
    if m2a_only:
        from gba_m2a_verify import STARTERS
        parser.add_argument("--starter", choices=("all", *STARTERS), default="all",
                            help="Hoenn starter to verify (default: all)")
        parser.set_defaults(m2a=True)
    else:
        parser.add_argument("--m2a", action="store_true", help="verify the M2a checkpoint for all starters")
        parser.set_defaults(starter="all")
    debug = parser.add_mutually_exclusive_group()
    debug.add_argument("--elf", type=Path, help="matching ARM ELF symbol table (default: ELF beside ROM)")
    debug.add_argument("--map", type=Path, help="matching GNU linker map")
    args = parser.parse_args()
    receipt = {}
    if args.rom is None:
        artifacts = ROOT / ".local/artifacts/gba"
        latest = json.loads((artifacts / "latest.json").read_text(encoding="utf-8"))
        bundle = artifacts / latest["path"]
        receipt = json.loads((bundle / "receipt.json").read_text(encoding="utf-8"))["sha256"]
        rom = bundle / ROM_NAME
    else:
        rom = args.rom.resolve()
    digest = hashlib.sha256(rom.read_bytes()).hexdigest()
    if receipt:
        require(digest == receipt[ROM_NAME], "ROM SHA-256 differs from the latest build receipt")

    debug_file = args.map or args.elf or rom.with_suffix(".elf")
    data = debug_file.read_bytes()
    if receipt and args.elf is None and args.map is None:
        require(hashlib.sha256(data).hexdigest() == receipt[debug_file.name],
                "ELF SHA-256 differs from the latest build receipt")
    required = SYMBOLS
    starters = (None,)
    if args.m2a:
        from gba_m2a_verify import M2A_RELEASE_SHA256, M2A_SYMBOLS, STARTERS
        require(digest == M2A_RELEASE_SHA256,
                f"Expected M2a release ROM SHA-256 {M2A_RELEASE_SHA256}, got {digest}")
        required |= M2A_SYMBOLS
        starters = STARTERS if args.starter == "all" else (args.starter,)
    symbols = map_symbols(data.decode("utf-8"), required) if args.map else elf_symbols(data, required)
    for starter in starters:
        verify(rom, symbols, digest, starter)


def cli(m2a_only=False):
    try:
        if sys.argv[1:2] == ["--worker"]:
            worker(*sys.argv[2:])
        else:
            main(m2a_only)
    except (OSError, ValueError, KeyError, struct.error, subprocess.TimeoutExpired) as error:
        sys.exit(f"FAIL: {error}")


if __name__ == "__main__":
    cli()
