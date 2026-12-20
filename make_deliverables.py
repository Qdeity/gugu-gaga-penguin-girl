"""Compose the final turnaround sheet and the reference/model comparison.

Run with the bundled Pillow-enabled Python:
    python make_deliverables.py

All inputs are real renders produced by render_views.py from penguin_girl.blend.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
RENDERS = HERE / "renders"

FONT_CN = r"C:\Windows\Fonts\msyh.ttc"
FONT_CN_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"

INK = (37, 41, 58)
MUTED = (102, 108, 129)
HAIRLINE = (211, 213, 222)
PAPER = (255, 255, 255)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_CN_BOLD if bold else FONT_CN, size)


def draw_centered(draw, xy, text, fnt, fill):
    draw.text(xy, text, font=fnt, fill=fill, anchor="mm")


# ---------------------------------------------------------------------------
# 1) Clean labeled three-view sheet (2364 x 1366)
# ---------------------------------------------------------------------------
views = [("front", "正面", "FRONT"), ("side", "左侧面", "LEFT PROFILE"),
         ("back", "背面", "BACK")]
panels = {name: Image.open(RENDERS / f"final_{name}.png").convert("RGB")
          for name, _, _ in views}
pw, ph = panels["front"].size  # 760 x 1180
margin, gap, title_h, label_h = 36, 24, 96, 56
W = margin * 2 + pw * 3 + gap * 2
H = title_h + label_h + ph + 30
sheet = Image.new("RGB", (W, H), PAPER)
d = ImageDraw.Draw(sheet)
d.text((margin, 22), "企鹅兜帽女孩 · 三视图", font=font(36, True), fill=INK)
d.text((W - margin, 42), "PENGUIN GIRL  /  THREE-VIEW TURNAROUND", font=font(22), fill=MUTED,
       anchor="ra")
d.line([(margin, title_h - 8), (W - margin, title_h - 8)], fill=HAIRLINE, width=2)
for i, (name, cn, en) in enumerate(views):
    x = margin + i * (pw + gap)
    draw_centered(d, (x + pw // 2, title_h + label_h // 2 + 6),
                  f"{cn}   {en}", font(26, True), MUTED)
    sheet.paste(panels[name], (x, title_h + label_h))
sheet.save(RENDERS / "final_turnaround.png", optimize=True)

# ---------------------------------------------------------------------------
# 2) Reference / model comparison, both in the same three-panel order
# ---------------------------------------------------------------------------
reference = Image.open(HERE / "reference_threeview.png").convert("RGB")
ref_w, ref_h = reference.size  # 2010 x 1206
CW = ref_w
header_ref = 62
header_model = 78
model_w = CW // 3                 # 670 px each
model_h = round(model_w * ph / pw)  # keep the render aspect ratio (1040 px)
gap_model = 0
Hc = header_ref + ref_h + header_model + model_h + 34
comp = Image.new("RGB", (CW, Hc), PAPER)
dc = ImageDraw.Draw(comp)

dc.text((30, 18), "①  参考图  /  REFERENCE", font=font(28, True), fill=INK)
dc.text((CW - 30, 32), "原图：2010 × 1206（三视图按左→右：正面 / 左侧面 / 背面）",
        font=font(20), fill=MUTED, anchor="ra")
comp.paste(reference, (0, header_ref))

y2 = header_ref + ref_h
dc.rectangle([(0, y2), (CW, y2 + header_model)], fill=(246, 247, 251))
dc.text((30, y2 + 16), "②  模型重建  /  MODEL RECONSTRUCTION", font=font(28, True), fill=INK)
dc.text((CW - 30, y2 + 30),
        "Blender 5.2 · Cycles · 760 × 1180 px / 视角 · 真网格，无参考图贴片",
        font=font(20), fill=MUTED, anchor="ra")
yrow = y2 + header_model
for i, (name, cn, en) in enumerate(views):
    x = i * (model_w + gap_model)
    im = panels[name].resize((model_w, model_h), Image.Resampling.LANCZOS)
    comp.paste(im, (x, yrow))
    # small caption over the top-right whitespace of the render
    caption = f"{cn}  {en}"
    tw = dc.textlength(caption, font=font(19, True))
    px = x + model_w - tw - 42
    py = yrow + 28
    dc.rounded_rectangle([(px - 12, py - 4), (px + tw + 12, py + 30)],
                         radius=14, fill=(255, 255, 255, 255), outline=HAIRLINE, width=1)
    dc.text((px, py + 12), caption, font=font(19, True), fill=MUTED)

dc.text((30, Hc - 27),
        "同序对照：正面 / 左侧面 / 背面。模型材质为占位色，细节为程序化重建的近似结果，并非原图逐像素复制。",
        font=font(18), fill=MUTED)
comp.save(RENDERS / "comparison_reference_vs_model.png", optimize=True)

# ---------------------------------------------------------------------------
# 3) Smaller side-by-side-at-a-glance comparison (front column etc. repeated
#    in two rows) is intentionally not made: the two-row image above is the
#    single canonical comparison deliverable.
# ---------------------------------------------------------------------------
print("final_turnaround.png", sheet.size)
print("comparison_reference_vs_model.png", comp.size)
