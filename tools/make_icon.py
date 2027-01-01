"""Generate JK Voice logo assets with Pillow.

Draws a JK monogram + soundwave mark at 4x supersample, then downscales
for crisp edges. Outputs:
  assets/jk-voice.ico          multi-size 16..256 (exe, installer, shortcut)
  assets/jk-voice.png          512 px master
  assets/jk-voice-*.png        individual sizes (tray, settings header)
  assets/wizard-large.bmp      Inno Setup wizard banner (164x314)
  assets/wizard-small.bmp      Inno Setup wizard small image (55x58)

Dev-only tool: pip install pillow. Pillow is not a runtime dependency.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

INK_TOP = (38, 32, 29)
INK_BOTTOM = (20, 17, 15)
ORANGE = (240, 90, 40)
CORAL = (255, 122, 69)
CREAM = (255, 247, 237)
MUTED = (214, 196, 182)

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def _font(px: int):
    for candidate in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(candidate, px)
        except OSError:
            continue
    return ImageFont.load_default()


def _lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw_mark(size: int) -> Image.Image:
    """JK monogram + soundwave on a rounded ink tile, transparent corners."""
    ss = 4
    s = size * ss
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    radius = int(s * 0.235)
    gradient = Image.new("RGB", (1, s))
    for y in range(s):
        gradient.putpixel((0, y), _lerp(INK_TOP, INK_BOTTOM, y / max(1, s - 1)))
    gradient = gradient.resize((s, s))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, s - 1, s - 1], radius, fill=255)
    img.paste(gradient, (0, 0), mask)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([ss, ss, s - ss - 1, s - ss - 1], radius,
                           outline=(255, 180, 140, 70), width=max(2, ss))

    font = _font(int(s * 0.36))
    bbox = draw.textbbox((0, 0), "JK", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = int(s * 0.35) - tw // 2 - bbox[0]
    ty = int(s * 0.47) - th // 2 - bbox[1]
    draw.text((tx, ty), "JK", font=font, fill=CREAM + (255,))

    bars = [0.14, 0.26, 0.38, 0.22]
    bar_w = max(3 * ss, int(s * 0.045))
    gap = int(s * 0.038)
    total_w = len(bars) * bar_w + (len(bars) - 1) * gap
    x = int(s * 0.74) - total_w // 2
    cy = int(s * 0.47)
    for i, frac in enumerate(bars):
        bar_h = int(s * frac)
        color = _lerp(ORANGE, CORAL, i / (len(bars) - 1))
        draw.rounded_rectangle([x, cy - bar_h // 2, x + bar_w, cy + bar_h // 2],
                               bar_w // 2, fill=color + (255,))
        x += bar_w + gap

    if size >= 64:
        dot_r = int(s * 0.016)
        for i in range(3):
            cx = int(s * (0.44 + i * 0.06))
            cy2 = int(s * 0.74)
            draw.ellipse([cx - dot_r, cy2 - dot_r, cx + dot_r, cy2 + dot_r],
                         fill=(ORANGE if i == 1 else MUTED) + (255,))
    return img.resize((size, size), Image.LANCZOS)


def draw_wizard(width: int, height: int, with_text: bool) -> Image.Image:
    """Inno Setup wizard banner: ink panel, mark, name, tagline."""
    ss = 3
    w, h = width * ss, height * ss
    img = Image.new("RGB", (w, h), INK_BOTTOM)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        draw.line([(0, y), (w, y)], fill=_lerp(INK_TOP, INK_BOTTOM, y / h))
    draw.rectangle([w - 6 * ss, 0, w, h], fill=ORANGE)

    mark_size = int(min(w, h) * (0.62 if with_text else 0.86))
    mark = draw_mark(max(16, mark_size // ss)).resize(
        (mark_size, mark_size), Image.LANCZOS)
    mx = (w - 6 * ss - mark_size) // 2
    my = int(h * 0.14) if with_text else (h - mark_size) // 2
    img.paste(mark, (mx, my), mark)
    draw = ImageDraw.Draw(img)

    if with_text:
        name_font = _font(int(w * 0.17))
        tag_font = _font(int(w * 0.072))
        for text, font, y_frac, color in (
            ("JK Voice", name_font, 0.50, CREAM),
            ("Bangla + English", tag_font, 0.62, MUTED),
            ("dictation, 100% local", tag_font, 0.675, MUTED),
        ):
            bbox = draw.textbbox((0, 0), text, font=font)
            tw = bbox[2] - bbox[0]
            draw.text(((w - 6 * ss - tw) // 2 - bbox[0], int(h * y_frac)),
                      text, font=font, fill=color)
        bars = [0.35, 0.6, 1.0, 0.55, 0.8, 0.4]
        bar_w, gap = 5 * ss, 6 * ss
        total = len(bars) * bar_w + (len(bars) - 1) * gap
        x = (w - 6 * ss - total) // 2
        cy = int(h * 0.86)
        for i, frac in enumerate(bars):
            bar_h = int(h * 0.07 * frac)
            color = _lerp(ORANGE, CORAL, i / (len(bars) - 1))
            draw.rounded_rectangle([x, cy - bar_h // 2, x + bar_w,
                                    cy + bar_h // 2], bar_w // 2, fill=color)
            x += bar_w + gap
    return img.resize((width, height), Image.LANCZOS)


def main():
    assets = Path(__file__).resolve().parent.parent / "assets"
    assets.mkdir(exist_ok=True)
    draw_mark(512).save(assets / "jk-voice.png")
    print("jk-voice.png", (assets / "jk-voice.png").stat().st_size)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = [draw_mark(s) for s in sizes]
    for size, image in zip(sizes, images):
        image.save(assets / f"jk-voice-{size}.png")
    images[-1].save(assets / "jk-voice.ico", format="ICO",
                    sizes=[(s, s) for s in sizes], append_images=images[:-1])
    print("jk-voice.ico", (assets / "jk-voice.ico").stat().st_size, "sizes", sizes)
    draw_wizard(164, 314, with_text=True).save(assets / "wizard-large.bmp")
    draw_wizard(55, 58, with_text=False).save(assets / "wizard-small.bmp")
    print("wizard bmps written")


if __name__ == "__main__":
    main()
