"""Build before/after evidence for the single-base-radius change.

BEFORE images come from commit 160cd61 (window 27 / control 16 / container 14).
They were plain widget grabs, so the old window token is applied here with a
27 px rounded mask to make the change visible. AFTER images come from
``previews.py`` and already carry the 14 px window mask. Only evidence is
composed; no UI pixels are otherwise edited.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "docs" / "baseline" / "p3"
BEFORE = BASE / "radius-v2" / "before-1x"
AFTER = BASE / "previews-v2" / "1x"
OUT = BASE / "radius-v2"
FONT_PATH = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"


def font(size: int):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except OSError:
        return ImageFont.load_default()


def rounded(image: Image.Image, radius: int, margin: int = 28,
            theme: str = "light") -> Image.Image:
    image = image.convert("RGBA")
    width, height = image.size
    backdrop = (191, 191, 191) if theme == "light" else (58, 58, 58)
    border = (208, 208, 208) if theme == "light" else (51, 51, 51)
    scale = 4
    mask = Image.new("L", (width * scale, height * scale), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, width * scale - 1, height * scale - 1),
        radius=radius * scale, fill=255)
    mask = mask.resize((width, height), Image.LANCZOS)
    out = Image.new("RGBA", (width + margin * 2, height + margin * 2),
                    backdrop + (255,))
    out.paste(image, (margin, margin), mask)
    ImageDraw.Draw(out).rounded_rectangle(
        (margin, margin, margin + width - 1, margin + height - 1),
        radius=radius, outline=border, width=1)
    return out.convert("RGB")


def pair(name: str, theme: str) -> tuple[Image.Image, Image.Image]:
    before = Image.open(BEFORE / f"{name}-{theme}.png").convert("RGB")
    after = Image.open(AFTER / f"{name}-{theme}.png").convert("RGB")
    if name != "overlay":
        before = rounded(before, 27, 28, theme)
    return before, after


def fit(image: Image.Image, width: int, height: int) -> Image.Image:
    copy = image.copy()
    copy.thumbnail((width, height), Image.LANCZOS)
    return copy


def grid(names: list[str], theme: str, columns: int, cell: tuple[int, int],
         title: str) -> Image.Image:
    label_font = font(18)
    head_font = font(22)
    cell_w, cell_h = cell
    rows = (len(names) + columns - 1) // columns
    row_h = cell_h + 90
    out = Image.new("RGB", (columns * cell_w * 2 + 40, rows * row_h + 70),
                    (232, 232, 232) if theme == "light" else (28, 28, 28))
    draw = ImageDraw.Draw(out)
    fg = (20, 20, 20) if theme == "light" else (235, 235, 235)
    draw.text((20, 16), title, font=head_font, fill=fg)
    draw.text((20, 46), "每对：左 BEFORE（window 27 / control 16 / container 14）"
                        " · 右 AFTER（base 14）", font=label_font, fill=fg)
    for index, name in enumerate(names):
        before, after = pair(name, theme)
        col = index % columns
        row = index // columns
        x = 20 + col * cell_w * 2
        y = 74 + row * row_h
        draw.text((x, y), name, font=label_font, fill=fg)
        draw.text((x, y + 22), "BEFORE", font=label_font, fill=fg)
        draw.text((x + cell_w, y + 22), "AFTER", font=label_font, fill=fg)
        left = fit(before, cell_w - 10, cell_h - 10)
        right = fit(after, cell_w - 10, cell_h - 10)
        out.paste(left, (x, y + 46))
        out.paste(right, (x + cell_w, y + 46))
    return out


def main() -> int:
    settings = ["settings-接入与模式", "settings-快捷键", "settings-外观",
                "settings-识别与语音", "settings-个性化", "settings-桌宠",
                "settings-人设"]
    others = ["consent-screen", "consent-api", "download-model", "crop",
              "browser", "screen-preview", "overlay", "compact",
              "bubble-light", "bubble-dark"]
    OUT.mkdir(parents=True, exist_ok=True)
    for theme in ("light", "dark"):
        main_before, main_after = pair("main", theme)
        left = fit(main_before, 1100, 760)
        right = fit(main_after, 1100, 760)
        head_font = font(22)
        label_font = font(18)
        fg = (20, 20, 20) if theme == "light" else (235, 235, 235)
        canvas = Image.new("RGB", (left.width + right.width + 60, 830),
                           (232, 232, 232) if theme == "light" else (28, 28, 28))
        draw = ImageDraw.Draw(canvas)
        draw.text((20, 16), "主窗口圆角：BEFORE 27 / AFTER 14", font=head_font, fill=fg)
        draw.text((20, 48), "重点：侧栏选中条、窗口外角、卡片", font=label_font, fill=fg)
        draw.text((20 + left.width + 20, 48), "AFTER", font=label_font, fill=fg)
        canvas.paste(left, (20, 80))
        canvas.paste(right, (20 + left.width + 20, 80))
        canvas.save(OUT / f"compare-main-{theme}.png")
        grid(settings, theme, 2, (520, 360),
             "设置各页：BEFORE（27/16/14） vs AFTER（统一 14）"
             ).save(OUT / f"compare-settings-{theme}.png")
        grid(others, theme, 2, (520, 360),
             "对话框/浏览器/紧凑/气泡/遮罩：BEFORE vs AFTER"
             ).save(OUT / f"compare-others-{theme}.png")
        print("WROTE", OUT / f"compare-main-{theme}.png")
        print("WROTE", OUT / f"compare-settings-{theme}.png")
        print("WROTE", OUT / f"compare-others-{theme}.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())