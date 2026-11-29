# Pokemon 151 Wallpaper Studio

An interactive **Streamlit** application for extracting all 151 Generation 1 sprites and original Game Boy Color palettes directly from a Pokémon Yellow ROM, customizing color palettes and subsets, arranging space-filling wallpaper layouts, and applying a reorderable pixel-art post-processing filter pipeline.

> **Legal Notice:** This project does **not** include any game assets or ROM files. You must provide your own legally acquired Pokémon Yellow (`.gb` or `.gbc`) ROM. The repository's `.gitignore` excludes `*.gb`, `*.gbc`, and `*.sgb` files so ROMs are never committed.

---

## Table of Contents

- [Features & 5-Step Workflow](#features--5-step-workflow)
- [Getting Started (Build & Run Locally)](#getting-started-build--run-locally)
  - [Prerequisites](#prerequisites)
  - [Option 1: Using `uv` (Recommended)](#option-1-using-uv-recommended)
  - [Option 2: Using Standard `venv` & `pip`](#option-2-using-standard-venv--pip)
  - [Linting, Formatting & Tests](#linting-formatting--tests)
  - [CI & Streamlit Community Cloud Deployment](#ci--streamlit-community-cloud-deployment)
- [Project Structure](#project-structure)
- [Sprite & Palette Extraction Architecture](#sprite--palette-extraction-architecture)
  - [Signature-Based ROM Discovery](#signature-based-rom-discovery)
  - [ROM Bank Mapping](#rom-bank-mapping)
  - [Gen 1 Bitstream Decompression](#gen-1-bitstream-decompression)
  - [GBC / SGB Palette Decoding](#gbc--sgb-palette-decoding)
- [Color Palettes, Transformations & Clustering](#color-palettes-transformations--clustering)
  - [Base Palette Modes](#base-palette-modes)
  - [Global Color Transformations](#global-color-transformations)
  - [Dominant Foreground Color Clustering](#dominant-foreground-color-clustering)
- [Post-Processing Filter Pipeline](#post-processing-filter-pipeline)
  - [How the Pipeline Executes](#how-the-pipeline-executes)
  - [Filter Reference](#filter-reference)
  - [Example Filter Combinations](#example-filter-combinations)

---

## Features & 5-Step Workflow

The application (`main.py`) guides you through a single-screen 5-step wizard with persistent session state and cached rendering:

1. **Step 1 — Import Pokémon Yellow ROM:** Upload a `.gb` or `.gbc` ROM. The app validates ROM signatures in memory, extracts all 151 front sprites (`56×56` 2-bit grids) and authentic GBC palettes, warns on invalid ROMs, and unlocks Step 2.
2. **Step 2 — Color Palette & Transformations:** Choose a base palette mode and global color transforms while inspecting a **live single-Pokémon preview** (selectable from `#001`–`#151` or randomized) so changes react instantaneously without re-rendering hundreds of sprites.
3. **Step 3 — Select Pokémon Subset:** Choose which Pokémon will use your locked palette via 5 modes:
   - **All 151 Pokémon** (`#001`–`#151`)
   - **Filter by Dominant Color** (post-transform dominant foreground color families)
   - **Pokédex Range** (dual-handle `#001`–`#151` slider)
   - **Manual Selection** (searchable multiselect of individual Pokédex numbers)
   - **Random Sample** (seeded random selection of `N` Pokémon with a reshuffle button)
4. **Step 4 — Wallpaper Arrangement:** Configure aspect ratio presets (`16:9`, `16:10`, `21:9`, `4:3`, `9:16`, `1:1`) or custom dimensions (`320×240` up to `7680×4320`), outer canvas margin (`0–15%`), row configurations ranked by screen fill and aspect-ratio match, horizontal distribution (`Evenly Distribute`, `Justify Per Row`, `Uniform Grid Pitch`), 6 uneven-row placement patterns, and integer sprite scale.
5. **Step 5 — Reorderable Post-Processing Pipeline & Export:** Build, toggle, reorder, and tune multi-stage sprite filters with a side-by-side **Zoomed Edge Inspector** (Original vs. After Pipeline), preview the full wallpaper, and export either the final **PNG wallpaper** or a **`.zip` archive** of all post-processed individual sprites (generated lazily on download).

---

## Getting Started (Build & Run Locally)

### Prerequisites

- **Git**
- **Python 3.12+** (pinned to `3.12` in `.python-version`)
- **[uv](https://docs.astral.sh/uv/)** (recommended) or standard `pip` / `venv`
- A legally obtained Pokémon Yellow (`.gb` / `.gbc`) ROM file

### Option 1: Using `uv` (Recommended)

This project is managed with `uv` and ships with a locked dependency graph in `uv.lock`.

```bash
# 1. Clone the repository
git clone https://github.com/jfrvs/pokemon-151-wallpapers.git
cd pokemon-151-wallpapers

# 2. Create the virtual environment and install locked dependencies
uv sync

# 3. Launch the Streamlit app
uv run streamlit run main.py
```

Streamlit will start a local development server (by default at `http://localhost:8501`) and open the studio in your browser.

### Option 2: Using Standard `venv` & `pip`

```bash
# 1. Clone the repository
git clone https://github.com/jfrvs/pokemon-151-wallpapers.git
cd pokemon-151-wallpapers

# 2. Create and activate a Python 3.12+ virtual environment
python3.12 -m venv .venv
source .venv/bin/activate

# 3. Install runtime dependencies from pyproject.toml
pip install .

# 4. Launch the Streamlit app
streamlit run main.py
```

#### Dependencies (`pyproject.toml`)

| Group | Package | Version Requirement | Purpose |
| :--- | :--- | :--- | :--- |
| Runtime | `streamlit` | `>=1.67.0` | Interactive web UI, caching, and deferred downloads |
| Runtime | `pillow` | `>=13.0.0` | Sprite rendering, morphological/Gaussian filters, PNG export |
| Runtime | `numpy` | `>=2.0.0` | Vectorized pixel-art scaling (`Scale2x`, `hq2x`, `xBR2x`) |
| Dev | `ruff` | `>=0.8.0` | Linting and code formatting |

### Linting, Formatting & Tests

Ruff is configured in `pyproject.toml` (`line-length = 79`, `target-version = "py312"`, rules `E`, `F`, `I`, `W`, `UP`, `B`):

```bash
# Lint and check formatting
uv run ruff check .
uv run ruff format --check .

# Run the unit and end-to-end test suite
uv run python -m unittest discover -s tests -v
```

### CI & Streamlit Community Cloud Deployment

- **GitHub Actions (`.github/workflows/ci.yml`):** Runs automatically on pushes and pull requests to `main` (and via manual dispatch), executing `ruff check .`, `ruff format --check .`, and the full `unittest` suite on `ubuntu-latest` with a 5-minute timeout and concurrency cancellation.
- **Streamlit Community Cloud:** Deploy directly from `main` on [share.streamlit.io](https://share.streamlit.io) by selecting this repository, branch `main`, and main file path `main.py`. Streamlit Community Cloud reads `uv.lock` natively and automatically redeploys whenever commits land on `main`.

---

## Project Structure

```text
pokemon-151-wallpapers/
├── .github/
│   └── workflows/
│       └── ci.yml    # GitHub Actions workflow (Ruff lint/format + unit tests)
├── main.py           # 5-step Streamlit wizard UI, state management, and caching
├── extractor.py      # ROM signature discovery, bitstream decompression, palette decoding
├── wallpaper.py      # Colorization, color transforms, hue clustering, layout & ZIP/PNG export
├── filters.py        # Reorderable post-processing filter pipeline & vectorized scalers
├── tests/            # Unit & Streamlit AppTest suites for all modules
│   ├── test_extractor.py
│   ├── test_wallpaper.py
│   ├── test_filters.py
│   └── test_app.py
├── pyproject.toml    # Project metadata, dependencies, and Ruff configuration
├── uv.lock           # Locked uv dependency tree
├── .python-version   # Python 3.12 pin
└── .gitignore        # Excludes venvs, caches, and Game Boy ROM files
```

---

## Sprite & Palette Extraction Architecture

All extraction logic lives in `extractor.py` and operates purely on the uploaded ROM bytes in memory—no external emulator or pre-dumped sprite sheets are required.

### Signature-Based ROM Discovery

Rather than relying solely on brittle hardcoded offsets that vary across ROM revisions, `extractor.py` locates internal tables dynamically via byte signatures:

1. **`BaseStats` Table (`find_base_stats_offset`):** Searches for Bulbasaur's 10-byte base stat signature (`[1, 45, 49, 49, 45, 65, 22, 3, 45, 64]`). Each Pokémon's header is `28` bytes (`HEADER_SIZE = 28`). Bytes `0x0B:0x0D` inside each header store the little-endian 16-bit pointer (`<H`) to that Pokémon's compressed front sprite.
2. **`PokedexOrder` Table (`get_internal_index_map`):** Searches for the 10-byte signature (`[112, 115, 32, 35, 21, 100, 34, 80, 2, 103]`) and builds a mapping from Pokédex numbers (`1–151`) to Generation 1 internal species IDs (`1–190`).
3. **`MonsterPalettes` & `SuperPalettes` (`extract_pokemon_palettes`):** Searches for the 15-byte palette-ID sequence for Pokédex `#001–#015` (`0x16, 0x16, 0x16, 0x12, ...`). `MonsterPalettes` starts 1 byte before the match, and `SuperPalettes` starts `152` bytes after `MonsterPalettes`.

If any required signature is missing, `ValueError` is raised and displayed to the user via `st.warning` in Step 1.

### ROM Bank Mapping

Game Boy ROM banks are `0x4000` (16 KiB) each, and sprite pointers reference switchable bank space (`0x4000–0x7FFF`). Using each Pokémon's internal ID, `get_sprite_bank` resolves the Pokémon Yellow sprite bank:

| Internal ID Range | ROM Bank |
| :--- | :--- |
| `< 0x1F` | `0x09` |
| `0x1F` – `0x49` | `0x0A` |
| `0x4A` – `0x73` | `0x0B` |
| `0x74` – `0x98` | `0x0C` |
| `>= 0x99` | `0x0D` |

The physical byte offset in the ROM is computed as:

```text
rom_offset = (bank * 0x4000) + (ptr - 0x4000)
```

### Gen 1 Bitstream Decompression

Generation 1 sprites are stored as two 1-bit-per-pixel (1BPP) bitplanes compressed into an MSB-first variable-length bitstream (`BitstreamReader` & `decompress_sprite_indices`):

1. **Sprite Dimensions:** Reads a 4-bit width and 4-bit height in `8×8` tiles (validated to `1–7` tiles, i.e., `8×8` up to `56×56` pixels).
2. **Primary Plane Flag:** Reads 1 bit selecting whether the first unpacked bitplane is `plane0` or `plane1`.
3. **Bitplane Unpacking (`unpack_bitplane`):** Unpacks 2-bit horizontal pixel pairs traversed column-by-column (top to bottom within each 2-pixel column pair). The stream alternates between two packet types:
   - **Zero-run packet (`0`):** Reads `k` leading `1` bits terminated by a `0`, followed by `k + 1` value bits, producing `(1 << (k + 1)) - 1 + val_bits` zero pairs.
   - **Literal packet (`1`):** Reads raw 2-bit pixel pairs until a `00` terminator pair is encountered.
4. **Encoding Mode & Post-Decoding:** Reads the compression mode (`0` → mode `0`, `10` → mode `1`, `11` → mode `2`), unpacks the second bitplane, and reverses the ROM's delta/XOR encoding:
   - **Mode `0`:** Applies horizontal cumulative XOR (`delta_decode`) independently to `plane0` and `plane1`.
   - **Mode `1`:** Applies `delta_decode` to the first bitplane, then XORs the second bitplane with the decoded first bitplane (`xor_grids`).
   - **Mode `2`:** Applies `delta_decode` to both bitplanes, then XORs the second bitplane with the first.
5. **Canvas Normalization:** Combines both bitplanes into 2-bit color indices (`(plane1 << 1) | plane0`, values `0–3`) and places the sprite onto a standardized `56×56` (`CANVAS_SIZE`) grid—horizontally centered and bottom-aligned (`pad_y = 56 - sprite_h`) so Pokémon stand on a consistent baseline.

### GBC / SGB Palette Decoding

Each palette in `SuperPalettes` is 8 bytes containing four 16-bit little-endian **BGR555** color words (`decode_bgr555_palette`). Each 5-bit channel (`0–31`) is expanded to 8-bit RGB (`0–255`):

```text
R = ((word & 0x1F) * 255) // 31
G = (((word >> 5) & 0x1F) * 255) // 31
B = (((word >> 10) & 0x1F) * 255) // 31
```

---

## Color Palettes, Transformations & Clustering

All colorization and clustering logic is implemented in `wallpaper.py`.

Every Generation 1 sprite uses a **4-slot indexed palette**:
- **Slot `0` — Background:** Empty/canvas pixels around and inside the sprite.
- **Slot `1` — Light / Highlight:** Brightest foreground shading.
- **Slot `2` — Dark / Midtone:** Primary shaded foreground tone.
- **Slot `3` — Ink / Outline:** Darkest contour and outline pixels.

### Base Palette Modes

1. **Original GBC (Per-Pokemon):** Retains each Pokémon's unique ROM-extracted 4-color palette while allowing you to choose a unified **Wallpaper Background Color** (`bg_hex`, default `#1E1E24`) for Slot `0` and the canvas.
2. **2-Color Auto Gradient (`build_interpolated_palette`):** Pick a **Background (Slot 0)** color and a **Foreground (Slot 3)** color. Slots `1` and `2` are linearly interpolated at `1/3` and `2/3` between them—ideal for classic Game Boy DMG greens, monochrome themes, or duotone aesthetics across all 151 Pokémon.
3. **4-Color Custom GBC:** Manually define all four color slots (`BG (0)`, `Light (1)`, `Dark (2)`, `Ink (3)`) and apply the custom 4-color palette uniformly to every Pokémon.

### Global Color Transformations

After selecting a base palette, global transformations (`transform_color` & `transform_palette_map`) are applied in a fixed order to Slots `1–3` (and optionally Slot `0` + the canvas background):

| Operation | Range / Options | Behavior |
| :--- | :--- | :--- |
| **RGB Channel Swap** | `RGB (Default)`, `BGR (Blue <-> Red)`, `RBG (Green <-> Blue)`, `GRB (Red <-> Green)`, `BRG (Cycle Right)`, `GBR (Cycle Left)` | Permutes the `(R, G, B)` channel tuple of each color for instant alternate colorways. |
| **Hue Shift (Degrees)** | `-180°` to `+180°` (step `5°`) | Converts RGB to HSV (`colorsys.rgb_to_hsv`), rotates hue `H` modulo `360°`, and converts back to RGB—preserving brightness and saturation. |
| **Invert Sprite Palettes** | `Off` / `On` | Negates each RGB channel (`255 - R`, `255 - G`, `255 - B`) for high-contrast negative/neon looks. |
| **Transform Background Too** | `Off` / `On` | When enabled, applies the same channel swap, hue shift, and inversion to Slot `0` and the wallpaper background; when disabled, the background color remains anchored. |

### Dominant Foreground Color Clustering

To power the **Filter by Dominant Color** subset mode in Step 3 (`classify_sprite_color` & `categorize_all_sprites`), each sprite is classified **after** Step 2's palette and color transformations:

- Slot `0` (background) is ignored.
- Slots `1`, `2`, and `3` are weighted by pixel count × slot weight `(1.0, 1.0, 0.25)` (down-weighting dark outlines) × a chroma boost (`1.0 + 2.0 * S` when value `V > 0.15`, else `0.1`).
- The resulting weighted average RGB color is converted to HSV (`classify_rgb_hue`) and grouped into 8 color families:
  - **Neutral** (`S < 0.18` or `V < 0.15`)
  - **Red** (`hue < 18°` or `>= 340°`)
  - **Orange / Brown** (`18°–42°`)
  - **Yellow** (`42°–72°`)
  - **Green** (`72°–160°`)
  - **Cyan / Teal** (`160°–200°`)
  - **Blue** (`200°–265°`)
  - **Purple / Pink** (`265°–340°`)

---

## Post-Processing Filter Pipeline

All post-processing filters are implemented in `filters.py` and configured interactively in Step 5.

### How the Pipeline Executes

`run_filter_pipeline` executes enabled filter stages **sequentially from top to bottom** on each individual `56×56` sprite before compositing it onto the wallpaper:

1. **Empty Pipeline Fast Path:** If no enabled filters exist, the sprite is upscaled directly to `target_px = 56 * scale` using crisp `NEAREST` resampling.
2. **2-Pixel Background Padding:** Before the first filter runs, the sprite is padded by `2` pixels on every side (`60×60`) using the active wallpaper background color (`bg_rgb`). This prevents border clipping and edge-darkening artifacts during neighborhood scalers, morphological passes, and Gaussian blurs.
3. **Scaler-Aware Lookahead:** At each step, the pipeline checks whether any pixel-art scaler (`scale2x`, `hq2x`, `xbr2x`) appears *later* in the chain:
   - If a pixel scaler is still upcoming, `ssaa` and `gaussian_blur` preserve the current working pixel resolution so the subsequent scaler still sees clean pixel boundaries.
   - If no pixel scaler follows, `ssaa` and `gaussian_blur` operate at the full target resolution for crisp finishing.
4. **Proportional Crop & Final Fit:** Once all stages complete, the proportional 2-pixel border is cropped away. If the resulting width differs from `target_px`, it is fitted to exact `target_px × target_px` using `LANCZOS` (when downscaling) or `BICUBIC` (when upscaling).
5. **Perceptual YUV Distance (`_yuv_dist`):** Both `hq2x` and `xBR2x` measure color difference using a weighted YUV metric (`48·|ΔY| + 7·|ΔU| + 6·|ΔV|`), which matches human visual sensitivity by weighting brightness (`Y`) much more heavily than chrominance (`U, V`).

### Filter Reference

#### 1. EPX / Scale2x (`scale2x`) — *45° Bevel Scaler*

- **How it works:** A vectorized NumPy implementation of Eric's Pixel Expansion (EPX / AdvMAME2x). Each pass doubles width and height (`2×`) by inspecting every pixel `P` and its 4 cardinal neighbors (`A` north, `B` east, `C` west, `D` south). Whenever opposing neighbors differ (`C ≠ B` and `A ≠ D`), each of the four subpixel corners adopts an adjacent neighbor's color if the two adjacent cardinal neighbors match within an L1 RGB tolerance (`|ΔR| + |ΔG| + |ΔB| <= tolerance`).
- **Key Parameters:**
  - `passes` (`1` or `2`, default `1`): Number of `2×` passes (`1` → `2×`, `2` → `4×`).
  - `tolerance` (`0–60`, step `5`, default `15`): L1 RGB color matching threshold.
- **Effect on Final Image:** Smooths jagged 45° stair-stepped diagonals into clean beveled edges while keeping strictly hard, unblurred pixels and introducing **zero new intermediate colors**. Increasing `tolerance` merges nearby shading tones across bevels; running 2 passes produces finer `4×` diagonal bevels.

#### 2. hq2x (`hq2x`) — *8-Neighbor Weighted AA*

- **How it works:** A vectorized hq2x-style `2×` magnification pass using perceptual YUV distance (`threshold = 1800.0`). When opposing cardinal neighbors (`N` vs. `S` and `W` vs. `E`) differ, each of the 4 subpixel corners checks whether its two adjacent cardinal neighbors are perceptually similar. Where they match, the corner blends the center pixel `C` with the average of the two matching neighbors weighted by `strength`.
- **Key Parameters:**
  - `passes` (`1` or `2`, default `1`): Number of `2×` magnification passes (`2×` or `4×`).
  - `strength` (`0.10–1.00`, step `0.05`, default `0.75`): Interpolation weight toward the matched corner neighbors.
- **Effect on Final Image:** Creates noticeably softer, anti-aliased diagonal contours than `Scale2x` by introducing blended transition colors at corners. Lower `strength` (`0.25–0.45`) keeps a punchy retro feel with mild edge softening; higher `strength` (`0.75–1.00`) produces a smooth, classic emulator-style hand-drawn finish.

#### 3. xBR2x (`xbr2x`) — *Directional Edge Scaler*

- **How it works:** A vectorized `5×5` directional edge-rule scaler (`_xbr_br_corner`) applied symmetrically across all four 90°-rotated orientations (`np.rot90`). For each subpixel corner, it computes competing edge-direction weights (`e_w` vs. `i_w`) across a 12-pixel neighborhood in the `5×5` window using perceptual YUV distance. When a directional edge is detected across the corner, the center pixel is blended toward the closer adjacent neighbor by `blend`.
- **Key Parameters:**
  - `passes` (`1` or `2`, default `1`): Number of `2×` passes (`2×` or `4×`).
  - `blend` (`0.10–1.00`, step `0.05`, default `0.65`): Edge blend intensity.
- **Effect on Final Image:** Produces the cleanest, most vector-like curves of all scalers—handling not only 45° diagonals but also steeper and shallower pixel slopes (`2:1` curves) while preserving fine silhouette features and dark outlines. Especially impactful at high wallpaper scales (`1440p` / `4K`).

#### 4. Morphological Corner-Cutting (`morphological`) — *Mode / Median*

- **How it works:** Optionally pre-upscales the sprite with nearest-neighbor (`NEAREST`) so the filter operates on sub-pixel blocks, then applies Pillow's `ImageFilter.ModeFilter` (replaces each pixel with the most frequent color in an `N×N` window) or `ImageFilter.MedianFilter` (per-channel median in an `N×N` window).
- **Key Parameters:**
  - `mode` (`ModeFilter` or `MedianFilter`, default `ModeFilter`): Neighborhood aggregation rule.
  - `kernel` (`3` or `5`, default `3`): Size of the square filter window (`3×3` or `5×5`).
  - `upscale` (`1`, `2`, or `4`, default `2`): Nearest-neighbor pre-upscale factor before applying the kernel.
- **Effect on Final Image:** Rounds sharp 90° pixel corners and trims isolated 1-pixel spikes. `ModeFilter` strictly preserves existing palette colors without introducing blur, whereas `MedianFilter` subtly smooths transitions. High `upscale` (`4`) + `kernel=3` yields subtle micro-chamfered corners; low `upscale` (`1–2`) + `kernel=5` yields bold, rounded, organic shapes.

#### 5. Supersampling Downscale (`ssaa`)

- **How it works:** Oversamples the sprite by an integer `factor` (`2×` or `4×`) using `NEAREST`, then downscales back to the destination width with a smooth resampling kernel.
- **Key Parameters:**
  - `factor` (`2` or `4`, default `2`): Supersampling multiplier.
  - `resampler` (`Bilinear`, `Bicubic`, or `Lanczos`, default `Bilinear`): Downscale filter kernel.
- **Effect on Final Image:** Softens jagged pixel transitions via clean edge anti-aliasing and cleanly resolves high-res output from preceding pixel scalers. `Bilinear` produces the gentlest smoothing, `Bicubic` balances softness and sharpness, and `Lanczos` delivers the sharpest micro-contrast along outlines.

#### 6. Alpha-Blended Gaussian Blur (`gaussian_blur`)

- **How it works:** Ensures the sprite is scaled to at least the padded target resolution (when no pixel scaler follows), applies `ImageFilter.GaussianBlur(radius)`, and alpha-blends the blurred result back onto the sharp input (`Image.blend(rgb, blurred, alpha=strength)`).
- **Key Parameters:**
  - `radius` (`0.1–3.0` px, step `0.1`, default `0.6`): Gaussian blur radius.
  - `strength` (`0.05–1.00`, step `0.05`, default `0.30`): Blend opacity of the blurred layer over the crisp sprite.
- **Effect on Final Image:** Because it blends over the sharp image rather than fully replacing it, low settings (`radius 0.4–0.8`, `strength 0.15–0.35`) add subtle CRT-like anti-aliasing and take the harsh edge off black outlines without losing crispness. Higher values produce a soft-focus glow or dreamy painterly atmosphere.

### Example Filter Combinations

Because the pipeline is reorderable, placing a pixel scaler **before** a finishing filter yields very different results than the reverse:

| Visual Style | Suggested Pipeline Order | Notes |
| :--- | :--- | :--- |
| **Crisp Modern / Vector-Like** | `xBR2x` (1–2 passes, blend `0.65`) → `SSAA` (2×, `Lanczos`) | Smooth curves with razor-sharp downsampled outlines; great for 1440p/4K. |
| **Sharp Retro Beveled** | `Scale2x` (1 pass, tol `15`) → `Morphological` (`ModeFilter`, kernel `3`, upscale `2`) | Removes jaggies while keeping 100% pure, unblurred palette colors. |
| **Soft Painterly / Emulator** | `hq2x` (1 pass, strength `0.75`) → `Gaussian Blur` (radius `0.6`, alpha `0.25`) | Smooth organic edges with gentle halo softening. |
| **Chunky Rounded Sticker** | `Morphological` (`ModeFilter`, kernel `5`, upscale `2`) → `xBR2x` (1 pass) | Pre-rounds corners before directional edge smoothing. |
