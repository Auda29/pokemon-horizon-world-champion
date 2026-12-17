#!/usr/bin/env python3
"""Verify the M2a release ROM from Roxanne through Save and Continue."""
import struct

from gba_save_restart_test import A, DOWN, RIGHT, HZSV_BYTES, HZSV_OFFSET, Game, cli, require

M2A_RELEASE_SHA256 = "57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e"
# Birch selection, species, trained level, and a move from the level-up learnset.
STARTERS = {
    "treecko": (0, "SPECIES_TREECKO", 26, "MOVE_MEGA_DRAIN"),
    "torchic": (1, "SPECIES_TORCHIC", 43, "MOVE_FLAMETHROWER"),
    "mudkip": (2, "SPECIES_MUDKIP", 28, "MOVE_WATER_GUN"),
}

M2A_SYMBOLS = frozenset("""
    MAP_RUSTBORO_CITY_GYM MAP_RUSTBORO_CITY MAP_ROUTE104
    ITEM_TM_ROCK_TOMB POCKET_TM_HM
    ScrCmd_createmon sGlobalScriptContext sGlobalScriptContextStatus
    gBattleOutcome CB2_InitBattle gBagPockets
    RustboroCity_Gym_Text_AlphaCompletion RustboroCity_Gym_Text_RoxannePostBattle
    Route104_Text_HorizonDockLocked
""".split()) | {symbol for _, species, _, attack in STARTERS.values() for symbol in (species, attack)}

# Pinned expansion event opcodes and prologue variables.
END, SETVAR, CALLNATIVE, WAITSTATE, SETFLAG, WARP = 0x02, 0x16, 0x23, 0x27, 0x29, 0x39
VAR_STARTER_MON, VAR_BIRCH_LAB_STATE, VAR_PETALBURG_GYM_STATE = 0x4023, 0x4084, 0x4085
FLAG_RESCUED_BIRCH, FLAG_SYS_POKEMON_GET = 0x52, 0x860
UP = 0x040
HOENN_RECORD = 16 + 2 * 96  # HZSV v3 region 2, 96 bytes per region.
ROUTE104_PIER = 0x03000002
COMPLETION_BIT = 193
ENCRYPTION_KEY_OFFSET = 0x44  # SaveBlock2 layout in the pinned engine.


class M2aGame(Game):
    def __init__(self, gba, symbols, starter):
        super().__init__(gba, symbols)
        self.starter = starter

    def write(self, address, data):
        for offset, value in enumerate(data):
            self.gba.write8(self.gba.core, address + offset, value)

    def run_fixture(self, script):
        """Run short setup or travel scripts through the release event interpreter."""
        require(self.field_control(), "Expected free field control before checkpoint setup")
        # Use the unused tail of the message buffer as transient script storage.
        scratch = self.symbols["gStringVar4"] + 512
        context = self.symbols["sGlobalScriptContext"]
        require(self.read("sGlobalScriptContextStatus", 8) == 2, "Expected a stopped field script")
        self.write(scratch, script + bytes([END]))
        # ScriptContext prefix: empty stack, bytecode mode, no native handler, script pointer.
        self.write(context, struct.pack("<BB2xII", 0, 1, 0, scratch))
        self.write(self.symbols["sGlobalScriptContextStatus"], b"\0")
        self.gba.step()
        self.wait(self.field_control, "checkpoint script to finish", 600)

    def map_is(self, name):
        group, number = self.location()[:2]
        return (group << 8) | number == self.symbols[name]

    def tile(self):
        block1, _ = self.blocks()
        return struct.unpack("<hh", self.gba.read(block1, 4))

    def warp(self, name, x, y, setup=b""):
        group, number = divmod(self.symbols[name], 256)
        script = setup + struct.pack("<BBBBhhB", WARP, group, number, 0xFF, x, y, WAITSTATE)
        self.run_fixture(script)
        require(self.map_is(name), f"Checkpoint warp to {name} failed")

    def start_at_roxanne(self):
        self.new_game()
        self.gba.step(90)  # Allow the house arrival scene to start.
        self.wait(self.field_control, "Littleroot field control", 1200, A)
        _, block2 = self.blocks()
        # Faster text, Set battle style, and battle animations off.
        self.write(block2 + 0x14, struct.pack("<H", 2 | (1 << 9) | (1 << 10)))

        # Seed a pre-Gym opening checkpoint. The party starts with a trained starter
        # and the original Birch story variables, as in a pre-Horizon Hoenn save.
        # Production scripts perform the battle, grant the rewards and discover the pier.
        selection, species, level, attack = STARTERS[self.starter]
        setup = b"".join(struct.pack("<BHH", SETVAR, var, value) for var, value in (
            (VAR_STARTER_MON, selection), (VAR_BIRCH_LAB_STATE, 3), (VAR_PETALBURG_GYM_STATE, 2)
        ))
        setup += b"".join(struct.pack("<BH", SETFLAG, flag)
                          for flag in (FLAG_RESCUED_BIRCH, FLAG_SYS_POKEMON_GET))
        # createmon player, slot 0, selected species and level, with move 1 overridden.
        setup += struct.pack("<BIBBHHIH", CALLNATIVE, self.symbols["ScrCmd_createmon"] | 1,
                             0, 0, self.symbols[species], level, 1 << 17, self.symbols[attack])
        self.warp("MAP_RUSTBORO_CITY_GYM", 5, 3, setup)
        self.gba.press(UP, 20)
        require(self.badge_state() == (0, 0, False, False), "The checkpoint already has M2a rewards")

    def message_is(self, name):
        # These dialogue lines begin with literal text, before any placeholders.
        prefix = self.gba.read(self.symbols[name], 16)
        return self.gba.read(self.symbols["gStringVar4"], len(prefix)) == prefix

    def talk(self, message, forbidden=None, frames=2400):
        self.gba.press(A)
        require(not self.field_control(), f"Interaction did not start for {message}")
        seen = False
        for frame in range(frames):
            if self.field_control():
                require(seen, f"Expected dialogue {message}")
                return
            seen |= self.message_is(message)
            if forbidden is not None:
                require(not self.message_is(forbidden), f"Unexpected dialogue {forbidden}")
            self.gba.step(keys=A if frame % 8 == 0 else 0)
        raise ValueError(f"Timed out clearing dialogue {message}")

    def badge_state(self):
        block1, block2 = self.blocks()
        record = self.gba.read(block1 + HZSV_OFFSET, HZSV_BYTES)
        badges = struct.unpack_from("<H", record, HOENN_RECORD)[0]
        completion_byte = record[HOENN_RECORD + 4 + COMPLETION_BIT // 8]
        complete = bool(completion_byte & (1 << (COMPLETION_BIT % 8)))
        pier = ROUTE104_PIER in struct.unpack_from("<8I", record, HOENN_RECORD + 36)

        # BagPocket contains an ARM pointer, a packed 10-bit capacity and 6-bit pocket ID.
        pocket = self.symbols["gBagPockets"] + 8 * self.symbols["POCKET_TM_HM"]
        slots, packed = struct.unpack("<IH", self.gba.read(pocket, 6))
        capacity = packed & 0x3FF
        require(block1 <= slots and slots + capacity * 4 <= block1 + HZSV_OFFSET and capacity > 0,
                f"Invalid live TM pocket (block={block1:#x}, slots={slots:#x}, capacity={capacity})")
        key = self.gba.read16(self.gba.core, block2 + ENCRYPTION_KEY_OFFSET)
        tm39 = sum(quantity ^ key for item, quantity
                   in struct.iter_unpack("<HH", self.gba.read(slots, capacity * 4))
                   if item == self.symbols["ITEM_TM_ROCK_TOMB"])
        return badges, tm39, pier, complete

    def check_dock(self):
        self.talk("Route104_Text_HorizonDockLocked")
        require(self.map_is("MAP_ROUTE104"), "Dock interaction departed Route 104")
        require(self.badge_state() == (1, 1, True, True),
                "Expected Stone Badge, one TM39, Route 104 pier and completion flag")

    def new_game_and_save(self):
        self.start_at_roxanne()
        self.gba.press(A)
        self.wait(lambda: self.callback("CB2_InitBattle"), "production Roxanne battle", 1600, A)
        self.wait(lambda: self.message_is("RustboroCity_Gym_Text_AlphaCompletion"),
                  "Roxanne's completion announcement", 8000, A)
        self.wait(self.field_control, "Roxanne's reward scene to finish", 1200, A)
        require(self.read("gBattleOutcome", 8) == 1, "Roxanne battle did not end in a win")
        require(self.badge_state() == (1, 1, False, True), "Unexpected Roxanne rewards")

        self.warp("MAP_RUSTBORO_CITY_GYM", 5, 18)
        self.gba.step(24, DOWN)
        self.wait(lambda: self.map_is("MAP_RUSTBORO_CITY") and self.field_control(),
                  "walk out of Rustboro Gym", 600)
        self.gba.step(32)  # Finish the exit step.
        x, y = self.tile()
        self.gba.step(24, RIGHT)
        self.gba.step(32)
        require(self.tile()[0] > x and self.field_control(), "East exit from Rustboro Gym stalled")
        self.gba.step(24, DOWN)
        self.gba.step(32)
        require(self.tile()[1] > y and self.field_control(), "South exit from Rustboro Gym stalled")

        self.warp("MAP_ROUTE104", 13, 51)
        self.check_dock()
        return self.save_game(3) | {"badge_state": list(self.badge_state())}

    def continue_game(self):
        restored = super().continue_game() | {"badge_state": list(self.badge_state())}
        require(self.map_is("MAP_ROUTE104") and restored["badge_state"] == [1, 1, True, True],
                "Continue did not restore the Route 104 Badge 1 checkpoint")
        self.check_dock()
        self.warp("MAP_RUSTBORO_CITY_GYM", 5, 3)
        self.gba.press(UP, 20)
        self.talk("RustboroCity_Gym_Text_RoxannePostBattle",
                  forbidden="RustboroCity_Gym_Text_AlphaCompletion")
        require(self.badge_state() == (1, 1, True, True), "Roxanne's revisit changed the rewards")
        return restored


if __name__ == "__main__":
    cli(m2a_only=True)
