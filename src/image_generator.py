from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from .card_template import TemplateSpec
import re

OUTPUT_SIZE = (1080, 1350)
PADDING = 80
LINE_SPACING = 12


def _load_font(size: int):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _parse_gradient(value: str):
    match = re.match(r"linear-gradient\(([^,]+),\s*([^\)]+)\)", value)
    if not match:
        return None
    start = match.group(1).strip().lstrip("#")
    end = match.group(2).strip().lstrip("#")
    try:
        start_rgb = tuple(int(start[i:i+2], 16) for i in (0, 2, 4))
        end_rgb = tuple(int(end[i:i+2], 16) for i in (0, 2, 4))
        return start_rgb, end_rgb
    except ValueError:
        return None


def _draw_text_with_wrap(draw, text, font, x, y, max_width, fill):
    words = text.split()
    if not words:
        return y
    lines = []
    current = words[0]
    for word in words[1:]:
        test = f"{current} {word}"
        if draw.textlength(test, font=font) <= max_width:
            current = test
        else:
            lines.append(current)
            current = word
    lines.append(current)

    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += font.size + LINE_SPACING
    return y


def _create_background(template: TemplateSpec):
    if template.background.startswith("linear-gradient"):
        colors = _parse_gradient(template.background)
        if colors:
            start_rgb, end_rgb = colors
            gradient = Image.new("RGB", OUTPUT_SIZE)
            for y in range(OUTPUT_SIZE[1]):
                ratio = y / (OUTPUT_SIZE[1] - 1)
                pixel = tuple(
                    int(start_rgb[i] * (1 - ratio) + end_rgb[i] * ratio)
                    for i in range(3)
                )
                ImageDraw.Draw(gradient).line([(0, y), (OUTPUT_SIZE[0], y)], fill=pixel)
            return gradient
    try:
        return Image.new("RGB", OUTPUT_SIZE, template.background)
    except ValueError:
        return Image.new("RGB", OUTPUT_SIZE, "#FFFFFF")


def generate_card_image(title: str, lines: list[str], template: TemplateSpec, output_path: Path, card_number: int | None = None, total_cards: int | None = None):
    image = _create_background(template)
    draw = ImageDraw.Draw(image)
    title_font = _load_font(template.title_size)
    body_font = _load_font(template.body_size)

    if template.layout == "numbered" and card_number is not None and total_cards is not None:
        badge_text = f"{card_number}/{total_cards}"
        badge_font = _load_font(int(template.body_size * 0.9))
        try:
            bbox = badge_font.getbbox(badge_text)
            badge_size = (bbox[2] - bbox[0], bbox[3] - bbox[1])
        except AttributeError:
            badge_size = badge_font.getsize(badge_text)
        badge_padding = 18
        badge_box = [OUTPUT_SIZE[0] - PADDING - badge_size[0] - badge_padding * 2,
                     PADDING,
                     OUTPUT_SIZE[0] - PADDING,
                     PADDING + badge_size[1] + badge_padding * 2]
        draw.rounded_rectangle(badge_box, radius=24, fill=template.accent_color)
        draw.text((badge_box[0] + badge_padding, badge_box[1] + badge_padding), badge_text, font=badge_font, fill=template.title_color)

    title_y = PADDING
    draw.text((PADDING, title_y), title, font=title_font, fill=template.title_color)
    title_y += title_font.size + LINE_SPACING * 2

    if template.layout == "bold_line":
        line_bar = [PADDING, title_y, OUTPUT_SIZE[0] - PADDING, title_y + 8]
        draw.rectangle(line_bar, fill=template.accent_color)
        title_y += 24

    body_x = PADDING
    body_width = OUTPUT_SIZE[0] - PADDING * 2
    y = title_y
    for line in lines:
        y = _draw_text_with_wrap(draw, line, body_font, body_x, y, body_width, fill=template.body_color)
        y += LINE_SPACING

    accent_y = OUTPUT_SIZE[1] - PADDING - body_font.size
    draw.rectangle([PADDING, accent_y, PADDING + 160, accent_y + 12], fill=template.accent_color)
    image.save(output_path, format="PNG")
    return output_path


def generate_multiple_cards(title: str, content_lines: list[str], template: TemplateSpec, count: int, output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    total_cards = min(count, len(content_lines))
    for idx in range(total_cards):
        line_text = content_lines[idx]
        card_title = title if idx == 0 else f"{title}"
        path = output_dir / f"card_{idx+1}.png"
        generate_card_image(card_title, [line_text], template, path, card_number=idx + 1, total_cards=total_cards)
        paths.append(path)
    return paths
