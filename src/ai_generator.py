import json
import os
import re
from dotenv import load_dotenv

load_dotenv()

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:
    genai = None
    genai_types = None

MODEL = "gemini-2.5-flash"

def _build_schema_e(tl: int) -> str:
    """style_e (포토 카드뉴스) 전용 스키마. 6가지 카드 타입 모두 포함."""
    sub_lo,  sub_hi  = int(tl * 0.4), int(tl * 0.7)
    body_lo, body_hi = int(tl * 0.8), int(tl * 1.2)
    desc_lo, desc_hi = int(tl * 0.5), int(tl * 0.8)
    return f"""
{{
  "style": "style_e",
  "account": "@계정명",
  "total": 숫자,
  "cards": [
    {{
      "index": 1,
      "type": "text_cover",
      "tag": "카테고리 태그 (8자 이내, 예: TREND / AI활용)",
      "top_subtitle": "우측 상단 보조 텍스트 ({sub_lo}~{sub_hi}자, 짧은 소개 문구)",
      "highlight_label": "강조 레이블 (6~12자, 예: 지금 바로 시작!)",
      "title": "메인 제목 (10~20자, \\\\n으로 줄바꿈, 임팩트 있게)",
      "accent": "강조 단어 (title 안에 포함된 단어 하나)",
      "subtitle": "부제목 ({sub_lo}~{sub_hi}자)",
      "source": "출처 (선택, 없으면 빈 문자열)"
    }},
    {{
      "index": 2,
      "type": "photo_content",
      "tag": "TREND",
      "title": "소제목 (10~18자)",
      "accent": "강조 단어",
      "body_text": "본문 ({body_lo}~{body_hi}자, 구체적이고 읽기 쉽게, 줄바꿈 \\\\n 활용)",
      "source": "출처 (선택)"
    }},
    {{
      "index": 3,
      "type": "photo_dual",
      "tag": "INSIGHT",
      "title": "소제목 (10~18자)",
      "accent": "강조 단어",
      "insight_emoji": "이모지 하나 (예: 💡 / 📌 / ✅)",
      "insight_label": "인사이트 레이블 (6~12자)",
      "body_text": "본문 ({body_lo}~{body_hi}자, 두 사진을 연결하는 내용)",
      "source": "출처 (선택)"
    }},
    {{
      "index": 4,
      "type": "photo_mixed",
      "tag": "POINT",
      "title": "소제목 (10~18자)",
      "accent": "강조 단어",
      "body_text": "설명 ({desc_lo}~{desc_hi}자)",
      "source": "출처 (선택)"
    }},
    {{
      "index": 5,
      "type": "photo_cover",
      "tag": "카테고리 태그",
      "title": "제목 (10~20자, \\\\n으로 줄바꿈)",
      "accent": "강조 단어",
      "subtitle": "부제목 ({sub_lo}~{sub_hi}자)",
      "source": "출처 (선택)"
    }},
    {{
      "index": 6,
      "type": "cta",
      "tag": "FOLLOW",
      "title": "CTA 제목 (10~18자, \\\\n 가능)",
      "accent": "강조 단어",
      "subtitle": "부제목 ({sub_lo}~{sub_hi}자)",
      "cta_text": "행동 유도 문구 (예: 팔로우 & 저장)"
    }}
  ]
}}
"""


def _build_schema(tl: int) -> str:
    """tl = 본문 목표 글자수. 각 필드 범위를 비례 계산."""
    body_lo, body_hi   = int(tl * 0.8),  int(tl * 1.2)
    sub_lo,  sub_hi    = int(tl * 0.35), int(tl * 0.6)
    ex_lo,   ex_hi     = int(tl * 0.45), int(tl * 0.7)
    err_lo,  err_hi    = int(tl * 0.35), int(tl * 0.55)
    hl_lo,   hl_hi     = int(tl * 0.45), int(tl * 0.7)
    tsr_lo,  tsr_hi    = int(tl * 0.2),  int(tl * 0.35)
    return f"""
{{
  "style": "style_b",
  "account": "@계정명",
  "total": 숫자,
  "cards": [
    {{
      "index": 1,
      "type": "cover",
      "tag": "카테고리 태그 (10자 이내)",
      "title": "제목 (줄바꿈은\\\\n 사용, 최대 3줄, 합계 12~20자)",
      "accent": "강조할 단어 하나 (title 안에 포함된 단어)",
      "subtitle": "부제목 ({sub_lo}~{sub_hi}자, 주제를 구체적으로 설명)",
      "teaser": "하단 바 티저 ({tsr_lo}~{tsr_hi}자)"
    }},
    {{
      "index": 2,
      "type": "tip",
      "title": "카드 제목 (10~18자, \\\\n으로 줄바꿈 가능)",
      "tip_number": "01",
      "tip_content": "팁 본문 설명 ({body_lo}~{body_hi}자, 방법과 이유를 구체적으로)",
      "tip_example": "예시 또는 보충 설명 ({ex_lo}~{ex_hi}자)",
      "teaser": "하단 바 티저 ({tsr_lo}~{tsr_hi}자)"
    }},
    {{
      "index": 3,
      "type": "comparison",
      "title": "카드 제목 (10~18자)",
      "error_label": "오해/문제 레이블 (예: 흔한 오해들)",
      "errors": ["오해 항목 1 ({err_lo}~{err_hi}자)", "오해 항목 2 ({err_lo}~{err_hi}자)", "오해 항목 3 ({err_lo}~{err_hi}자)"],
      "solution_label": "해결/사실 레이블 (예: 진짜 원인)",
      "solution_highlight": "핵심 문장 ({hl_lo}~{hl_hi}자)",
      "solution_body": "상세 설명 ({body_lo}~{body_hi}자, 근거와 맥락 포함)",
      "teaser": "하단 바 티저 ({tsr_lo}~{tsr_hi}자)"
    }}
  ]
}}
"""


def _fallback_content(topic: str, count: int, style: str, account: str) -> dict:
    cards = [{
        "index": 1,
        "type": "cover",
        "tag": "AI 활용",
        "title": topic[:15] if len(topic) <= 15 else topic[:12] + "...",
        "accent": "",
        "subtitle": "AI를 활용한 스마트한 대학생활",
        "teaser": "지금 바로 시작해보세요",
    }]
    for i in range(2, count + 1):
        cards.append({
            "index": i,
            "type": "tip",
            "title": f"방법 {i - 1}",
            "tip_number": f"{i - 1:02d}",
            "tip_content": f"{topic}에 대한 활용 팁 {i - 1}입니다.",
            "tip_example": "",
            "teaser": "다음 내용도 확인하세요",
        })
    return {"style": style, "account": account, "total": count, "cards": cards}


def generate_card_content(
    topic: str,
    count: int | None,
    style: str,
    source_text: str = "",
    search_context: str = "",
    account: str = "@care_ai",
    text_length: int = 60,
) -> dict:
    if genai is None:
        return _fallback_content(topic, count or 5, style, account)

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return _fallback_content(topic, count or 5, style, account)

    client = genai.Client(api_key=api_key)

    count_instruction = (
        f"{count}장으로 구성해줘." if count
        else "주제의 깊이에 맞게 적절한 장수(3~8장)를 판단해서 구성해줘."
    )

    context_section = ""
    if search_context:
        context_section += f"\n\n[검색된 최신 정보]\n{search_context}"
    if source_text:
        context_section += f"\n\n[사용자 제공 소스]\n{source_text}"

    schema = _build_schema_e(text_length) if style == "style_e" else _build_schema(text_length)
    prompt = f"""인스타그램 카드뉴스를 만들어줘.

주제: {topic}
스타일: {style}
계정명: {account}
{count_instruction}{context_section}

아래 JSON 스키마 형식으로만 응답해. (다른 텍스트 없이, 마크다운 코드블록 없이)

{schema}

중요 규칙:
- accent 단어는 반드시 title 안에 포함된 단어
- title은 \\n으로 줄바꿈 표시 (예: "절약하는\\n5가지 방법")
- 주제에 충실하게, 주제 그 자체의 내용으로 카드를 구성할 것
- 인스타그램 카드뉴스답게 임팩트 있게, 본문 내용은 충분히 구체적으로
- 첫 번째 카드는 반드시 cover 타입
- cover 다음엔 tip 또는 comparison 타입 혼합
- 한국어로 작성
- JSON만 출력

할루시네이션 방지 규칙 (반드시 준수):
- 실제로 확인되지 않은 수치, 통계, 연구 결과를 만들어서 쓰지 말 것
- "네이버 블로그에 올렸다", "실제로 해봤다", "○○에서 발표했다" 같은 구체적 출처를 지어내지 말 것
- 특정 날짜, 기관명, 인물명을 근거 없이 사용하지 말 것
- 확실하지 않은 정보는 "~로 알려져 있다", "~하는 경우가 많다" 같은 일반적 표현으로 완화할 것
- 소스 텍스트나 검색 결과가 있으면 그 내용에 근거해서 작성, 없으면 일반적으로 알려진 사실만 사용"""

    try:
        response = client.models.generate_content(model=MODEL, contents=prompt)
        text = response.text.strip()
        json_match = re.search(r"\{[\s\S]+\}", text)
        if json_match:
            text = json_match.group()
        data = json.loads(text)
        data["account"] = account
        if "total" not in data:
            data["total"] = len(data.get("cards", []))
        return data
    except Exception:
        return _fallback_content(topic, count or 5, style, account)
