"""Generate BENQ logo concept SVGs + transparent PNGs into branding/concepts/.

Does not touch live site assets.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / "branding" / "concepts"

# Premium palette (black / white / purple)
BLACK = "#0B0B0F"
WHITE = "#FFFFFF"
PURPLE = "#6D28D9"
PURPLE_DEEP = "#4C1D95"
GRAY = "#A1A1AA"

WORDMARK_PATH = (
    # Custom geometric sans "BENQ" as a single path group (viewBox text area ~ 0 0 200 40)
    # Built from simple letter geometry for brand originality.
)


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.strip() + "\n", encoding="utf-8")
    print("svg", path.relative_to(ROOT))


def png_from_draw(path: Path, size: int, drawer) -> None:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    drawer(draw, size)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", optimize=True)
    print("png", path.relative_to(ROOT), img.size)


def horizontal_canvas(width: int, height: int, drawer) -> Image.Image:
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    drawer(draw, width, height)
    return img


def font_bold(size: int) -> ImageFont.ImageFont:
    for candidate in (
        "C:/Windows/Fonts/seguisb.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ):
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


# —— Shared wordmark SVG snippet (geometric custom letterforms) ——
def wordmark_svg(fill: str, x: float = 52, y: float = 8) -> str:
    """Return SVG paths for a custom BENQ wordmark starting at (x,y)."""
    # Letter height 24, tracking tight/premium
    return f'''
  <g fill="{fill}" transform="translate({x} {y})">
    <!-- B -->
    <path d="M0 0h10.2c3.6 0 6 2.1 6 5.1 0 2-.9 3.5-2.5 4.3 2.1.8 3.4 2.5 3.4 5 0 3.4-2.7 5.6-6.8 5.6H0V0zm4.2 3.5v4.6h5.4c1.6 0 2.6-.9 2.6-2.3S11.2 3.5 9.6 3.5H4.2zm0 7.7v5.3h6c1.8 0 3-1 3-2.6s-1.2-2.7-3-2.7h-6z"/>
    <!-- E -->
    <path d="M22.5 0h15.2v3.5H26.7v5.3h9.6v3.4h-9.6v7.8h11.4V24H22.5z"/>
    <!-- N -->
    <path d="M43.2 0h4.4l8.8 14.2V0h4.1v24h-4.4L47.3 9.6V24h-4.1z"/>
    <!-- Q (distinctive geometric Q with purple-ready terminal drawn separate in some marks) -->
    <path d="M64.2 12c0-6.7 4.9-12 11.4-12s11.4 5.3 11.4 12-4.9 12-11.4 12c-2.4 0-4.5-.6-6.3-1.7l-2.2 2.9h-4.2l3.1-4.1C65.4 18.7 64.2 15.5 64.2 12zm4.3 0c0 4.3 3.1 7.8 7.1 7.8s7.1-3.5 7.1-7.8-3.1-7.8-7.1-7.8-7.1 3.5-7.1 7.8z"/>
    <path d="M82.8 17.2l3.4 4.6 3.2-2.3-3.5-4.7z"/>
  </g>'''


def concept_01() -> None:
    """Quantum Q — open ring + square terminal (connectivity / Q)."""
    base = BRAND / "01-quantum-q"
    icon = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <circle cx="30" cy="30" r="18" stroke="{BLACK}" stroke-width="5"/>
  <circle cx="30" cy="30" r="9" stroke="{BLACK}" stroke-width="5"/>
  <rect x="40" y="40" width="12" height="12" rx="2.5" fill="{PURPLE}" transform="rotate(18 46 46)"/>
</svg>'''
    write(base / "icon.svg", icon)

    for name, bg, ink, accent in (
        ("icon-on-dark.svg", BLACK, WHITE, PURPLE),
        ("icon-on-light.svg", WHITE, BLACK, PURPLE),
        ("icon-mono.svg", "none", BLACK, BLACK),
    ):
        plate = f'<rect width="64" height="64" rx="14" fill="{bg}"/>' if bg != "none" else ""
        write(
            base / name,
            f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  {plate}
  <circle cx="30" cy="30" r="16" stroke="{ink}" stroke-width="4.5"/>
  <circle cx="30" cy="30" r="7.5" stroke="{ink}" stroke-width="4.5"/>
  <rect x="39" y="39" width="11" height="11" rx="2.2" fill="{accent}" transform="rotate(18 44.5 44.5)"/>
</svg>''',
        )

    write(
        base / "horizontal-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 64" fill="none">
  <circle cx="30" cy="32" r="16" stroke="{BLACK}" stroke-width="4.5"/>
  <circle cx="30" cy="32" r="7.5" stroke="{BLACK}" stroke-width="4.5"/>
  <rect x="39" y="41" width="11" height="11" rx="2.2" fill="{PURPLE}" transform="rotate(18 44.5 46.5)"/>
  {wordmark_svg(BLACK, 68, 20)}
</svg>''',
    )
    write(
        base / "horizontal-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 64" fill="none">
  <rect width="280" height="64" rx="12" fill="{BLACK}"/>
  <circle cx="30" cy="32" r="16" stroke="{WHITE}" stroke-width="4.5"/>
  <circle cx="30" cy="32" r="7.5" stroke="{WHITE}" stroke-width="4.5"/>
  <rect x="39" y="41" width="11" height="11" rx="2.2" fill="{PURPLE}" transform="rotate(18 44.5 46.5)"/>
  {wordmark_svg(WHITE, 68, 20)}
</svg>''',
    )
    write(
        base / "horizontal-mono.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 64" fill="none">
  <circle cx="30" cy="32" r="16" stroke="{BLACK}" stroke-width="4.5"/>
  <circle cx="30" cy="32" r="7.5" stroke="{BLACK}" stroke-width="4.5"/>
  <rect x="39" y="41" width="11" height="11" rx="2.2" fill="{BLACK}" transform="rotate(18 44.5 46.5)"/>
  {wordmark_svg(BLACK, 68, 20)}
</svg>''',
    )

    def draw_icon(draw: ImageDraw.ImageDraw, size: int, ink=(11, 11, 15), accent=(109, 40, 217)) -> None:
        s = size / 64
        draw.ellipse([14 * s, 14 * s, 46 * s, 46 * s], outline=ink + (255,), width=max(2, int(4.5 * s)))
        draw.ellipse([22.5 * s, 22.5 * s, 37.5 * s, 37.5 * s], outline=ink + (255,), width=max(2, int(4.5 * s)))
        # rotated square approx as axis-aligned for PNG clarity at small size
        box = [40 * s, 40 * s, 52 * s, 52 * s]
        draw.rounded_rectangle(box, radius=2 * s, fill=accent + (255,))

    png_from_draw(base / "icon-512.png", 512, lambda d, sz: draw_icon(d, sz))
    png_from_draw(base / "icon-32.png", 32, lambda d, sz: draw_icon(d, sz))
    png_from_draw(base / "icon-192.png", 192, lambda d, sz: draw_icon(d, sz))

    # Transparent horizontal PNG
    img = horizontal_canvas(1120, 256, lambda d, w, h: _draw_h_quantum(d, w, h, dark=False))
    (base / "horizontal-transparent.png").parent.mkdir(parents=True, exist_ok=True)
    img.save(base / "horizontal-transparent.png", format="PNG", optimize=True)
    print("png", (base / "horizontal-transparent.png").relative_to(ROOT), img.size)


def _draw_h_quantum(draw, w, h, *, dark: bool) -> None:
    ink = (255, 255, 255) if dark else (11, 11, 15)
    accent = (109, 40, 217)
    s = h / 64
    cx, cy = 30 * s, 32 * s
    draw.ellipse([cx - 16 * s, cy - 16 * s, cx + 16 * s, cy + 16 * s], outline=ink + (255,), width=max(2, int(4.5 * s)))
    draw.ellipse([cx - 7.5 * s, cy - 7.5 * s, cx + 7.5 * s, cy + 7.5 * s], outline=ink + (255,), width=max(2, int(4.5 * s)))
    draw.rounded_rectangle([40 * s, 42 * s, 52 * s, 54 * s], radius=2 * s, fill=accent + (255,))
    font = font_bold(int(28 * s))
    draw.text((68 * s, 18 * s), "BENQ", font=font, fill=ink + (255,))


def concept_02() -> None:
    """Facet — hexagonal crystal / premium cut suggesting glass + Q notch."""
    base = BRAND / "02-facet"
    # Hexagon points
    write(
        base / "icon.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <path d="M32 6L54 19V45L32 58L10 45V19L32 6Z" stroke="{BLACK}" stroke-width="4.5" stroke-linejoin="round"/>
  <path d="M32 18L44 25V39L32 46L20 39V25L32 18Z" fill="{PURPLE}"/>
  <path d="M38 40L46 50" stroke="{BLACK}" stroke-width="4" stroke-linecap="round"/>
</svg>''',
    )
    write(
        base / "icon-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <rect width="64" height="64" rx="14" fill="{BLACK}"/>
  <path d="M32 10L50 20.5V43.5L32 54L14 43.5V20.5L32 10Z" stroke="{WHITE}" stroke-width="3.5" stroke-linejoin="round"/>
  <path d="M32 20L42 26V38L32 44L22 38V26L32 20Z" fill="{PURPLE}"/>
  <path d="M38 40L45 49" stroke="{WHITE}" stroke-width="3.5" stroke-linecap="round"/>
</svg>''',
    )
    write(
        base / "icon-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <rect width="64" height="64" rx="14" fill="{WHITE}" stroke="#E4E4E7"/>
  <path d="M32 10L50 20.5V43.5L32 54L14 43.5V20.5L32 10Z" stroke="{BLACK}" stroke-width="3.5" stroke-linejoin="round"/>
  <path d="M32 20L42 26V38L32 44L22 38V26L32 20Z" fill="{PURPLE}"/>
  <path d="M38 40L45 49" stroke="{BLACK}" stroke-width="3.5" stroke-linecap="round"/>
</svg>''',
    )
    write(
        base / "icon-mono.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <path d="M32 6L54 19V45L32 58L10 45V19L32 6Z" stroke="{BLACK}" stroke-width="4.5" stroke-linejoin="round"/>
  <path d="M32 18L44 25V39L32 46L20 39V25L32 18Z" fill="{BLACK}"/>
  <path d="M38 40L46 50" stroke="{BLACK}" stroke-width="4" stroke-linecap="round"/>
</svg>''',
    )
    write(
        base / "horizontal-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 64" fill="none">
  <g transform="translate(2 0)">
    <path d="M32 8L50 18.5V41.5L32 52L14 41.5V18.5L32 8Z" stroke="{BLACK}" stroke-width="3.2" stroke-linejoin="round"/>
    <path d="M32 18L42 24V36L32 42L22 36V24L32 18Z" fill="{PURPLE}"/>
    <path d="M38 38L45 48" stroke="{BLACK}" stroke-width="3.2" stroke-linecap="round"/>
  </g>
  {wordmark_svg(BLACK, 70, 20)}
</svg>''',
    )
    write(
        base / "horizontal-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 64" fill="none">
  <rect width="280" height="64" rx="12" fill="{BLACK}"/>
  <g transform="translate(2 0)">
    <path d="M32 8L50 18.5V41.5L32 52L14 41.5V18.5L32 8Z" stroke="{WHITE}" stroke-width="3.2" stroke-linejoin="round"/>
    <path d="M32 18L42 24V36L32 42L22 36V24L32 18Z" fill="{PURPLE}"/>
    <path d="M38 38L45 48" stroke="{WHITE}" stroke-width="3.2" stroke-linecap="round"/>
  </g>
  {wordmark_svg(WHITE, 70, 20)}
</svg>''',
    )
    write(
        base / "horizontal-mono.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 64" fill="none">
  <g transform="translate(2 0)">
    <path d="M32 8L50 18.5V41.5L32 52L14 41.5V18.5L32 8Z" stroke="{BLACK}" stroke-width="3.2" stroke-linejoin="round"/>
    <path d="M32 18L42 24V36L32 42L22 36V24L32 18Z" fill="{BLACK}"/>
    <path d="M38 38L45 48" stroke="{BLACK}" stroke-width="3.2" stroke-linecap="round"/>
  </g>
  {wordmark_svg(BLACK, 70, 20)}
</svg>''',
    )

    def hex_pts(cx, cy, r):
        pts = []
        for i in range(6):
            a = math.radians(-90 + i * 60)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        return pts

    def draw_icon(draw, size):
        s = size / 64
        cx, cy = 32 * s, 32 * s
        draw.polygon(hex_pts(cx, cy, 22 * s), outline=(11, 11, 15, 255))
        # thicken by drawing multiple
        for i in range(3):
            draw.line(hex_pts(cx, cy, 22 * s) + [hex_pts(cx, cy, 22 * s)[0]], fill=(11, 11, 15, 255), width=max(2, int(3.5 * s)))
        inner = hex_pts(cx, cy, 12 * s)
        draw.polygon(inner, fill=(109, 40, 217, 255))
        draw.line([(38 * s, 40 * s), (46 * s, 50 * s)], fill=(11, 11, 15, 255), width=max(2, int(3.5 * s)))

    png_from_draw(base / "icon-512.png", 512, draw_icon)
    png_from_draw(base / "icon-32.png", 32, draw_icon)
    png_from_draw(base / "icon-192.png", 192, draw_icon)

    img = horizontal_canvas(
        1120,
        256,
        lambda d, w, h: (
            draw_icon.__wrapped__(d, h) if False else _draw_h_facet(d, h)
        ),
    )
    # fix: call helper
    img = Image.new("RGBA", (1120, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _draw_h_facet(d, 256)
    img.save(base / "horizontal-transparent.png", format="PNG", optimize=True)
    print("png", (base / "horizontal-transparent.png").relative_to(ROOT), img.size)


def _draw_h_facet(draw, h):
    s = h / 64
    cx, cy = 32 * s, 32 * s

    def hex_pts(r):
        pts = []
        for i in range(6):
            a = math.radians(-90 + i * 60)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        return pts

    pts = hex_pts(22 * s)
    draw.line(pts + [pts[0]], fill=(11, 11, 15, 255), width=max(2, int(3.2 * s)))
    draw.polygon(hex_pts(12 * s), fill=(109, 40, 217, 255))
    draw.line([(38 * s, 40 * s), (46 * s, 50 * s)], fill=(11, 11, 15, 255), width=max(2, int(3.2 * s)))
    font = font_bold(int(28 * s))
    draw.text((70 * s, 18 * s), "BENQ", font=font, fill=(11, 11, 15, 255))


def concept_03() -> None:
    """Pulse monogram — interlocking B + Q in a rounded square."""
    base = BRAND / "03-pulse-monogram"
    mark = f'''
  <rect x="4" y="4" width="56" height="56" rx="14" fill="{BLACK}"/>
  <path d="M18 18h12c4.2 0 7 2.4 7 6.1 0 2.3-1.1 4.1-3 5 2.5.9 4 2.9 4 5.7 0 4-3.1 6.6-7.9 6.6H18V18zm5 4.2v5.6h6.2c1.9 0 3-1.1 3-2.8s-1.1-2.8-3-2.8H23zm0 9.2v6.4h7c2.2 0 3.6-1.2 3.6-3.2S32.2 31.4 30 31.4h-7z" fill="{WHITE}"/>
  <path d="M42 40c0-5.2 3.6-9 8.2-9 2.1 0 3.9.7 5.2 2l2.4-2.4 2.5 2.5-2.3 2.3c.9 1.4 1.4 3.1 1.4 5.1 0 5.3-3.7 9.2-8.7 9.2H42V40zm5.1 0v5.8h3.4c2.4 0 4-1.6 4-4.1s-1.6-4.1-4-4.1h-3.4z" fill="{PURPLE}"/>
'''
    write(base / "icon.svg", f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">{mark}</svg>')
    write(
        base / "icon-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <rect width="64" height="64" rx="14" fill="{BLACK}"/>
  <path d="M16 16h13c4.5 0 7.5 2.6 7.5 6.6 0 2.5-1.2 4.4-3.2 5.4 2.7 1 4.3 3.1 4.3 6.1 0 4.3-3.3 7.1-8.4 7.1H16V16zm5.4 4.5v6h6.6c2 0 3.2-1.2 3.2-3s-1.2-3-3.2-3h-6.6zm0 9.8v6.8h7.4c2.3 0 3.8-1.3 3.8-3.4s-1.5-3.4-3.8-3.4h-7.4z" fill="{WHITE}"/>
  <circle cx="44" cy="42" r="10" stroke="{PURPLE}" stroke-width="4" fill="none"/>
  <path d="M50 48l6 6" stroke="{PURPLE}" stroke-width="4" stroke-linecap="round"/>
</svg>''',
    )
    write(
        base / "icon-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <rect width="64" height="64" rx="14" fill="{WHITE}" stroke="#E4E4E7"/>
  <path d="M16 16h13c4.5 0 7.5 2.6 7.5 6.6 0 2.5-1.2 4.4-3.2 5.4 2.7 1 4.3 3.1 4.3 6.1 0 4.3-3.3 7.1-8.4 7.1H16V16zm5.4 4.5v6h6.6c2 0 3.2-1.2 3.2-3s-1.2-3-3.2-3h-6.6zm0 9.8v6.8h7.4c2.3 0 3.8-1.3 3.8-3.4s-1.5-3.4-3.8-3.4h-7.4z" fill="{BLACK}"/>
  <circle cx="44" cy="42" r="10" stroke="{PURPLE}" stroke-width="4" fill="none"/>
  <path d="M50 48l6 6" stroke="{PURPLE}" stroke-width="4" stroke-linecap="round"/>
</svg>''',
    )
    write(
        base / "icon-mono.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <rect x="4" y="4" width="56" height="56" rx="14" stroke="{BLACK}" stroke-width="3"/>
  <path d="M16 16h13c4.5 0 7.5 2.6 7.5 6.6 0 2.5-1.2 4.4-3.2 5.4 2.7 1 4.3 3.1 4.3 6.1 0 4.3-3.3 7.1-8.4 7.1H16V16zm5.4 4.5v6h6.6c2 0 3.2-1.2 3.2-3s-1.2-3-3.2-3h-6.6zm0 9.8v6.8h7.4c2.3 0 3.8-1.3 3.8-3.4s-1.5-3.4-3.8-3.4h-7.4z" fill="{BLACK}"/>
  <circle cx="44" cy="42" r="10" stroke="{BLACK}" stroke-width="4" fill="none"/>
  <path d="M50 48l6 6" stroke="{BLACK}" stroke-width="4" stroke-linecap="round"/>
</svg>''',
    )
    for fname, ink in (("horizontal-on-light.svg", BLACK), ("horizontal-mono.svg", BLACK)):
        write(
            base / fname,
            f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 64" fill="none">
  <rect x="2" y="4" width="56" height="56" rx="14" fill="{BLACK}"/>
  <path d="M14 16h12c4.2 0 7 2.4 7 6.1 0 2.3-1.1 4.1-3 5 2.5.9 4 2.9 4 5.7 0 4-3.1 6.6-7.9 6.6H14V16zm5 4.2v5.6h6.2c1.9 0 3-1.1 3-2.8s-1.1-2.8-3-2.8H19zm0 9.2v6.4h7c2.2 0 3.6-1.2 3.6-3.2S28.2 29.4 26 29.4h-7z" fill="{WHITE}"/>
  <circle cx="42" cy="40" r="9" stroke="{PURPLE}" stroke-width="3.5" fill="none"/>
  <path d="M47.5 45.5l5 5" stroke="{PURPLE}" stroke-width="3.5" stroke-linecap="round"/>
  {wordmark_svg(ink, 72, 20)}
</svg>''',
        )
    write(
        base / "horizontal-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 64" fill="none">
  <rect width="280" height="64" rx="12" fill="{BLACK}"/>
  <rect x="2" y="4" width="56" height="56" rx="14" fill="#16161D" stroke="{PURPLE}" stroke-width="1.5"/>
  <path d="M14 16h12c4.2 0 7 2.4 7 6.1 0 2.3-1.1 4.1-3 5 2.5.9 4 2.9 4 5.7 0 4-3.1 6.6-7.9 6.6H14V16zm5 4.2v5.6h6.2c1.9 0 3-1.1 3-2.8s-1.1-2.8-3-2.8H19zm0 9.2v6.4h7c2.2 0 3.6-1.2 3.6-3.2S28.2 29.4 26 29.4h-7z" fill="{WHITE}"/>
  <circle cx="42" cy="40" r="9" stroke="{PURPLE}" stroke-width="3.5" fill="none"/>
  <path d="M47.5 45.5l5 5" stroke="{PURPLE}" stroke-width="3.5" stroke-linecap="round"/>
  {wordmark_svg(WHITE, 72, 20)}
</svg>''',
    )

    def draw_icon(draw, size):
        s = size / 64
        draw.rounded_rectangle([4 * s, 4 * s, 60 * s, 60 * s], radius=14 * s, fill=(11, 11, 15, 255))
        font = font_bold(int(22 * s))
        draw.text((14 * s, 16 * s), "B", font=font, fill=(255, 255, 255, 255))
        # Q ring
        draw.ellipse([34 * s, 32 * s, 54 * s, 52 * s], outline=(109, 40, 217, 255), width=max(2, int(3.5 * s)))
        draw.line([(48 * s, 48 * s), (56 * s, 56 * s)], fill=(109, 40, 217, 255), width=max(2, int(3.5 * s)))

    png_from_draw(base / "icon-512.png", 512, draw_icon)
    png_from_draw(base / "icon-32.png", 32, draw_icon)
    png_from_draw(base / "icon-192.png", 192, draw_icon)
    img = Image.new("RGBA", (1120, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = 256 / 64
    draw_icon(d, 256)
    d.text((72 * s, 18 * s), "BENQ", font=font_bold(int(28 * s)), fill=(11, 11, 15, 255))
    img.save(base / "horizontal-transparent.png", format="PNG", optimize=True)
    print("png", (base / "horizontal-transparent.png").relative_to(ROOT), img.size)


def concept_04() -> None:
    """Signal Ring — three-quarter arc / connectivity node (abstract Q)."""
    base = BRAND / "04-signal-ring"
    write(
        base / "icon.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <path d="M48.5 45.5A20 20 0 1 1 46 14.5" stroke="{BLACK}" stroke-width="5" stroke-linecap="round"/>
  <path d="M44 40.5A12 12 0 1 1 42.5 20" stroke="{BLACK}" stroke-width="5" stroke-linecap="round"/>
  <circle cx="48" cy="48" r="5.5" fill="{PURPLE}"/>
</svg>''',
    )
    write(
        base / "icon-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <rect width="64" height="64" rx="14" fill="{BLACK}"/>
  <path d="M48.5 45.5A20 20 0 1 1 46 14.5" stroke="{WHITE}" stroke-width="4.5" stroke-linecap="round"/>
  <path d="M44 40.5A12 12 0 1 1 42.5 20" stroke="{WHITE}" stroke-width="4.5" stroke-linecap="round"/>
  <circle cx="48" cy="48" r="5.5" fill="{PURPLE}"/>
</svg>''',
    )
    write(
        base / "icon-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <rect width="64" height="64" rx="14" fill="{WHITE}" stroke="#E4E4E7"/>
  <path d="M48.5 45.5A20 20 0 1 1 46 14.5" stroke="{BLACK}" stroke-width="4.5" stroke-linecap="round"/>
  <path d="M44 40.5A12 12 0 1 1 42.5 20" stroke="{BLACK}" stroke-width="4.5" stroke-linecap="round"/>
  <circle cx="48" cy="48" r="5.5" fill="{PURPLE}"/>
</svg>''',
    )
    write(
        base / "icon-mono.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <path d="M48.5 45.5A20 20 0 1 1 46 14.5" stroke="{BLACK}" stroke-width="5" stroke-linecap="round"/>
  <path d="M44 40.5A12 12 0 1 1 42.5 20" stroke="{BLACK}" stroke-width="5" stroke-linecap="round"/>
  <circle cx="48" cy="48" r="5.5" fill="{BLACK}"/>
</svg>''',
    )
    write(
        base / "horizontal-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 64" fill="none">
  <path d="M46 44A18 18 0 1 1 44 16" stroke="{BLACK}" stroke-width="4.2" stroke-linecap="round"/>
  <path d="M42 39A11 11 0 1 1 40.5 20.5" stroke="{BLACK}" stroke-width="4.2" stroke-linecap="round"/>
  <circle cx="46" cy="46" r="5" fill="{PURPLE}"/>
  {wordmark_svg(BLACK, 70, 20)}
</svg>''',
    )
    write(
        base / "horizontal-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 64" fill="none">
  <rect width="280" height="64" rx="12" fill="{BLACK}"/>
  <path d="M46 44A18 18 0 1 1 44 16" stroke="{WHITE}" stroke-width="4.2" stroke-linecap="round"/>
  <path d="M42 39A11 11 0 1 1 40.5 20.5" stroke="{WHITE}" stroke-width="4.2" stroke-linecap="round"/>
  <circle cx="46" cy="46" r="5" fill="{PURPLE}"/>
  {wordmark_svg(WHITE, 70, 20)}
</svg>''',
    )
    write(
        base / "horizontal-mono.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 280 64" fill="none">
  <path d="M46 44A18 18 0 1 1 44 16" stroke="{BLACK}" stroke-width="4.2" stroke-linecap="round"/>
  <path d="M42 39A11 11 0 1 1 40.5 20.5" stroke="{BLACK}" stroke-width="4.2" stroke-linecap="round"/>
  <circle cx="46" cy="46" r="5" fill="{BLACK}"/>
  {wordmark_svg(BLACK, 70, 20)}
</svg>''',
    )

    def draw_icon(draw, size):
        s = size / 64
        # approximate arcs with ellipses + cover
        width = max(2, int(4.5 * s))
        draw.arc([12 * s, 10 * s, 52 * s, 50 * s], start=40, end=320, fill=(11, 11, 15, 255), width=width)
        draw.arc([20 * s, 18 * s, 44 * s, 42 * s], start=40, end=320, fill=(11, 11, 15, 255), width=width)
        r = 5.5 * s
        draw.ellipse([48 * s - r, 48 * s - r, 48 * s + r, 48 * s + r], fill=(109, 40, 217, 255))

    png_from_draw(base / "icon-512.png", 512, draw_icon)
    png_from_draw(base / "icon-32.png", 32, draw_icon)
    png_from_draw(base / "icon-192.png", 192, draw_icon)
    img = Image.new("RGBA", (1120, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    draw_icon(d, 256)
    s = 256 / 64
    d.text((70 * s, 18 * s), "BENQ", font=font_bold(int(28 * s)), fill=(11, 11, 15, 255))
    img.save(base / "horizontal-transparent.png", format="PNG", optimize=True)
    print("png", (base / "horizontal-transparent.png").relative_to(ROOT), img.size)


def concept_05() -> None:
    """Apex Wordmark — typography-led lockup; favicon is a refined geometric Q."""
    base = BRAND / "05-apex-wordmark"
    write(
        base / "icon.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <circle cx="30" cy="30" r="18" stroke="{BLACK}" stroke-width="6"/>
  <path d="M41 41l12 12" stroke="{PURPLE}" stroke-width="6" stroke-linecap="round"/>
  <circle cx="30" cy="30" r="6" fill="{BLACK}"/>
</svg>''',
    )
    write(
        base / "icon-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <rect width="64" height="64" rx="14" fill="{BLACK}"/>
  <circle cx="30" cy="30" r="16" stroke="{WHITE}" stroke-width="5"/>
  <path d="M40 40l13 13" stroke="{PURPLE}" stroke-width="5" stroke-linecap="round"/>
  <circle cx="30" cy="30" r="5" fill="{WHITE}"/>
</svg>''',
    )
    write(
        base / "icon-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <rect width="64" height="64" rx="14" fill="{WHITE}" stroke="#E4E4E7"/>
  <circle cx="30" cy="30" r="16" stroke="{BLACK}" stroke-width="5"/>
  <path d="M40 40l13 13" stroke="{PURPLE}" stroke-width="5" stroke-linecap="round"/>
  <circle cx="30" cy="30" r="5" fill="{BLACK}"/>
</svg>''',
    )
    write(
        base / "icon-mono.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <circle cx="30" cy="30" r="18" stroke="{BLACK}" stroke-width="6"/>
  <path d="M41 41l12 12" stroke="{BLACK}" stroke-width="6" stroke-linecap="round"/>
  <circle cx="30" cy="30" r="6" fill="{BLACK}"/>
</svg>''',
    )
    # Wordmark-forward horizontal: large custom BENQ with purple Q tail
    write(
        base / "horizontal-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 72" fill="none">
  {wordmark_svg(BLACK, 8, 22)}
  <rect x="8" y="54" width="28" height="4" rx="2" fill="{PURPLE}"/>
</svg>''',
    )
    write(
        base / "horizontal-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 72" fill="none">
  <rect width="320" height="72" rx="12" fill="{BLACK}"/>
  {wordmark_svg(WHITE, 8, 22)}
  <rect x="8" y="54" width="28" height="4" rx="2" fill="{PURPLE}"/>
</svg>''',
    )
    write(
        base / "horizontal-mono.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 72" fill="none">
  {wordmark_svg(BLACK, 8, 22)}
  <rect x="8" y="54" width="28" height="4" rx="2" fill="{BLACK}"/>
</svg>''',
    )
    # Also provide mark+wordmark variant
    write(
        base / "horizontal-lockup-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 64" fill="none">
  <circle cx="28" cy="32" r="16" stroke="{BLACK}" stroke-width="4.5"/>
  <path d="M38 42l12 12" stroke="{PURPLE}" stroke-width="4.5" stroke-linecap="round"/>
  <circle cx="28" cy="32" r="5" fill="{BLACK}"/>
  {wordmark_svg(BLACK, 62, 20)}
</svg>''',
    )

    def draw_icon(draw, size):
        s = size / 64
        w = max(2, int(5 * s))
        draw.ellipse([12 * s, 12 * s, 48 * s, 48 * s], outline=(11, 11, 15, 255), width=w)
        draw.line([(41 * s, 41 * s), (54 * s, 54 * s)], fill=(109, 40, 217, 255), width=w)
        r = 6 * s
        draw.ellipse([30 * s - r, 30 * s - r, 30 * s + r, 30 * s + r], fill=(11, 11, 15, 255))

    png_from_draw(base / "icon-512.png", 512, draw_icon)
    png_from_draw(base / "icon-32.png", 32, draw_icon)
    png_from_draw(base / "icon-192.png", 192, draw_icon)
    img = Image.new("RGBA", (1280, 288), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = font_bold(96)
    d.text((32, 70), "BENQ", font=font, fill=(11, 11, 15, 255))
    d.rounded_rectangle([32, 200, 140, 214], radius=4, fill=(109, 40, 217, 255))
    img.save(base / "horizontal-transparent.png", format="PNG", optimize=True)
    print("png", (base / "horizontal-transparent.png").relative_to(ROOT), img.size)


def verify() -> None:
    required_png = []
    required_svg = []
    for folder in sorted(BRAND.iterdir()):
        if not folder.is_dir():
            continue
        pngs = list(folder.glob("*.png"))
        svgs = list(folder.glob("*.svg"))
        assert pngs, folder
        assert svgs, folder
        # alpha check on a transparent PNG
        for p in pngs:
            if "transparent" in p.name or p.name.startswith("icon-"):
                im = Image.open(p)
                assert im.mode == "RGBA", p
                # ensure some transparent pixels exist for transparent horizontal / icons without plate
                if "transparent" in p.name:
                    alpha = im.getchannel("A")
                    assert min(alpha.getdata()) == 0, p
        required_png.extend(pngs)
        required_svg.extend(svgs)
    print(f"verified {len(required_svg)} SVGs, {len(required_png)} PNGs")


def main() -> None:
    concept_01()
    concept_02()
    concept_03()
    concept_04()
    concept_05()
    verify()


if __name__ == "__main__":
    main()
