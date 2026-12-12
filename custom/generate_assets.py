#!/usr/bin/env python3
"""Derive a full branded image set from four source images per brand.

Layout (all relative to the repository root):

    custom/<brand-id>/
        source/
            浅色-横版.png   wide logo, light theme (dark artwork on light BG)
            浅色-竖版.png   square/vertical logo, light theme
            深色-横版.png   wide logo, dark theme (light artwork on dark BG)
            深色-竖版.png   square/vertical logo, dark theme
        assets/             GENERATED — the fixed filenames the app references

Running with no arguments regenerates assets for every brand directory found
under custom/. Pass one or more brand ids to regenerate only those.

Naming note: the app's internal names are inverted relative to the source
files — `logo_horizontal_dark.png` means "dark artwork for a light theme", so
it is built from 浅色-横版.png; `..._white.png` is built from 深色-横版.png.

Some dark-theme sources come with an opaque black background (e.g. MCZL). We
key it out to transparency so the white artwork composites onto any dark UI
background. Sources that are already transparent (e.g. CloudBoat) are untouched.

Deterministic: same sources -> byte-identical assets. Requires Pillow only.
"""

from __future__ import annotations

import argparse
import io
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

# Windows runners default stdout/stderr to cp1252, which cannot encode CJK or
# other non-ASCII characters and crashes on print(). Force UTF-8 everywhere so
# the same script runs unchanged on Linux/macOS/Windows.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass  # stream has no reconfigure (e.g. captured in-process)

ROOT = Path(__file__).resolve().parents[1]
CUSTOM = ROOT / "custom"

SOURCES = ["浅色-横版.png", "浅色-竖版.png", "深色-横版.png", "深色-竖版.png"]

ICON_PX = 512
PWA_PX = (192, 512)
APPLY_PX = 180
DMG_SIZES = [(600, 400), (1200, 800), (2560, 1696)]

LIGHT_BG = (247, 248, 250)
BLACK_KEY_THRESHOLD = 45  # pixels this dark are treated as the black backdrop


def log(msg: str) -> None:
    print(f"[generate_assets] {msg}")


def discover_brands() -> list[str]:
    if not CUSTOM.is_dir():
        return []
    return sorted(
        d.name
        for d in CUSTOM.iterdir()
        if d.is_dir() and (d / "source").is_dir()
    )


def load_rgba(path: Path) -> Image.Image:
    if not path.is_file():
        raise SystemExit(f"missing source image: {path}")
    return Image.open(path).convert("RGBA")


def key_out_black(im: Image.Image) -> Image.Image:
    """Turn a near-black backdrop transparent while keeping light/colored art.

    Only opaque, near-black pixels are keyed out; their alpha is reduced
    linearly by luminance so anti-aliased edges stay smooth. Already-transparent
    images (alpha 0 background) pass through unchanged.
    """
    # Pillow 13 renamed getdata -> get_flattened_data; support both.
    flattened = im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata()
    src = list(flattened)
    out = []
    for r, g, b, a in src:
        if a == 0:
            out.append((r, g, b, 0))
            continue
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        if lum < BLACK_KEY_THRESHOLD and max(r, g, b) < BLACK_KEY_THRESHOLD + 15:
            new_a = int(a * (lum / BLACK_KEY_THRESHOLD))
            out.append((r, g, b, new_a))
        else:
            out.append((r, g, b, a))
    result = Image.new("RGBA", im.size)
    result.putdata(out)
    return result


def contain(im: Image.Image, size: tuple[int, int]) -> Image.Image:
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    w, h = im.size
    scale = min(size[0] / w, size[1] / h)
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    resized = im.resize((nw, nh), Image.LANCZOS)
    canvas.alpha_composite(resized, ((size[0] - nw) // 2, (size[1] - nh) // 2))
    return canvas


def solid_bg(size: tuple[int, int], color: tuple[int, int, int]) -> Image.Image:
    return Image.new("RGBA", size, color + (255,))


def rounded_icon(im: Image.Image, size: int) -> Image.Image:
    """Square brand mark on a rounded, light backing so the silhouette stays
    visible on both light and dark launchers."""
    base = solid_bg((size, size), (255, 255, 255))
    art = contain(im, (int(size * 0.86), int(size * 0.86)))
    base.alpha_composite(art, ((size - art.width) // 2, (size - art.height) // 2))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, size - 1, size - 1], radius=max(2, size // 6), fill=255
    )
    base.putalpha(mask)
    return base


def save_png(im: Image.Image, path: Path) -> None:
    im.save(path, format="PNG", optimize=True)


def svg_embed(png: Image.Image, width: int, height: int, *, view_box=None) -> str:
    """Wrap a raster logo in an SVG so fixed-name `.svg` targets stay valid."""
    import base64

    buf = io.BytesIO()
    png.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    vb = view_box or f"0 0 {width} {height}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="{vb}">\n'
        f'  <image href="data:image/png;base64,{b64}" '
        f'x="0" y="0" width="{width}" height="{height}" preserveAspectRatio="xMidYMid meet"/>\n'
        f"</svg>\n"
    )


def build_animated_mascot(icon: Image.Image, size: tuple[int, int], path: Path) -> None:
    """24-frame gentle 'breathing' loop built from the light-theme mark."""
    frames: list[Image.Image] = []
    count = 24
    w, h = size
    for i in range(count):
        phase = (math.sin(2 * math.pi * i / count) + 1) / 2
        scale = 0.86 + 0.14 * phase
        fw, fh = int(w * 0.7 * scale), int(h * 0.7 * scale)
        frame = solid_bg(size, LIGHT_BG)
        art = contain(icon, (fw, fh))
        y_off = int(h * 0.04 * (1 - phase))
        frame.alpha_composite(art, ((w - art.width) // 2, (h - art.height) // 2 + y_off))
        frames.append(frame.convert("RGB").convert("P", palette=Image.Palette.ADAPTIVE))
    frames[0].save(
        path,
        format="WEBP",
        save_all=True,
        append_images=frames[1:],
        duration=70,
        loop=0,
        disposal=2,
    )


def build_dmg_backgrounds(wordmark: Image.Image, assets: Path) -> None:
    for w, h in DMG_SIZES:
        scale = w / 2560
        light = solid_bg((w, h), LIGHT_BG)
        wm = contain(wordmark, (int(1500 * scale), int(420 * scale)))
        light.alpha_composite(wm, ((w - wm.width) // 2, int(h * 0.55)))
        if w == 2560:
            light.convert("RGB").save(assets / "dmg-background.jpeg", quality=88)
        else:
            name = "dmg-background.png" if w == 600 else "dmg-background@2x.png"
            save_png(light.convert("RGB"), assets / name)


def generate_brand(brand: str) -> None:
    src_dir = CUSTOM / brand / "source"
    assets = CUSTOM / brand / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for name in SOURCES:
        load_rgba(src_dir / name)  # validate early

    light_h = load_rgba(src_dir / "浅色-横版.png")   # dark artwork, light theme
    dark_h = load_rgba(src_dir / "深色-横版.png")    # light artwork, dark theme
    light_v = load_rgba(src_dir / "浅色-竖版.png")
    dark_v = load_rgba(src_dir / "深色-竖版.png")
    dark_h = key_out_black(dark_h)
    dark_v = key_out_black(dark_v)
    log(f"{brand}: light-h={light_h.size} dark-h={dark_h.size} light-v={light_v.size} dark-v={dark_v.size}")

    # 1) Horizontal lockups: app `dark` name <- 浅色 source; `white` <- 深色 source.
    wm_dark = contain(light_h, (753, 289)) if light_h.size != (753, 289) else light_h
    wm_white = contain(dark_h, (753, 289)) if dark_h.size != (753, 289) else dark_h
    save_png(wm_dark, assets / "logo_horizontal_dark.png")
    save_png(wm_white, assets / "logo_horizontal_white.png")

    # 2) Vertical SVG lockups for the two themes.
    (assets / "logo_vertical_dark.svg").write_text(
        svg_embed(contain(light_v, (512, 512)), 512, 512), encoding="utf-8"
    )
    (assets / "logo_vertical_white.svg").write_text(
        svg_embed(contain(dark_v, (512, 512)), 512, 512), encoding="utf-8"
    )

    # 3) Marks / favicon from the light vertical mark.
    mark = rounded_icon(light_v, 256)
    (assets / "logo_mark.svg").write_text(svg_embed(mark, 256, 256), encoding="utf-8")
    (assets / "octop-mark.svg").write_text(svg_embed(mark, 352, 255), encoding="utf-8")
    (assets / "favico.svg").write_text(
        svg_embed(rounded_icon(light_v, 64), 33, 33, view_box="0 0 64 64"), encoding="utf-8"
    )

    # 4) App / PWA / touch icons from the light vertical mark.
    save_png(rounded_icon(light_v, APPLY_PX), assets / "apple-touch-icon.png")
    for px in PWA_PX:
        save_png(rounded_icon(light_v, px), assets / f"pwa-{px}.png")
    save_png(rounded_icon(light_v, ICON_PX), assets / "icon.png")
    rounded_icon(light_v, 256).save(
        assets / "icon.ico", format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    rounded_icon(light_v, 1024).save(assets / "icon.icns", format="ICNS")

    # 5) Empty / placeholder mascot images.
    for name, size, art_px in [
        ("octop-mascot-empty.png", (512, 512), 330),
        ("octop-mascot-tasks.png", (600, 600), 380),
    ]:
        canvas = solid_bg(size, LIGHT_BG)
        art = contain(light_v, (art_px, art_px))
        canvas.alpha_composite(art, ((size[0] - art.width) // 2, (size[1] - art.height) // 2))
        save_png(canvas, assets / name)

    peek = solid_bg((352, 320), LIGHT_BG)
    art = contain(light_v, (280, 280))
    peek.alpha_composite(art, ((352 - art.width) // 2, 320 - art.height))
    peek.convert("RGB").save(assets / "octop-mascot-peek.webp", format="WEBP", quality=88)

    build_animated_mascot(light_v, (856, 812), assets / "octop-mascot-type.webp")

    # 6) DMG backgrounds (light theme wordmark).
    build_dmg_backgrounds(wm_dark, assets)

    produced = sorted(p.name for p in assets.iterdir() if p.is_file())
    log(f"{brand}: wrote {len(produced)} assets -> {assets.relative_to(ROOT)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("brands", nargs="*", help="Brand ids to regenerate (default: all)")
    args = ap.parse_args()

    all_brands = discover_brands()
    wanted = args.brands or all_brands
    unknown = [b for b in wanted if b not in all_brands]
    if unknown:
        print(f"unknown brand(s): {', '.join(unknown)}; available: {', '.join(all_brands)}", file=sys.stderr)
        return 1
    if not wanted:
        print("no brands found under custom/", file=sys.stderr)
        return 1
    for brand in wanted:
        generate_brand(brand)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
