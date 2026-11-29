"""End-to-end Streamlit AppTest suite for the 5-step wizard in main.py."""

import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import extractor

APP_PATH = str(Path(__file__).resolve().parent.parent / "main.py")


def make_mock_rom_data() -> extractor.RomData:
    """Builds lightweight deterministic sprites and palettes for 151 mons."""
    grid = [
        [1 if (16 <= x < 40 and 16 <= y < 40) else 0 for x in range(56)]
        for y in range(56)
    ]
    sprites = {dex: grid for dex in range(1, 152)}
    palettes = {
        dex: [
            (255, 255, 255),
            (220, 40, 40) if dex % 2 else (40, 90, 230),
            (120, 20, 20),
            (0, 0, 0),
        ]
        for dex in range(1, 152)
    }
    return sprites, palettes


class TestWizardEndToEnd(unittest.TestCase):
    """Tests UI flows, widget responsiveness, and state persistence."""

    def setUp(self) -> None:
        self.mock_data = make_mock_rom_data()

    def test_step1_initial_invalid_and_valid_rom(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=15).run()
        self.assertFalse(at.exception)
        self.assertEqual(at.title[0].value, "Pokemon 151 Wallpaper Studio")
        self.assertEqual(len(at.info), 1)
        self.assertEqual(len(at.button), 0)

        # Invalid ROM triggers st.warning and blocks proceeding
        with patch.object(
            extractor,
            "extract_rom_data",
            side_effect=ValueError("Invalid ROM signature"),
        ):
            at_bad = AppTest.from_file(APP_PATH, default_timeout=15)
            at_bad.session_state["rom_bytes"] = b"bad-rom"
            at_bad.run()
            self.assertFalse(at_bad.exception)
            self.assertEqual(
                [w.value for w in at_bad.warning], ["Invalid ROM signature"]
            )
            self.assertEqual(len(at_bad.button), 0)

        # Valid ROM displays success inside the proceed button (no st.success)
        with patch.object(
            extractor, "extract_rom_data", return_value=self.mock_data
        ):
            at_ok = AppTest.from_file(APP_PATH, default_timeout=15)
            at_ok.session_state["rom_bytes"] = b"valid-rom"
            at_ok.run()
            self.assertFalse(at_ok.exception)
            self.assertEqual(len(at_ok.success), 0)
            self.assertEqual(len(at_ok.button), 1)
            self.assertIn("Success! Proceed to Step 2", at_ok.button[0].label)

    def test_step2_rapid_color_and_preview_controls(self) -> None:
        with patch.object(
            extractor, "extract_rom_data", return_value=self.mock_data
        ):
            at = AppTest.from_file(APP_PATH, default_timeout=15)
            at.session_state["rom_bytes"] = b"valid-rom"
            at.session_state["step"] = 2
            at.run()
            self.assertFalse(at.exception)

            # Rapid consecutive Hue Shift slider updates take effect every time
            for deg in (45, 90, -135, 180, -180, 0, 60):
                at.slider(key="_w_hue_shift").set_value(deg).run()
                self.assertFalse(at.exception)
                self.assertEqual(at.session_state["hue_shift"], deg)

            # Rapid toggles, swap, and palette mode switching
            for inv in (True, False, True):
                at.toggle(key="_w_invert_colors").set_value(inv).run()
                self.assertIs(at.session_state["invert_colors"], inv)

            at.toggle(key="_w_transform_bg").set_value(True).run()
            self.assertIs(at.session_state["transform_bg"], True)

            at.selectbox(key="_w_swap_label").set_value(
                "BGR (Blue <-> Red)"
            ).run()
            self.assertEqual(
                at.session_state["swap_label"], "BGR (Blue <-> Red)"
            )

            for mode in (
                "2-Color Auto Gradient",
                "4-Color Custom GBC",
                "Original GBC (Per-Pokemon)",
            ):
                at.radio(key="_w_color_mode").set_value(mode).run()
                self.assertFalse(at.exception)
                self.assertEqual(at.session_state["color_mode"], mode)

            # Sample Pokemon selection and Random button
            at.selectbox(key="_w_preview_dex").set_value(25).run()
            self.assertEqual(at.session_state["preview_dex"], 25)
            rand_btn = [b for b in at.button if b.label == "Random"][0]
            rand_btn.click().run()
            self.assertFalse(at.exception)
            self.assertNotEqual(at.session_state["preview_dex"], 25)

    def test_step3_all_subset_modes(self) -> None:
        with patch.object(
            extractor, "extract_rom_data", return_value=self.mock_data
        ):
            at = AppTest.from_file(APP_PATH, default_timeout=15)
            at.session_state["rom_bytes"] = b"valid-rom"
            at.session_state["step"] = 3
            at.run()
            self.assertFalse(at.exception)
            self.assertEqual(len(at.session_state["selected_dex"]), 151)

            # Filter by Dominant Color
            at.radio(key="_w_subset_mode").set_value(
                "Filter by Dominant Color"
            ).run()
            self.assertFalse(at.exception)
            self.assertGreater(len(at.session_state["selected_dex"]), 0)

            # Pokedex Range
            at.radio(key="_w_subset_mode").set_value("Pokedex Range").run()
            at.slider(key="_w_dex_range").set_value((10, 20)).run()
            self.assertEqual(
                at.session_state["selected_dex"], list(range(10, 21))
            )

            # Manual Selection + Clear warning + re-select
            at.radio(key="_w_subset_mode").set_value("Manual Selection").run()
            clr_btn = [b for b in at.button if b.label == "Clear"][0]
            clr_btn.click().run()
            self.assertEqual(at.session_state["selected_dex"], [])
            self.assertEqual(len(at.warning), 1)
            at.multiselect(key="_w_manual_dex").set_value([150, 25]).run()
            self.assertEqual(at.session_state["selected_dex"], [25, 150])

            # Random Sample + Reshuffle
            at.radio(key="_w_subset_mode").set_value("Random Sample").run()
            at.slider(key="_w_random_count").set_value(12).run()
            self.assertEqual(len(at.session_state["selected_dex"]), 12)
            old_seed = at.session_state["random_seed"]
            shuf_btn = [b for b in at.button if b.label == "Reshuffle"][0]
            shuf_btn.click().run()
            self.assertNotEqual(at.session_state["random_seed"], old_seed)
            self.assertEqual(len(at.session_state["selected_dex"]), 12)

    def test_step4_and_step5_layout_pipeline_and_navigation(self) -> None:
        with patch.object(
            extractor, "extract_rom_data", return_value=self.mock_data
        ):
            at = AppTest.from_file(APP_PATH, default_timeout=15)
            at.session_state["rom_bytes"] = b"valid-rom"
            at.session_state["selected_dex"] = list(range(1, 13))
            at.session_state["step"] = 4
            at.run()
            self.assertFalse(at.exception)

            # Rapid margin & scale updates in Step 4
            for margin in (0, 5, 10, 2):
                at.slider(key="_w_margin_pct").set_value(margin).run()
                self.assertFalse(at.exception)
                self.assertEqual(at.session_state["margin_pct"], margin)

            max_scale = at.slider(key="_w_scale").max
            for scale in (1, max_scale, 1):
                at.slider(key="_w_scale").set_value(scale).run()
                self.assertFalse(at.exception)
                self.assertEqual(at.session_state["scale"], scale)

            # Custom aspect ratio dimensions
            at.selectbox(key="_w_ar_choice").set_value("Custom").run()
            at.number_input(key="_w_custom_w").set_value(1600).run()
            at.number_input(key="_w_custom_h").set_value(900).run()
            self.assertEqual(at.session_state["resolution"], (1600, 900))

            # Advance to Step 5
            step5_btn = [
                b for b in at.button if "Proceed to Step 5" in b.label
            ][0]
            step5_btn.click().run()
            self.assertFalse(at.exception)
            self.assertEqual(at.session_state["step"], 5)

            # Add two filters, reorder, tweak parameters, toggle, and clear
            at.selectbox(key="_w_new_filter").set_value("scale2x").run()
            [b for b in at.button if b.label == "+ Add Filter"][
                0
            ].click().run()
            at.selectbox(key="_w_new_filter").set_value("gaussian_blur").run()
            [b for b in at.button if b.label == "+ Add Filter"][
                0
            ].click().run()
            pipeline = at.session_state["filter_pipeline"]
            self.assertEqual(
                [s["type"] for s in pipeline], ["scale2x", "gaussian_blur"]
            )

            # Move gaussian_blur up
            gb_uid = pipeline[1]["id"]
            at.button(key=f"up_{gb_uid}").click().run()
            self.assertEqual(
                [s["type"] for s in at.session_state["filter_pipeline"]],
                ["gaussian_blur", "scale2x"],
            )

            # Rapid slider tweaks on gaussian_blur
            for rad in (1.2, 2.4, 0.5):
                at.slider(key=f"gb_r_{gb_uid}").set_value(rad).run()
                self.assertFalse(at.exception)
                self.assertAlmostEqual(
                    at.session_state["filter_pipeline"][0]["params"]["radius"],
                    rad,
                )

            # Toggle off and clear all
            at.toggle(key=f"en_{gb_uid}").set_value(False).run()
            self.assertFalse(at.session_state["filter_pipeline"][0]["enabled"])
            [b for b in at.button if b.label == "Clear All"][0].click().run()
            self.assertEqual(at.session_state["filter_pipeline"], [])

            # Back navigation Step 5 -> 4 -> 3 preserves custom resolution
            [b for b in at.button if "Back to Step 4" in b.label][
                0
            ].click().run()
            self.assertEqual(at.session_state["step"], 4)
            self.assertEqual(at.session_state["resolution"], (1600, 900))
            [b for b in at.button if "Back to Step 3" in b.label][
                0
            ].click().run()
            self.assertEqual(at.session_state["step"], 3)


if __name__ == "__main__":
    unittest.main()
