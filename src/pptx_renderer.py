"""
카드뉴스 PPTX 변환기

render_pptx          : PNG 삽입 방식 (고품질, 이미지만)
render_pptx_editable : python-pptx 재구성 (캔바 편집 가능)
"""
from pathlib import Path
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN


W = Emu(1080 * 9144)
H = Emu(1350 * 9144)
FONT = "Noto Sans KR"


def _px(n): return Emu(int(n * 9144))


def _rgb(hex_str: str) -> RGBColor:
    h = hex_str.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _rect(slide, x, y, w, h, fill="#FFFFFF", rounded=False, roundness=0.45):
    shape = slide.shapes.add_shape(5 if rounded else 1,
                                   _px(x), _px(y), _px(w), _px(h))
    shape.line.fill.background()
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(fill)
    if rounded:
        shape.adjustments[0] = roundness
    return shape


def _text(slide, text, x, y, w, h,
          size=28, bold=False, color="#111111",
          align=PP_ALIGN.LEFT, wrap=True):
    import re
    box = slide.shapes.add_textbox(_px(x), _px(y), _px(w), _px(h))
    tf = box.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = re.sub(r"<[^>]+>", "", (text or "")).replace("\\n", "\n")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = _rgb(color)
    run.font.name = FONT
    return box


def _pill(slide, text, x, y, w, h, bg, fg="#FFFFFF", size=22):
    """둥근 태그 pill."""
    sh = _rect(slide, x, y, w, h, fill=bg, rounded=True, roundness=0.45)
    tf = sh.text_frame
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text or ""
    run.font.size = Pt(size)
    run.font.bold = True
    run.font.color.rgb = _rgb(fg)
    run.font.name = FONT
    return sh


def _label(slide, text, x, y, w, h, bg, fg="#FFFFFF", size=24):
    """약간 둥근 레이블 박스."""
    sh = _rect(slide, x, y, w, h, fill=bg, rounded=True, roundness=0.12)
    tf = sh.text_frame
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text or ""
    run.font.size = Pt(size)
    run.font.bold = True
    run.font.color.rgb = _rgb(fg)
    run.font.name = FONT
    return sh


def _img_or_placeholder(slide, path, x, y, w, h):
    if path and Path(path).exists():
        slide.shapes.add_picture(str(path), _px(x), _px(y), _px(w), _px(h))
    else:
        _rect(slide, x, y, w, h, fill="#E8E8E8")
        _text(slide, "📷 사진 영역", x, y + h // 2 - 18, w, 36,
              size=22, color="#BBBBBB", align=PP_ALIGN.CENTER)


def _footer(slide, source, idx, total, account):
    _rect(slide, 72, 1268, 936, 1, fill="#EEEEEE")
    if source:
        _text(slide, f"출처 · {source}", 72, 1278, 560, 48, size=20, color="#CCCCCC")
    _text(slide, f"{idx} / {total}", 800, 1278, 260, 48,
          size=20, color="#DDDDDD", align=PP_ALIGN.RIGHT)
    _text(slide, account, 72, 1278, 936, 48,
          size=18, color="#CCCCCC", align=PP_ALIGN.CENTER)


# ── style_e 빌더 (모두 동일한 시그니처) ─────────────────────────────────
# (slide, card, accent, account, image_path, image_path2, idx, total)

def _e_text_cover(slide, card, accent, account,
                  image_path=None, image_path2=None, idx=1, total=1):
    _rect(slide, 0, 0, 1080, 1350, "#FFFFFF")

    if card.get("tag"):
        _pill(slide, card["tag"], 72, 72, 220, 60, bg=accent, size=22)

    if card.get("top_subtitle"):
        _text(slide, card["top_subtitle"], 520, 72, 490, 200,
              size=26, color="#888888", align=PP_ALIGN.RIGHT, wrap=True)

    if card.get("highlight_label"):
        _label(slide, card["highlight_label"], 72, 800, 480, 68,
               bg=accent, size=24)

    _text(slide, card.get("title", ""), 72, 896, 936, 330,
          size=72, bold=True, color="#111111", wrap=True)

    if card.get("subtitle"):
        _text(slide, card["subtitle"], 72, 1248, 780, 72,
              size=30, color="#666666", wrap=True)

    if card.get("source"):
        _text(slide, f"출처 · {card['source']}", 72, 1304, 560, 40,
              size=18, color="#CCCCCC")
    _text(slide, account, 800, 1304, 260, 40,
          size=18, color="#BBBBBB", align=PP_ALIGN.RIGHT)


def _e_photo_cover(slide, card, accent, account,
                   image_path=None, image_path2=None, idx=1, total=1):
    # 배경
    if image_path and Path(image_path).exists():
        slide.shapes.add_picture(str(image_path), 0, 0, W, H)
    else:
        _rect(slide, 0, 0, 1080, 1350, "#1A1A1A")

    # 하단 어두운 영역 (텍스트 가독성)
    _rect(slide, 0, 840, 1080, 510, "#000000")

    if card.get("tag"):
        _pill(slide, card["tag"], 72, 60, 200, 56, bg=accent, size=20)
    _text(slide, account, 800, 62, 260, 52,
          size=20, color="#AAAAAA", align=PP_ALIGN.RIGHT)

    if card.get("source"):
        _text(slide, f"출처 · {card['source']}", 72, 860, 600, 44,
              size=20, color="#777777")

    _text(slide, card.get("title", ""), 72, 920, 936, 280,
          size=72, bold=True, color="#FFFFFF", wrap=True)

    if card.get("subtitle"):
        _text(slide, card["subtitle"], 72, 1232, 936, 70,
              size=30, color="#CCCCCC", wrap=True)


def _e_photo_content(slide, card, accent, account,
                     image_path=None, image_path2=None, idx=1, total=1):
    _rect(slide, 0, 0, 1080, 1350, "#FFFFFF")

    _text(slide, card.get("tag", "TREND"), 72, 48, 300, 56,
          size=22, bold=True, color=accent)
    _text(slide, account, 800, 48, 260, 56,
          size=22, color="#BBBBBB", align=PP_ALIGN.RIGHT)

    _text(slide, card.get("title", ""), 72, 128, 936, 200,
          size=56, bold=True, color="#111111", wrap=True)

    _img_or_placeholder(slide, image_path, 72, 356, 936, 500)

    _text(slide, card.get("body_text", ""), 72, 876, 936, 340,
          size=30, color="#444444", wrap=True)

    _footer(slide, card.get("source"), idx, total, account)


def _e_photo_dual(slide, card, accent, account,
                  image_path=None, image_path2=None, idx=1, total=1):
    _rect(slide, 0, 0, 1080, 1350, "#FFFFFF")

    _text(slide, card.get("tag", "INSIGHT"), 72, 56, 300, 56,
          size=22, bold=True, color=accent)
    _text(slide, account, 800, 56, 260, 56,
          size=22, color="#BBBBBB", align=PP_ALIGN.RIGHT)

    _text(slide, card.get("title", ""), 72, 130, 936, 160,
          size=52, bold=True, color="#111111", wrap=True)

    _img_or_placeholder(slide, image_path,  72,  318, 456, 476)
    _img_or_placeholder(slide, image_path2, 552, 318, 456, 476)

    emoji = card.get("insight_emoji", "💡")
    label_text = f"{emoji} {card.get('insight_label', '')}"
    _label(slide, label_text, 72, 822, 500, 66, bg=accent, size=24)

    _text(slide, card.get("body_text", ""), 72, 910, 936, 320,
          size=30, color="#444444", wrap=True)

    _footer(slide, card.get("source"), idx, total, account)


def _e_photo_mixed(slide, card, accent, account,
                   image_path=None, image_path2=None, idx=1, total=1):
    _rect(slide, 0, 0, 1080, 1350, "#F5F5F5")

    _text(slide, card.get("tag", "POINT"), 72, 52, 300, 56,
          size=22, bold=True, color=accent)
    _text(slide, account, 800, 52, 260, 56,
          size=22, color="#AAAAAA", align=PP_ALIGN.RIGHT)

    _img_or_placeholder(slide, image_path, 72, 130, 936, 540)
    _img_or_placeholder(slide, image_path2, 756, 586, 260, 310)

    _text(slide, card.get("title", ""), 72, 900, 936, 250,
          size=62, bold=True, color="#111111", wrap=True)

    _text(slide, card.get("body_text", ""), 72, 1166, 936, 130,
          size=28, color="#555555", wrap=True)

    if card.get("source"):
        _text(slide, f"출처 · {card['source']}", 72, 1308, 560, 38,
              size=18, color="#BBBBBB")
    _text(slide, f"{idx} / {total}", 800, 1308, 260, 38,
          size=18, color="#CCCCCC", align=PP_ALIGN.RIGHT)


def _e_cta(slide, card, accent, account,
           image_path=None, image_path2=None, idx=1, total=1):
    _rect(slide, 0, 0, 1080, 1350, "#111111")

    if card.get("tag"):
        _pill(slide, card["tag"], 390, 160, 300, 62, bg=accent, size=22)

    _text(slide, card.get("title", ""), 80, 278, 920, 400,
          size=72, bold=True, color="#FFFFFF",
          align=PP_ALIGN.CENTER, wrap=True)

    if card.get("subtitle"):
        _text(slide, card["subtitle"], 80, 700, 920, 200,
              size=32, color="#AAAAAA",
              align=PP_ALIGN.CENTER, wrap=True)

    _label(slide, card.get("cta_text", "팔로우 & 저장"),
           240, 960, 600, 110, bg=accent, size=34)

    _text(slide, account, 80, 1270, 920, 60,
          size=24, color="#555555", align=PP_ALIGN.CENTER)


_E_BUILDERS = {
    "text_cover":    _e_text_cover,
    "photo_cover":   _e_photo_cover,
    "photo_content": _e_photo_content,
    "photo_dual":    _e_photo_dual,
    "photo_mixed":   _e_photo_mixed,
    "cta":           _e_cta,
    # style_b/c 폴백
    "cover":      _e_text_cover,
    "tip":        _e_photo_content,
    "comparison": _e_photo_content,
}


# ── 공개 함수 ────────────────────────────────────────────────────────────

def render_pptx(content: dict, output_dir: Path) -> Path:
    """PNG 삽입 방식 — 완전 동일 퀄리티, 이미지로만 구성."""
    from src.html_renderer import (
        render_card_to_png, _resolve_colors,
        DEFAULT_FONT, DEFAULT_FONT_SCALE,
    )

    style       = content.get("style", "style_e")
    account     = content.get("account", "@care_ai")
    colors      = _resolve_colors(style, content.get("colors"))
    total       = content.get("total", len(content.get("cards", [])))
    font_family = content.get("font_family", DEFAULT_FONT)
    font_scale  = content.get("font_scale", DEFAULT_FONT_SCALE)

    prs = Presentation()
    prs.slide_width  = W
    prs.slide_height = H

    for card in content.get("cards", []):
        idx      = card.get("index", 1)
        png_path = output_dir / f"card_{idx:02d}.png"

        if not png_path.exists():
            render_card_to_png(
                card, style, account, total,
                png_path, colors, font_family, font_scale,
                images_dir=output_dir / "images",
            )

        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.shapes.add_picture(str(png_path), 0, 0, W, H)

    out_path = output_dir / "cardnews.pptx"
    prs.save(str(out_path))
    return out_path


def render_pptx_editable(content: dict, output_dir: Path) -> Path:
    """편집 가능 PPTX — 텍스트/색상/이미지 모두 캔바에서 수정 가능."""
    from src.html_renderer import _resolve_colors

    style   = content.get("style", "style_e")
    account = content.get("account", "@care_ai")
    colors  = _resolve_colors(style, content.get("colors"))
    total   = content.get("total", len(content.get("cards", [])))
    accent  = colors.get("accent", "#FF3B3B")

    prs = Presentation()
    prs.slide_width  = W
    prs.slide_height = H

    def _resolve_img(url):
        if not url:
            return None
        fname = url.split("/")[-1]
        p = output_dir / "images" / fname
        return str(p) if p.exists() else None

    fallback = _E_BUILDERS["photo_content"]
    for card in content.get("cards", []):
        card_type = card.get("type", "photo_content")
        builder   = _E_BUILDERS.get(card_type, fallback)
        idx       = card.get("index", 1)
        img1      = _resolve_img(card.get("image_url", ""))
        img2      = _resolve_img(card.get("image_url2", ""))

        slide = prs.slides.add_slide(prs.slide_layouts[6])
        builder(slide, card, accent, account,
                image_path=img1, image_path2=img2,
                idx=idx, total=total)

    out_path = output_dir / "cardnews_edit.pptx"
    prs.save(str(out_path))
    return out_path
