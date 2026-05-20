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
    """style_e 카드 타입 라이브러리. AI가 직접 기획하도록 각 타입의 용도와 필드를 설명."""
    sub_lo,  sub_hi  = int(tl * 0.4), int(tl * 0.7)
    body_lo, body_hi = int(tl * 0.8), int(tl * 1.2)
    desc_lo, desc_hi = int(tl * 0.5), int(tl * 0.8)
    return f"""## 사용 가능한 카드 타입

### text_cover (텍스트 커버)
용도: 텍스트 중심 커버. 사진 없이 강렬한 제목으로 시선을 끌 때. 정보성·트렌드 주제에 적합.
위치: 반드시 첫 번째 카드 (photo_cover 대신 선택 가능)
{{
  "index": 1, "type": "text_cover",
  "tag": "카테고리 태그 (8자 이내, 예: TREND / AI활용 / 건강)",
  "top_subtitle": "우측 상단 보조 텍스트 ({sub_lo}~{sub_hi}자, 짧은 소개 문구)",
  "highlight_label": "강조 레이블 (6~12자, 예: 지금 바로 시작!)",
  "title": "메인 제목 (10~20자, \\\\n으로 줄바꿈, 임팩트 있게)",
  "accent": "title 안의 강조 단어 하나",
  "subtitle": "부제목 ({sub_lo}~{sub_hi}자)",
  "source": "출처 (없으면 빈 문자열)"
}}

### photo_cover (사진 커버)
용도: 사진 배경 커버. 비주얼이 강한 주제, 감성적·라이프스타일 톤에 적합.
위치: 반드시 첫 번째 카드 (text_cover 대신 선택 가능)
{{
  "index": 1, "type": "photo_cover",
  "tag": "카테고리 태그 (8자 이내)",
  "title": "메인 제목 (10~20자, \\\\n으로 줄바꿈)",
  "accent": "title 안의 강조 단어 하나",
  "subtitle": "부제목 ({sub_lo}~{sub_hi}자)",
  "source": "출처 (없으면 빈 문자열)"
}}

### photo_content (사진+본문)
용도: 사진 1장과 본문 텍스트. 하나의 핵심 정보·팁·단계를 설명할 때.
위치: 중간 카드 (첫 번째·마지막 제외)
{{
  "index": N, "type": "photo_content",
  "tag": "소카테고리 태그 (8자 이내)",
  "title": "소제목 (10~18자)",
  "accent": "title 안의 강조 단어",
  "body_text": "본문 ({body_lo}~{body_hi}자, \\\\n으로 줄바꿈 활용)",
  "source": "출처 (없으면 빈 문자열)"
}}

### photo_dual (사진 2장+인사이트)
용도: 사진 2장 나란히 배치. 전후 비교, 두 사례 대조, 원인·결과 구조 설명에 적합.
위치: 중간 카드 (첫 번째·마지막 제외)
{{
  "index": N, "type": "photo_dual",
  "tag": "소카테고리 태그 (8자 이내)",
  "title": "소제목 (10~18자)",
  "accent": "title 안의 강조 단어",
  "insight_emoji": "이모지 하나 (예: 💡 📌 ✅ 🔥)",
  "insight_label": "인사이트 레이블 (6~12자)",
  "body_text": "본문 ({body_lo}~{body_hi}자, 두 사진을 연결하는 내용)",
  "source": "출처 (없으면 빈 문자열)"
}}

### photo_mixed (혼합 레이아웃)
용도: 큰 사진 1장+작은 사진 1장 혼합. 임팩트 있는 포인트 하나를 시각적으로 강조.
위치: 중간 카드 (첫 번째·마지막 제외)
{{
  "index": N, "type": "photo_mixed",
  "tag": "소카테고리 태그 (8자 이내)",
  "title": "소제목 (10~18자)",
  "accent": "title 안의 강조 단어",
  "body_text": "설명 ({desc_lo}~{desc_hi}자)",
  "source": "출처 (없으면 빈 문자열)"
}}

### cta (행동 유도)
용도: 마지막 카드. 팔로우·저장 유도. 반드시 마지막에 위치.
위치: 반드시 마지막 카드
{{
  "index": N, "type": "cta",
  "tag": "FOLLOW",
  "title": "CTA 제목 (10~18자, \\\\n 가능)",
  "accent": "title 안의 강조 단어",
  "subtitle": "부제목 ({sub_lo}~{sub_hi}자)",
  "cta_text": "행동 유도 문구 (예: 팔로우 & 저장)"
}}

## 출력 JSON 형식
{{
  "style": "style_e",
  "account": "@계정명",
  "total": 카드 총 장수,
  "cards": [ ...위 타입 중에서 골라 배열... ]
}}"""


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

    context_section = ""
    if search_context:
        context_section += f"\n\n[검색된 최신 정보]\n{search_context}"
    if source_text:
        context_section += f"\n\n[사용자 제공 소스]\n{source_text}"

    if style == "style_e":
        schema = _build_schema_e(text_length)
        if count:
            middle = count - 2
            count_instruction = (
                f"총 {count}장으로 구성해줘. "
                f"첫 번째 카드는 커버(text_cover 또는 photo_cover 중 선택), "
                f"마지막 카드는 cta, "
                f"나머지 중간 {middle}장은 photo_content·photo_dual·photo_mixed 중에서 "
                f"내용에 맞게 자유롭게 선택해서 기획해줘."
            )
        else:
            count_instruction = (
                "총 장수는 주제의 깊이와 전달할 내용의 양에 맞게 네가 직접 판단해줘. "
                "첫 번째 카드는 커버(text_cover 또는 photo_cover 중 선택), "
                "마지막 카드는 cta, "
                "중간 카드는 photo_content·photo_dual·photo_mixed 중에서 "
                "각 카드에서 전달할 내용을 먼저 기획하고 그에 맞는 타입을 골라줘."
            )
        prompt = f"""인스타그램 카드뉴스를 기획하고 제작해줘.

주제: {topic}
스타일: style_e (포토 카드뉴스)
계정명: {account}
{count_instruction}{context_section}

## 기획 지침
각 카드마다 "이 카드에서 무엇을 전달할지"를 먼저 결정하고, 그 내용에 가장 적합한 타입을 선택해줘.
- 단순 정보 설명 → photo_content
- 두 가지를 비교하거나 대조할 내용 → photo_dual
- 하나의 포인트를 강하게 강조 → photo_mixed
- 커버: 주제 분위기가 정보성·실용적이면 text_cover, 감성적·비주얼이면 photo_cover

{schema}

## 출력 규칙
- JSON만 출력 (마크다운 코드블록 없이, 설명 텍스트 없이)
- accent 단어는 반드시 해당 카드의 title 안에 포함된 단어
- title 줄바꿈은 \\n 사용 (예: "절약하는\\n5가지 방법")
- 주제에 충실하게, 본문 내용은 구체적이고 실용적으로
- 한국어로 작성

## 할루시네이션 방지 규칙
- 확인되지 않은 수치·통계·연구 결과를 만들어 쓰지 말 것
- 구체적 출처(기관명, 날짜, 인물명)를 근거 없이 사용하지 말 것
- 불확실한 정보는 "~로 알려져 있다", "~하는 경우가 많다"로 완화
- 소스/검색 결과가 있으면 그 내용에 근거, 없으면 일반적 사실만 사용"""
    else:
        schema = _build_schema(text_length)
        count_instruction = (
            f"{count}장으로 구성해줘." if count
            else "주제의 깊이에 맞게 적절한 장수(3~8장)를 판단해서 구성해줘."
        )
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
