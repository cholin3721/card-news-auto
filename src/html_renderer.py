from pathlib import Path
from jinja2 import Environment, FileSystemLoader

TEMPLATES_DIR = Path(__file__).parent / "card_templates"

_DEFAULT_COLORS = {
    "style_b": {"accent": "#C4622D", "bg": "#F4EFE6", "bar": "#2D1A0E"},
    "style_c": {"accent": "#4A7EFF", "bg": "#FFFFFF",  "bar": "#1A1A1A"},
    "style_a": {"accent": "#FF9500", "bg": "#1a1a2e",  "bar": "#0f3460"},
}

FONTS = {
    "Noto Sans KR": {
        "gf":  "Noto+Sans+KR:wght@400;500;700;900",
        "css": "'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif",
        "label": "Noto Sans KR (기본)",
    },
    "Black Han Sans": {
        "gf":  "Black+Han+Sans",
        "css": "'Black Han Sans', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif",
        "label": "Black Han Sans (강렬/임팩트)",
    },
    "Nanum Gothic": {
        "gf":  "Nanum+Gothic:wght@400;700;800",
        "css": "'Nanum Gothic', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif",
        "label": "Nanum Gothic (친근)",
    },
    "Nanum Myeongjo": {
        "gf":  "Nanum+Myeongjo:wght@400;700",
        "css": "'Nanum Myeongjo', 'Apple SD Gothic Neo', 'Malgun Gothic', serif",
        "label": "Nanum Myeongjo (명조/세련)",
    },
    "IBM Plex Sans KR": {
        "gf":  "IBM+Plex+Sans+KR:wght@400;500;700",
        "css": "'IBM Plex Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif",
        "label": "IBM Plex Sans KR (기술적)",
    },
    "Do Hyeon": {
        "gf":  "Do+Hyeon",
        "css": "'Do Hyeon', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif",
        "label": "Do Hyeon (둥글/캐주얼)",
    },
}

DEFAULT_FONT = "Noto Sans KR"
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

    return template.render(
        card=card,
        title_html=title_html,
        account=account,
        total=total,
        colors=resolved,
        font_gf=font_info["gf"],
        font_css=font_info["css"],
        font_scale=fs,
        fs_h=font_sizes.get("h", 1.0),
        fs_b=font_sizes.get("b", 1.0),
        fs_s=font_sizes.get("s", 1.0),
    )


def render_card_to_png(
    card: dict,
    style: str,
    account: str,
    total: int,
    output_path: Path,
    colors: dict | None = None,
    font_family: str | None = None,
    font_scale: float | None = None,
) -> Path:
    from playwright.sync_api import sync_playwright

    html = render_card_html(card, style, account, total, colors, font_family, font_scale)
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
    paths = []
    for card in content.get("cards", []):
        idx = card.get("index", len(paths) + 1)
        out = output_dir / f"card_{idx:02d}.png"
        render_card_to_png(card, style, account, total, out, colors, font_family, font_scale)
        paths.append(out)
    return paths
