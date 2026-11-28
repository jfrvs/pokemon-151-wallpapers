"""Pokemon 151 Wallpaper Studio Streamlit application."""

import hashlib
import random
import uuid
from typing import Any

import streamlit as st
from PIL import Image

from extractor import RGBColor, RomData, SpriteGrid, extract_rom_data
from filters import (
    FILTER_LABELS,
    RESAMPLERS,
    default_filter_params,
)
from wallpaper import (
    ASPECT_RATIOS,
    CHANNEL_SWAPS,
    COLOR_CATEGORIES,
    REMAINDER_MODES,
    ROW_ALIGN_MODES,
    build_interpolated_palette,
    categorize_all_sprites,
    compute_row_arrangements,
    create_sprites_zip,
    generate_wallpaper,
    hex_to_rgb,
    image_to_png_bytes,
    render_comparison_pair,
    render_sprite,
    transform_color,
    transform_palette_map,
)


@st.cache_data(show_spinner="Extracting sprites and palettes from ROM...")
def cached_extract(rom_bytes: bytes) -> RomData:
    """Caches raw 2-bit sprite grids and GBC palettes in memory."""
    return extract_rom_data(rom_bytes)


@st.cache_data(show_spinner=False)
def cached_rom_key(rom_bytes: bytes) -> str:
    """Returns a short stable digest identifying the loaded ROM."""
    return hashlib.sha256(rom_bytes).hexdigest()[:16]


@st.cache_data(show_spinner=False, max_entries=32)
def cached_categorize(
    rom_key: str,
    _sprites: dict[int, SpriteGrid],
    palettes: dict[int, list[RGBColor]],
) -> dict[str, list[int]]:
    """Caches dominant foreground color grouping for a ROM and palette map."""
    del rom_key
    return categorize_all_sprites(_sprites, palettes)


@st.cache_data(show_spinner=False, max_entries=512)
def cached_preview_sprite(
    rom_key: str,
    dex_num: int,
    _grid: SpriteGrid,
    palette: tuple[RGBColor, ...],
    bg_rgb: RGBColor,
    scale: int,
) -> Image.Image:
    """Caches individual rendered preview sprites for snappy Step 3 UI."""
    del rom_key, dex_num
    return render_sprite(
        _grid,
        palette=list(palette),
        scale=scale,
        transparent_bg=False,
        bg_override=bg_rgb,
    )


@st.cache_data(show_spinner=False, max_entries=16)
def cached_wallpaper(
    rom_key: str,
    _sprites: dict[int, SpriteGrid],
    palettes: dict[int, list[RGBColor]],
    selected_dex: tuple[int, ...],
    resolution: tuple[int, int],
    bg_rgb: RGBColor,
    rows: int,
    scale: int,
    margin_pct: int,
    row_align_mode: str,
    remainder_mode: str,
    active_pipeline: list[dict[str, Any]] | None = None,
) -> Image.Image:
    """Caches composed wallpapers so unrelated widget changes stay instant."""
    del rom_key
    return generate_wallpaper(
        sprites=_sprites,
        palettes=palettes,
        selected_dex=list(selected_dex),
        resolution=resolution,
        bg_rgb=bg_rgb,
        rows=rows,
        scale=scale,
        margin_pct=margin_pct,
        row_align_mode=row_align_mode,
        remainder_mode=remainder_mode,
        filter_pipeline=active_pipeline,
    )


def init_session_state() -> None:
    """Initializes default session state keys for the 5-step wizard."""
    defaults: dict[str, object] = {
        "step": 1,
        "rom_bytes": None,
        "preview_dex": 6,
        "color_mode": "Original GBC (Per-Pokemon)",
        "bg_hex": "#1E1E24",
        "grad_bg_hex": "#0F380F",
        "grad_fg_hex": "#9BBC0F",
        "cust_c0": "#1E1E24",
        "cust_c1": "#F8A858",
        "cust_c2": "#D84020",
        "cust_c3": "#000000",
        "swap_label": "RGB (Default)",
        "hue_shift": 0,
        "invert_colors": False,
        "transform_bg": False,
        "subset_mode": "All 151 Pokemon",
        "selected_color_cats": None,
        "dex_range": (1, 151),
        "manual_dex": [1, 4, 7, 25],
        "random_count": 24,
        "random_seed": 42,
        "selected_dex": list(range(1, 152)),
        "ar_choice": "16:9 (Widescreen)",
        "res_label": "",
        "custom_width": 1920,
        "custom_height": 1080,
        "resolution": (1920, 1080),
        "margin_pct": 2,
        "rows": 9,
        "scale": 2,
        "last_scale_ctx": None,
        "row_align": ROW_ALIGN_MODES[0],
        "remainder_mode": REMAINDER_MODES[0],
        "new_filter": next(iter(FILTER_LABELS)),
        "inspect_dex": 6,
        "filter_pipeline": [],
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def go_to_step(step_num: int) -> None:
    """Transitions the active wizard step."""
    st.session_state["step"] = step_num


def seed_key(widget_key: str, default_val: Any) -> None:
    """Seeds a widget key once when it is not currently in session state."""
    if widget_key not in st.session_state:
        st.session_state[widget_key] = default_val


def sync_widget_key(widget_key: str, state_key: str) -> None:
    """Seeds a widget key from persistent session state when unmounted."""
    if widget_key not in st.session_state:
        st.session_state[widget_key] = st.session_state[state_key]


def persist_widget(widget_key: str, state_key: str) -> None:
    """Copies a widget's updated value into persistent session state."""
    st.session_state[state_key] = st.session_state[widget_key]


def sync_filter_param(
    widget_key: str,
    params: dict[str, Any],
    param_name: str,
) -> None:
    """Copies a filter widget's updated value into the filter params dict."""
    params[param_name] = st.session_state[widget_key]


def sync_filter_enabled(widget_key: str, step: dict[str, Any]) -> None:
    """Copies a filter toggle's updated value into the filter step dict."""
    step["enabled"] = bool(st.session_state[widget_key])


def randomize_preview_dex() -> None:
    """Selects a random Pokedex number for the Step 2 color preview."""
    current = int(st.session_state["preview_dex"])
    choices = [d for d in range(1, 152) if d != current]
    new_dex = random.choice(choices)
    st.session_state["preview_dex"] = new_dex
    st.session_state["_w_preview_dex"] = new_dex


def clear_manual_selection() -> None:
    """Clears the manual Pokemon selection list."""
    st.session_state["manual_dex"] = []
    st.session_state["_w_manual_dex"] = []


def reshuffle_random_subset() -> None:
    """Generates a new random seed for the random Pokemon subset mode."""
    st.session_state["random_seed"] = random.randint(0, 1_000_000)


def add_filter_step(filter_type: str) -> None:
    """Appends a new filter configuration to the ordered pipeline."""
    pipeline: list[dict[str, Any]] = st.session_state["filter_pipeline"]
    pipeline.append(
        {
            "id": uuid.uuid4().hex[:8],
            "type": filter_type,
            "enabled": True,
            "params": default_filter_params(filter_type),
        }
    )


def move_filter_step(index: int, delta: int) -> None:
    """Moves a pipeline step up (-1) or down (+1) in execution order."""
    pipeline: list[dict[str, Any]] = st.session_state["filter_pipeline"]
    target = index + delta
    if 0 <= target < len(pipeline):
        pipeline[index], pipeline[target] = pipeline[target], pipeline[index]


def remove_filter_step(index: int) -> None:
    """Removes a filter step from the pipeline by index."""
    pipeline: list[dict[str, Any]] = st.session_state["filter_pipeline"]
    if 0 <= index < len(pipeline):
        pipeline.pop(index)


def clear_filter_pipeline() -> None:
    """Clears all post-processing filters from the pipeline."""
    st.session_state["filter_pipeline"] = []


def build_active_palettes(
    rom_palettes: dict[int, list[RGBColor]],
) -> tuple[dict[int, list[RGBColor]], RGBColor]:
    """Computes transformed per-Pokemon palettes and background from state."""
    mode = str(st.session_state["color_mode"])
    if mode == "Original GBC (Per-Pokemon)":
        base_map = rom_palettes
        raw_bg_hex = str(st.session_state["bg_hex"])
    elif mode == "2-Color Auto Gradient":
        raw_bg_hex = str(st.session_state["grad_bg_hex"])
        fg_hex = str(st.session_state["grad_fg_hex"])
        uni = build_interpolated_palette(raw_bg_hex, fg_hex)
        base_map = {dex: list(uni) for dex in range(1, 152)}
    else:
        raw_bg_hex = str(st.session_state["cust_c0"])
        uni = [
            hex_to_rgb(raw_bg_hex),
            hex_to_rgb(str(st.session_state["cust_c1"])),
            hex_to_rgb(str(st.session_state["cust_c2"])),
            hex_to_rgb(str(st.session_state["cust_c3"])),
        ]
        base_map = {dex: list(uni) for dex in range(1, 152)}

    swap_key = str(st.session_state["swap_label"])
    chan_order = CHANNEL_SWAPS[swap_key]
    hue_shift = int(st.session_state["hue_shift"])
    invert = bool(st.session_state["invert_colors"])
    transform_bg = bool(st.session_state["transform_bg"])

    transformed_map = transform_palette_map(
        palettes=base_map,
        channel_order=chan_order,
        hue_shift=hue_shift,
        invert=invert,
        transform_bg_slot=transform_bg,
    )

    bg_rgb = hex_to_rgb(raw_bg_hex)
    if transform_bg:
        bg_rgb = transform_color(bg_rgb, chan_order, hue_shift, invert)

    return transformed_map, bg_rgb


def render_step1_import() -> None:
    """Renders Step 1: Main-screen ROM import and sprite extraction."""
    st.subheader("Step 1: Import Pokemon Yellow ROM")
    st.write(
        "Upload your legally acquired Pokemon Yellow (`.gbc` or `.gb`) ROM "
        "to extract all 151 sprites and original Game Boy Color palettes."
    )

    rom_file = st.file_uploader(
        "Select ROM File",
        type=["gb", "gbc"],
        key="_w_rom_uploader",
    )
    if rom_file is not None:
        st.session_state["rom_bytes"] = rom_file.getvalue()

    rom_bytes: bytes | None = st.session_state["rom_bytes"]
    if rom_bytes is None:
        st.info("Waiting for ROM upload to unlock Step 2.")
        return

    try:
        cached_extract(rom_bytes)
    except ValueError as err:
        st.warning(str(err))
        return

    st.button(
        "Success! Proceed to Step 2: Color Palette \u2192",
        type="primary",
        width="stretch",
        on_click=go_to_step,
        args=(2,),
    )


def render_step2_colors(
    sprites: dict[int, SpriteGrid],
    rom_palettes: dict[int, list[RGBColor]],
) -> None:
    """Renders Step 2: Palette and global color transform controls."""
    col_back, col_title = st.columns([1, 3])
    col_back.button(
        "\u2190 Back to Step 1 (ROM Import)",
        on_click=go_to_step,
        args=(1,),
        width="stretch",
    )
    col_title.subheader("Step 2: Color Palette & Transformations")

    col_controls, col_preview = st.columns([1.6, 1])

    with col_controls:
        st.markdown("**Base Palette & Wallpaper Background**")
        modes = [
            "Original GBC (Per-Pokemon)",
            "2-Color Auto Gradient",
            "4-Color Custom GBC",
        ]
        sync_widget_key("_w_color_mode", "color_mode")
        active_mode = str(
            st.radio(
                "Palette Mode",
                options=modes,
                key="_w_color_mode",
                on_change=persist_widget,
                args=("_w_color_mode", "color_mode"),
            )
        )
        st.session_state["color_mode"] = active_mode

        if active_mode == "Original GBC (Per-Pokemon)":
            sync_widget_key("_w_bg_hex", "bg_hex")
            st.session_state["bg_hex"] = st.color_picker(
                "Wallpaper Background Color",
                key="_w_bg_hex",
                on_change=persist_widget,
                args=("_w_bg_hex", "bg_hex"),
            )
        elif active_mode == "2-Color Auto Gradient":
            c_bg, c_fg = st.columns(2)
            sync_widget_key("_w_grad_bg_hex", "grad_bg_hex")
            sync_widget_key("_w_grad_fg_hex", "grad_fg_hex")
            st.session_state["grad_bg_hex"] = c_bg.color_picker(
                "Background (Slot 0)",
                key="_w_grad_bg_hex",
                on_change=persist_widget,
                args=("_w_grad_bg_hex", "grad_bg_hex"),
            )
            st.session_state["grad_fg_hex"] = c_fg.color_picker(
                "Foreground (Slot 3)",
                key="_w_grad_fg_hex",
                on_change=persist_widget,
                args=("_w_grad_fg_hex", "grad_fg_hex"),
            )
        else:
            c0, c1, c2, c3 = st.columns(4)
            sync_widget_key("_w_cust_c0", "cust_c0")
            sync_widget_key("_w_cust_c1", "cust_c1")
            sync_widget_key("_w_cust_c2", "cust_c2")
            sync_widget_key("_w_cust_c3", "cust_c3")
            st.session_state["cust_c0"] = c0.color_picker(
                "BG (0)",
                key="_w_cust_c0",
                on_change=persist_widget,
                args=("_w_cust_c0", "cust_c0"),
            )
            st.session_state["cust_c1"] = c1.color_picker(
                "Light (1)",
                key="_w_cust_c1",
                on_change=persist_widget,
                args=("_w_cust_c1", "cust_c1"),
            )
            st.session_state["cust_c2"] = c2.color_picker(
                "Dark (2)",
                key="_w_cust_c2",
                on_change=persist_widget,
                args=("_w_cust_c2", "cust_c2"),
            )
            st.session_state["cust_c3"] = c3.color_picker(
                "Ink (3)",
                key="_w_cust_c3",
                on_change=persist_widget,
                args=("_w_cust_c3", "cust_c3"),
            )

        st.divider()
        st.markdown("**Global Color Transformations**")
        swap_keys = list(CHANNEL_SWAPS.keys())
        sync_widget_key("_w_swap_label", "swap_label")
        st.session_state["swap_label"] = st.selectbox(
            "RGB Channel Swap",
            options=swap_keys,
            key="_w_swap_label",
            on_change=persist_widget,
            args=("_w_swap_label", "swap_label"),
        )
        sync_widget_key("_w_hue_shift", "hue_shift")
        st.session_state["hue_shift"] = int(
            st.slider(
                "Hue Shift (Degrees)",
                min_value=-180,
                max_value=180,
                step=5,
                key="_w_hue_shift",
                on_change=persist_widget,
                args=("_w_hue_shift", "hue_shift"),
            )
        )
        t1, t2 = st.columns(2)
        sync_widget_key("_w_invert_colors", "invert_colors")
        sync_widget_key("_w_transform_bg", "transform_bg")
        st.session_state["invert_colors"] = t1.toggle(
            "Invert Sprite Palettes",
            key="_w_invert_colors",
            on_change=persist_widget,
            args=("_w_invert_colors", "invert_colors"),
        )
        st.session_state["transform_bg"] = t2.toggle(
            "Transform Background Too",
            key="_w_transform_bg",
            on_change=persist_widget,
            args=("_w_transform_bg", "transform_bg"),
        )

    active_palettes, bg_rgb = build_active_palettes(rom_palettes)

    with col_preview:
        st.markdown("**Live Palette Preview**")
        all_dex = list(range(1, 152))
        c_sel, c_rand = st.columns([2.5, 1])
        sync_widget_key("_w_preview_dex", "preview_dex")
        preview_dex = int(
            c_sel.selectbox(
                "Sample Pokemon",
                options=all_dex,
                format_func=lambda d: f"#{d:03d}",
                key="_w_preview_dex",
                on_change=persist_widget,
                args=("_w_preview_dex", "preview_dex"),
            )
        )
        st.session_state["preview_dex"] = preview_dex
        c_rand.write("")
        c_rand.button(
            "Random",
            width="stretch",
            on_click=randomize_preview_dex,
        )

        preview_img = render_sprite(
            sprites[preview_dex],
            palette=active_palettes[preview_dex],
            scale=6,
            transparent_bg=False,
            bg_override=bg_rgb,
        )
        st.image(
            preview_img,
            caption=f"#{preview_dex:03d} — {active_mode}",
            width="stretch",
        )

    st.divider()
    st.button(
        "Lock Color Palette & Proceed to Step 3 (Pokemon Subset) \u2192",
        type="primary",
        width="stretch",
        on_click=go_to_step,
        args=(3,),
    )


def render_step3_subset(
    rom_key: str,
    sprites: dict[int, SpriteGrid],
    rom_palettes: dict[int, list[RGBColor]],
) -> None:
    """Renders Step 3: Pokemon subset selection using the locked palette."""
    active_palettes, bg_rgb = build_active_palettes(rom_palettes)

    col_back, col_title = st.columns([1, 3])
    col_back.button(
        "\u2190 Back to Step 2 (Color Palette)",
        on_click=go_to_step,
        args=(2,),
        width="stretch",
    )
    col_title.subheader("Step 3: Select Pokemon Subset")

    scope_opts = [
        "All 151 Pokemon",
        "Filter by Dominant Color",
        "Pokedex Range",
        "Manual Selection",
        "Random Sample",
    ]
    cur_mode = str(st.session_state["subset_mode"])
    if cur_mode not in scope_opts:
        st.session_state["subset_mode"] = scope_opts[0]
    sync_widget_key("_w_subset_mode", "subset_mode")

    col_scope, col_opts = st.columns([1, 2])
    subset_mode = str(
        col_scope.radio(
            "Selection Mode",
            options=scope_opts,
            key="_w_subset_mode",
            on_change=persist_widget,
            args=("_w_subset_mode", "subset_mode"),
        )
    )
    st.session_state["subset_mode"] = subset_mode

    selected_dex: list[int] = []

    with col_opts:
        if subset_mode == "All 151 Pokemon":
            selected_dex = list(range(1, 152))
            st.info("All 151 Pokemon (#001 to #151) are included.")
        elif subset_mode == "Filter by Dominant Color":
            color_groups = cached_categorize(rom_key, sprites, active_palettes)
            non_empty_cats = [
                cat for cat in COLOR_CATEGORIES if color_groups[cat]
            ]
            stored_cats: list[str] | None = st.session_state[
                "selected_color_cats"
            ]
            if "_w_color_cats" not in st.session_state:
                if stored_cats is None:
                    init_cats = non_empty_cats[:1]
                else:
                    valid = [c for c in stored_cats if c in non_empty_cats]
                    init_cats = (
                        valid
                        if valid or not stored_cats
                        else non_empty_cats[:1]
                    )
                st.session_state["_w_color_cats"] = init_cats
            else:
                cur_cats = list(st.session_state["_w_color_cats"])
                valid = [c for c in cur_cats if c in non_empty_cats]
                if len(valid) != len(cur_cats):
                    st.session_state["_w_color_cats"] = (
                        valid if valid or not cur_cats else non_empty_cats[:1]
                    )
            selected_cats = list(
                st.multiselect(
                    "Dominant Foreground Colors (Ignores Background)",
                    options=non_empty_cats,
                    format_func=lambda cat: (
                        f"{cat} ({len(color_groups[cat])})"
                    ),
                    key="_w_color_cats",
                    on_change=persist_widget,
                    args=("_w_color_cats", "selected_color_cats"),
                )
            )
            st.session_state["selected_color_cats"] = selected_cats
            for cat in selected_cats:
                selected_dex.extend(color_groups[cat])
            selected_dex.sort()
        elif subset_mode == "Pokedex Range":
            sync_widget_key("_w_dex_range", "dex_range")
            start_dex, end_dex = st.slider(
                "Pokedex Number Range",
                min_value=1,
                max_value=151,
                key="_w_dex_range",
                on_change=persist_widget,
                args=("_w_dex_range", "dex_range"),
            )
            st.session_state["dex_range"] = (int(start_dex), int(end_dex))
            selected_dex = list(range(int(start_dex), int(end_dex) + 1))
            st.caption(
                f"Selected #{int(start_dex):03d} through "
                f"#{int(end_dex):03d} ({len(selected_dex)} Pokemon)."
            )
        elif subset_mode == "Manual Selection":
            c_multi, c_clr = st.columns([4, 1])
            sync_widget_key("_w_manual_dex", "manual_dex")
            chosen_manual = c_multi.multiselect(
                "Select Individual Pokemon",
                options=list(range(1, 152)),
                format_func=lambda d: f"#{d:03d}",
                key="_w_manual_dex",
                on_change=persist_widget,
                args=("_w_manual_dex", "manual_dex"),
            )
            c_clr.write("")
            c_clr.button(
                "Clear",
                width="stretch",
                on_click=clear_manual_selection,
            )
            selected_dex = sorted(int(d) for d in chosen_manual)
            st.session_state["manual_dex"] = selected_dex
        else:
            c_cnt, c_shuf = st.columns([3, 1])
            sync_widget_key("_w_random_count", "random_count")
            count = int(
                c_cnt.slider(
                    "Number of Random Pokemon",
                    min_value=1,
                    max_value=151,
                    key="_w_random_count",
                    on_change=persist_widget,
                    args=("_w_random_count", "random_count"),
                )
            )
            st.session_state["random_count"] = count
            c_shuf.write("")
            c_shuf.button(
                "Reshuffle",
                width="stretch",
                on_click=reshuffle_random_subset,
            )
            rng = random.Random(int(st.session_state["random_seed"]))
            selected_dex = sorted(rng.sample(range(1, 152), count))

    st.session_state["selected_dex"] = selected_dex

    with st.expander(
        f"Preview Selected Pokemon with Locked Palette "
        f"({len(selected_dex)} Pokemon)",
        expanded=True,
    ):
        if not selected_dex:
            st.warning("Select at least one Pokemon above to continue.")
        else:
            preview_grid = st.grid(columns=10)
            for dex_num in selected_dex:
                img = cached_preview_sprite(
                    rom_key,
                    dex_num,
                    sprites[dex_num],
                    tuple(active_palettes[dex_num]),
                    bg_rgb,
                    2,
                )
                preview_grid.image(img, caption=f"#{dex_num:03d}")

    if selected_dex:
        st.button(
            f"Lock {len(selected_dex)} Pokemon & Proceed to Step 4 "
            "(Wallpaper Layout) \u2192",
            type="primary",
            width="stretch",
            on_click=go_to_step,
            args=(4,),
        )


def render_step4_layout(
    rom_key: str,
    sprites: dict[int, SpriteGrid],
    rom_palettes: dict[int, list[RGBColor]],
) -> None:
    """Renders Step 4: Aspect ratio and 6 uneven row placement options."""
    active_palettes, bg_rgb = build_active_palettes(rom_palettes)
    selected_dex: list[int] = st.session_state["selected_dex"]

    col_back, col_title = st.columns([1, 3])
    col_back.button(
        "\u2190 Back to Step 3 (Pokemon Subset)",
        on_click=go_to_step,
        args=(3,),
        width="stretch",
    )
    col_title.subheader(
        f"Step 4: Wallpaper Arrangement ({len(selected_dex)} Pokemon)"
    )

    c_ar, c_res, c_margin = st.columns(3)
    ar_opts = [*list(ASPECT_RATIOS.keys()), "Custom"]
    sync_widget_key("_w_ar_choice", "ar_choice")
    ar_choice = str(
        c_ar.selectbox(
            "Aspect Ratio",
            options=ar_opts,
            key="_w_ar_choice",
            on_change=persist_widget,
            args=("_w_ar_choice", "ar_choice"),
        )
    )
    st.session_state["ar_choice"] = ar_choice

    if ar_choice == "Custom":
        cw, ch = c_res.columns(2)
        sync_widget_key("_w_custom_w", "custom_width")
        sync_widget_key("_w_custom_h", "custom_height")
        width = int(
            cw.number_input(
                "Width (px)",
                min_value=320,
                max_value=7680,
                step=10,
                key="_w_custom_w",
                on_change=persist_widget,
                args=("_w_custom_w", "custom_width"),
            )
        )
        height = int(
            ch.number_input(
                "Height (px)",
                min_value=240,
                max_value=4320,
                step=10,
                key="_w_custom_h",
                on_change=persist_widget,
                args=("_w_custom_h", "custom_height"),
            )
        )
        st.session_state["custom_width"] = width
        st.session_state["custom_height"] = height
        resolution = (width, height)
    else:
        presets = ASPECT_RATIOS[ar_choice]
        preset_keys = list(presets.keys())
        if (
            "_w_res_label" not in st.session_state
            or st.session_state["_w_res_label"] not in preset_keys
        ):
            saved_lbl = str(st.session_state["res_label"])
            st.session_state["_w_res_label"] = (
                saved_lbl if saved_lbl in preset_keys else preset_keys[0]
            )
        res_label = str(
            c_res.selectbox(
                "Target Resolution",
                options=preset_keys,
                key="_w_res_label",
                on_change=persist_widget,
                args=("_w_res_label", "res_label"),
            )
        )
        st.session_state["res_label"] = res_label
        resolution = presets[res_label]

    sync_widget_key("_w_margin_pct", "margin_pct")
    margin_pct = int(
        c_margin.slider(
            "Outer Canvas Margin (%)",
            min_value=0,
            max_value=15,
            key="_w_margin_pct",
            on_change=persist_widget,
            args=("_w_margin_pct", "margin_pct"),
        )
    )

    arrangements = compute_row_arrangements(
        count=len(selected_dex),
        resolution=resolution,
        margin_pct=margin_pct,
    )

    if not arrangements:
        st.error(
            "Resolution is too small to fit all selected sprites without "
            "clipping. Increase resolution or reduce outer margin."
        )
        return

    c_rows, c_align, c_rem, c_scale = st.columns([2, 2, 1.5, 1])
    arr_by_rows = {arr.rows: arr for arr in arrangements}
    row_opts = [arr.rows for arr in arrangements]
    if (
        "_w_rows" not in st.session_state
        or st.session_state["_w_rows"] not in arr_by_rows
    ):
        saved_rows = int(st.session_state["rows"])
        st.session_state["_w_rows"] = (
            saved_rows if saved_rows in arr_by_rows else row_opts[0]
        )
    chosen_rows = int(
        c_rows.selectbox(
            "Row Configuration (Ranked by Screen Fill & Aspect Ratio)",
            options=row_opts,
            format_func=lambda r: arr_by_rows[r].label,
            key="_w_rows",
            on_change=persist_widget,
            args=("_w_rows", "rows"),
        )
    )
    chosen_arr = arr_by_rows[chosen_rows]

    align_opts = list(ROW_ALIGN_MODES)
    sync_widget_key("_w_row_align", "row_align")
    row_align = str(
        c_align.selectbox(
            "Horizontal Space Distribution",
            options=align_opts,
            key="_w_row_align",
            on_change=persist_widget,
            args=("_w_row_align", "row_align"),
        )
    )

    has_uneven_rows = chosen_arr.min_cols != chosen_arr.max_cols
    rem_opts = list(REMAINDER_MODES)
    sync_widget_key("_w_remainder_mode", "remainder_mode")
    remainder_mode = str(
        c_rem.selectbox(
            "Uneven Row Placement",
            options=rem_opts,
            disabled=not has_uneven_rows,
            key="_w_remainder_mode",
            on_change=persist_widget,
            args=("_w_remainder_mode", "remainder_mode"),
        )
    )

    scale_ctx = (len(selected_dex), resolution, chosen_arr.rows)
    if chosen_arr.auto_scale == 1:
        c_scale.metric("Sprite Scale", "1x (Max)")
        scale = 1
        st.session_state["last_scale_ctx"] = scale_ctx
    else:
        max_scale = chosen_arr.auto_scale
        if st.session_state["last_scale_ctx"] != scale_ctx:
            st.session_state["scale"] = max_scale
            st.session_state["_w_scale"] = max_scale
            st.session_state["last_scale_ctx"] = scale_ctx
        elif "_w_scale" not in st.session_state:
            st.session_state["_w_scale"] = max(
                1, min(int(st.session_state["scale"]), max_scale)
            )
        else:
            cur_s = int(st.session_state["_w_scale"])
            if cur_s < 1 or cur_s > max_scale:
                st.session_state["_w_scale"] = max(1, min(cur_s, max_scale))

        scale = int(
            c_scale.slider(
                "Sprite Scale",
                min_value=1,
                max_value=max_scale,
                key="_w_scale",
                on_change=persist_widget,
                args=("_w_scale", "scale"),
            )
        )

    st.session_state["resolution"] = resolution
    st.session_state["margin_pct"] = margin_pct
    st.session_state["rows"] = chosen_arr.rows
    st.session_state["scale"] = scale
    st.session_state["row_align"] = row_align
    st.session_state["remainder_mode"] = remainder_mode

    wall_img = cached_wallpaper(
        rom_key=rom_key,
        _sprites=sprites,
        palettes=active_palettes,
        selected_dex=tuple(selected_dex),
        resolution=resolution,
        bg_rgb=bg_rgb,
        rows=chosen_arr.rows,
        scale=scale,
        margin_pct=margin_pct,
        row_align_mode=row_align,
        remainder_mode=remainder_mode,
    )

    st.image(
        wall_img,
        caption=(
            f"Layout Preview: {resolution[0]}x{resolution[1]} px | "
            f"{chosen_arr.rows} Rows | {scale}x Scale | {remainder_mode}"
        ),
        width="stretch",
    )

    st.button(
        "Lock Layout & Proceed to Step 5 (Filter Pipeline & Export) \u2192",
        type="primary",
        width="stretch",
        on_click=go_to_step,
        args=(5,),
    )


def render_filter_controls(step: dict[str, Any]) -> None:
    """Renders inline parameter widgets for a single pipeline filter step."""
    uid = str(step["id"])
    f_type = str(step["type"])
    params: dict[str, Any] = step["params"]

    if f_type == "scale2x":
        c1, c2 = st.columns(2)
        pk, tk = f"s2x_p_{uid}", f"s2x_t_{uid}"
        seed_key(pk, int(params.get("passes", 1)))
        seed_key(tk, int(params.get("tolerance", 15)))
        params["passes"] = c1.radio(
            "Passes (2x or 4x)",
            options=[1, 2],
            horizontal=True,
            key=pk,
            on_change=sync_filter_param,
            args=(pk, params, "passes"),
        )
        params["tolerance"] = c2.slider(
            "Color Match Tolerance",
            min_value=0,
            max_value=60,
            step=5,
            key=tk,
            on_change=sync_filter_param,
            args=(tk, params, "tolerance"),
        )
    elif f_type == "hq2x":
        c1, c2 = st.columns(2)
        pk, sk = f"hq_p_{uid}", f"hq_s_{uid}"
        seed_key(pk, int(params.get("passes", 1)))
        seed_key(sk, float(params.get("strength", 0.75)))
        params["passes"] = c1.radio(
            "Passes (2x or 4x)",
            options=[1, 2],
            horizontal=True,
            key=pk,
            on_change=sync_filter_param,
            args=(pk, params, "passes"),
        )
        params["strength"] = c2.slider(
            "Corner Blend Strength",
            min_value=0.1,
            max_value=1.0,
            step=0.05,
            key=sk,
            on_change=sync_filter_param,
            args=(sk, params, "strength"),
        )
    elif f_type == "xbr2x":
        c1, c2 = st.columns(2)
        pk, bk = f"xbr_p_{uid}", f"xbr_b_{uid}"
        seed_key(pk, int(params.get("passes", 1)))
        seed_key(bk, float(params.get("blend", 0.65)))
        params["passes"] = c1.radio(
            "Passes (2x or 4x)",
            options=[1, 2],
            horizontal=True,
            key=pk,
            on_change=sync_filter_param,
            args=(pk, params, "passes"),
        )
        params["blend"] = c2.slider(
            "Directional Edge Blend",
            min_value=0.1,
            max_value=1.0,
            step=0.05,
            key=bk,
            on_change=sync_filter_param,
            args=(bk, params, "blend"),
        )
    elif f_type == "morphological":
        c1, c2, c3 = st.columns(3)
        mk, kk, uk = f"mor_m_{uid}", f"mor_k_{uid}", f"mor_u_{uid}"
        seed_key(mk, str(params.get("mode", "ModeFilter")))
        seed_key(kk, int(params.get("kernel", 3)))
        seed_key(uk, int(params.get("upscale", 2)))
        params["mode"] = c1.selectbox(
            "Filter Type",
            options=["ModeFilter", "MedianFilter"],
            key=mk,
            on_change=sync_filter_param,
            args=(mk, params, "mode"),
        )
        params["kernel"] = c2.radio(
            "Kernel Size",
            options=[3, 5],
            horizontal=True,
            key=kk,
            on_change=sync_filter_param,
            args=(kk, params, "kernel"),
        )
        params["upscale"] = c3.radio(
            "Pre-Upscale",
            options=[1, 2, 4],
            horizontal=True,
            key=uk,
            on_change=sync_filter_param,
            args=(uk, params, "upscale"),
        )
    elif f_type == "ssaa":
        c1, c2 = st.columns(2)
        fk, rk = f"ssaa_f_{uid}", f"ssaa_r_{uid}"
        seed_key(fk, int(params.get("factor", 2)))
        seed_key(rk, str(params.get("resampler", "Bilinear")))
        params["factor"] = c1.radio(
            "Supersample Factor",
            options=[2, 4],
            horizontal=True,
            key=fk,
            on_change=sync_filter_param,
            args=(fk, params, "factor"),
        )
        params["resampler"] = c2.selectbox(
            "Downscale Kernel",
            options=list(RESAMPLERS.keys()),
            key=rk,
            on_change=sync_filter_param,
            args=(rk, params, "resampler"),
        )
    elif f_type == "gaussian_blur":
        c1, c2 = st.columns(2)
        rk, sk = f"gb_r_{uid}", f"gb_s_{uid}"
        seed_key(rk, float(params.get("radius", 0.6)))
        seed_key(sk, float(params.get("strength", 0.30)))
        params["radius"] = c1.slider(
            "Blur Radius (px)",
            min_value=0.1,
            max_value=3.0,
            step=0.1,
            key=rk,
            on_change=sync_filter_param,
            args=(rk, params, "radius"),
        )
        params["strength"] = c2.slider(
            "Blend Alpha",
            min_value=0.05,
            max_value=1.0,
            step=0.05,
            key=sk,
            on_change=sync_filter_param,
            args=(sk, params, "strength"),
        )


def render_step5_postprocess(
    rom_key: str,
    sprites: dict[int, SpriteGrid],
    rom_palettes: dict[int, list[RGBColor]],
) -> None:
    """Renders Step 5: Reorderable filter pipeline, inspector, and export."""
    active_palettes, bg_rgb = build_active_palettes(rom_palettes)
    selected_dex: list[int] = st.session_state["selected_dex"]
    resolution: tuple[int, int] = st.session_state["resolution"]
    rows = int(st.session_state["rows"])
    scale = int(st.session_state["scale"])
    margin_pct = int(st.session_state["margin_pct"])
    row_align = str(st.session_state["row_align"])
    remainder_mode = str(st.session_state["remainder_mode"])

    col_back, col_title = st.columns([1, 3])
    col_back.button(
        "\u2190 Back to Step 4 (Wallpaper Layout)",
        on_click=go_to_step,
        args=(4,),
        width="stretch",
    )
    col_title.subheader("Step 5: Reorderable Post-Processing Pipeline")

    c_pick, c_add, c_clr = st.columns([3, 1.5, 1])
    filter_keys = list(FILTER_LABELS.keys())
    sync_widget_key("_w_new_filter", "new_filter")
    new_filter = str(
        c_pick.selectbox(
            "Add Filter to Pipeline",
            options=filter_keys,
            format_func=lambda k: FILTER_LABELS[str(k)],
            key="_w_new_filter",
            on_change=persist_widget,
            args=("_w_new_filter", "new_filter"),
        )
    )
    c_add.write("")
    c_add.button(
        "+ Add Filter",
        type="primary",
        width="stretch",
        on_click=add_filter_step,
        args=(new_filter,),
    )
    c_clr.write("")
    c_clr.button(
        "Clear All",
        width="stretch",
        on_click=clear_filter_pipeline,
    )

    pipeline: list[dict[str, Any]] = st.session_state["filter_pipeline"]

    col_queue, col_inspect = st.columns([1.4, 1])

    with col_queue:
        st.markdown("**Active Pipeline (Applied Top to Bottom)**")
        if not pipeline:
            st.info(
                "No filters added yet. Add one or more filters above to "
                "test and reorder transformations."
            )
        for idx, step in enumerate(pipeline):
            uid = str(step["id"])
            title = FILTER_LABELS[str(step["type"])]
            with st.container(border=True):
                h_lbl, h_en, h_up, h_dn, h_rm = st.columns(
                    [3.5, 1.2, 0.7, 0.7, 0.7]
                )
                h_lbl.markdown(f"**{idx + 1}. {title}**")
                en_key = f"en_{uid}"
                seed_key(en_key, bool(step["enabled"]))
                step["enabled"] = h_en.toggle(
                    "On",
                    key=en_key,
                    on_change=sync_filter_enabled,
                    args=(en_key, step),
                )
                h_up.button(
                    "\u2191",
                    key=f"up_{uid}",
                    disabled=idx == 0,
                    on_click=move_filter_step,
                    args=(idx, -1),
                )
                h_dn.button(
                    "\u2193",
                    key=f"dn_{uid}",
                    disabled=idx == len(pipeline) - 1,
                    on_click=move_filter_step,
                    args=(idx, 1),
                )
                h_rm.button(
                    "\u2715",
                    key=f"rm_{uid}",
                    on_click=remove_filter_step,
                    args=(idx,),
                )
                render_filter_controls(step)

    with col_inspect:
        st.markdown("**Zoomed Edge Inspector (Before vs. After)**")
        if (
            "_w_inspect_dex" not in st.session_state
            or st.session_state["_w_inspect_dex"] not in selected_dex
        ):
            saved_inspect = int(st.session_state["inspect_dex"])
            if saved_inspect in selected_dex:
                default_dex = saved_inspect
            else:
                default_dex = 6 if 6 in selected_dex else selected_dex[0]
            st.session_state["_w_inspect_dex"] = default_dex
        inspect_dex = int(
            st.selectbox(
                "Sample Pokemon",
                options=selected_dex,
                format_func=lambda d: f"#{d:03d}",
                key="_w_inspect_dex",
                on_change=persist_widget,
                args=("_w_inspect_dex", "inspect_dex"),
            )
        )
        st.session_state["inspect_dex"] = inspect_dex
        raw_zoom, flt_zoom = render_comparison_pair(
            grid=sprites[inspect_dex],
            palette=active_palettes[inspect_dex],
            bg_rgb=bg_rgb,
            scale=scale,
            filter_pipeline=pipeline,
        )
        ci1, ci2 = st.columns(2)
        ci1.image(raw_zoom, caption="Original (Nearest)", width="stretch")
        ci2.image(flt_zoom, caption="After Pipeline", width="stretch")

    st.divider()
    active_pipeline = [
        {"type": s["type"], "params": dict(s["params"]), "enabled": True}
        for s in pipeline
        if s.get("enabled", True)
    ]
    wall_img = cached_wallpaper(
        rom_key=rom_key,
        _sprites=sprites,
        palettes=active_palettes,
        selected_dex=tuple(selected_dex),
        resolution=resolution,
        bg_rgb=bg_rgb,
        rows=rows,
        scale=scale,
        margin_pct=margin_pct,
        row_align_mode=row_align,
        remainder_mode=remainder_mode,
        active_pipeline=active_pipeline or None,
    )

    active_names = [
        FILTER_LABELS[str(s["type"])].split(" (")[0] for s in active_pipeline
    ]
    chain_desc = " -> ".join(active_names) if active_names else "None (Raw)"

    st.image(
        wall_img,
        caption=(
            f"Final Output: {resolution[0]}x{resolution[1]} px | "
            f"Pipeline: {chain_desc}"
        ),
        width="stretch",
    )

    col_dl_wall, col_dl_zip = st.columns(2)
    col_dl_wall.download_button(
        label="Download Final Wallpaper PNG",
        data=lambda: image_to_png_bytes(wall_img),
        file_name=f"pokemon_151_wallpaper_{resolution[0]}x{resolution[1]}.png",
        mime="image/png",
        type="primary",
        width="stretch",
        on_click="ignore",
    )
    col_dl_zip.download_button(
        label=f"Download Post-Processed Sprites ({len(selected_dex)} .zip)",
        data=lambda: create_sprites_zip(
            sprites=sprites,
            palettes=active_palettes,
            selected_dex=selected_dex,
            scale=scale,
            transparent_bg=False,
            bg_override=bg_rgb,
            filter_pipeline=active_pipeline,
        ),
        file_name="pokemon_smoothed_sprites.zip",
        mime="application/zip",
        width="stretch",
        on_click="ignore",
    )


def main() -> None:
    """Main Streamlit application entry point."""
    st.set_page_config(
        page_title="Pokemon 151 Wallpaper Studio",
        page_icon=":material/wallpaper:",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    init_session_state()

    st.title("Pokemon 151 Wallpaper Studio")

    step = int(st.session_state["step"])
    rom_bytes: bytes | None = st.session_state["rom_bytes"]

    if step == 1 or rom_bytes is None:
        st.session_state["step"] = 1
        render_step1_import()
        return

    rom_key = cached_rom_key(rom_bytes)
    sprites, rom_palettes = cached_extract(rom_bytes)

    if step == 2:
        render_step2_colors(sprites, rom_palettes)
    elif step == 3:
        render_step3_subset(rom_key, sprites, rom_palettes)
    elif step in (4, 5):
        if not st.session_state["selected_dex"]:
            st.session_state["step"] = 3
            st.rerun()
        if step == 4:
            render_step4_layout(rom_key, sprites, rom_palettes)
        else:
            render_step5_postprocess(rom_key, sprites, rom_palettes)


if __name__ == "__main__":
    main()
