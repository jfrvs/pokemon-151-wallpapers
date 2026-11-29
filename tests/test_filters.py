"""Unit tests for all post-processing filters and pipeline execution."""

import unittest

import numpy as np
from PIL import Image

import filters


def make_diagonal_sprite(
    size: int = 56,
    bg: tuple[int, int, int] = (30, 30, 36),
    fg: tuple[int, int, int] = (240, 80, 40),
    ink: tuple[int, int, int] = (0, 0, 0),
) -> Image.Image:
    """Creates a synthetic pixel-art diamond with crisp 45-degree edges."""
    img = Image.new("RGB", (size, size), bg)
    px = img.load()
    assert px is not None
    center = size // 2
    radius = size // 4
    for y in range(size):
        for x in range(size):
            dist = abs(x - center) + abs(y - center)
            if dist == radius:
                px[x, y] = ink
            elif dist < radius:
                px[x, y] = fg
    return img


class TestFilterDefaults(unittest.TestCase):
    """Tests filter parameter defaults and metadata completeness."""

    def test_default_filter_params_for_all_registered_filters(self) -> None:
        for f_type in filters.FILTER_LABELS:
            params = filters.default_filter_params(f_type)
            self.assertIsInstance(params, dict)
            self.assertGreater(len(params), 0)
        self.assertEqual(filters.default_filter_params("unknown"), {})


class TestIndividualFilters(unittest.TestCase):
    """Tests each post-processing filter stage directly."""

    def setUp(self) -> None:
        self.bg = (30, 30, 36)
        self.fg = (240, 80, 40)
        self.ink = (0, 0, 0)
        self.sprite = make_diagonal_sprite(56, self.bg, self.fg, self.ink)

    def test_scale2x_preserves_palette_and_scales(self) -> None:
        out_1x = filters.apply_scale2x(
            self.sprite, {"passes": 1, "tolerance": 15}
        )
        self.assertEqual(out_1x.size, (112, 112))
        # Scale2x must not introduce any colors outside the source palette
        allowed = {self.bg, self.fg, self.ink}
        unique_colors = set(out_1x.get_flattened_data())
        self.assertTrue(unique_colors.issubset(allowed))

        out_2x = filters.apply_scale2x(
            self.sprite, {"passes": 2, "tolerance": 15}
        )
        self.assertEqual(out_2x.size, (224, 224))

    def test_hq2x_scales_and_blends_diagonals(self) -> None:
        out_1 = filters.apply_hq2x(self.sprite, {"passes": 1, "strength": 0.8})
        self.assertEqual(out_1.size, (112, 112))
        # Blended corners introduce intermediate colors beyond the 3 base ones
        self.assertGreater(len(set(out_1.get_flattened_data())), 3)

        out_2 = filters.apply_hq2x(self.sprite, {"passes": 2, "strength": 0.5})
        self.assertEqual(out_2.size, (224, 224))

    def test_xbr2x_scales_and_detects_edges(self) -> None:
        out_1 = filters.apply_xbr2x(self.sprite, {"passes": 1, "blend": 0.65})
        self.assertEqual(out_1.size, (112, 112))
        self.assertGreater(len(set(out_1.get_flattened_data())), 3)

        out_2 = filters.apply_xbr2x(self.sprite, {"passes": 2, "blend": 0.5})
        self.assertEqual(out_2.size, (224, 224))

    def test_morphological_modes_and_upscale(self) -> None:
        for mode in ("ModeFilter", "MedianFilter"):
            for kernel in (3, 5):
                out = filters.apply_morphological(
                    self.sprite,
                    {"mode": mode, "kernel": kernel, "upscale": 2},
                )
                self.assertEqual(out.size, (112, 112))
        out_1x = filters.apply_morphological(
            self.sprite,
            {"mode": "ModeFilter", "kernel": 3, "upscale": 1},
        )
        self.assertEqual(out_1x.size, (56, 56))

    def test_ssaa_all_resamplers(self) -> None:
        for resampler in filters.RESAMPLERS:
            out = filters.apply_ssaa(
                self.sprite,
                {"factor": 2, "resampler": resampler},
                target_w=112,
            )
            self.assertEqual(out.size, (112, 112))

    def test_gaussian_blur_zero_and_positive(self) -> None:
        unchanged = filters.apply_gaussian_blur(
            self.sprite, {"radius": 0.0, "strength": 0.5}
        )
        self.assertEqual(unchanged.tobytes(), self.sprite.tobytes())

        blurred = filters.apply_gaussian_blur(
            self.sprite, {"radius": 1.0, "strength": 0.4}
        )
        self.assertEqual(blurred.size, self.sprite.size)
        self.assertNotEqual(blurred.tobytes(), self.sprite.tobytes())


class TestFilterPipeline(unittest.TestCase):
    """Tests ordered multi-stage pipeline execution and border handling."""

    def setUp(self) -> None:
        self.bg = (30, 30, 36)
        self.sprite = make_diagonal_sprite(56, bg=self.bg).convert("RGBA")

    def test_empty_and_disabled_pipeline_fast_path(self) -> None:
        out_empty = filters.run_filter_pipeline(
            self.sprite, target_px=112, bg_rgb=self.bg, pipeline=[]
        )
        self.assertEqual(out_empty.size, (112, 112))

        disabled = [
            {
                "type": "scale2x",
                "enabled": False,
                "params": filters.default_filter_params("scale2x"),
            }
        ]
        out_disabled = filters.run_filter_pipeline(
            self.sprite, target_px=112, bg_rgb=self.bg, pipeline=disabled
        )
        self.assertEqual(out_empty.tobytes(), out_disabled.tobytes())

    def test_each_single_filter_in_pipeline(self) -> None:
        for f_type in filters.FILTER_LABELS:
            pipeline = [
                {
                    "type": f_type,
                    "enabled": True,
                    "params": filters.default_filter_params(f_type),
                }
            ]
            out = filters.run_filter_pipeline(
                self.sprite, target_px=168, bg_rgb=self.bg, pipeline=pipeline
            )
            self.assertEqual(out.size, (168, 168))
            # Corner pixels must remain clean background (no edge bleed)
            corner = np.asarray(out.getpixel((0, 0)), dtype=np.int16)
            expected = np.asarray(self.bg, dtype=np.int16)
            self.assertLessEqual(int(np.max(np.abs(corner - expected))), 2)

    def test_multi_stage_pipeline_and_lookahead(self) -> None:
        # Place non-scaler before scaler and finishing filters after scaler
        pipeline = [
            {
                "type": "gaussian_blur",
                "enabled": True,
                "params": {"radius": 0.5, "strength": 0.2},
            },
            {
                "type": "xbr2x",
                "enabled": True,
                "params": {"passes": 1, "blend": 0.65},
            },
            {
                "type": "ssaa",
                "enabled": True,
                "params": {"factor": 2, "resampler": "Lanczos"},
            },
        ]
        out = filters.run_filter_pipeline(
            self.sprite, target_px=112, bg_rgb=self.bg, pipeline=pipeline
        )
        self.assertEqual(out.size, (112, 112))
        self.assertEqual(out.mode, "RGB")


if __name__ == "__main__":
    unittest.main()
