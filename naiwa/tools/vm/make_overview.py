"""Compose preview contact sheets (run on the Mac)."""
from __future__ import annotations
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "docs" / "baseline" / "p3" / "previews"
FONT_CANDIDATES = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
]

def load_font(size: int):
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()

def sheet(files, out: Path, cols: int = 4, thumb_w: int = 340):
    font = load_font(16)
    pad = 16
    label_h = 26
    thumbs = []
    for path in files:
        image = Image.open(path).convert("RGB")
        ratio = thumb_w / image.width
        thumb = image.resize((thumb_w, int(image.height * ratio)))
        thumbs.append((path.stem, thumb))
    rows = (len(thumbs) + cols - 1) // cols
    cell_h = max(t.height for _, t in thumbs) + label_h + pad
    width = cols * (thumb_w + pad) + pad
    height = rows * cell_h + pad
    canvas = Image.new("RGB", (width, height), (245, 245, 245))
    draw = ImageDraw.Draw(canvas)
    for index, (name, thumb) in enumerate(thumbs):
        row, col = divmod(index, cols)
        x = pad + col * (thumb_w + pad)
        y = pad + row * cell_h
        draw.text((x, y), name, fill=(20, 20, 20), font=font)
        canvas.paste(thumb, (x, y + label_h))
    canvas.save(out)
    print("WROTE", out, canvas.size)

def main() -> int:
    for theme in ("light", "dark"):
        for scale in ("1x", "2x"):
            folder = BASE / scale
            files = sorted(folder.glob(f"*-{theme}.png"))
            if files:
                sheet(files, BASE / f"overview-{theme}-{scale}.png")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
