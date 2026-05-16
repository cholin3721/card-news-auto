from dataclasses import dataclass
from pathlib import Path
import re

@dataclass
class TemplateSpec:
    key: str
    name: str
    description: str
    background: str
    accent: str
    title_color: str
    body_color: str
    accent_color: str
    font_family: str
    title_size: int
    body_size: int
    layout: str


def parse_design_markdown(path: Path):
    text = path.read_text(encoding="utf-8")
    sections = re.split(r"^## ", text, flags=re.MULTILINE)
    templates = []

    for section in sections:
        section = section.strip()
        if not section:
            continue
        lines = section.splitlines()
        key = lines[0].strip()
        if key.lower().startswith("#") or key.lower() == "templates":
            continue
        props = {"key": key}
        for line in lines[1:]:
            if ":" not in line:
                continue
            name, value = line.split(":", 1)
            props[name.strip()] = value.strip()
        templates.append(TemplateSpec(
            key=props["key"],
            name=props.get("name", props["key"]),
            description=props.get("description", ""),
            background=props.get("background", "#FFFFFF"),
            accent=props.get("accent", "#000000"),
            title_color=props.get("title_color", "#222222"),
            body_color=props.get("body_color", "#333333"),
            accent_color=props.get("accent_color", "#000000"),
            font_family=props.get("font_family", "Arial"),
            title_size=int(props.get("title_size", 48)),
            body_size=int(props.get("body_size", 32)),
            layout=props.get("layout", "simple"),
        ))
    return templates
