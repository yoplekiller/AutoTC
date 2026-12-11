"""
기획서 원문에서 예외 케이스·범위 밖 항목을 규칙으로 뽑는다 (2026-12-10, 품질 고도화 Phase 1a).

왜: 12-10 10개 측정에서 기획서가 정한 예외 케이스 중 TC가 있는 것은 60%(Claude 수작업 대조).
보완 단계 LLM이 요구사항을 "기능 3~5, 예외 2~3개"로 줄이면서 빠진 케이스는 뒤 단계에서 되살릴 수 없다.
LLM 요약을 거치지 않은 원문 목록이 있어야 (1) TC 단계에 그대로 넘기고 (2) 빠진 케이스를 코드로 셀 수 있다.

- 의미 해석은 하지 않는다. "예외/에러/오류/엣지" 제목 절의 번호 목록만 읽는다 — 그런 절이 없는 기획서는 빈 목록.
- 케이스마다 숫자·따옴표 문구(앵커)를 뽑아 둔다. 앵커만으로 커버 여부를 판정하는 방식은 12-10 출력으로
  시험해 보니 수작업 판정과 기획서별 2~6개씩 어긋났다(앵커 없는 케이스 136개 중 36개, 테스트 데이터 우연 일치).
  그래서 앵커는 판정이 아니라 "TC가 이 케이스를 인용했다면 숫자·문구가 실제로 들어 있는지" 검증에 쓴다(1b).
"""

import re
import unicodedata

_SECTION_PATTERN = re.compile(r"^(#{1,6})\s*(?:\d+(?:\.\d+)*\.?\s*)?(.+?)\s*$", re.M)
_EXCEPTION_TITLE = re.compile(r"예외|에러|오류|엣지|edge|exception", re.I)
_OUT_OF_SCOPE_TITLE = re.compile(r"범위\s*밖|범위\s*외|out\s*of\s*scope", re.I)
_NUMBERED_ITEM = re.compile(r"^\s*(\d+)[.)]\s+(.+?)\s*$")
_BULLET_ITEM = re.compile(r"^\s*[-*•]\s+(.+?)\s*$")
_OPEN_QUESTION = re.compile(r"확인\s*필요|미정|TBD", re.I)
_ARROW = re.compile(r"\s*(?:→|->|⇒)\s*")

_NUMBER = re.compile(r"[-−]?\d[\d,]*(?:\.\d+)?")
_QUOTE = re.compile(r"[\"“]([^\"“”]{2,}?)[\"”]|'([^']{2,}?)'")


def _sections(spec: str) -> list:
    """(제목, 본문) 목록. 제목 수준과 무관하게 다음 제목 전까지를 본문으로 본다."""
    matches = list(_SECTION_PATTERN.finditer(spec or ""))
    out = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(spec)
        out.append((m.group(2).strip(), spec[m.end():end]))
    return out


def normalize_number(raw: str) -> str:
    """'10,000' → '10000', '28.0' → '28', '−5' → '-5'."""
    v = raw.replace("−", "-").replace(",", "")
    if "." in v:
        v = v.rstrip("0").rstrip(".")
    return v


def extract_numbers(text: str) -> list:
    seen = []
    for m in _NUMBER.finditer(text or ""):
        v = normalize_number(m.group())
        if v not in seen:
            seen.append(v)
    return seen


def extract_quotes(text: str) -> list:
    return [(a or b) for a, b in _QUOTE.findall(text or "")]


def normalize_text(text: str) -> str:
    """대조용: NFKC 후 문자·숫자만 (find_unverified_requirements와 같은 방식)."""
    return "".join(ch for ch in unicodedata.normalize("NFKC", text or "") if ch.isalnum())


def extract_spec_cases(spec: str) -> list:
    """예외 절의 번호 목록 → [{case_id, number, text, input, expected, numbers, quotes, status, section}].

    status: SPECIFIED(기대 동작이 적혀 있음) / OPEN_QUESTION("확인 필요" 등 — 기대결과를 정하면 안 됨).
    """
    cases = []
    for title, body in _sections(spec):
        if not _EXCEPTION_TITLE.search(title):
            continue
        for line in body.splitlines():
            m = _NUMBERED_ITEM.match(line)
            if not m:
                continue
            number, text = int(m.group(1)), m.group(2)
            parts = _ARROW.split(text, maxsplit=1)
            input_part = parts[0]
            expected_part = parts[1] if len(parts) > 1 else ""
            cases.append({
                "case_id": f"EXC-{len(cases) + 1}",
                "number": number,
                "section": title,
                "text": text,
                "input": input_part,
                "expected": expected_part,
                "numbers": extract_numbers(text),
                "quotes": extract_quotes(text),
                "status": "OPEN_QUESTION" if _OPEN_QUESTION.search(expected_part or text) else "SPECIFIED",
            })
    return cases


def extract_out_of_scope(spec: str) -> list:
    """'범위 밖' 절의 목록 항목(번호·글머리표) 문자열. Phase 2 Scope Gate에서 쓴다."""
    items = []
    for title, body in _sections(spec):
        if not _OUT_OF_SCOPE_TITLE.search(title):
            continue
        for line in body.splitlines():
            m = _NUMBERED_ITEM.match(line) or _BULLET_ITEM.match(line)
            if m:
                items.append(m.groups()[-1])
    return items
