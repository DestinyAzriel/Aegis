"""
Generate single-colour "Cut A, floating bar" brand assets for Aegis Recover.

Outputs (all in aegis_forensic_desktop/assets/brand/):
  aegis_mark.svg            – light-bg mark (#16293F)
  aegis_mark_dark.svg       – dark-bg mark (#EEF3FA)
  aegis_mark_mono.svg       – monochrome ink mark (#16293F)
  aegis_mark_small.svg      – small-size variant <= 24 px (#16293F)
  aegis_lockup_light.svg    – horizontal lockup, light (outlined IBM Plex Sans)
  aegis_lockup_dark.svg     – horizontal lockup, dark (outlined IBM Plex Sans)
  app_icon.ico              – 16/24/32/48/64/128/256 px Windows icon
  app_icon_256.png          – 256 px reference PNG

Also copied to:
  aegis_forensic_desktop/windows/runner/resources/app_icon.ico

And review assets exported to:
  docs/screenshots/logo/app_icon_{16,24,32,48,64,128,256}px.png
  docs/screenshots/logo/logo_review_sheet.png

Geometry (viewBox "4 7 56 54", two filled shapes, no strokes, no clip paths):
  Body:           M6.875 58L23.53 12.59L39.38 9.62L57.125 58H46.474L32 18.53L17.526 58Z
  Bar (> 24 px):  M25 41H39V47H25Z
  Bar (<= 24 px): M27 40H37V47H27Z
"""

import shutil
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from PIL import Image, ImageDraw

ROOT = Path(".")
BRAND_DIR = ROOT / "aegis_forensic_desktop/assets/brand"
FONTS_DIR = ROOT / "aegis_forensic_desktop/assets/fonts"
RUNNER_RES = ROOT / "aegis_forensic_desktop/windows/runner/resources"
REVIEW_DIR = ROOT / "docs/screenshots/logo"

BRAND_DIR.mkdir(parents=True, exist_ok=True)
RUNNER_RES.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

NAVY_LIGHT = "#16293F"
NAVY_DARK = "#EEF3FA"
MUTED_LIGHT = "#525D70"
MUTED_DARK = "#9AA6B5"

BODY_PATH = "M6.875 58L23.53 12.59L39.38 9.62L57.125 58H46.474L32 18.53L17.526 58Z"
BAR_DEFAULT = "M25 41H39V47H25Z"
BAR_SMALL = "M27 40H37V47H27Z"


def _mark_svg(bar_path: str, color: str, w: int = 56, h: int = 54) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="4 7 56 54" '
        f'width="{w}" height="{h}">\n'
        f'  <path d="{BODY_PATH}" fill="{color}"/>\n'
        f'  <path d="{bar_path}" fill="{color}"/>\n'
        f'</svg>\n'
    )


def _load_font(name: str) -> TTFont:
    return TTFont(str(FONTS_DIR / name))


def _text_to_path(font: TTFont, text: str, size_pt: float, x_origin: float, baseline_y: float, tracking_em: float = 0.0) -> str:
    glyph_set = font.getGlyphSet()
    cmap = font.getBestCmap()
    upem = font["head"].unitsPerEm
    scale = size_pt / upem
    extra_adv = tracking_em * size_pt

    pen_paths = []
    cursor_x = x_origin
    for ch in text:
        gid = cmap.get(ord(ch))
        if gid is None:
            continue
        pen = SVGPathPen(glyph_set)
        t_pen = TransformPen(pen, (scale, 0, 0, -scale, cursor_x, baseline_y))
        glyph_set[gid].draw(t_pen)
        d = pen.getCommands()
        if d:
            pen_paths.append(d)
        cursor_x += glyph_set[gid].width * scale + extra_adv

    return " ".join(pen_paths)


def build_lockup_svg(is_dark: bool = False) -> str:
    """Horizontal lockup: mark + 'Aegis' (IBM Plex Sans 600) + 'DATA RECOVERY' (IBM Plex Sans 500)."""
    ink = NAVY_DARK if is_dark else NAVY_LIGHT
    sub_ink = MUTED_DARK if is_dark else MUTED_LIGHT

    vb_w, vb_h = 260, 54
    sem = _load_font("IBMPlexSans-SemiBold.ttf")
    med = _load_font("IBMPlexSans-Medium.ttf")

    # Wordmark size ~ 0.55 * mark height (54 * 0.55 = 29.7)
    aegis_size = 29.7
    sub_size = 10.5
    text_x = 72.0

    aegis_path = _text_to_path(sem, "Aegis", aegis_size, text_x, 34.0, tracking_em=-0.01)
    sub_path = _text_to_path(med, "DATA RECOVERY", sub_size, text_x + 1.0, 49.0, tracking_em=0.3)

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb_w} {vb_h}" '
        f'width="{vb_w}" height="{vb_h}">\n'
        f'  <g transform="translate(-4,-7)">\n'
        f'    <path d="{BODY_PATH}" fill="{ink}"/>\n'
        f'    <path d="{BAR_DEFAULT}" fill="{ink}"/>\n'
        f'  </g>\n'
        f'  <path d="{aegis_path}" fill="{ink}"/>\n'
        f'  <path d="{sub_path}" fill="{sub_ink}"/>\n'
        f'</svg>\n'
    )


def _hex(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def _rasterise_cut_a(frame_px: int, small: bool, fg_hex: str = NAVY_DARK, bg_rgba=None) -> Image.Image:
    """Render Cut A at frame_px using 4x supersampling for crisp edges."""
    ss = 4
    w = frame_px * ss
    img = Image.new("RGBA", (w, w), bg_rgba if bg_rgba is not None else (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Mark height = 56% of icon height, optically centred in viewBox (4..60 x, 7..61 y)
    # Artwork bounds: x in [6.875, 57.125] (width 50.25), y in [9.62, 58.0] (height 48.38)
    art_h = 58.0 - 9.62
    art_w = 57.125 - 6.875
    scale = (w * 0.56) / art_h
    offset_x = (w - art_w * scale) / 2.0
    offset_y = (w - art_h * scale) / 2.0

    def px(x: float) -> float:
        return offset_x + (x - 6.875) * scale

    def py(y: float) -> float:
        return offset_y + (y - 9.62) * scale

    ink = _hex(fg_hex) + (255,)
    body_pts = [
        (px(6.875), py(58)),
        (px(23.53), py(12.59)),
        (px(39.38), py(9.62)),
        (px(57.125), py(58)),
        (px(46.474), py(58)),
        (px(32), py(18.53)),
        (px(17.526), py(58)),
    ]
    draw.polygon(body_pts, fill=ink)

    if small:
        bar_box = [px(27), py(40), px(37), py(47)]
    else:
        bar_box = [px(25), py(41), px(39), py(47)]
    draw.rectangle(bar_box, fill=ink)

    return img.resize((frame_px, frame_px), Image.Resampling.LANCZOS)


def _rounded_square(size_px: int, bg: tuple[int, int, int, int], radius_frac: float = 0.22) -> Image.Image:
    ss = 4
    w = size_px * ss
    img = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    mask = Image.new("L", (w, w), 0)
    md = ImageDraw.Draw(mask)
    r = int(w * radius_frac)
    md.rounded_rectangle([0, 0, w - 1, w - 1], radius=r, fill=255)
    base = Image.new("RGBA", (w, w), bg)
    img.paste(base, mask=mask)
    return img.resize((size_px, size_px), Image.Resampling.LANCZOS)


def generate_ico_and_review() -> None:
    sizes = [256, 128, 64, 48, 32, 24, 16]
    frames: list[Image.Image] = []
    bg = _hex(NAVY_LIGHT) + (255,)

    for px in sizes:
        small = px <= 24
        icon = _rounded_square(px, bg, radius_frac=0.22)
        mark = _rasterise_cut_a(px, small=small, fg_hex=NAVY_DARK)
        icon.alpha_composite(mark, (0, 0))
        frames.append(icon)
        icon.save(REVIEW_DIR / f"app_icon_{px}px.png")

    png_path = BRAND_DIR / "app_icon_256.png"
    frames[0].save(png_path)
    print(f"Saved {png_path}")

    ico_path = BRAND_DIR / "app_icon.ico"
    frames[0].save(
        ico_path,
        format="ICO",
        sizes=[(f.width, f.height) for f in frames],
        append_images=frames[1:],
    )
    print(f"Saved {ico_path}")

    runner_ico = RUNNER_RES / "app_icon.ico"
    shutil.copy2(ico_path, runner_ico)
    print(f"Copied to {runner_ico}")

    # Export composite review sheet
    sheet = Image.new("RGBA", (920, 340), (243, 245, 248, 255))
    x_cursor = 24
    for px, frame in zip(sizes, frames):
        y_pos = 180 - px // 2
        sheet.alpha_composite(frame, (x_cursor, y_pos))
        x_cursor += px + 24
    sheet.save(REVIEW_DIR / "logo_review_sheet.png")
    print(f"Saved {REVIEW_DIR / 'logo_review_sheet.png'}")


def main() -> None:
    (BRAND_DIR / "aegis_mark.svg").write_text(_mark_svg(BAR_DEFAULT, NAVY_LIGHT), encoding="utf-8")
    (BRAND_DIR / "aegis_mark_dark.svg").write_text(_mark_svg(BAR_DEFAULT, NAVY_DARK), encoding="utf-8")
    (BRAND_DIR / "aegis_mark_mono.svg").write_text(_mark_svg(BAR_DEFAULT, NAVY_LIGHT), encoding="utf-8")
    (BRAND_DIR / "aegis_mark_small.svg").write_text(_mark_svg(BAR_SMALL, NAVY_LIGHT, w=24, h=23), encoding="utf-8")
    print("Generated Cut A mark SVGs")

    (BRAND_DIR / "aegis_lockup_light.svg").write_text(build_lockup_svg(is_dark=False), encoding="utf-8")
    (BRAND_DIR / "aegis_lockup_dark.svg").write_text(build_lockup_svg(is_dark=True), encoding="utf-8")
    print("Generated Cut A lockup SVGs")

    generate_ico_and_review()
    print("Done.")


if __name__ == "__main__":
    main()
