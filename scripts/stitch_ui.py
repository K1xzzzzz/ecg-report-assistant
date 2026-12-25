# -*- coding: utf-8 -*-
"""把同一页面上下两屏截图纵向拼接为一张长图，并加白边。"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def stitch(top: Path, bottom: Path, out: Path, overlap: int = 17, pad: int = 10) -> None:
    a = Image.open(top).convert("RGB")
    b = Image.open(bottom).convert("RGB")
    h = a.height - overlap
    canvas = Image.new("RGB", (a.width, h + b.height), "white")
    canvas.paste(a.crop((0, 0, a.width, h)), (0, 0))
    canvas.paste(b, (0, h))
    if pad:
        padded = Image.new("RGB", (canvas.width + pad * 2, canvas.height + pad * 2), "white")
        padded.paste(canvas, (pad, pad))
        canvas = padded
    canvas.save(out)
    print(f"saved {out.name}: {canvas.width}x{canvas.height}")


if __name__ == "__main__":
    top, bottom, out = sys.argv[1:4]
    stitch(Path(top), Path(bottom), ROOT / "results" / out)
