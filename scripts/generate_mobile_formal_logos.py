"""Formal BENQ mobile-B logo concepts (phone + B swoosh). Site assets untouched."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "branding" / "concepts" / "06-mobile-formal"

BLACK = "#0B0B0F"
WHITE = "#FFFFFF"
INK = "#111827"
MUTED = "#6B7280"
PURPLE = "#5B21B6"  # restrained formal accent only


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")
    print("svg", path.relative_to(ROOT))


def font_bold(size: int) -> ImageFont.ImageFont:
    for p in (
        "C:/Windows/Fonts/seguisb.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ):
        if Path(p).is_file():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def wordmark(fill: str, x: float = 78, y: float = 22) -> str:
    # Formal upright geometric BENQ
    return f'''<g fill="{fill}" transform="translate({x} {y})">
  <path d="M0 0h11.2c3.9 0 6.5 2.2 6.5 5.4 0 2.1-1 3.7-2.8 4.5 2.3.8 3.7 2.6 3.7 5.2 0 3.6-2.9 5.9-7.2 5.9H0V0zm4.4 3.6v4.8h5.8c1.7 0 2.8-.9 2.8-2.4s-1.1-2.4-2.8-2.4H4.4zm0 8v5.6h6.4c1.9 0 3.2-1 3.2-2.8s-1.3-2.8-3.2-2.8H4.4z"/>
  <path d="M24.2 0H40v3.6H28.6v5.4h10v3.5h-10v7.9H40.6V24H24.2z"/>
  <path d="M46.2 0h4.6l9.2 14.6V0h4.3v24h-4.6L50.5 9.2V24h-4.3z"/>
  <path d="M68.2 12c0-6.8 5.1-12.1 11.8-12.1S91.8 5.2 91.8 12s-5.1 12.1-11.8 12.1c-2.3 0-4.4-.6-6.2-1.6L71.4 26H67l3.3-4.2C69.1 19.3 68.2 15.8 68.2 12zm4.5 0c0 4.4 3.2 7.9 7.3 7.9s7.3-3.5 7.3-7.9-3.2-7.9-7.3-7.9-7.3 3.5-7.3 7.9z"/>
  <path d="M87.2 17.6l3.5 4.7 3.1-2.3-3.5-4.7z"/>
</g>'''


# Shared mark geometry (viewBox 0 0 64 64): formal phone + B swoosh
MARK_PATHS = f'''
  <!-- phone body (upper bowl of B) -->
  <rect x="26" y="8" width="22" height="34" rx="4.2" transform="rotate(8 37 25)" fill="none" stroke="currentColor" stroke-width="3.2"/>
  <rect x="32.5" y="12.2" width="7.5" height="1.6" rx="0.8" transform="rotate(8 36.25 13)" fill="currentColor" opacity="0.55"/>
  <!-- B spine + lower swoosh -->
  <path d="M18 10.5c0 0-1.5 8.5-1.2 16.5 0.4 9.2 5.2 16.8 14.8 20.2 7.2 2.5 14.6 1.2 19.2-1.8" fill="none" stroke="currentColor" stroke-width="5.2" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M17.5 12c2.2 7.5 2 15.5-0.2 22.8" fill="none" stroke="currentColor" stroke-width="5.2" stroke-linecap="round"/>
'''


def mark_svg(color: str = INK, plate: str | None = None, accent_ear: bool = False) -> str:
    ear = (
        f'<rect x="32.5" y="12.2" width="7.5" height="1.6" rx="0.8" transform="rotate(8 36.25 13)" fill="{PURPLE}"/>'
        if accent_ear
        else '<rect x="32.5" y="12.2" width="7.5" height="1.6" rx="0.8" transform="rotate(8 36.25 13)" fill="currentColor" opacity="0.55"/>'
    )
    plate_el = f'<rect width="64" height="64" rx="14" fill="{plate}"/>' if plate else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  {plate_el}
  <g color="{color}">
    <rect x="26" y="8" width="22" height="34" rx="4.2" transform="rotate(8 37 25)" fill="none" stroke="currentColor" stroke-width="3.2"/>
    {ear}
    <path d="M18 10.5c0 0-1.5 8.5-1.2 16.5 0.4 9.2 5.2 16.8 14.8 20.2 7.2 2.5 14.6 1.2 19.2-1.8" fill="none" stroke="currentColor" stroke-width="5.2" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M17.5 12c2.2 7.5 2 15.5-0.2 22.8" fill="none" stroke="currentColor" stroke-width="5.2" stroke-linecap="round"/>
  </g>
</svg>'''


def slim_mark_svg(color: str = INK, plate: str | None = None) -> str:
    plate_el = f'<rect width="64" height="64" rx="14" fill="{plate}"/>' if plate else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  {plate_el}
  <g color="{color}">
    <rect x="28" y="9" width="18" height="32" rx="3.6" transform="rotate(6 37 25)" fill="none" stroke="currentColor" stroke-width="2.6"/>
    <rect x="33.2" y="12.5" width="6.2" height="1.3" rx="0.65" transform="rotate(6 36.3 13.1)" fill="currentColor" opacity="0.5"/>
    <path d="M20 11c-1 9-0.2 17.5 3.2 24.5 4.2 8.5 13.5 13.2 23.5 12" fill="none" stroke="currentColor" stroke-width="3.8" stroke-linecap="round"/>
    <path d="M19.5 12.5c1.5 8 1.2 16-1 23" fill="none" stroke="currentColor" stroke-width="3.8" stroke-linecap="round"/>
  </g>
</svg>'''


def badge_mark_svg(fg: str = WHITE, bg: str = BLACK) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
  <rect width="64" height="64" rx="14" fill="{bg}"/>
  <g color="{fg}">
    <rect x="26" y="10" width="20" height="30" rx="3.8" transform="rotate(7 36 25)" fill="none" stroke="currentColor" stroke-width="2.8"/>
    <rect x="31.8" y="13.5" width="6.5" height="1.3" rx="0.65" transform="rotate(7 35 14)" fill="{PURPLE}"/>
    <path d="M19 12c-0.8 8.5 0 16.5 3.5 23.2 4.5 8.6 13.8 13 23 11.2" fill="none" stroke="currentColor" stroke-width="4.4" stroke-linecap="round"/>
    <path d="M18.8 13c1.8 7.8 1.5 15.5-0.6 22.5" fill="none" stroke="currentColor" stroke-width="4.4" stroke-linecap="round"/>
  </g>
</svg>'''


def draw_mark(draw: ImageDraw.ImageDraw, size: int, *, color=(17, 24, 39), slim: bool = False, badge: bool = False) -> None:
    s = size / 64
    w_phone = max(2, int((2.6 if slim else 3.2) * s))
    w_swoosh = max(2, int((3.8 if slim else 5.2) * s))
    if badge:
        draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=14 * s, fill=(11, 11, 15, 255))
        color = (255, 255, 255)
    # phone
    phone = [26 * s, 10 * s, 48 * s, 42 * s]
    draw.rounded_rectangle(phone, radius=4 * s, outline=color + (255,), width=w_phone)
    # earpiece
    ear_fill = (91, 33, 182, 255) if badge else (*color, 140)
    draw.rounded_rectangle([33 * s, 13 * s, 40 * s, 14.6 * s], radius=s, fill=ear_fill)
    # swoosh as thick arc approx with pieslice outline trick — use polyline
    pts = []
    import math
    for i in range(0, 21):
        t = i / 20
        # parametric curve around lower-left to right
        x = (18 + t * 28) * s
        y = (12 + 18 * math.sin(t * math.pi * 0.85) + t * 14) * s
        pts.append((x, y))
    draw.line(pts, fill=color + (255,), width=w_swoosh, joint="curve")
    # spine
    draw.line([(18 * s, 12 * s), (17 * s, 36 * s)], fill=color + (255,), width=w_swoosh)


def save_png(path: Path, size: int, **kwargs) -> None:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw_mark(draw, size, **kwargs)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", optimize=True)
    # verify alpha
    assert img.mode == "RGBA"
    print("png", path.relative_to(ROOT), img.size)


def save_horizontal(path: Path, *, dark: bool = False, slim: bool = False, badge: bool = False) -> None:
    w, h = 1120, 256
    img = Image.new("RGBA", (w, h), (11, 11, 15, 255) if dark else (0, 0, 0, 0))
    if dark:
        # already filled
        pass
    draw = ImageDraw.Draw(img)
    mark_size = 200
    mark = Image.new("RGBA", (mark_size, mark_size), (0, 0, 0, 0))
    md = ImageDraw.Draw(mark)
    ink = (255, 255, 255) if dark else (17, 24, 39)
    draw_mark(md, mark_size, color=ink, slim=slim, badge=badge and not dark)
    if badge and dark:
        # redraw badge style on dark horizontal: white mark without extra plate
        mark = Image.new("RGBA", (mark_size, mark_size), (0, 0, 0, 0))
        md = ImageDraw.Draw(mark)
        draw_mark(md, mark_size, color=(255, 255, 255), slim=False, badge=False)
    img.alpha_composite(mark, (24, (h - mark_size) // 2))
    font = font_bold(92)
    text_color = (255, 255, 255, 255) if dark else (17, 24, 39, 255)
    draw.text((260, 70), "BENQ", font=font, fill=text_color)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG", optimize=True)
    print("png", path.relative_to(ROOT), img.size)


def concept_a() -> None:
    d = BASE / "A-classic"
    write(d / "icon.svg", mark_svg(INK))
    write(d / "icon-on-light.svg", mark_svg(INK, plate=WHITE))
    write(d / "icon-on-dark.svg", mark_svg(WHITE, plate=BLACK, accent_ear=True))
    write(d / "icon-mono.svg", mark_svg(BLACK))
    write(
        d / "horizontal-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 64" fill="none">
  <g transform="translate(0 0)">{mark_svg(INK).split(">", 1)[1].rsplit("</svg>", 1)[0]}</g>
  {wordmark(INK, 78, 20)}
</svg>''',
    )
    # cleaner horizontal without nested svg
    write(
        d / "horizontal-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 64" fill="none">
  <g color="{INK}">
    <rect x="26" y="8" width="22" height="34" rx="4.2" transform="rotate(8 37 25)" fill="none" stroke="currentColor" stroke-width="3.2"/>
    <rect x="32.5" y="12.2" width="7.5" height="1.6" rx="0.8" transform="rotate(8 36.25 13)" fill="currentColor" opacity="0.55"/>
    <path d="M18 10.5c0 0-1.5 8.5-1.2 16.5 0.4 9.2 5.2 16.8 14.8 20.2 7.2 2.5 14.6 1.2 19.2-1.8" fill="none" stroke="currentColor" stroke-width="5.2" stroke-linecap="round"/>
    <path d="M17.5 12c2.2 7.5 2 15.5-0.2 22.8" fill="none" stroke="currentColor" stroke-width="5.2" stroke-linecap="round"/>
  </g>
  {wordmark(INK, 78, 20)}
</svg>''',
    )
    write(
        d / "horizontal-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 64" fill="none">
  <rect width="320" height="64" rx="12" fill="{BLACK}"/>
  <g color="{WHITE}">
    <rect x="26" y="8" width="22" height="34" rx="4.2" transform="rotate(8 37 25)" fill="none" stroke="currentColor" stroke-width="3.2"/>
    <rect x="32.5" y="12.2" width="7.5" height="1.6" rx="0.8" transform="rotate(8 36.25 13)" fill="{PURPLE}"/>
    <path d="M18 10.5c0 0-1.5 8.5-1.2 16.5 0.4 9.2 5.2 16.8 14.8 20.2 7.2 2.5 14.6 1.2 19.2-1.8" fill="none" stroke="currentColor" stroke-width="5.2" stroke-linecap="round"/>
    <path d="M17.5 12c2.2 7.5 2 15.5-0.2 22.8" fill="none" stroke="currentColor" stroke-width="5.2" stroke-linecap="round"/>
  </g>
  {wordmark(WHITE, 78, 20)}
</svg>''',
    )
    write(
        d / "horizontal-mono.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 64" fill="none">
  <g color="{BLACK}">
    <rect x="26" y="8" width="22" height="34" rx="4.2" transform="rotate(8 37 25)" fill="none" stroke="currentColor" stroke-width="3.2"/>
    <rect x="32.5" y="12.2" width="7.5" height="1.6" rx="0.8" transform="rotate(8 36.25 13)" fill="currentColor" opacity="0.55"/>
    <path d="M18 10.5c0 0-1.5 8.5-1.2 16.5 0.4 9.2 5.2 16.8 14.8 20.2 7.2 2.5 14.6 1.2 19.2-1.8" fill="none" stroke="currentColor" stroke-width="5.2" stroke-linecap="round"/>
    <path d="M17.5 12c2.2 7.5 2 15.5-0.2 22.8" fill="none" stroke="currentColor" stroke-width="5.2" stroke-linecap="round"/>
  </g>
  {wordmark(BLACK, 78, 20)}
</svg>''',
    )
    save_png(d / "icon-32.png", 32)
    save_png(d / "icon-192.png", 192)
    save_png(d / "icon-512.png", 512)
    save_horizontal(d / "horizontal-transparent.png", dark=False)
    save_horizontal(d / "horizontal-on-dark.png", dark=True)


def concept_b() -> None:
    d = BASE / "B-slim"
    write(d / "icon.svg", slim_mark_svg(INK))
    write(d / "icon-on-light.svg", slim_mark_svg(INK, plate=WHITE))
    write(d / "icon-on-dark.svg", slim_mark_svg(WHITE, plate=BLACK))
    write(d / "icon-mono.svg", slim_mark_svg(BLACK))
    write(
        d / "horizontal-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 64" fill="none">
  <g color="{INK}">
    <rect x="28" y="9" width="18" height="32" rx="3.6" transform="rotate(6 37 25)" fill="none" stroke="currentColor" stroke-width="2.6"/>
    <rect x="33.2" y="12.5" width="6.2" height="1.3" rx="0.65" transform="rotate(6 36.3 13.1)" fill="currentColor" opacity="0.5"/>
    <path d="M20 11c-1 9-0.2 17.5 3.2 24.5 4.2 8.5 13.5 13.2 23.5 12" fill="none" stroke="currentColor" stroke-width="3.8" stroke-linecap="round"/>
    <path d="M19.5 12.5c1.5 8 1.2 16-1 23" fill="none" stroke="currentColor" stroke-width="3.8" stroke-linecap="round"/>
  </g>
  {wordmark(INK, 78, 20)}
</svg>''',
    )
    write(
        d / "horizontal-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 64" fill="none">
  <rect width="320" height="64" rx="12" fill="{BLACK}"/>
  <g color="{WHITE}">
    <rect x="28" y="9" width="18" height="32" rx="3.6" transform="rotate(6 37 25)" fill="none" stroke="currentColor" stroke-width="2.6"/>
    <rect x="33.2" y="12.5" width="6.2" height="1.3" rx="0.65" transform="rotate(6 36.3 13.1)" fill="currentColor" opacity="0.5"/>
    <path d="M20 11c-1 9-0.2 17.5 3.2 24.5 4.2 8.5 13.5 13.2 23.5 12" fill="none" stroke="currentColor" stroke-width="3.8" stroke-linecap="round"/>
    <path d="M19.5 12.5c1.5 8 1.2 16-1 23" fill="none" stroke="currentColor" stroke-width="3.8" stroke-linecap="round"/>
  </g>
  {wordmark(WHITE, 78, 20)}
</svg>''',
    )
    write(
        d / "horizontal-mono.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 64" fill="none">
  <g color="{BLACK}">
    <rect x="28" y="9" width="18" height="32" rx="3.6" transform="rotate(6 37 25)" fill="none" stroke="currentColor" stroke-width="2.6"/>
    <rect x="33.2" y="12.5" width="6.2" height="1.3" rx="0.65" transform="rotate(6 36.3 13.1)" fill="currentColor" opacity="0.5"/>
    <path d="M20 11c-1 9-0.2 17.5 3.2 24.5 4.2 8.5 13.5 13.2 23.5 12" fill="none" stroke="currentColor" stroke-width="3.8" stroke-linecap="round"/>
    <path d="M19.5 12.5c1.5 8 1.2 16-1 23" fill="none" stroke="currentColor" stroke-width="3.8" stroke-linecap="round"/>
  </g>
  {wordmark(BLACK, 78, 20)}
</svg>''',
    )
    save_png(d / "icon-32.png", 32, slim=True)
    save_png(d / "icon-192.png", 192, slim=True)
    save_png(d / "icon-512.png", 512, slim=True)
    save_horizontal(d / "horizontal-transparent.png", slim=True)
    save_horizontal(d / "horizontal-on-dark.png", dark=True, slim=True)


def concept_c() -> None:
    d = BASE / "C-badge"
    write(d / "icon.svg", badge_mark_svg())
    write(d / "icon-on-dark.svg", badge_mark_svg(WHITE, BLACK))
    write(d / "icon-on-light.svg", badge_mark_svg(BLACK, WHITE))
    write(d / "icon-mono.svg", badge_mark_svg(BLACK, WHITE))
    write(
        d / "horizontal-on-light.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 72" fill="none">
  <g transform="translate(0 4)">
    <rect width="64" height="64" rx="14" fill="{BLACK}"/>
    <g color="{WHITE}" transform="translate(0 0)">
      <rect x="26" y="10" width="20" height="30" rx="3.8" transform="rotate(7 36 25)" fill="none" stroke="currentColor" stroke-width="2.8"/>
      <rect x="31.8" y="13.5" width="6.5" height="1.3" rx="0.65" transform="rotate(7 35 14)" fill="{PURPLE}"/>
      <path d="M19 12c-0.8 8.5 0 16.5 3.5 23.2 4.5 8.6 13.8 13 23 11.2" fill="none" stroke="currentColor" stroke-width="4.4" stroke-linecap="round"/>
      <path d="M18.8 13c1.8 7.8 1.5 15.5-0.6 22.5" fill="none" stroke="currentColor" stroke-width="4.4" stroke-linecap="round"/>
    </g>
  </g>
  {wordmark(INK, 84, 24)}
</svg>''',
    )
    write(
        d / "horizontal-on-dark.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 72" fill="none">
  <rect width="340" height="72" rx="12" fill="{BLACK}"/>
  <g transform="translate(4 4)">
    <rect width="64" height="64" rx="14" fill="#16161D" stroke="{PURPLE}" stroke-width="1.2"/>
    <g color="{WHITE}">
      <rect x="26" y="10" width="20" height="30" rx="3.8" transform="rotate(7 36 25)" fill="none" stroke="currentColor" stroke-width="2.8"/>
      <rect x="31.8" y="13.5" width="6.5" height="1.3" rx="0.65" transform="rotate(7 35 14)" fill="{PURPLE}"/>
      <path d="M19 12c-0.8 8.5 0 16.5 3.5 23.2 4.5 8.6 13.8 13 23 11.2" fill="none" stroke="currentColor" stroke-width="4.4" stroke-linecap="round"/>
      <path d="M18.8 13c1.8 7.8 1.5 15.5-0.6 22.5" fill="none" stroke="currentColor" stroke-width="4.4" stroke-linecap="round"/>
    </g>
  </g>
  {wordmark(WHITE, 88, 24)}
</svg>''',
    )
    write(
        d / "horizontal-mono.svg",
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 72" fill="none">
  <g transform="translate(0 4)">
    <rect width="64" height="64" rx="14" stroke="{BLACK}" stroke-width="2"/>
    <g color="{BLACK}">
      <rect x="26" y="10" width="20" height="30" rx="3.8" transform="rotate(7 36 25)" fill="none" stroke="currentColor" stroke-width="2.8"/>
      <rect x="31.8" y="13.5" width="6.5" height="1.3" rx="0.65" transform="rotate(7 35 14)" fill="currentColor"/>
      <path d="M19 12c-0.8 8.5 0 16.5 3.5 23.2 4.5 8.6 13.8 13 23 11.2" fill="none" stroke="currentColor" stroke-width="4.4" stroke-linecap="round"/>
      <path d="M18.8 13c1.8 7.8 1.5 15.5-0.6 22.5" fill="none" stroke="currentColor" stroke-width="4.4" stroke-linecap="round"/>
    </g>
  </g>
  {wordmark(BLACK, 84, 24)}
</svg>''',
    )
    save_png(d / "icon-32.png", 32, badge=True)
    save_png(d / "icon-192.png", 192, badge=True)
    save_png(d / "icon-512.png", 512, badge=True)
    save_horizontal(d / "horizontal-transparent.png", badge=True)
    save_horizontal(d / "horizontal-on-dark.png", dark=True, badge=True)


def verify() -> None:
    count_svg = count_png = 0
    for p in BASE.rglob("*"):
        if p.suffix == ".svg":
            count_svg += 1
            assert "<svg" in p.read_text(encoding="utf-8")
        elif p.suffix == ".png":
            count_png += 1
            im = Image.open(p)
            assert im.size[0] >= 32 and im.size[1] >= 32
            if "transparent" in p.name or p.name.startswith("icon-"):
                assert im.mode == "RGBA"
    print(f"verified svg={count_svg} png={count_png}")


def main() -> None:
    concept_a()
    concept_b()
    concept_c()
    verify()


if __name__ == "__main__":
    main()
