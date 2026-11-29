"""Unit tests for ROM table discovery, bitstream decoding, and extraction."""

import struct
import unittest

import extractor

BULBASAUR_SIG = bytes([1, 45, 49, 49, 45, 65, 22, 3, 45, 64])
POKEDEX_ORDER_SIG = bytes([112, 115, 32, 35, 21, 100, 34, 80, 2, 103])
PALETTE_DEX_1_TO_15_SIG = bytes(
    [
        0x16,
        0x16,
        0x16,
        0x12,
        0x12,
        0x12,
        0x13,
        0x13,
        0x13,
        0x16,
        0x16,
        0x13,
        0x18,
        0x18,
        0x18,
    ]
)


class BitWriter:
    """MSB-first bit writer used to synthesize compressed sprite streams."""

    def __init__(self) -> None:
        self._bits: list[int] = []

    def write_bit(self, bit: int) -> None:
        self._bits.append(bit & 1)

    def write_bits(self, value: int, count: int) -> None:
        for shift in range(count - 1, -1, -1):
            self._bits.append((value >> shift) & 1)

    def to_bytes(self) -> bytes:
        padded = list(self._bits)
        while len(padded) % 8 != 0:
            padded.append(0)
        out = bytearray()
        for idx in range(0, len(padded), 8):
            byte = 0
            for bit in padded[idx : idx + 8]:
                byte = (byte << 1) | bit
            out.append(byte)
        return bytes(out)


def encode_constant_zero_bitplane(writer: BitWriter, total_pairs: int) -> None:
    """Encodes an all-zero bitplane using a single RLE zero-run packet."""
    # packet_type = 0 (RLE zero run)
    writer.write_bit(0)
    # Find k such that (1 << (k + 1)) - 1 <= total_pairs < (1 << (k + 2)) - 1
    prefix_ones = 0
    while (1 << (prefix_ones + 2)) - 1 <= total_pairs:
        prefix_ones += 1
    base = (1 << (prefix_ones + 1)) - 1
    val_bits = total_pairs - base
    for _ in range(prefix_ones):
        writer.write_bit(1)
    writer.write_bit(0)
    writer.write_bits(val_bits, prefix_ones + 1)


def encode_literal_bitplane(writer: BitWriter, pairs: list[int]) -> None:
    """Encodes a bitplane of non-zero 2-bit pairs using literal packet."""
    writer.write_bit(1)
    for pair in pairs:
        writer.write_bits(pair, 2)


def make_compressed_sprite(
    width_tiles: int,
    height_tiles: int,
    primary_plane: int,
    mode: int,
    first_pairs: list[int] | None = None,
    second_pairs: list[int] | None = None,
) -> bytes:
    """Builds a valid Gen 1 compressed sprite bitstream for testing."""
    writer = BitWriter()
    writer.write_bits(width_tiles, 4)
    writer.write_bits(height_tiles, 4)
    writer.write_bit(primary_plane)

    total_pairs = (width_tiles * 4) * (height_tiles * 8)
    if first_pairs is None:
        encode_constant_zero_bitplane(writer, total_pairs)
    else:
        encode_literal_bitplane(writer, first_pairs)

    if mode == 0:
        writer.write_bit(0)
    elif mode == 1:
        writer.write_bits(0b10, 2)
    else:
        writer.write_bits(0b11, 2)

    if second_pairs is None:
        encode_constant_zero_bitplane(writer, total_pairs)
    else:
        encode_literal_bitplane(writer, second_pairs)

    return writer.to_bytes()


def build_synthetic_rom() -> bytes:
    """Constructs a minimal synthetic Pokemon Yellow ROM for all 151 mons."""
    rom = bytearray(0x0E * 0x4000)

    # 1. Place PokedexOrder table in bank 0 (maps internal IDs 1..151)
    pokedex_order_off = 0x1000
    rom[pokedex_order_off : pokedex_order_off + len(POKEDEX_ORDER_SIG)] = (
        POKEDEX_ORDER_SIG
    )
    used_dex = set(POKEDEX_ORDER_SIG)
    remaining_dex = [d for d in range(1, 152) if d not in used_dex]
    cursor = len(POKEDEX_ORDER_SIG)
    for dex_num in remaining_dex:
        rom[pokedex_order_off + cursor] = dex_num
        cursor += 1
    while cursor < 190:
        rom[pokedex_order_off + cursor] = 0
        cursor += 1

    # 2. Place MonsterPalettes and SuperPalettes in bank 1
    mon_pal_off = 0x4200
    rom[mon_pal_off] = 0x00
    rom[mon_pal_off + 1 : mon_pal_off + 1 + len(PALETTE_DEX_1_TO_15_SIG)] = (
        PALETTE_DEX_1_TO_15_SIG
    )
    for dex_num in range(16, 152):
        rom[mon_pal_off + dex_num] = dex_num % 4

    super_pal_off = mon_pal_off + 152
    # Populate 0x20 palettes (8 bytes each) with distinct BGR555 colors
    for pal_id in range(0x20):
        words = (
            0x7FFF,  # White
            ((pal_id & 0x1F) << 10) | 0x03E0,
            0x001F,  # Red
            0x0000,  # Black
        )
        entry_off = super_pal_off + pal_id * 8
        rom[entry_off : entry_off + 8] = struct.pack("<4H", *words)

    # 3. Place one valid compressed 1x1-tile sprite at 0x4000 in banks 0x09..0D
    # 1x1 tile = 4 column pairs x 8 rows = 32 pairs
    sprite_bytes = make_compressed_sprite(
        width_tiles=1,
        height_tiles=1,
        primary_plane=0,
        mode=0,
        first_pairs=[0b10] * 32,
        second_pairs=None,
    )
    for bank in range(0x09, 0x0E):
        bank_start = bank * 0x4000
        rom[bank_start : bank_start + len(sprite_bytes)] = sprite_bytes

    # 4. Place BaseStats table (151 entries x 28 bytes) in bank 2
    base_stats_off = 0x8000
    for dex_num in range(1, 152):
        h_off = base_stats_off + (dex_num - 1) * extractor.HEADER_SIZE
        if dex_num == 1:
            rom[h_off : h_off + len(BULBASAUR_SIG)] = BULBASAUR_SIG
        else:
            rom[h_off] = dex_num
        # Point front sprite pointer (bytes 0x0B..0x0C) to 0x4000 in its bank
        rom[h_off + 0x0B : h_off + 0x0D] = struct.pack("<H", 0x4000)

    return bytes(rom)


class TestBitstreamReader(unittest.TestCase):
    """Tests MSB-first bitstream reading across byte boundaries."""

    def test_read_bit_and_read_bits(self) -> None:
        reader = extractor.BitstreamReader(bytes([0b10110010, 0b01011100]), 0)
        self.assertEqual(reader.read_bit(), 1)
        self.assertEqual(reader.read_bit(), 0)
        self.assertEqual(reader.read_bits(4), 0b1100)
        # Spans across byte 0 (last 2 bits: 10) and byte 1 (first 3 bits: 010)
        self.assertEqual(reader.read_bits(5), 0b10010)
        self.assertEqual(reader.read_bits(5), 0b11100)


class TestRomDiscoveryAndPalettes(unittest.TestCase):
    """Tests table discovery, bank mapping, and BGR555 palette decoding."""

    def test_find_base_stats_offset(self) -> None:
        rom = b"\x00" * 32 + BULBASAUR_SIG + b"\x00" * 32
        self.assertEqual(extractor.find_base_stats_offset(rom), 32)
        with self.assertRaises(ValueError):
            extractor.find_base_stats_offset(b"\x00" * 64)

    def test_get_internal_index_map(self) -> None:
        rom = build_synthetic_rom()
        mapping = extractor.get_internal_index_map(rom)
        self.assertEqual(len(mapping), 151)
        self.assertEqual(set(mapping.keys()), set(range(1, 152)))
        with self.assertRaises(ValueError):
            extractor.get_internal_index_map(b"\x00" * 256)

    def test_get_sprite_bank_boundaries(self) -> None:
        expected = [
            (0x01, 0x09),
            (0x1E, 0x09),
            (0x1F, 0x0A),
            (0x49, 0x0A),
            (0x4A, 0x0B),
            (0x73, 0x0B),
            (0x74, 0x0C),
            (0x98, 0x0C),
            (0x99, 0x0D),
            (0xBE, 0x0D),
        ]
        for internal_id, bank in expected:
            self.assertEqual(extractor.get_sprite_bank(internal_id), bank)

    def test_decode_bgr555_palette(self) -> None:
        # Black, White, Red (R=31), Green (G=31)
        raw = struct.pack("<4H", 0x0000, 0x7FFF, 0x001F, 0x03E0)
        self.assertEqual(
            extractor.decode_bgr555_palette(raw),
            [(0, 0, 0), (255, 255, 255), (255, 0, 0), (0, 255, 0)],
        )
        # Pure Blue (B=31)
        blue_raw = struct.pack("<4H", 0x7C00, 0, 0, 0)
        self.assertEqual(
            extractor.decode_bgr555_palette(blue_raw)[0],
            (0, 0, 255),
        )

    def test_extract_pokemon_palettes_invalid_rom(self) -> None:
        with self.assertRaises(ValueError):
            extractor.extract_pokemon_palettes(b"\x00" * 512)


class TestSpriteDecompression(unittest.TestCase):
    """Tests bitplane delta/XOR decoding and all 3 compression modes."""

    def test_delta_decode_and_xor_grids(self) -> None:
        grid = [[1, 0, 0, 1, 0, 1]]
        extractor.delta_decode(grid)
        self.assertEqual(grid, [[1, 1, 1, 0, 0, 1]])

        dest = [[1, 0, 1, 0]]
        src = [[1, 1, 0, 0]]
        extractor.xor_grids(dest, src)
        self.assertEqual(dest, [[0, 1, 1, 0]])

    def test_decompress_all_modes_and_alignment(self) -> None:
        # 1x1 tile -> 8x8 pixels placed at pad_x=24, pad_y=48 on 56x56 canvas
        for mode in (0, 1, 2):
            for primary in (0, 1):
                data = make_compressed_sprite(
                    width_tiles=1,
                    height_tiles=1,
                    primary_plane=primary,
                    mode=mode,
                    first_pairs=[0b10] * 32,
                    second_pairs=None,
                )
                canvas = extractor.decompress_sprite_indices(data, 0)
                self.assertEqual(len(canvas), extractor.CANVAS_SIZE)
                self.assertEqual(len(canvas[0]), extractor.CANVAS_SIZE)
                # Pixels outside centered bottom 8x8 region must be 0
                self.assertEqual(canvas[0][0], 0)
                self.assertEqual(canvas[47][24], 0)
                # Inside 8x8 region: all pairs [1, 0] -> delta-decoded to
                # alternating [1, 1, 0, 0, 1, 1, 0, 0] in primary plane.
                row = canvas[48][24:32]
                self.assertTrue(all(0 <= px <= 3 for px in row))
                self.assertTrue(any(px > 0 for px in row))
                if mode in (1, 2):
                    # Second plane XORs with decoded first plane -> both planes
                    # match, yielding color index 3 on active pixels.
                    self.assertEqual(row, [3, 3, 0, 0, 3, 3, 0, 0])
                elif primary == 0:
                    self.assertEqual(row, [1, 1, 0, 0, 1, 1, 0, 0])
                else:
                    self.assertEqual(row, [2, 2, 0, 0, 2, 2, 0, 0])

    def test_decompress_invalid_dimensions_raises(self) -> None:
        # width=0, height=0 -> invalid
        with self.assertRaises(ValueError):
            extractor.decompress_sprite_indices(bytes([0x00, 0x00]), 0)
        # width=8, height=8 -> invalid (> 7)
        with self.assertRaises(ValueError):
            extractor.decompress_sprite_indices(bytes([0x88, 0x00]), 0)

    def test_extract_rom_data_end_to_end(self) -> None:
        rom = build_synthetic_rom()
        sprites, palettes = extractor.extract_rom_data(rom)
        self.assertEqual(len(sprites), 151)
        self.assertEqual(len(palettes), 151)
        for dex_num in range(1, 152):
            self.assertEqual(len(sprites[dex_num]), extractor.CANVAS_SIZE)
            self.assertEqual(len(sprites[dex_num][0]), extractor.CANVAS_SIZE)
            self.assertEqual(len(palettes[dex_num]), 4)
        # First row of active 8x8 area matches our mode-0 primary-0 sprite
        self.assertEqual(sprites[1][48][24:32], [1, 1, 0, 0, 1, 1, 0, 0])

    def test_extract_rom_data_rejects_bad_bytes(self) -> None:
        with self.assertRaises(ValueError):
            extractor.extract_rom_data(b"not a valid pokemon rom")


if __name__ == "__main__":
    unittest.main()
