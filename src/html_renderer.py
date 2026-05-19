from pathlib import Path
from jinja2 import Environment, FileSystemLoader

TEMPLATES_DIR = Path(__file__).parent / "card_templates"

_DEFAULT_COLORS = {
    "style_b": {"accent": "#C4622D", "bg": "#F4EFE6", "bar": "#2D1A0E"},
    "style_c": {"accent": "#4A7EFF", "bg": "#FFFFFF",  "bar": "#1A1A1A"},
    "style_a": {"accent": "#FF9500", "bg": "#1a1a2e",  "bar": "#0f3460"},
    "style_e": {"accent": "#FF3B3B", "bg": "#FFFFFF",  "bar": "#111111"},
}

_GF_BASE = "https://fonts.googleapis.com/css2?family={gf}&display=swap"

FONTS = {
    "Pretendard": {
        "gf":    "",
        "link":  "https://cdn.jsdelivr.net/npm/pretendard@latest/dist/web/variable/pretendardvariable-dynamic-subset.css",
        "css":   "'Pretendard Variable', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif",
        "label": "Pretendard (기본)",
    },
    "Noto Sans KR": {
        "gf":    "Noto+Sans+KR:wght@400;500;700;900",
        "link":  _GF_BASE.format(gf="Noto+Sans+KR:wght@400;500;700;900"),
        "css":   "'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif",
        "label": "Noto Sans KR",
    },
    "Black Han Sans": {
        "gf":    "Black+Han+Sans",
        "link":  _GF_BASE.format(gf="Black+Han+Sans"),
        "css":   "'Black Han Sans', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif",
        "label": "Black Han Sans (강렬/임팩트)",
    },
    "Nanum Gothic": {
        "gf":    "Nanum+Gothic:wght@400;700;800",
        "link":  _GF_BASE.format(gf="Nanum+Gothic:wght@400;700;800"),
        "css":   "'Nanum Gothic', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif",
        "label": "Nanum Gothic (친근)",
    },
    "Nanum Myeongjo": {
        "gf":    "Nanum+Myeongjo:wght@400;700",
        "link":  _GF_BASE.format(gf="Nanum+Myeongjo:wght@400;700"),
        "css":   "'Nanum Myeongjo', 'Apple SD Gothic Neo', 'Malgun Gothic', serif",
        "label": "Nanum Myeongjo (명조/세련)",
    },
    "IBM Plex Sans KR": {
        "gf":    "IBM+Plex+Sans+KR:wght@400;500;700",
        "link":  _GF_BASE.format(gf="IBM+Plex+Sans+KR:wght@400;500;700"),
        "css":   "'IBM Plex Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif",
        "label": "IBM Plex Sans KR (기술적)",
    },
    "Do Hyeon": {
        "gf":    "Do+Hyeon",
        "link":  _GF_BASE.format(gf="Do+Hyeon"),
        "css":   "'Do Hyeon', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif",
        "label": "Do Hyeon (둥글/캐주얼)",
    },
}

DEFAULT_FONT = "Pretendard"
DEFAULT_FONT_SCALE = 1.0


def _resolve_font(font_family: str | None) -> dict:
    return FONTS.get(font_family or DEFAULT_FONT, FONTS[DEFAULT_FONT])


def _title_to_html(title: str, accent: str = "") -> str:
    title_html = title.replace("\n", "<br>")
    if accent and accent in title_html:
        title_html = title_html.replace(
            accent, f'<span class="accent">{accent}</span>', 1
        )
    return title_html


def _resolve_colors(style: str, overrides: dict | None) -> dict:
    base = dict(_DEFAULT_COLORS.get(style, _DEFAULT_COLORS["style_b"]))
    if overrides:
        base.update({k: v for k, v in overrides.items() if v})
    return base


# 카드별 region 색상 override를 위한 selector 매핑
# 각 style의 모든 카드 타입에서 공통으로 쓰이는 클래스명을 묶음
_REGION_SELECTORS = {
    "title": ".title, .card-title, .cta-title, .header-title, .ai-label",
    "body": (".tip-content, .info-content, .subtitle, .solution-body, "
             ".solution-highlight, .cta-body, .info-example, .tip-example, "
             ".info-body, .errors > div, .err-item"),
    "bar": ".bottom-bar, .header-bar, .footer",
    "bar_text": ".teaser, .credit, .brand, .account, .follow-cta",
}


def _build_override_css(card: dict) -> str:
    """카드의 region_colors / bg_gradient 를 CSS override 블록으로 생성."""
    rules = []
    rc = card.get("region_colors") or {}
    bg_grad = card.get("bg_gradient") or {}

    if rc.get("title"):
        rules.append(f"{_REGION_SELECTORS['title']} {{ color: {rc['title']} !important; }}")
    if rc.get("body"):
        rules.append(f"{_REGION_SELECTORS['body']} {{ color: {rc['body']} !important; }}")
    if rc.get("accent"):
        rules.append(f":root {{ --color-accent: {rc['accent']} !important; }}")
        rules.append(f".accent {{ color: {rc['accent']} !important; }}")
    if rc.get("bar"):
        rules.append(f"{_REGION_SELECTORS['bar']} {{ background: {rc['bar']} !important; }}")
    if rc.get("bar_text"):
        rules.append(f"{_REGION_SELECTORS['bar_text']} {{ color: {rc['bar_text']} !important; }}")

    # 배경: 그라데이션이 있으면 그게 우선, 아니면 단색
    if bg_grad.get("from") and bg_grad.get("to"):
        angle = bg_grad.get("angle", 135)
        rules.append(
            f".card {{ background: linear-gradient({angle}deg, "
            f"{bg_grad['from']}, {bg_grad['to']}) !important; }}"
        )
    elif rc.get("bg"):
        rules.append(f".card {{ background: {rc['bg']} !important; }}")

    if not rules:
        return ""
    return "<style id='card-override'>\n" + "\n".join(rules) + "\n</style>"


def render_card_html(
    card: dict,
    style: str,
    account: str,
    total: int,
    colors: dict | None = None,
    font_family: str | None = None,
    font_scale: float | None = None,
) -> str:
    env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=False)

    card_type = card.get("type", "tip")
    template_name = f"{style}_{card_type}.html"

    if not (TEMPLATES_DIR / template_name).exists():
        template_name = f"{style}_tip.html"
    if not (TEMPLATES_DIR / template_name).exists():
        template_name = "style_b_tip.html"

    template = env.get_template(template_name)
    title_html = _title_to_html(card.get("title", ""), card.get("accent", ""))
    resolved = _resolve_colors(style, colors)
    font_info = _resolve_font(font_family)
    fs = font_scale if font_scale is not None else DEFAULT_FONT_SCALE
    font_sizes = card.get("font_sizes", {})

    html = template.render(
        card=card,
        title_html=title_html,
        account=account,
        total=total,
        colors=resolved,
        font_gf=font_info["gf"],
        font_link=font_info["link"],
        font_css=font_info["css"],
        font_scale=fs,
        fs_h=font_sizes.get("h", 1.0),
        fs_b=font_sizes.get("b", 1.0),
        fs_s=font_sizes.get("s", 1.0),
    )

    # 카드별 색상 override / 그라데이션을 head 끝에 주입
    override = _build_override_css(card)
    if override:
        html = html.replace("</head>", f"{override}\n</head>", 1)

    return html


def _embed_images_as_b64(html: str, images_dir: Path) -> str:
    """HTML 내 /output/... 이미지 URL을 base64 데이터 URI로 인라인 치환."""
    import re, base64, mimetypes

    def to_data_uri(url: str) -> str | None:
        fname = url.split("/")[-1]
        p = images_dir / fname
        if not p.exists():
            return None
        mime = mimetypes.guess_type(str(p))[0] or "image/jpeg"
        b64 = base64.b64encode(p.read_bytes()).decode()
        return f"data:{mime};base64,{b64}"

    # CSS: url('/output/...') 또는 url("/output/...")
    def replace_css(m):
        uri = to_data_uri(m.group(1))
        return f"url('{uri}')" if uri else m.group(0)

    html = re.sub(r"url\(['\"]?(/output/[^'\"\)]+)['\"]?\)", replace_css, html)

    # img src="/output/..."
    def replace_src(m):
        uri = to_data_uri(m.group(1))
        return f'src="{uri}"' if uri else m.group(0)

    html = re.sub(r'src="(/output/[^"]+)"', replace_src, html)

    return html


def _resolve_card_images(card: dict, output_dir: Path) -> dict:
    """pptx_renderer 등 외부에서 file 경로가 필요할 때 사용."""
    card = dict(card)
    for key in ("image_url", "image_url2"):
        url = card.get(key, "")
        if url:
            fname = url.split("/")[-1]
            img_path = output_dir / "images" / fname
            if img_path.exists():
                card[key] = str(img_path)
    return card


def render_card_to_png(
    card: dict,
    style: str,
    account: str,
    total: int,
    output_path: Path,
    colors: dict | None = None,
    font_family: str | None = None,
    font_scale: float | None = None,
    images_dir: Path | None = None,
) -> Path:
    from playwright.sync_api import sync_playwright

    html = render_card_html(card, style, account, total, colors, font_family, font_scale)

    if images_dir:
        html = _embed_images_as_b64(html, images_dir)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1350})
        page.set_content(html, wait_until="networkidle", timeout=15000)
        page.screenshot(
            path=str(output_path),
            clip={"x": 0, "y": 0, "width": 1080, "height": 1350},
        )
        browser.close()
    return output_path


def render_all_cards(content: dict, output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    style = content.get("style", "style_b")
    account = content.get("account", "@care_ai")
    total = content.get("total", len(content.get("cards", [])))
    colors = content.get("colors")
    font_family = content.get("font_family")
    font_scale = content.get("font_scale")
    images_dir = output_dir / "images"
    paths = []
    for card in content.get("cards", []):
        idx = card.get("index", len(paths) + 1)
        out = output_dir / f"card_{idx:02d}.png"
        render_card_to_png(card, style, account, total, out,
                           colors, font_family, font_scale,
                           images_dir=images_dir)
        paths.append(out)
    return paths
