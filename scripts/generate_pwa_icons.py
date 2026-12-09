"""Rasterize BENQ mark into PWA PNG icons."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "static" / "img" / "pwa"
MARK = ROOT / "static" / "img" / "logo-mark-on-dark.png"
INK = (18, 38, 48, 255)


def fit_on_canvas(src: Image.Image, canvas: int, *, content_ratio: float = 0.72, bg=INK) -> Image.Image:
    img = Image.new("RGBA", (canvas, canvas), bg)
    max_side = int(canvas * content_ratio)
    ratio = min(max_side / src.width, max_side / src.height)
    nw = max(1, int(src.width * ratio))
    nh = max(1, int(src.height * ratio))
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    x = (canvas - nw) // 2
    y = (canvas - nh) // 2
    img.alpha_composite(resized, (x, y))
    return img


def save(img: Image.Image, name: str) -> None:
    path = OUT / name
    img.save(path, format="PNG", optimize=True)
    print("wrote", path.relative_to(ROOT), img.size)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    mark = Image.open(MARK).convert("RGBA")
    save(fit_on_canvas(mark, 192), "icon-192.png")
    save(fit_on_canvas(mark, 512), "icon-512.png")
    save(fit_on_canvas(mark, 512, content_ratio=0.62), "icon-512-maskable.png")
    save(fit_on_canvas(mark, 180), "apple-touch-icon.png")
    save(fit_on_canvas(mark, 32, content_ratio=0.78), "favicon-32.png")
    fav = fit_on_canvas(mark, 64, content_ratio=0.78)
    fav_path = ROOT / "static" / "img" / "favicon.png"
    fav.save(fav_path, format="PNG", optimize=True)
    print("wrote", fav_path.relative_to(ROOT))


if __name__ == "__main__":
    main()
