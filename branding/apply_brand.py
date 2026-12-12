#!/usr/bin/env python3
"""Apply a custom/ brand to the checked-out Octop tree.

Brands are discovered from directory names under ``custom/``: every child
folder that contains a ``source/`` directory is one brand, and the folder name
is the brand id (also the default site / client name).  Each brand folder may
carry an optional ``brand.json`` to override the display name, artifact prefix,
app id, theme colors, etc.  Everything else is derived from the folder name.

Usage:
    python3 branding/apply_brand.py list                  # JSON list of brands
    python3 branding/apply_brand.py apply  <id> [--env-file GITHUB_ENV]
    python3 branding/apply_brand.py check  <id>

`apply` overwrites logo/icon/mascot images from ``custom/<id>/assets`` and
performs exact text substitutions (product names, app ids, artifact prefixes,
theme colors).  Every substitution asserts the expected number of matches, so
an upstream change fails loudly instead of shipping a half-branded build.

Run from anywhere; paths are resolved relative to the repository root.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CUSTOM = ROOT / "custom"

DEFAULT_THEME = {
    "light": "#ffffff",
    "dark": "#1a1c28",
    "manifest_background": "#0f1117",
    "manifest_theme": "#ffffff",
}


def _slug(value: str) -> str:
    """Lowercase ascii identifier usable as a package / app id segment."""
    s = re.sub(r"[^a-z0-9]+", "", value.lower())
    return s or "brand"


def discover_ids() -> list[str]:
    if not CUSTOM.is_dir():
        return []
    return sorted(
        d.name
        for d in CUSTOM.iterdir()
        if d.is_dir() and (d / "source").is_dir()
    )


def get_brand(brand_id: str) -> dict:
    ids = discover_ids()
    if brand_id not in ids:
        raise SystemExit(
            f"unknown brand id: {brand_id} (available: {', '.join(ids)})"
        )
    folder = CUSTOM / brand_id
    cfg_path = folder / "brand.json"
    cfg = {}
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise SystemExit(f"invalid {cfg_path}: {e}") from e

    slug = _slug(brand_id)
    prefix = cfg.get("artifact_prefix") or brand_id.upper()
    theme = dict(DEFAULT_THEME)
    theme.update(cfg.get("theme") or {})

    b = {
        "id": brand_id,
        "display_name": cfg.get("display_name") or brand_id,
        "short_name": cfg.get("short_name") or cfg.get("display_name") or brand_id,
        "description": cfg.get("description")
        or f"{cfg.get('display_name') or brand_id} — 更聪明的自托管智能助理",
        "artifact_prefix": prefix,
        "app_id": cfg.get("app_id") or f"com.{slug}.app",
        "package_name": cfg.get("package_name") or slug,
        "executable_name": cfg.get("executable_name") or slug,
        "author": cfg.get("author") or f"{prefix} Team",
        "homepage": cfg.get("homepage") or f"https://{slug}.example.com",
        "assets": f"custom/{brand_id}/assets",
        "theme": theme,
    }
    return b


def all_brands() -> list[dict]:
    return [get_brand(i) for i in discover_ids()]


def image_map() -> list[tuple[str, list[str]]]:
    """(asset filename, destination paths relative to repo root)."""
    return [
        ("logo_horizontal_dark.png", [
            "dashboard/public/logo_horizontal_dark.png",
            "desktop/src/renderer/src/assets/logo_horizontal_dark.png",
        ]),
        ("logo_horizontal_white.png", [
            "dashboard/public/logo_horizontal_white.png",
            "desktop/src/renderer/src/assets/logo_horizontal_white.png",
        ]),
        ("logo_mark.svg", ["dashboard/public/logo_mark.svg"]),
        ("favico.svg", ["dashboard/public/favico.svg"]),
        ("apple-touch-icon.png", ["dashboard/public/apple-touch-icon.png"]),
        ("pwa-192.png", ["dashboard/public/pwa-192.png"]),
        ("pwa-512.png", ["dashboard/public/pwa-512.png"]),
        ("logo_vertical_dark.svg", ["dashboard/public/logo_vertical_dark.svg"]),
        ("logo_vertical_white.svg", ["dashboard/public/logo_vertical_white.svg"]),
        ("octop-mark.svg", ["desktop/src/renderer/src/assets/octop-mark.svg"]),
        ("icon.png", ["desktop/src/resources/icon.png"]),
        ("icon.ico", ["desktop/src/resources/icon.ico"]),
        ("icon.icns", ["desktop/src/resources/icon.icns"]),
        ("dmg-background.png", ["desktop/src/resources/dmg-background.png"]),
        ("dmg-background@2x.png", ["desktop/src/resources/dmg-background@2x.png"]),
        ("dmg-background.jpeg", ["desktop/src/resources/dmg-background.jpeg"]),
        # Mascot / placeholder / loading imagery (user-visible brand surfaces).
        ("octop-mascot-empty.png", ["dashboard/public/octop-mascot-empty.png"]),
        ("octop-mascot-tasks.png", ["dashboard/public/octop-mascot-tasks.png"]),
        ("octop-mascot-peek.webp", ["dashboard/public/octop-mascot-peek.webp"]),
        ("octop-mascot-type.webp", ["dashboard/public/octop-mascot-type.webp"]),
    ]


def build_replacements(b: dict) -> list[tuple[str, str, str, int]]:
    """Return (relative path, old, new, expected_count) tuples."""
    dn = b["display_name"]
    short = b["short_name"]
    prefix = b["artifact_prefix"]
    app_id = b["app_id"]
    pkg = b["package_name"]
    exe = b["executable_name"]
    author = b["author"]
    homepage = b["homepage"]
    desc = b["description"]
    light = b["theme"]["light"]
    dark = b["theme"]["dark"]
    bg = b["theme"]["manifest_background"]
    mtheme = b["theme"]["manifest_theme"]

    r: list[tuple[str, str, str, int]] = []

    # ---- Web: dashboard shell (index.html) ----
    r += [
        ("dashboard/index.html", "    <title>Octop</title>",
         f"    <title>{dn}</title>", 1),
        ("dashboard/index.html",
         '<meta name="apple-mobile-web-app-title" content="Octop" />',
         f'<meta name="apple-mobile-web-app-title" content="{dn}" />', 1),
        ("dashboard/index.html", 'alt="Octop"', f'alt="{dn}"', 2),
        ("dashboard/index.html",
         '      name="theme-color"\n      content="#ffffff"\n'
         '      media="(prefers-color-scheme: light)"',
         f'      name="theme-color"\n      content="{light}"\n'
         '      media="(prefers-color-scheme: light)"', 1),
        ("dashboard/index.html",
         '      name="theme-color"\n      content="#1a1c28"\n'
         '      media="(prefers-color-scheme: dark)"',
         f'      name="theme-color"\n      content="{dark}"\n'
         '      media="(prefers-color-scheme: dark)"', 1),
        ("dashboard/index.html",
         'var themeColor = mode === "dark" ? "#1a1c28" : "#ffffff";',
         f'var themeColor = mode === "dark" ? "{dark}" : "{light}";', 1),
    ]

    # ---- Web: PWA manifest ----
    r += [
        ("dashboard/public/manifest.json", '"name": "Octop"',
         f'"name": "{dn}"', 1),
        ("dashboard/public/manifest.json", '"short_name": "Octop"',
         f'"short_name": "{short}"', 1),
        ("dashboard/public/manifest.json",
         '"description": "Smarter self-hosted AI assistant — multi-user, multi-agent"',
         f'"description": "{desc}"', 1),
        ("dashboard/public/manifest.json", '"background_color": "#0f1117"',
         f'"background_color": "{bg}"', 1),
        ("dashboard/public/manifest.json", '"theme_color": "#ffffff"',
         f'"theme_color": "{mtheme}"', 1),
    ]

    # ---- Web: theme runtime ----
    r += [
        ("dashboard/src/context/ThemeContext.tsx",
         'const themeColor = mode === "dark" ? "#1a1c28" : "#ffffff";',
         f'const themeColor = mode === "dark" ? "{dark}" : "{light}";', 1),
    ]

    # ---- Web: visible brand alt text / labels ----
    for path, old, cnt in [
        ("dashboard/src/layouts/Header.tsx", 'alt="octop"', 1),
        ("dashboard/src/layouts/Sidebar.tsx", 'alt="Octop"', 1),
        ("dashboard/src/components/BrandLoading/index.tsx", 'alt="Octop"', 1),
        ("dashboard/src/pages/Setup/index.tsx", 'alt="Octop"', 1),
        ("dashboard/src/pages/Login/index.tsx", 'alt="Octop"', 1),
        ("dashboard/src/pages/Agent/Memory/CandidatesReview.tsx",
         "Octop 的建议", 1),
        ("dashboard/src/pages/Chat/components/WelcomeScreen.tsx",
         'aria-label="Octop mascot"', 1),
    ]:
        new = old.replace("octop", dn).replace("Octop", dn)
        r.append((path, old, new, cnt))

    # ---- Desktop: electron-builder packaging metadata ----
    r += [
        ("desktop/src/electron-builder.config.ts",
         'const productName = "Octop";', f'const productName = "{dn}";', 1),
        ("desktop/src/electron-builder.config.ts",
         'appId: "com.tencent.octop"', f'appId: "{app_id}"', 1),
        ("desktop/src/electron-builder.config.ts",
         r'`Octop-desktop-${process.env.OCTOP_PLATFORM}-${productVersion}.\${ext}`',
         f'`{prefix}-desktop-${{process.env.OCTOP_PLATFORM}}-${{productVersion}}.\\${{ext}}`', 1),
        ("desktop/src/electron-builder.config.ts",
         r'`Octop-desktop-\${os}-\${arch}-\${version}.\${ext}`',
         f'`{prefix}-desktop-\\${{os}}-\\${{arch}}-\\${{version}}.\\${{ext}}`', 1),
        ("desktop/src/electron-builder.config.ts",
         'maintainer: "Octop"', f'maintainer: "{author}"', 1),
        ("desktop/src/electron-builder.config.ts",
         'executableName: "octop"', f'executableName: "{exe}"', 1),
        ("desktop/src/electron-builder.config.ts",
         'packageName: "octop"', f'packageName: "{pkg}"', 2),
    ]

    # ---- Desktop: package metadata ----
    r += [
        ("desktop/src/package.json",
         '"homepage": "https://octop.cloud"', f'"homepage": "{homepage}"', 1),
        ("desktop/src/package.json",
         '"author": "octop contributors"', f'"author": "{author}"', 1),
    ]

    # ---- Desktop: splash / error copy ----
    r += [
        ("desktop/src/renderer/src/splash.tsx", 'alt="Octop"', f'alt="{dn}"', 2),
        ("desktop/src/renderer/src/error.tsx",
         '"Octop 无法启动"', f'"{dn} 无法启动"', 1),
        ("desktop/src/renderer/src/error.tsx",
         "Octop Desktop v${version}", f"{dn} Desktop v${{version}}", 1),
    ]

    # ---- Desktop: release-asset name contracts (updater / extractor) ----
    r += [
        ("desktop/src/main/update/installer.ts",
         "Octop-${tag.replace", f"{prefix}-${{tag.replace", 1),
        # downloadFilename's empty-name fallback uses the branded prefix, so the
        # corresponding unit-test expectation must follow it too.
        ("desktop/src/main/update/installer.test.ts",
         '"Octop-v1.0.3.dmg"', f'"{prefix}-v1.0.3.dmg"', 1),
        ("desktop/src/main/supervisor/runtime-extractor.ts",
         "Octop-portable-${platformTag}-${version}.zip",
         f"{prefix}-portable-${{platformTag}}-${{version}}.zip".replace("}}.zip", "}.zip"), 1),
        # portableZipName()'s return value is branded, so its unit-test
        # expectation must follow the prefix too.
        ("desktop/src/main/supervisor/runtime-extractor.test.ts",
         '"Octop-portable-windows-amd64-1.0.3b4.zip"',
         f'"{prefix}-portable-windows-amd64-1.0.3b4.zip"', 1),
    ]

    # ---- Portable build: public artifact basenames ----
    r += [
        ("desktop/portable/_common.sh",
         'echo "Octop-portable-${1}-$(octop_version).zip"',
         f'echo "{prefix}-portable-${{1}}-$(octop_version).zip"', 1),
        ("desktop/portable/_common.sh",
         'darwin-*) echo "Octop-desktop-${plat}-${ver}.dmg" ;;',
         f'darwin-*) echo "{prefix}-desktop-${{plat}}-${{ver}}.dmg" ;;', 1),
        ("desktop/portable/_common.sh",
         'windows-*) echo "Octop-desktop-${plat}-${ver}.exe" ;;',
         f'windows-*) echo "{prefix}-desktop-${{plat}}-${{ver}}.exe" ;;'.replace("}}.exe", "}.exe"), 1),
        ("desktop/portable/_common.sh",
         'linux-*) echo "Octop-desktop-${plat}-${ver}.tar.gz" ;;',
         f'linux-*) echo "{prefix}-desktop-${{plat}}-${{ver}}.tar.gz" ;;', 1),
    ]

    return r


def do_images(b: dict, check_only: bool) -> list[str]:
    """Validate all source/target images exist first; then copy."""
    errors: list[str] = []
    pending: list[tuple[Path, Path]] = []
    assets = ROOT / b["assets"]
    for name, dests in image_map():
        src = assets / name
        if not src.is_file():
            errors.append(f"missing brand asset: {src.relative_to(ROOT)}")
            continue
        for dest_rel in dests:
            dest = ROOT / dest_rel
            if not dest.is_file():
                errors.append(f"missing target file (upstream changed?): {dest_rel}")
                continue
            if not check_only:
                pending.append((src, dest))
    if errors:
        return errors
    for src, dest in pending:
        shutil.copyfile(src, dest)
    return []


def do_text(b: dict, check_only: bool) -> list[str]:
    """Validate every substitution against the pristine text, aggregate edits
    per file, and only write to disk if all substitutions pass."""
    errors: list[str] = []
    originals: dict[Path, str] = {}
    edits: dict[Path, str] = {}

    for path, old, new, expected in build_replacements(b):
        p = ROOT / path
        if p not in originals:
            if not p.is_file():
                errors.append(f"missing file: {path}")
                continue
            originals[p] = p.read_text(encoding="utf-8")
            edits[p] = originals[p]
        pristine = originals[p]
        n_old = pristine.count(old)
        n_new = pristine.count(new)
        if not check_only:
            if n_old != expected:
                errors.append(f"{path}: expected {expected} occurrence(s) of "
                              f"{old!r}, found {n_old} (upstream changed?)")
                continue
            if old != new:
                edits[p] = edits[p].replace(old, new)
        else:
            if n_new < expected or (old != new and n_old != 0):
                errors.append(f"{path}: check failed (old={n_old}, new={n_new}, "
                              f"expected new>={expected})")
    if errors:
        return errors
    if not check_only:
        for p, new_text in edits.items():
            p.write_text(new_text, encoding="utf-8")
    return []


def env_lines(b: dict) -> str:
    return (
        f"BRAND_ID={b['id']}\n"
        f"BRAND_DISPLAY_NAME={b['display_name']}\n"
        f"BRAND_ARTIFACT_PREFIX={b['artifact_prefix']}\n"
        f"BRAND_PACKAGE_NAME={b['package_name']}\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=["list", "apply", "check"])
    ap.add_argument("brand_id", nargs="?")
    ap.add_argument("--env-file", help="Append BRAND_* vars to this file (apply only)")
    args = ap.parse_args()

    if args.command == "list":
        rows = [
            {"brand": b["id"], "prefix": b["artifact_prefix"],
             "display": b["display_name"]}
            for b in all_brands()
        ]
        print(json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
        return 0

    if not args.brand_id:
        print("brand_id is required for apply/check", file=sys.stderr)
        return 1
    brand = get_brand(args.brand_id)
    check_only = args.command == "check"

    errors = do_images(brand, check_only) + do_text(brand, check_only)
    if errors:
        print("branding FAILED:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    if args.command == "apply":
        if args.env_file:
            with open(args.env_file, "a", encoding="utf-8") as fh:
                fh.write(env_lines(brand))
        print(f"Applied brand '{brand['id']}' ({brand['display_name']} / "
              f"{brand['artifact_prefix']})")
    else:
        print(f"Brand '{brand['id']}' verified OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
