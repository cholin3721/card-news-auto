import json
import re
import uuid
import zipfile
from datetime import datetime
from io import BytesIO
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, send_from_directory, send_file, jsonify

from src.ai_generator import generate_card_content
from src.web_search import search_topic, format_search_context
from src.html_renderer import render_all_cards, render_card_html, _resolve_colors, FONTS, DEFAULT_FONT, DEFAULT_FONT_SCALE
from src.pptx_renderer import render_pptx, render_pptx_editable

ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_BASE = BASE_DIR / "output"

app = Flask(__name__)
app.secret_key = "care-news-auto-2024"


def _content_path(sid: str) -> Path:
    return OUTPUT_BASE / sid / "content.json"


def _load_content(sid: str) -> dict | None:
    path = _content_path(sid)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def _save_content(sid: str, content: dict) -> None:
    path = _content_path(sid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")


def _get_png_paths(sid: str, content: dict) -> dict[int, str]:
    out_dir = OUTPUT_BASE / sid
    result = {}
    for card in content.get("cards", []):
        idx = card.get("index", 0)
        p = out_dir / f"card_{idx:02d}.png"
        if p.exists():
            result[idx] = f"{sid}/card_{idx:02d}.png"
    return result


def _append_cta_card(content: dict) -> dict:
    cards = content.get("cards", [])
    new_idx = len(cards) + 1
    cards.append({
        "index": new_idx,
        "type": "cta",
        "tag": "FOLLOW",
        "title": "더 많은 꿀팁이\n궁금하다면?",
        "accent": "꿀팁",
        "subtitle": "팔로우하고 매일 업데이트되는 정보를 놓치지 마세요!",
        "cta_text": "팔로우 & 저장",
    })
    content["cards"] = cards
    content["total"] = len(cards)
    return content


def _zip_filename(content: dict) -> str:
    date = datetime.now().strftime("%Y%m%d")
    topic = content.get("topic", "카드뉴스")
    slug = re.sub(r'[\\/:*?"<>|\s]+', "_", topic)[:24].strip("_")
    return f"{date}_{slug}.zip"


_TYPE_DEFAULTS: dict[str, dict] = {
    "text_cover":    {"tag": "TREND", "top_subtitle": "", "highlight_label": "", "title": "", "accent": "", "subtitle": "", "source": ""},
    "photo_cover":   {"tag": "TREND", "title": "", "accent": "", "subtitle": "", "source": ""},
    "photo_content": {"tag": "TREND", "title": "", "accent": "", "body_text": "", "source": ""},
    "photo_dual":    {"tag": "INSIGHT", "title": "", "accent": "", "insight_emoji": "💡", "insight_label": "", "body_text": "", "source": ""},
    "photo_mixed":   {"tag": "POINT", "title": "", "accent": "", "body_text": "", "source": ""},
    "cta":           {"tag": "FOLLOW", "title": "", "accent": "", "subtitle": "", "cta_text": "팔로우 & 저장"},
    "cover":         {"tag": "", "title": "", "accent": "", "subtitle": "", "teaser": ""},
    "tip":           {"title": "", "tip_number": "01", "tip_content": "", "tip_example": "", "teaser": ""},
    "comparison":    {"title": "", "error_label": "흔한 오해들", "errors": [], "solution_label": "사실은", "solution_highlight": "", "solution_body": "", "teaser": ""},
}


def _reindex_cards(cards: list) -> list:
    for i, card in enumerate(cards, 1):
        card["index"] = i
    return cards


@app.route("/output/<path:filename>")
def output_file(filename):
    return send_from_directory(OUTPUT_BASE, filename)


@app.route("/", methods=["GET", "POST"])
def index():
    error = None
    if request.method == "POST":
        topic = request.form.get("topic", "").strip()
        source_text = request.form.get("source_text", "").strip()
        style = request.form.get("style", "style_b")
        account = request.form.get("account", "@care_ai").strip() or "@care_ai"
        count_raw = request.form.get("count", "").strip()
        tl_raw = request.form.get("text_length", "60").strip()
        text_length = int(tl_raw) if tl_raw.isdigit() else 60
        use_search = request.form.get("use_search") == "on"

        if not topic and not source_text:
            error = "주제 또는 소스 내용을 입력해주세요."
        else:
            count = int(count_raw) if count_raw.isdigit() else None

            search_context = ""
            if use_search and topic:
                results = search_topic(topic)
                search_context = format_search_context(results)

            effective_topic = topic or source_text[:60]
            content = generate_card_content(
                topic=effective_topic,
                count=count,
                style=style,
                source_text=source_text,
                search_context=search_context,
                account=account,
                text_length=text_length,
            )
            content["topic"] = effective_topic
            _append_cta_card(content)

            sid = uuid.uuid4().hex
            _save_content(sid, content)
            return redirect(url_for("editor", sid=sid))

    return render_template("index.html", error=error)


@app.route("/editor/<sid>", methods=["GET"])
def editor(sid):
    content = _load_content(sid)
    if not content:
        return redirect(url_for("index"))
    png_paths = _get_png_paths(sid, content)
    style = content.get("style", "style_b")
    current_colors = _resolve_colors(style, content.get("colors"))
    font_scale = content.get("font_scale", DEFAULT_FONT_SCALE)
    font_family = content.get("font_family", DEFAULT_FONT)
    return render_template(
        "editor.html",
        content=content, sid=sid, png_paths=png_paths,
        current_colors=current_colors,
        font_scale=font_scale, font_family=font_family, fonts=FONTS,
    )


@app.route("/render/<sid>", methods=["POST"])
def render(sid):
    content = _load_content(sid)
    if not content:
        return redirect(url_for("index"))
    render_all_cards(content, OUTPUT_BASE / sid)
    return redirect(url_for("editor", sid=sid))


@app.route("/download/<sid>")
def download(sid):
    out_dir = OUTPUT_BASE / sid
    pngs = sorted(out_dir.glob("card_*.png"))
    if not pngs:
        return redirect(url_for("editor", sid=sid))
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for png in pngs:
            zf.write(png, png.name)
    buf.seek(0)
    content = _load_content(sid) or {}
    return send_file(buf, mimetype="application/zip", as_attachment=True, download_name=_zip_filename(content))


# ── JSON API routes ──────────────────────────────────────────────────────────

@app.route("/api/preview/<sid>/<int:idx>")
def api_preview(sid, idx):
    content = _load_content(sid)
    if not content:
        return "Not found", 404
    cards = content.get("cards", [])
    card = next((c for c in cards if c.get("index") == idx), None)
    if not card:
        return "Card not found", 404
    html = render_card_html(
        card,
        content.get("style", "style_b"),
        content.get("account", "@care_ai"),
        content.get("total", len(cards)),
        content.get("colors"),
        font_family=content.get("font_family"),
        font_scale=content.get("font_scale"),
    )
    return html, 200, {"Content-Type": "text/html; charset=utf-8"}


@app.route("/api/content/<sid>", methods=["POST"])
def api_save_content(sid):
    content = _load_content(sid)
    if not content:
        return jsonify({"error": "not found"}), 404
    data = request.get_json(force=True) or {}

    if "colors" in data:
        content["colors"] = {k: v for k, v in data["colors"].items() if v}

    if "card" in data:
        card_data = data["card"]
        card_idx = card_data.get("index")
        for i, c in enumerate(content.get("cards", [])):
            if c.get("index") == card_idx:
                # region_colors / bg_gradient 가 빈 dict 면 제거(override 끔)
                if "region_colors" in card_data and not card_data["region_colors"]:
                    card_data.pop("region_colors")
                    content["cards"][i].pop("region_colors", None)
                if "bg_gradient" in card_data and not card_data["bg_gradient"]:
                    card_data.pop("bg_gradient")
                    content["cards"][i].pop("bg_gradient", None)
                content["cards"][i].update(card_data)
                break

    if "account" in data:
        content["account"] = data["account"]
    if "style" in data:
        content["style"] = data["style"]
    if "font_family" in data:
        content["font_family"] = data["font_family"]
    if "font_scale" in data:
        try:
            content["font_scale"] = float(data["font_scale"])
        except (TypeError, ValueError):
            pass

    _save_content(sid, content)
    return jsonify({"ok": True})


@app.route("/api/add_card/<sid>", methods=["POST"])
def api_add_card(sid):
    content = _load_content(sid)
    if not content:
        return jsonify({"error": "not found"}), 404
    data = request.get_json(force=True) or {}
    card_type = data.get("type", "tip")
    cards = content.get("cards", [])
    new_idx = len(cards) + 1

    if card_type == "comparison":
        new_card = {
            "index": new_idx, "type": "comparison",
            "title": "새 비교 카드", "error_label": "흔한 오해들",
            "errors": ["오해 1", "오해 2"], "solution_label": "사실은",
            "solution_highlight": "핵심 내용", "solution_body": "설명 내용을 입력하세요.",
            "teaser": "계속 읽어보세요",
        }
    elif card_type == "photo_content":
        new_card = {
            "index": new_idx, "type": "photo_content",
            "tag": "TREND", "title": "소제목을 입력하세요", "accent": "",
            "body_text": "본문 내용을 입력하세요.", "source": "",
        }
    elif card_type == "photo_dual":
        new_card = {
            "index": new_idx, "type": "photo_dual",
            "tag": "INSIGHT", "title": "소제목을 입력하세요", "accent": "",
            "insight_emoji": "💡", "insight_label": "핵심 인사이트",
            "body_text": "본문 내용을 입력하세요.", "source": "",
        }
    elif card_type == "photo_mixed":
        new_card = {
            "index": new_idx, "type": "photo_mixed",
            "tag": "POINT", "title": "소제목을 입력하세요", "accent": "",
            "body_text": "설명 내용을 입력하세요.", "source": "",
        }
    elif card_type == "text_cover":
        new_card = {
            "index": new_idx, "type": "text_cover",
            "tag": "TREND", "top_subtitle": "오늘의 주제를 소개합니다",
            "highlight_label": "지금 바로 시작!", "title": "제목을\n입력하세요", "accent": "",
            "subtitle": "부제목을 입력하세요.", "source": "",
        }
    elif card_type == "photo_cover":
        new_card = {
            "index": new_idx, "type": "photo_cover",
            "tag": "TREND", "title": "제목을\n입력하세요", "accent": "",
            "subtitle": "부제목을 입력하세요.", "source": "",
        }
    elif card_type == "cta":
        new_card = {
            "index": new_idx, "type": "cta",
            "tag": "FOLLOW", "title": "더 많은 내용이\n궁금하다면?", "accent": "",
            "subtitle": "팔로우하고 최신 정보를 받아보세요!", "cta_text": "팔로우 & 저장",
        }
    else:
        new_card = {
            "index": new_idx, "type": "tip",
            "title": "새 팁", "tip_number": f"{new_idx - 1:02d}",
            "tip_content": "팁 내용을 입력하세요.", "tip_example": "",
            "teaser": "다음 내용도 확인하세요",
        }

    cards.append(new_card)
    content["cards"] = cards
    content["total"] = len(cards)
    _save_content(sid, content)
    return jsonify({"ok": True, "index": new_idx})


@app.route("/api/delete_card/<sid>/<int:idx>", methods=["POST"])
def api_delete_card(sid, idx):
    content = _load_content(sid)
    if not content:
        return jsonify({"error": "not found"}), 404
    cards = [c for c in content.get("cards", []) if c.get("index") != idx]
    _reindex_cards(cards)
    content["cards"] = cards
    content["total"] = len(cards)
    _save_content(sid, content)
    return jsonify({"ok": True})


@app.route("/api/upload_image/<sid>/<int:idx>", methods=["POST"])
def api_upload_image(sid, idx):
    content = _load_content(sid)
    if not content:
        return jsonify({"error": "not found"}), 404
    file = request.files.get("image")
    if not file or not file.filename:
        return jsonify({"error": "no file"}), 400
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        return jsonify({"error": "invalid type"}), 400

    slot = request.form.get("slot", "1")
    images_dir = OUTPUT_BASE / sid / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    suffix = "_2" if slot == "2" else ""
    filename = f"card_{idx:02d}{suffix}{ext}"
    file.save(images_dir / filename)

    image_url = f"/output/{sid}/images/{filename}"
    field = "image_url2" if slot == "2" else "image_url"
    for i, c in enumerate(content.get("cards", [])):
        if c.get("index") == idx:
            content["cards"][i][field] = image_url
            break
    _save_content(sid, content)
    return jsonify({"ok": True, "image_url": image_url})


@app.route("/download_pptx/<sid>")
def download_pptx(sid):
    content = _load_content(sid)
    if not content:
        return redirect(url_for("editor", sid=sid))
    out_dir = OUTPUT_BASE / sid
    pptx_path = render_pptx(content, out_dir)
    date = datetime.now().strftime("%Y%m%d")
    topic = content.get("topic", "카드뉴스")
    slug = re.sub(r'[\\/:*?"<>|\s]+', "_", topic)[:24].strip("_")
    return send_file(
        pptx_path, mimetype="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        as_attachment=True, download_name=f"{date}_{slug}.pptx"
    )


@app.route("/download_pptx_edit/<sid>")
def download_pptx_edit(sid):
    content = _load_content(sid)
    if not content:
        return redirect(url_for("editor", sid=sid))
    out_dir = OUTPUT_BASE / sid
    pptx_path = render_pptx_editable(content, out_dir)
    date = datetime.now().strftime("%Y%m%d")
    topic = content.get("topic", "카드뉴스")
    slug = re.sub(r'[\\/:*?"<>|\s]+', "_", topic)[:24].strip("_")
    return send_file(
        pptx_path, mimetype="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        as_attachment=True, download_name=f"{date}_{slug}_편집용.pptx"
    )


@app.route("/api/change_type/<sid>/<int:idx>", methods=["POST"])
def api_change_type(sid, idx):
    content = _load_content(sid)
    if not content:
        return jsonify({"error": "not found"}), 404
    new_type = (request.get_json(force=True) or {}).get("type")
    if not new_type or new_type not in _TYPE_DEFAULTS:
        return jsonify({"error": "invalid type"}), 400
    for i, c in enumerate(content.get("cards", [])):
        if c.get("index") == idx:
            c["type"] = new_type
            for k, v in _TYPE_DEFAULTS[new_type].items():
                if k not in c:
                    c[k] = v
            content["cards"][i] = c
            break
    _save_content(sid, content)
    return jsonify({"ok": True})


@app.route("/api/reorder/<sid>", methods=["POST"])
def api_reorder(sid):
    content = _load_content(sid)
    if not content:
        return jsonify({"error": "not found"}), 404
    new_order = (request.get_json(force=True) or {}).get("order", [])
    cards_by_idx = {c["index"]: c for c in content.get("cards", [])}
    reordered = [cards_by_idx[i] for i in new_order if i in cards_by_idx]
    _reindex_cards(reordered)
    content["cards"] = reordered
    _save_content(sid, content)
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(debug=True)
