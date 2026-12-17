"""Exercise the restart runner's parsers without a ROM or mGBA installed."""
import struct
import unittest
import zlib

from tools import gba_save_restart_test as restart


class GbaSaveRestartTests(unittest.TestCase):
    def test_linker_map_symbols(self):
        source = (
            " .text          0x08123454  0x60 main.o\n"
            "                0x08123454        CB2_MainMenu.lto_priv.0\n"
            "                0x0300237c        gSaveBlock1Ptr\n"
        )
        required = {"CB2_MainMenu", "gSaveBlock1Ptr"}
        self.assertEqual(restart.map_symbols(source, required), {
            "CB2_MainMenu": 0x08123454, "gSaveBlock1Ptr": 0x0300237c,
        })
        with self.assertRaisesRegex(ValueError, "Missing symbols: gSaveCounter"):
            restart.map_symbols(source, required | {"gSaveCounter"})
        with self.assertRaisesRegex(ValueError, "Ambiguous symbol: CB2_MainMenu"):
            restart.map_symbols(source + "    0x08123458 CB2_MainMenu\n", required)

    def test_arm_elf_static_symbols(self):
        header = bytearray(52)
        header[:7] = b"\x7fELF\x01\x01\x01"
        struct.pack_into("<H", header, 18, 40)  # EM_ARM
        struct.pack_into("<I", header, 32, len(header))
        struct.pack_into("<HH", header, 46, 40, 3)
        names = b"\0callback\0status\0"
        # The function carries the Thumb bit. An odd-addressed object keeps its low bit.
        symbols = (bytes(16) + struct.pack("<IIIBBH", 1, 0x08123455, 0, 0x02, 0, 1)
                   + struct.pack("<IIIBBH", 10, 0x03004b87, 1, 0x11, 0, 1))
        names_offset = len(header) + 3 * 40
        sections = (bytes(40)
                    + struct.pack("<10I", 0, 3, 0, 0, names_offset, len(names), 0, 0, 1, 0)
                    + struct.pack("<10I", 0, 2, 0, 0, names_offset + len(names),
                                  len(symbols), 1, 0, 4, 16))
        elf = header + sections + names + symbols
        self.assertEqual(restart.elf_symbols(elf, {"callback", "status"}), {
            "callback": 0x08123454, "status": 0x03004b87,
        })
        with self.assertRaisesRegex(ValueError, "Invalid ELF symbol table"):
            restart.elf_symbols(elf[:-1], {"callback"})

    def test_flash_slot_hzsv(self):
        record = bytearray(1024)
        struct.pack_into("<4sHH", record, 0, b"HZSV", 3, 1024)
        record[405] = 4
        crc = zlib.crc32(record[:8] + record[12:])
        struct.pack_into("<I", record, 8, crc)
        self.assertEqual(restart.validate_hzsv(record), crc)
        save = bytearray(b"\xff" * 131072)
        # Generation 1 uses the second slot and rotates sector 0 to physical sector 15.
        for physical in range(14):
            index = (physical - 1) % 14
            footer = (15 + physical) * 4096 - 12
            struct.pack_into("<HHII", save, footer, index, 0, 0x08012025, 1)
        offset = (14 + 5) * 4096 + (0x3340 - 3 * 3968)  # SaveBlock1 sector ID 4
        save[offset:offset + 1024] = record
        self.assertEqual(restart.flash_hzsv(save, 1), record)
        with self.assertRaisesRegex(ValueError, "131,072-byte FLASH1M"):
            restart.flash_hzsv(save + bytes(16), 1)
        with self.assertRaisesRegex(ValueError, "Invalid sector"):
            restart.flash_hzsv(save, 0)
        save[offset + 600] ^= 1
        with self.assertRaisesRegex(ValueError, "CRC32 mismatch"):
            restart.flash_hzsv(save, 1)
        save[offset + 4] = 2
        with self.assertRaisesRegex(ValueError, "Expected HZSV magic, version 3 and length 1,024"):
            restart.flash_hzsv(save, 1)
