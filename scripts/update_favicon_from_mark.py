"""Build favicon.svg from favicon.png (new BENQ mark)."""

from __future__ import annotations

import base64
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PNG = ROOT / "static" / "img" / "favicon.png"
SVG = ROOT / "static" / "img" / "favicon.svg"


def main() -> None:
    b64 = base64.b64encode(PNG.read_bytes()).decode("ascii")
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'xmlns:xlink="http://www.w3.org/1999/xlink" '
        'viewBox="0 0 64 64" width="64" height="64">\n'
        f'  <image width="64" height="64" href="data:image/png;base64,{b64}"/>\n'
        "</svg>\n"
    )
    SVG.write_text(svg, encoding="utf-8")
    print("wrote", SVG.relative_to(ROOT))


if __name__ == "__main__":
    main()
