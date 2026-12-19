"""인스타 캡션·해시태그 검사.

- 해시태그는 인스타 공식 상한(게시물당 5개, 2025-12 발표)에 맞춰 역할별 정확히 5개
  (상호·장소 이름 / 지역 / 카테고리 / 니치 / 브랜드)만 받고, 캡션 본문에는 해시태그를 쓰지 않게 합니다.
- 협찬 글은 앞 두 줄 안에 협찬 표기가 없거나 '내돈내산'이 있으면 거부합니다.
- 과장 후킹·AI 티 상투어는 경고만 합니다(외부 발행이 아니라 로컬 저장이므로).
"""

from __future__ import annotations

import re
import unicodedata

HASHTAG_ROLES: tuple[tuple[str, str], ...] = (
    ("name", "상호·장소 이름"),
    ("region", "지역·장소"),
    ("category", "카테고리"),
    ("niche", "니치"),
    ("brand", "브랜드"),
)
MAX_CAPTION_CHARS = 2200          # 인스타 캡션 최대 길이(해시태그 포함)
_TAG_RE = re.compile(r"^#[0-9A-Za-z가-힣_]{1,40}$")
_INLINE_TAG_RE = re.compile(r"(?<![\w&])#[0-9A-Za-z가-힣_]+")
_SPONSOR_WORDS = ("협찬", "제공받아", "제공 받아", "광고", "체험단", "유료 광고")
HYPE_PHRASES = (
    "숨은 맛집", "숨은맛집", "끝판왕", "인생 맛집", "인생맛집", "역대급", "미친 맛", "무조건 가세요",
    "놓치지 마세요", "강력 추천", "강력추천", "환상적인", "완벽한 조화", "최고의 선택", "꼭 가봐야 할",
)
AI_TELLS = (
    "에 대해 알아보", "결론적으로", "한마디로 말하자면", "다채로운", "어우러져", "선사합니다", "선사해요",
    "매력적인 공간", "특별한 경험", "잊지 못할 경험", "오감을 만족",
)


def normalize_hashtags(hashtags: dict[str, str]) -> list[str]:
    """역할별 5개 해시태그를 검증해 상호 → 지역 → 카테고리 → 니치 → 브랜드 순서의 목록으로 돌려줍니다."""
    if not isinstance(hashtags, dict):
        raise ValueError("hashtags는 {name, region, category, niche, brand} 다섯 키를 가진 객체여야 합니다.")
    keys = {k for k, _ in HASHTAG_ROLES}
    extra = set(hashtags) - keys
    if extra:
        raise ValueError(f"해시태그는 인스타 상한(5개)에 맞춰 역할별 5개만 받습니다. 알 수 없는 키: {sorted(extra)}")
    out: list[str] = []
    for key, label in HASHTAG_ROLES:
        raw = unicodedata.normalize("NFC", str(hashtags.get(key) or "")).strip()
        if not raw:
            raise ValueError(f"해시태그 '{key}'({label})가 비어 있습니다. 5개 역할을 모두 채우세요.")
        tag = raw if raw.startswith("#") else "#" + raw
        if not _TAG_RE.fullmatch(tag):
            raise ValueError(f"해시태그 형식이 올바르지 않습니다({label}): {raw} — 띄어쓰기·기호 없이 한글/영문/숫자/_만 씁니다.")
        if tag.lower() in (t.lower() for t in out):
            raise ValueError(f"해시태그가 중복됩니다: {tag}")
        out.append(tag)
    return out


def lint_caption(caption: str, *, is_sponsored: bool, place_names: tuple[str, ...] = ()) -> dict:
    """치명 오류는 ValueError, 나머지는 warnings 목록으로 돌려줍니다."""
    text = unicodedata.normalize("NFC", caption or "").strip()
    if not text:
        raise ValueError("caption이 비어 있습니다.")
    inline = _INLINE_TAG_RE.findall(text)
    if inline:
        raise ValueError(
            f"캡션 본문에 해시태그가 있습니다({', '.join(inline[:5])}). 인스타 상한 5개를 넘지 않도록 해시태그는 hashtags 인자로만 넣으세요."
        )
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if is_sponsored:
        head = " ".join(lines[:2])
        if not any(w in head for w in _SPONSOR_WORDS):
            raise ValueError("협찬 글은 캡션 앞 두 줄 안에 협찬 표기(예: '업체로부터 식사를 제공받아 작성했어요')가 있어야 합니다.")
        if "내돈내산" in text:
            raise ValueError("협찬 글에는 '내돈내산'을 쓸 수 없습니다.")
    warnings: list[str] = []
    for w in HYPE_PHRASES:
        if w in text:
            warnings.append(f"과장 후킹 표현 '{w}'은(는) 신뢰를 떨어뜨립니다. 실제 장면·메뉴로 바꾸세요.")
    for w in AI_TELLS:
        if w in text:
            warnings.append(f"AI 티 나는 상투어 '{w}'를 직접 겪은 장면으로 바꾸세요.")
    if text.count("!") > 3:
        warnings.append("느낌표가 많습니다(3개 이하 권장).")
    if place_names and not any(n and n.replace(" ", "") in lines[0].replace(" ", "") for n in place_names):
        warnings.append("첫 줄에 상호명이 없습니다. 검색 노출을 위해 첫 줄에 '분류.zip | 상호'를 두세요.")
    if not any(ln.startswith(("▫️", "📍", "▪️", "·")) for ln in lines):
        warnings.append("정보 줄(▫️상호/주소/시간/주차)이 없습니다. 저장을 부르는 실용 정보는 꼭 넣으세요.")
    return {"text": text, "warnings": warnings}


def compose_caption_file(caption_text: str, tags: list[str]) -> str:
    body = caption_text.strip() + "\n\n" + " ".join(tags) + "\n"
    if len(body) > MAX_CAPTION_CHARS:
        raise ValueError(f"캡션이 {len(body)}자로 인스타 최대 {MAX_CAPTION_CHARS}자를 넘습니다. 줄여 주세요.")
    return body
