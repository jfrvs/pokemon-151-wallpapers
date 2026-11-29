"""Unit tests for colorization, clustering, layout, and export helpers."""

import io
import unittest
import zipfile

from PIL import Image

import extractor
import wallpaper


def make_test_grid(fill_idx: int = 1) -> extractor.SpriteGrid:
    """Creates a 56x56 sprite grid with a centered 20x20 colored square."""
    grid = [[0] * extractor.CANVAS_SIZE for _ in range(extractor.CANVAS_SIZE)]
    for y in range(18, 38):
        for x in range(18, 38):
            grid[y][x] = fill_idx
    return grid


class TestColorOperations(unittest.TestCase):
    """Tests hex parsing, gradient palettes, and color transformations."""

    def test_hex_to_rgb(self) -> None:
        self.assertEqual(wallpaper.hex_to_rgb("#1E1E24"), (30, 30, 36))
        self.assertEqual(wallpaper.hex_to_rgb("FF8000"), (255, 128, 0))

    def test_build_interpolated_palette(self) -> None:
        pal = wallpaper.build_interpolated_palette("#000000", "#FFFFFF")
        self.assertEqual(len(pal), 4)
        self.assertEqual(pal[0], (0, 0, 0))
        self.assertEqual(pal[1], (85, 85, 85))
        self.assertEqual(pal[2], (170, 170, 170))
        self.assertEqual(pal[3], (255, 255, 255))

    def test_transform_color_swaps_hue_and_invert(self) -> None:
        # Channel swap
        self.assertEqual(
            wallpaper.transform_color((10, 20, 30), channel_order=(2, 1, 0)),
            (30, 20, 10),
        )
        # Hue rotation: pure red + 120 deg -> pure green
        self.assertEqual(
            wallpaper.transform_color((255, 0, 0), hue_shift=120),
            (0, 255, 0),
        )
        # Hue rotation: pure red - 120 deg -> pure blue
        self.assertEqual(
            wallpaper.transform_color((255, 0, 0), hue_shift=-120),
            (0, 0, 255),
        )
        # Inversion
        self.assertEqual(
            wallpaper.transform_color((10, 20, 30), invert=True),
            (245, 235, 225),
        )

    def test_transform_palette_map_bg_slot_behavior(self) -> None:
        base = {1: [(10, 20, 30), (255, 0, 0), (0, 255, 0), (0, 0, 255)]}
        keep_bg = wallpaper.transform_palette_map(
            base, invert=True, transform_bg_slot=False
        )
        self.assertEqual(keep_bg[1][0], (10, 20, 30))
        self.assertEqual(keep_bg[1][1], (0, 255, 255))

        shift_bg = wallpaper.transform_palette_map(
            base, invert=True, transform_bg_slot=True
        )
        self.assertEqual(shift_bg[1][0], (245, 235, 225))


class TestColorClassification(unittest.TestCase):
    """Tests HSV hue bucketing and dominant foreground color clustering."""

    def test_classify_rgb_hue_categories(self) -> None:
        samples = {
            "Red": (240, 20, 20),
            "Orange / Brown": (230, 120, 20),
            "Yellow": (240, 230, 20),
            "Green": (30, 200, 50),
            "Cyan / Teal": (20, 210, 210),
            "Blue": (30, 60, 240),
            "Purple / Pink": (200, 40, 220),
            "Neutral": (128, 128, 128),
        }
        for expected, rgb in samples.items():
            self.assertEqual(wallpaper.classify_rgb_hue(*rgb), expected)
        # Very dark color should also be classified as Neutral
        self.assertEqual(wallpaper.classify_rgb_hue(20, 5, 5), "Neutral")

    def test_classify_sprite_color_and_categorize(self) -> None:
        red_pal = [(0, 0, 255), (240, 20, 20), (180, 10, 10), (0, 0, 0)]
        blue_pal = [(255, 0, 0), (20, 60, 240), (10, 40, 200), (0, 0, 0)]
        empty_grid = [[0] * 56 for _ in range(56)]

        # Background slot 0 is ignored even if strongly colored
        self.assertEqual(
            wallpaper.classify_sprite_color(make_test_grid(1), red_pal),
            "Red",
        )
        self.assertEqual(
            wallpaper.classify_sprite_color(empty_grid, red_pal),
            "Neutral",
        )

        sprites = {1: make_test_grid(1), 2: make_test_grid(1), 3: empty_grid}
        palettes = {1: red_pal, 2: blue_pal, 3: red_pal}
        groups = wallpaper.categorize_all_sprites(sprites, palettes)
        self.assertEqual(groups["Red"], [1])
        self.assertEqual(groups["Blue"], [2])
        self.assertEqual(groups["Neutral"], [3])


class TestLayoutCalculations(unittest.TestCase):
    """Tests row distribution, space-filling arrangements, and coordinates."""

    def test_distribute_row_counts_all_modes(self) -> None:
        # Exact division
        for mode in wallpaper.REMAINDER_MODES:
            self.assertEqual(
                wallpaper.distribute_row_counts(12, 3, mode),
                [4, 4, 4],
            )
        # Uneven division: 14 items across 5 rows -> base=2, rem=4
        for mode in wallpaper.REMAINDER_MODES:
            counts = wallpaper.distribute_row_counts(14, 5, mode)
            self.assertEqual(len(counts), 5)
            self.assertEqual(sum(counts), 14)
            self.assertEqual(max(counts) - min(counts), 1)

        self.assertEqual(
            wallpaper.distribute_row_counts(12, 5, "Top Heavy (Contiguous)"),
            [3, 3, 2, 2, 2],
        )
        self.assertEqual(
            wallpaper.distribute_row_counts(
                12, 5, "Bottom Heavy (Contiguous)"
            ),
            [2, 2, 2, 3, 3],
        )
        self.assertEqual(
            wallpaper.distribute_row_counts(12, 5, "Centered (Contiguous)"),
            [2, 3, 3, 2, 2],
        )
        self.assertEqual(
            wallpaper.distribute_row_counts(12, 5, "Alternate (Top Heavy)"),
            [3, 2, 3, 2, 2],
        )
        self.assertEqual(
            wallpaper.distribute_row_counts(12, 5, "Alternate (Bottom Heavy)"),
            [2, 2, 3, 2, 3],
        )
        self.assertEqual(
            wallpaper.distribute_row_counts(12, 5, "Alternate (Centered)"),
            [2, 3, 2, 3, 2],
        )

    def test_compute_row_arrangements(self) -> None:
        self.assertEqual(
            wallpaper.compute_row_arrangements(0, (1920, 1080), 2),
            [],
        )
        # Too small to fit 151 sprites of 56x56
        self.assertEqual(
            wallpaper.compute_row_arrangements(151, (320, 240), 5),
            [],
        )
        arrs = wallpaper.compute_row_arrangements(151, (1920, 1080), 2)
        self.assertTrue(len(arrs) > 0)
        # Sorted by ascending score
        scores = [a.score for a in arrs]
        self.assertEqual(scores, sorted(scores))
        for arr in arrs:
            self.assertGreaterEqual(arr.auto_scale, 1)
            self.assertGreater(arr.fill_pct, 0.0)
            self.assertLessEqual(arr.fill_pct, 100.0)
            self.assertIn("Rows", arr.label)

    def test_compute_axis_positions_all_modes(self) -> None:
        self.assertEqual(
            wallpaper.compute_axis_positions(
                0, 0, 56, 1000, 10, wallpaper.ROW_ALIGN_MODES[0]
            ),
            [],
        )
        self.assertEqual(
            wallpaper.compute_axis_positions(
                1, 4, 56, 1000, 10, wallpaper.ROW_ALIGN_MODES[0]
            ),
            [10 + (1000 - 56) // 2],
        )
        for mode in wallpaper.ROW_ALIGN_MODES:
            positions = wallpaper.compute_axis_positions(
                count=4,
                max_count=5,
                cell_size=56,
                avail_span=1000,
                start_offset=20,
                mode=mode,
            )
            self.assertEqual(len(positions), 4)
            self.assertEqual(positions, sorted(positions))
            self.assertGreaterEqual(positions[0], 20)
            self.assertLessEqual(positions[-1] + 56, 1020)


class TestRenderingAndExports(unittest.TestCase):
    """Tests sprite rendering, wallpaper composition, PNG and ZIP export."""

    def setUp(self) -> None:
        self.palette = [
            (255, 255, 255),
            (200, 50, 50),
            (120, 20, 20),
            (0, 0, 0),
        ]
        self.sprites = {dex: make_test_grid(1) for dex in range(1, 7)}
        self.palettes = {dex: list(self.palette) for dex in range(1, 7)}

    def test_render_sprite_scaling_and_bg(self) -> None:
        bg = (30, 30, 36)
        img = wallpaper.render_sprite(
            self.sprites[1],
            palette=self.palette,
            scale=2,
            transparent_bg=False,
            bg_override=bg,
        )
        self.assertEqual(img.size, (112, 112))
        self.assertEqual(img.getpixel((0, 0)), (*bg, 255))
        # Center of 20x20 colored square at scale=2
        self.assertEqual(img.getpixel((56, 56)), (*self.palette[1], 255))

        trans = wallpaper.render_sprite(
            self.sprites[1], palette=self.palette, scale=1, transparent_bg=True
        )
        self.assertEqual(trans.getpixel((0, 0))[3], 0)

    def test_render_comparison_pair(self) -> None:
        raw, flt = wallpaper.render_comparison_pair(
            grid=self.sprites[1],
            palette=self.palette,
            bg_rgb=(30, 30, 36),
            scale=2,
            filter_pipeline=[
                {"type": "scale2x", "enabled": True, "params": {"passes": 1}}
            ],
            zoom_px=200,
        )
        self.assertEqual(raw.size, (200, 200))
        self.assertEqual(flt.size, (200, 200))
        self.assertEqual(raw.mode, "RGB")
        self.assertEqual(flt.mode, "RGB")

    def test_generate_wallpaper_and_png_bytes(self) -> None:
        bg = (15, 25, 35)
        empty_wall = wallpaper.generate_wallpaper(
            sprites=self.sprites,
            palettes=self.palettes,
            selected_dex=[],
            resolution=(640, 480),
            bg_rgb=bg,
            rows=1,
            scale=1,
            margin_pct=2,
            row_align_mode=wallpaper.ROW_ALIGN_MODES[0],
            remainder_mode=wallpaper.REMAINDER_MODES[0],
        )
        self.assertEqual(empty_wall.size, (640, 480))
        self.assertEqual(empty_wall.getpixel((10, 10)), bg)

        wall = wallpaper.generate_wallpaper(
            sprites=self.sprites,
            palettes=self.palettes,
            selected_dex=[1, 2, 3, 4, 5, 6],
            resolution=(800, 600),
            bg_rgb=bg,
            rows=2,
            scale=2,
            margin_pct=5,
            row_align_mode=wallpaper.ROW_ALIGN_MODES[0],
            remainder_mode=wallpaper.REMAINDER_MODES[0],
        )
        self.assertEqual(wall.size, (800, 600))
        png_bytes = wallpaper.image_to_png_bytes(wall)
        with Image.open(io.BytesIO(png_bytes)) as decoded:
            self.assertEqual(decoded.format, "PNG")
            self.assertEqual(decoded.size, (800, 600))

    def test_create_sprites_zip(self) -> None:
        zip_data = wallpaper.create_sprites_zip(
            sprites=self.sprites,
            palettes=self.palettes,
            selected_dex=[1, 4, 6],
            scale=2,
            transparent_bg=False,
            bg_override=(30, 30, 36),
        )
        with zipfile.ZipFile(io.BytesIO(zip_data), "r") as zf:
            self.assertEqual(zf.namelist(), ["001.png", "004.png", "006.png"])
            with Image.open(io.BytesIO(zf.read("001.png"))) as img:
                self.assertEqual(img.format, "PNG")
                self.assertEqual(img.size, (112, 112))


if __name__ == "__main__":
    unittest.main()
