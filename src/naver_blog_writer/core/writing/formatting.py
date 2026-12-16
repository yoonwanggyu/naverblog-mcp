"""본문 포맷 정규화와 점검(lint).

규칙 (style/default.md 3·4절 최소 형식 규약 기준)
- 한 줄 = 한 호흡. 에디터의 한 문단(줄)은 보통 15~28자다. 작성자가 나눈 줄(\\n)은 그대로 둔다.
- 너무 긴 줄(LINE_MAX자 초과)은 문장 끝, 쉼표, 연결 어미(~고, ~는데, ~서 등) 뒤에서 자동으로 나눈다.
  문장을 서로 합치지는 않는다.
- 빈 줄(\\n\\n)은 생각 묶음의 경계다. 묶음은 보통 1~4줄이고 묶음 사이에는 빈 줄이 하나 들어간다.
- 문장 앞 공백(들여쓰기)과 겹친 공백은 없앤다.
- 체크리스트와 정보 줄(✔, 📍, ⏰, •, -, 1.)은 쪼개지 않는다. 직접 입력 자리와 추천 문구 줄도 쪼개지 않는다.
- 협찬 표기처럼 통째로 들어가야 하는 문구는 keep=True로 넘겨 나누지 않는다.
- 줄 안의 **글자**는 에디터에서 굵게 들어간다(editor.type_line).
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

_ZERO_WIDTH = re.compile(r"[​‌‍﻿]")
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u231A-\u23FF☀-➿⭐❤✅✔][️‍]*")
# 가게 정보 줄의 이모지 머리표(📌 📍 ⏰ 🕒 🚗 📞 💰 🍽 ☕ 🚌 🚇): 주소, 영업시간, 주차, 전화, 가격처럼 확인된 사실을 적는 줄
_INFO_HEAD = "[\U0001F4CC\U0001F4CD⏰\U0001F552\U0001F697\U0001F4DE\U0001F4B0\U0001F37D☕\U0001F68C\U0001F687]"
_FACT_LINE = re.compile(rf"^{_INFO_HEAD}")
# 정보 줄과 목록 줄: 체크 표시, 이모지 머리표, 목록 기호, 번호
_LIST_LINE = re.compile(rf"^(?:[✔✅☑•·\-–▶▪︎◾️●○]|{_INFO_HEAD}|\d{{1,2}}[.)])\s*")
# 문장 끝: 마침표, 물음표, 느낌표 (뒤에 닫는 따옴표나 괄호, 이모지가 올 수 있음) 다음 공백
_SENT_END = re.compile(r"(?<=[.!?…~])[\"'”’)\]]*\s+")
# 줄을 나누기 좋은 자리: 쉼표 뒤, 연결 어미 뒤의 공백
_SOFT_BREAK = re.compile(r"(?:,|고|는데|은데|지만|어서|아서|해서|라서|니까|면서|다가|러|보니|하니|더니|에서|으로|하고|이랑)\s")

LINE_MAX = 32      # 이보다 긴 줄은 자동으로 나눕니다(상위 블로그 한 줄 길이 p75 28자, p90 42자)
LINE_TARGET = 22   # 나눌 때 목표로 삼는 길이

SPONSOR_WORDS = ("협찬", "광고", "제공받", "원고료", "지원받", "대가")

# 맛 평가, 외관 후기, 느낀 점처럼 사람의 주관이 필요한 자리에 넣는 문구. 사용자가 발행 전에 직접 채웁니다.
PLACEHOLDER = "[이 부분에 직접 입력하시기 바랍니다]"
# 예전에 추천 문구 줄 앞에 붙이던 머리말. 지우는 데 시간이 많이 든다는 사용자 피드백으로 더는 붙이지 않습니다(2026-11-28).
# 예전 글이나 사용자가 직접 쓴 표시를 알아보는 데만 씁니다.
SUGGESTION_PREFIX = "(추천 문구)"
CHECK_MARK = re.compile(r"\[\[확인필요[^\]]*\]\]")
# 사용자 메모 없이 Claude가 쓰면 안 되는 주관 표현(경고만 하고 저장은 막지 않습니다).
SUBJECTIVE = re.compile(
    r"맛있|맛이 좋|맛있었|존맛|꿀맛|맛집 인정|최고|최애|인생|감동|만족|실망|아쉬웠|아쉽|별로|추천해요|추천합니다|강추|"
    r"재방문|또 올|또 가고|친절|불친절|분위기(가|도)? (좋|최고|예쁘|아늑)|예뻤|예쁘더|깔끔했|고급스럽|훌륭|완벽|행복했|좋았"
)
# 사진 촬영 시각을 그대로 옮긴 표현(예: 오후 2시 17분). 사람이 쓴 후기에는 거의 없습니다.
EXIF_TIME = re.compile(r"(오전|오후)?\s?\d{1,2}시\s?\d{1,2}분")
# 사진 촬영 시각·날짜로 방문 시기와 끼니를 추정한 줄(예: '도락은 1월 첫 평일 점심에 찾았어요'). Gemini 시험 글에서 180줄 중 74줄(2026-11-26)
CAPTURE_GUESS = re.compile(r"(\d{1,2}\s?월|평일|주말|주중)[^.\n]{0,20}?(다녀왔|다녀온|방문|찾았|찾은|들렀|들른|먹었|챙겼|기록했|갔어|갔던|갔습)")
# 소제목으로 쓰면 정보 문서처럼 보이는 표현
FAQ_SUBTITLE = re.compile(r"자주\s?묻는\s?질문|FAQ|Q\s?&\s?A", re.I)
# 사람이 쓰지 않는 억지 장치: 퀴즈, 비유 소제목
GIMMICK = re.compile(r"뭐로\s?보이|무엇일까요|뭘까요|정답은|맞혀\s?보|퀴즈|퍼레이드|향연|대잔치|릴레이|쉼표|끝판왕|신세계")
# AI가 쓴 티가 뚜렷한 상투어·보고서식 문구 (일상 연결어나 법적 협찬 표기는 오탐 방지를 위해 제외)
AI_CLICHE = re.compile(
    r"기록을\s?남겨\s?(?:볼|보)|오늘의\s?주인공은|알아보겠습니다|결론적으로|종합해\s?보면|"
    r"다양한\s?측면|현명한\s?선택|완벽한\s?조화|특별한\s?경험|오감을\s?만족|"
    r"여기부터는\s?직접\s?결제"
)
# 음식 생김새를 사진 보고 해설하는 줄(음식 이름과 설명은 fill의 추천 문구로만 씁니다).
# 고유 음식 표현은 항상 감지하되, '놓여/모양/색이/담겨/올라가/올라와'처럼 공간·가구·간판 묘사에도 흔한 단어는
# 매장 인테리어 주어가 같은 줄에 있으면 오탐하지 않도록 분리합니다(유리잔·유리컵 등 음료 용기는 제외 대상 아님).
_FOOD_APPEARANCE_STRICT = re.compile(r"접시|한\s?점|단면|윤기|빼곡|그을린|껍질|속이\s?꽉|토핑|소스가|소스 위")
_FOOD_APPEARANCE_CTX = re.compile(r"올라가|올라와|놓여|담겨|색이|모양")
_SPACE_SUBJECT = re.compile(
    r"테이블|의자|좌석|바\s*좌석|창가|유리창|통유리|유리문|간판|로고|벽면|포스터|"
    r"크리스마스\s*트리|미니\s*트리|조명|테라스|입구|매장|실내|매장\s*홀|홀\s*(?:좌석|테이블|쪽|에는)|선반|인형|배너|소품"
)
PHOTO_NARRATION = re.compile(r"접시|한\s?점|단면|올라가|올라와|놓여|담겨|색이|윤기|모양|빼곡|그을린|껍질|속이\s?꽉|토핑|소스가|소스 위")


def is_photo_narration(line: str) -> bool:
    """음식 생김새 해설 줄인지 판별합니다(매장 인테리어·소품 사실 묘사 오탐 방지)."""
    plain = visible(clean_line(line or ""))
    if not plain:
        return False
    if _FOOD_APPEARANCE_STRICT.search(plain):
        return True
    return bool(_FOOD_APPEARANCE_CTX.search(plain) and not _SPACE_SUBJECT.search(plain))
# 가격·시간·거리·수량 등 구체 정보 없이 사진 속 사물만 건조하게 호명하는 짧은 캡션형 단문(20자 이하·숫자 없음·줄 전체 일치만 감지)
CAPTION_NARRATION = re.compile(
    r"^(?:가게|매장|식당|카페|주문한|기본|전체|안쪽)?\s*"
    r"(?:외관|입구|간판|내부|실내|홀|좌석|메뉴판|테이블\s*세팅|기본\s*세팅|상차림|음식|메뉴|비주얼)\s*"
    r"(?:모습|전경|풍경|사진|컷)?\s*"
    r"(?:이에요|예요|입니다|[이가]\s*나왔어요|[이가]\s*보여요)$"
)
_CAPTION_TAIL = re.compile(r"[\s.!?~,…:;)\]^ㅎㅋㅠㅜ]+$")


def is_caption_narration(line: str) -> bool:
    """가격·시간·거리 등 구체 정보 없이 사진 대상을 건조하게 호명하는 짧은 캡션 줄인지 판별합니다."""
    plain = _EMOJI.sub("", visible(clean_line(line or "")))
    plain = _CAPTION_TAIL.sub("", plain).strip()
    if not plain or len(plain) > 20 or re.search(r"\d", plain):
        return False
    return bool(CAPTION_NARRATION.fullmatch(plain))
# 제목 카테고리별 `.zip |` 접두사 (이모지 + FOOD/CAFE/TRIP/SHOP/DATE.zip | ...)
TITLE_ZIPS = ("FOOD.zip", "CAFE.zip", "TRIP.zip", "SHOP.zip", "DATE.zip")
# 제목 맨 앞 협찬/광고 접두사 (대괄호·전각·소괄호·공백 변형 포함)
SPONSOR_PREFIX = re.compile(r"^[\[【(]\s*(?:협찬|광고)\s*[\]】)]\s*")
# 제목 과장·낚시성 스팸 표현(유튜브 가이드·이슈 기반, 본문 GIMMICK/AI_CLICHE와 비중복)
TITLE_CLICKBAIT = re.compile(r"무조건\s?가(?:야|세요|보세요|봐야)|안\s?가면\s?손해|역대급|미친\s?가성비|초대박|절대\s?후회\s?없는|100%\s?만족")
# 협찬 글 제목에 서술형 후킹 꼬리가 붙었는지 감지(상호명 '카페이유' 등 오탐 방지를 위해 서술 문맥이 명확한 표현만 한정)
TITLE_HOOK_TAIL = re.compile(
    r"방문\s*포인트|예약\s*팁|이용\s*팁|꿀팁|순서와\s*내부|내부\s*구성|자리\s*잡기\s*좋은|"
    r"(?:가는|찾는|추천|인기|좋은|줄어든|높은)\s*이유|걸어서\s*돈|후기\s*정리|솔직\s*리뷰|\(\s*feat\.?",
    re.I,
)
TAG_MIN = 10
TAG_MAX = 30

# 글 하단 같은 카테고리 추천 글 링크 고정 안내 문구 (A안: 2·3줄 굵게)
OWN_LINK_TOPIC_LABELS: dict[str, str] = {
    "맛집": "맛집",
    "음식": "맛집",
    "카페": "카페",
    "여행": "여행지",
    "국내여행": "여행지",
    "해외여행": "여행지",
    "데이트": "데이트 코스",
    "쇼핑": "제품 후기",
    "결혼준비": "결혼 준비 후기",
    "취업준비": "취업 준비 후기",
}
_OWN_LINK_EXACT_LINES: frozenset[str] = frozenset(
    {
        "‼️☝️잠깐!☝️‼️",
        "‼☝잠깐!☝‼",
        "아래 글도 읽어보고 가세요",
        "⬇️ 🤍 ⬇️ 🤍 ⬇️",
        "⬇ 🤍 ⬇ 🤍 ⬇",
        *(f"저희가 추천하는 다른 {lbl}도 궁금하신가요??" for lbl in {*OWN_LINK_TOPIC_LABELS.values(), "글"}),
    }
)


def own_link_intro_text(topic: str | None = None) -> str:
    """글 하단 같은 카테고리 추천 글 링크 바로 위에 넣는 고정 안내 문구를 돌려줍니다."""
    key = unicodedata.normalize("NFC", (topic or "").strip())
    label = OWN_LINK_TOPIC_LABELS.get(key)
    if not label and key:
        for k, v in OWN_LINK_TOPIC_LABELS.items():
            if k in key:
                label = v
                break
    label = label or "글"
    return (
        "‼️☝️잠깐!☝️‼️\n"
        f"**저희가 추천하는 다른 {label}도 궁금하신가요??**\n"
        "**아래 글도 읽어보고 가세요**\n"
        "⬇️ 🤍 ⬇️ 🤍 ⬇️"
    )


def is_own_link_intro_line(line: str) -> bool:
    """하단 추천 글 고정 안내 문구의 정확한 4줄 중 하나인지 판별합니다(이모지·겹침·Gemini 수정 범위 오탐 방지)."""
    plain = unicodedata.normalize("NFC", visible(clean_line(line or "")))
    if plain in _OWN_LINK_EXACT_LINES:
        return True
    return plain.replace("\ufe0f", "") in _OWN_LINK_EXACT_LINES


def _is_sponsored_post(title: str, sponsored: str | None = None, *, is_sponsored: bool = False) -> bool:
    return bool((sponsored and sponsored.strip()) or is_sponsored or SPONSOR_PREFIX.match((title or "").strip()))


def sponsor_self_paid_title(title: str, sponsored: str | None = None, *, is_sponsored: bool = False) -> bool:
    """협찬 글인데 제목에 '내돈내산'이 들어가 법적 표기 위반인지 검사합니다."""
    return _is_sponsored_post(title, sponsored, is_sponsored=is_sponsored) and "내돈내산" in (title or "")


def tags_over_limit(tags: list[str] | None) -> bool:
    """네이버 블로그 태그 최대 한도(30개)를 넘었는지 검사합니다."""
    return bool(tags and len(tags) > TAG_MAX)


def clean_line(s: str) -> str:
    s = unicodedata.normalize("NFC", _ZERO_WIDTH.sub("", s))
    s = s.replace(" ", " ").replace("\t", " ")
    return re.sub(r" {2,}", " ", s).strip()


def visible(s: str) -> str:
    """화면에 보일 글자(굵게 표시 ** 제거)."""
    return re.sub(r"\*\*(.+?)\*\*", r"\1", s)


def split_sentences(line: str) -> list[str]:
    parts = [p.strip() for p in _SENT_END.split(line) if p and p.strip()]
    return parts or [line]


def _info_line(line: str) -> bool:
    """정보 줄, 직접 입력 자리, 추천 문구, 태그, 주소 줄. 말투 점검과 자동 나눔에서 뺍니다."""
    return (bool(_LIST_LINE.match(line)) or line.startswith(PLACEHOLDER) or line.startswith(SUGGESTION_PREFIX)
            or line.startswith("#") or "http" in line)


def fact_line(line: str) -> bool:
    """이모지 머리표로 시작하는 가게 정보 줄(📍 주소, 📞 전화, ⏰ 영업시간 등). 같은 가게면 누구 글이든 값이 같으므로
    겹침 검사에서 뺍니다. 추천 문구, 체크리스트, 목록 줄은 여기에 들지 않아 계속 검사합니다."""
    return bool(_FACT_LINE.match(line.strip()))


LAYOUT_NAMES = {"single": "개별", "strip": "나란히", "collage": "콜라주", "slide": "슬라이드"}


def layout_preview(blocks: list[dict]) -> dict:
    """모바일 화면에서 위에서 아래로 보이는 순서를 글로 그린 미리보기와 사진 배치 요약. 가독성 판단용(dry_run)."""
    out: list[str] = []
    counts: dict[str, dict[str, int]] = {}
    for b in blocks:
        typ = b.get("type")
        if typ in ("text", "fill"):
            n = sum(len(p) for p in (to_paragraphs(b.get("text") or "") if typ == "text" else fill_paragraphs(b.get("suggestions"))))
            label = f"글 {n}줄" if typ == "text" else f"직접 입력({b.get('topic') or '-'})"
            if out and out[-1].startswith("글 ") and typ == "text":
                out[-1] = f"글 {int(out[-1].split()[1][:-1]) + n}줄"
            else:
                out.append(label)
            continue
        if typ == "image":
            key, names = "single", [Path(b.get("path") or "").stem]
        elif typ == "gallery":
            key, names = b.get("layout") or "?", [Path(x).stem for x in b.get("paths") or []]
        else:
            out.append({"subtitle": f"소제목: {clean_line(b.get('text') or '')[:20]}", "quote": "마무리 상자", "divider": "구분선",
                        "place": f"지도: {b.get('query') or ''}", "video": "영상", "link": "내 글 링크",
                        "banner": f"협찬 배너({clean_line(b.get('alt_text') or b.get('banner_ref') or '링크')[:20]})"}.get(typ, typ or "?"))
            continue
        c = counts.setdefault(key, {"blocks": 0, "photos": 0})
        c["blocks"] += 1
        c["photos"] += len(names)
        out.append(f"[{LAYOUT_NAMES.get(key, key)} {len(names)}장: {' | '.join(names)}]" if key != "single" else f"[사진: {names[0]}]")
    summary = " · ".join(f"{LAYOUT_NAMES.get(k, k)} {v['blocks']}블록 {v['photos']}장" for k, v in counts.items()) or "사진 없음"
    return {"photo_layout": summary, "layout_preview": out}


def _protected(line: str) -> bool:
    """자동으로 나누지 않을 줄. 굵게 표시(**)가 있는 줄은 표시가 갈라지지 않게 나누지 않습니다."""
    return _info_line(line) or "**" in line


def _break_long(line: str) -> list[str]:
    """LINE_MAX보다 긴 줄을 자연스러운 자리에서 나눕니다. 나눌 자리가 없으면 그대로 둡니다."""
    if len(line) <= LINE_MAX or _protected(line):
        return [line]
    sents = split_sentences(line)
    if len(sents) > 1:
        return [x for s in sents for x in _break_long(s)]
    best = None
    for m in _SOFT_BREAK.finditer(line):
        cut = m.end()
        left, right = line[:cut].strip(), line[cut:].strip()
        if len(left) < 8 or len(right) < 6:
            continue
        score = abs(len(left) - max(LINE_TARGET, len(line) / 2 if len(line) < 2 * LINE_MAX else LINE_TARGET))
        if best is None or score < best[0]:
            best = (score, left, right)
    if best is None:
        return [line]
    return [best[1]] + _break_long(best[2])


def to_paragraphs(text: str, keep: bool = False) -> list[list[str]]:
    """텍스트를 묶음(빈 줄로 나뉨) 목록으로 바꿉니다. 각 묶음은 줄 목록이고, 줄 하나가 에디터의 한 문단입니다."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # 직접 입력 자리는 앞 문장과 섞이지 않게 줄 맨 앞에 둡니다(바로 아래 추천 문구 줄은 같은 묶음).
    text = re.sub(r"[ \t]*" + re.escape(PLACEHOLDER), "\n\n" + PLACEHOLDER, text)
    raw_groups = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    out: list[list[str]] = []
    for raw in raw_groups:
        lines = [clean_line(x) for x in raw.split("\n")]
        lines = [x for x in lines if x]
        if not lines:
            continue
        if keep:
            out.append(lines)
            continue
        out.append([part for ln in lines for part in _break_long(ln)])
    return out


def render_fill(suggestions: list[str] | None) -> str:
    """fill 블록(직접 입력 자리 + 추천 문구)을 본문 텍스트로 바꿉니다. 추천 문구 줄에는 머리말을 붙이지 않습니다(사용자 피드백)."""
    lines = [PLACEHOLDER]
    for s in suggestions or []:
        s = clean_line(s)
        if s:
            lines.append(s)
    return "\n".join(lines)


def fill_paragraphs(suggestions: list[str] | None) -> list[list[str]]:
    """fill 블록의 에디터 문단: 직접 입력 자리 한 줄 + 추천 문구 한 줄씩. 추천 문구는 자동으로 나누지 않습니다."""
    return to_paragraphs(render_fill(suggestions), keep=True)


def plain_len(text: str) -> int:
    return len(re.sub(r"\s", "", text))


def _ending(line: str) -> str:
    s = _EMOJI.sub("", visible(line)).strip()
    s = re.sub(r"[\s.!?~,…:;)\]^ㅎㅋㅠㅜ]+$", "", s)
    return s[-2:] if len(s) >= 2 else s


def is_capture_guess(line: str) -> bool:
    """사진 촬영 날짜·시각으로 방문 시기를 추정한 줄. 연도까지 쓴 날짜('2025년 3월 6일')는 폴더 이름 날짜로 봅니다."""
    return bool(CAPTURE_GUESS.search(visible(line))) and not re.search(r"\d{4}\s?년|\d{2,4}[./-]\d{1,2}[./-]\d{1,2}", line)


def text_lines(blocks: list[dict]) -> list[str]:
    """글(text)·소제목·마무리 상자의 화면 줄(빈 줄 제외). 추천 문구는 넣지 않습니다."""
    return [clean_line(ln) for b in blocks if b.get("type") in ("text", "subtitle", "quote")
            for ln in (b.get("text") or "").split("\n") if clean_line(ln)]


def infer_keyword(title: str, blocks: list[dict]) -> str | None:
    """main_keyword가 비어 있을 때 place 블록 검색어나 제목 '.zip |' 뒤 대상명에서 기본 키워드를 추출합니다.
    장소가 2곳 이상인 모음집 글은 특정 단일 키워드 스터핑 검사를 끄기 위해 None을 반환합니다."""
    places = [clean_line(b.get("query") or "") for b in blocks if b.get("type") == "place" and (b.get("query") or "").strip()]
    if len(set(places)) >= 2:
        return None
    if places:
        return places[0]
    t_body = SPONSOR_PREFIX.sub("", (title or "").strip())
    m = re.search(r"[A-Za-z]+\.zip\s*[|｜]\s*([^,(\[|｜]+)", t_body)
    if m:
        cand = clean_line(m.group(1))
        return cand if len(cand) >= 2 else None
    return None


def lint(title: str, blocks: list[dict], tags: list[str] | None, sponsored: str | None,
         main_keyword: str | None = None, *, is_sponsored: bool = False) -> list[str]:
    """저장을 막지는 않는 경고 목록. dry_run 결과에 포함됩니다."""
    w: list[str] = []
    t = title.strip()
    if not 20 <= len(t) <= 60:
        w.append(f"제목 길이 {len(t)}자. 권장 30~55자.")
    t_body = SPONSOR_PREFIX.sub("", t)
    lead_emoji = _EMOJI.match(t_body)
    if not lead_emoji:
        w.append("제목 맨 앞에 주제에 맞는 이모지를 1개 붙입니다(예: 🍷 FOOD.zip | 밤리단길 술집 밤의한잔 | 밤리단길데이트 정발산술집).")
    after_emoji = t_body[lead_emoji.end():].lstrip("\ufe0f ") if lead_emoji else t_body
    m = re.match(r"^([A-Za-z]+\.zip)\s*[|｜]\s*(.+)", after_emoji)
    has_banner = any(b.get("type") == "banner" for b in blocks)
    sponsored_post = _is_sponsored_post(t, sponsored, is_sponsored=is_sponsored or has_banner)
    if not m:
        w.append("제목은 '(이모지) <분류>.zip | <메인 키워드+상호> | <서브 키워드 또는 실경험 후킹>' 형식으로 씁니다(FOOD.zip, CAFE.zip, TRIP.zip, SHOP.zip, DATE.zip).")
    elif m.group(1) not in TITLE_ZIPS:
        w.append(f"제목 분류 '{m.group(1)}' 대신 {', '.join(TITLE_ZIPS)} 중 하나를 씁니다.")
    elif sponsored_post:
        segments = [clean_line(seg) for seg in re.split(r"[|｜]", m.group(2)) if clean_line(seg)]
        if len(segments) < 2:
            w.append("협찬 글 제목은 3단 파이프 순수 키워드 조합 형식('(이모지) <분류>.zip | <메인 키워드+상호> | <서브·업체 키워드 조합>')을 권장합니다.")
        if TITLE_HOOK_TAIL.search(m.group(2)):
            w.append("협찬 글 제목에 서술형 후킹 문구가 있습니다. 서술형 후킹 대신 실제 네이버 검색 어순 키워드 조합만으로 구성하세요.")
    if re.search(r"[!?~@#$%^*=+<>{}\\]", t):
        w.append("제목에 ! ? ~ # 같은 기호가 있습니다. 쓸 수 있는 기호는 [ ] ｜ | , & ( ) . 정도입니다.")
    if len(_EMOJI.findall(t)) > 1:
        w.append("제목 이모지는 맨 앞에 1개까지만 씁니다.")
    if re.search(r"부터.{1,25}까지", t):
        w.append("제목에 '~부터 ~까지'처럼 음식을 늘어놓지 않습니다. 실제 검색되는 핵심 키워드 중심으로 간결하게 쓰세요.")
    if TITLE_CLICKBAIT.search(t):
        w.append(
            "제목에 과장·낚시성 표현이 있습니다. "
            + ("실제 네이버 검색 어순 핵심 키워드 조합으로 간결하게 작성하세요." if sponsored_post else "실제 검색 키워드와 확인된 실경험·이득으로 자연스럽게 작성하세요.")
        )
    if SPONSOR_PREFIX.match(t):
        w.append("제목 맨 앞의 '[협찬]'/'[광고]' 표기는 검색 클릭률(CTR)을 떨어뜨리므로 빼고, 협찬 표기는 본문 첫 블록(sponsored)에 둡니다(사용자가 직접 요청한 경우 무시하고 유지).")
    if sponsor_self_paid_title(t, sponsored, is_sponsored=is_sponsored or has_banner):
        w.append("협찬 글 제목에 '내돈내산'을 쓸 수 없습니다(법적 표기 위반).")

    total = run = max_run = 0
    n_img = 0
    subtitles: list[str] = []
    lines: list[str] = []
    for b in blocks:
        typ = b.get("type")
        if typ in ("text", "fill"):
            txt = (b.get("text") or "") if typ == "text" else render_fill(b.get("suggestions"))
            n = plain_len(txt)
            total += n
            run += n
            max_run = max(max_run, run)
            if typ == "text":
                lines += [ln for g in to_paragraphs(txt) for ln in g]
        else:
            run = 0
            n_img += 1 if typ == "image" else len(b.get("paths") or []) if typ == "gallery" else 0
            if typ == "subtitle":
                subtitles.append(b.get("text") or "")
    photo_run = worst_run = 0
    for b in blocks:
        typ = b.get("type")
        if typ in ("image", "gallery"):
            photo_run += 1
            worst_run = max(worst_run, photo_run)
        elif typ not in ("place", "divider"):
            photo_run = 0
    meta = meta_lines(blocks)
    if meta:
        w.append(f"독자에게 필요 없는 줄 {len(meta)}개(사진·배치 설명, 작업 과정): {[x[:24] for x in meta[:5]]}. 지우세요. "
                 "사진만으로 충분한 자리는 글을 쓰지 않습니다. 남아 있으면 임시저장을 거부합니다.")
    if worst_run >= 4:
        w.append(f"사진 블록 {worst_run}개가 글 없이 이어집니다. 모바일에서 사진만 길게 내려갑니다. 같은 장면이나 같은 곳 사진이면 "
                 "나란히(strip)·콜라주·슬라이드로 묶거나, 사이에 1~2줄을 넣으세요(스타일 가이드 4-6절).")
    if max_run > 450:
        w.append(f"사진이나 소제목 없이 글이 {max_run}자 이어집니다. 사진 사이 글은 1~5줄(묶음 1~2개)이 보통입니다.")
    if total < 600:
        w.append(f"본문이 {total}자(공백 제외)로 짧습니다. 스타일 가이드 4-6절의 글 유형별 분량을 확인하세요.")
    if total > 3500:
        w.append(f"본문이 {total}자(공백 제외)로 깁니다. 3,000자 안쪽을 권장합니다.")
    if n_img < 3:
        w.append(f"사진이 {n_img}장입니다. 장소 후기는 10장 이상이 보통입니다.")
    if tags is not None and not TAG_MIN <= len(tags) <= TAG_MAX:
        w.append(f"태그가 {len(tags)}개입니다. 최소 {TAG_MIN}개~최대 {TAG_MAX}개(네이버 한도)로 상호·대상명·위치·커플데이트·핵심 키워드 등 검색 노출에 유리한 태그를 채우세요.")
    if sponsored is not None and not any(k in sponsored for k in SPONSOR_WORDS):
        w.append("협찬 문구에 '협찬', '광고', '제공받아' 같은 명확한 표현이 없습니다.")

    # 사람이 쓴 것처럼 보이게 하는 점검 (하단 추천 글 고정 안내 4줄은 전용 서식이라 제외)
    body = [ln for ln in lines if not _info_line(ln) and not is_own_link_intro_line(ln)]
    long_lines = [ln for ln in body if len(visible(ln)) > 40]
    if long_lines:
        w.append(f"40자가 넘는 줄 {len(long_lines)}개: {[x[:20] for x in long_lines[:3]]}. 한 줄 한 호흡(15~28자)으로 \\n을 넣어 나누세요.")
    if len(body) >= 10:
        dots = sum(1 for ln in body if visible(ln).rstrip().endswith("."))
        if dots / len(body) > 0.5:
            w.append(f"줄 {len(body)}개 중 {dots}개가 마침표로 끝납니다. 상위 블로그는 대부분 마침표 없이 끝내고 ! ~ ㅎㅎ :) 를 가끔 섞습니다.")
    streak, prev, worst = 1, None, (1, "")
    for ln in body:
        e = _ending(ln)
        streak = streak + 1 if e and e == prev else 1
        prev = e
        if streak > worst[0]:
            worst = (streak, e)
    if worst[0] >= 4:
        w.append(f"'~{worst[1]}'로 끝나는 줄이 {worst[0]}번 연달아 나옵니다. ~어요, ~더라고요, ~네요, ~죠, 명사로 끝내기처럼 섞으세요.")
    # 이모지: 적극적으로 쓰되 한 줄에 몰리지 않게 (스타일 가이드 3-1절)
    quote_lines = [ln for b in blocks if b.get("type") == "quote" for ln in (b.get("text") or "").split("\n")]
    n_emoji = sum(len(_EMOJI.findall(ln)) for ln in body + quote_lines)
    if len(body) >= 15 and n_emoji < 8:
        w.append(f"이모지가 {n_emoji}개뿐입니다. 묶음마다 감정이나 장면 줄 끝에 하나씩, 글당 12~25개를 쓰세요(스타일 가이드 3-1절).")
    crowded = [ln for ln in body if len(_EMOJI.findall(ln)) >= 3]
    if crowded:
        w.append(f"이모지가 3개 이상 몰린 줄 {len(crowded)}개: {[x[:20] for x in crowded[:2]]}. 한 줄에 2개까지 씁니다.")
    if re.search("[\u2600-\u27BF\u2B50]\uFE0F", " ".join(body + quote_lines + [title])):
        w.append("❤️ ☀️ ✔️ ⭐️처럼 변형 선택자가 붙는 기호는 흑백 글자로 들어갑니다. 🤍 💕 🔆 ✅ 🌟를 쓰세요.")
    exif = [ln for ln in body if EXIF_TIME.search(ln)]
    if exif:
        w.append(f"촬영 시각을 분 단위로 쓴 줄 {len(exif)}개: {[x[:20] for x in exif[:2]]}. 사진 시각은 본문에 쓰지 않습니다. 빼세요.")
    # 연도까지 쓴 날짜('2025년 3월 6일')는 폴더 이름의 날짜를 옮긴 것으로 봅니다(후쿠오카 시험 글의 잘못된 경고).
    guessed = [ln for ln in body if is_capture_guess(ln)]
    if guessed:
        w.append(f"사진 촬영 날짜·시각으로 방문 시기를 추정한 줄 {len(guessed)}개: {[x[:22] for x in guessed[:3]]}. 방문 날짜·끼니·횟수는 "
                 "폴더 이름, 사용자 메모, 대화에 있을 때만 씁니다. 그 밖의 경험은 fill(직접 입력 자리 + 추천 문구)로 남기세요.")
    section, sections_wo_fill, has_photo, has_fill, has_text = None, [], False, False, False
    for b in blocks + [{"type": "subtitle", "text": ""}]:
        typ = b.get("type")
        if typ in ("subtitle", "quote"):
            # 글 없이 사진만 모은 구역('필름카메라 컷' 같은 사진 구역)은 fill을 요구하지 않습니다.
            if section is not None and has_photo and has_text and not has_fill:
                sections_wo_fill.append(section)
            section = clean_line(b.get("text") or "")[:15] if typ == "subtitle" else None   # 마무리 상자는 구역을 닫기만 함
            has_photo, has_fill, has_text = False, False, False
        elif typ in ("image", "gallery"):
            has_photo = True
        elif typ == "fill":
            has_fill = True
        elif typ == "text":
            has_text = True
    if sections_wo_fill:
        w.append(f"사진은 있는데 직접 입력 자리(fill)가 없는 소제목 구역 {len(sections_wo_fill)}곳: {sections_wo_fill[:5]}. "
                 "구역마다 맛·분위기·느낀 점을 채울 fill(추천 문구 2~3개)을 하나 이상 넣으세요.")
    gimmicks = [x for x in [t] + subtitles + body if GIMMICK.search(x)]
    if gimmicks:
        w.append(f"사람이 쓰지 않는 장치(퀴즈, 비유 소제목) {len(gimmicks)}곳: {[x[:20] for x in gimmicks[:3]]}. 빼거나 평범한 말로 바꾸세요.")
    cliches = [ln for ln in body if AI_CLICHE.search(visible(ln))]
    if cliches:
        w.append(f"AI가 쓴 티가 나는 표현 {len(cliches)}곳: {[x[:24] for x in cliches[:3]]}. "
                 "보고서·홍보문 투 대신 사람이 대화하듯 자연스럽게 풀어 쓰세요(스타일 가이드 3-2절).")
    kw = clean_line(main_keyword or "")
    if len(kw) >= 2:
        variants = [kw]
        if " " in kw:
            head = kw.rsplit(" ", 1)[0].strip()
            if len(head) >= 2 and head not in variants:
                variants.append(head)
        kw_pat = "|".join(re.escape(v) for v in variants)
        end_stuff = [
            ln for ln in body
            if re.search(rf"(?:{kw_pat})(?:이에요|예요|입니다|이네요|네요|이거든요|거든요|이더라고요|더라고요|이었어요|였어요)[.!?~ㅎㅋ\s]*$",
                         _EMOJI.sub("", visible(ln)).strip())
        ]
        if len(end_stuff) >= 2:
            w.append(f"키워드 '{kw}'를 문장 끝에 반복 끼워 넣은 줄 {len(end_stuff)}개: {[x[:24] for x in end_stuff[:3]]}. "
                     "'~하는 키워드예요' 식 기계적 반복은 AI 티가 나므로 자연스럽게 풀어 쓰세요(3-2절).")
        total_kw_hits = sum(len(re.findall(kw_pat, visible(ln))) for ln in body)
        if total_kw_hits >= 6:
            w.append(f"본문에서 키워드 '{kw}'가 {total_kw_hits}번 반복됩니다(정보 줄 제외). "
                     "키워드를 억지로 반복하지 말고 3~5번 안쪽으로 자연스럽게 녹이세요(3-2절).")
    narration = [x for x in body if is_photo_narration(x)]
    if narration:
        w.append(f"음식 생김새를 해설하는 줄 {len(narration)}개: {[x[:20] for x in narration[:3]]}. 음식 이름과 설명은 본문에 쓰지 말고 "
                 "fill 블록의 추천 문구로만 넣으세요(스타일 가이드 2-1절).")
    captions = [x for x in body if is_caption_narration(x)]
    if captions:
        w.append(f"사진을 건조하게 중계만 하는 캡션형 줄 {len(captions)}개: {[x[:20] for x in captions[:3]]}. "
                 "사진만으로 충분하면 글을 비우고, 글을 쓸 때는 확인된 메뉴·가격 텍스트화나 이용 팁·AI 브리핑 핵심 사실 등 독자에게 도움 되는 정보를 쓰세요(3-2절).")
    odd = [b.get("style") for b in blocks if b.get("type") == "quote" and b.get("style") not in (None, "quotation_bubble", "quotation_postit", "quotation_corner")]
    if odd:
        w.append(f"마무리 상자 모양 {odd}: 기본은 말풍선, 포스트잇, 프레임입니다. 사용자가 요청한 모양이면 그대로 둡니다.")
    quotes = [i for i, b in enumerate(blocks) if b.get("type") == "quote"]
    after = [b.get("type") for b in blocks[quotes[-1] + 1:]] if quotes else []
    if not quotes or any(t not in ("text", "link", "banner") for t in after):
        w.append("글 끝에 마무리 상자(quote, 말풍선, 포스트잇, 프레임 중 하나)가 없습니다. 추천 상황과 댓글, 공감, 이웃추가 같은 참여 문구를 2~4줄로 넣으세요."
                 " 마무리 상자 뒤에는 내 글 링크(link)와 그 안내 한 줄, 하단 협찬 배너(banner)만 둡니다.")
    banner_idxs = [i for i, b in enumerate(blocks) if b.get("type") == "banner"]
    mid_banners = [i for i in banner_idxs if i != 0 and not (quotes and i > quotes[-1])]
    if mid_banners:
        w.append("협찬 배너(banner)는 본문 맨 위(blocks[0], 협찬 표기 직후) 또는 마무리 상자(quote) 뒤에 둡니다(현재 본문 중간에 배치됨).")
    links = [i for i, b in enumerate(blocks) if b.get("type") == "link"]
    if len(links) > 1:
        w.append(f"내 글 링크가 {len(links)}개입니다. 같은 카테고리 내 다른 글 1개로 고정합니다.")
    if quotes:
        bottom_banners = [i for i in banner_idxs if i > quotes[-1]]
        bottom_links = [i for i in links if i > quotes[-1]]
        if bottom_banners and bottom_links and max(bottom_banners) > min(bottom_links):
            w.append("마무리 상자 뒤 순서는 '하단 협찬 배너(banner) → 추천 안내(text) → 내 글 링크(link)' 순서로 둡니다.")
    if links and not any(blocks[i - 1].get("type") == "text" for i in links if i > 0):
        w.append("내 글 링크 앞에 추천 안내 문구(text, my_post_links의 intro_text)를 두세요.")
    if any(FAQ_SUBTITLE.search(s) for s in subtitles):
        w.append("'자주 묻는 질문' 소제목은 쓰지 않습니다. 필요한 정보는 본문 흐름과 정보 줄에 넣으세요.")
    q_subs = [s for s in subtitles if s.rstrip().endswith("?")]
    if len(q_subs) > 1:
        w.append(f"질문형 소제목이 {len(q_subs)}개입니다. 상위 블로그는 '메뉴', '내부', 메뉴 이름 같은 짧은 소제목을 씁니다. 질문형은 1개까지.")

    texts = [b.get("text") or "" for b in blocks if b.get("type") in ("text", "subtitle")]
    texts += [b.get("caption") or "" for b in blocks if b.get("type") == "image"]
    n_ph = sum(t.count(PLACEHOLDER) for t in texts) + sum(1 for b in blocks if b.get("type") == "fill")
    if n_ph == 0 and n_img >= 3:
        w.append("주관 평가 자리가 없습니다. 맛 평가, 외관 후기, 느낀 점은 직접 쓰지 말고 fill 블록(직접 입력 자리 + 추천 문구)으로 남기세요.")
    if any(b.get("type") == "fill" and not b.get("suggestions") for b in blocks):
        w.append("추천 문구가 없는 fill 블록이 있습니다. 상황에 맞는 추천 문구를 3개 넣으세요(스타일 가이드 2-1절).")
    off3 = [b.get("topic") or "-" for b in blocks if b.get("type") == "fill" and b.get("suggestions") and len(b["suggestions"]) != 3]
    if off3:
        w.append(f"추천 문구가 3개가 아닌 fill {len(off3)}곳: {off3[:3]}. 사용자가 골라 고쳐 쓰도록 3개씩 넣으세요.")
    subj = [x for t in texts for ln in t.split("\n") if not ln.strip().startswith((PLACEHOLDER, SUGGESTION_PREFIX))
            for x in split_sentences(ln) if SUBJECTIVE.search(x)]
    if subj:
        w.append(f"주관 평가로 보이는 문장 {len(subj)}개: {[x[:30] for x in subj[:3]]}. 사용자 메모에 있는 평가가 아니면 "
                 f"fill 블록의 추천 문구로 옮기세요.")
    return w


# 본문에 들어가면 안 되는 줄: 사진·배치를 설명하는 말과 작업 과정·내부 메모. 독자가 읽을 말이 아닙니다.
# 실제 예(2026-11-27 상암 모음 1~3탄): '라멘 사진 2장을 나란히', '사진 3장을 콜라주로 묶었어요', '버거 세트 사진 한 장',
# '지도 미등록 · 망고 컵 사진 한 장', '상호를 몰라 지도는 빠졌어요', '폴더 이름 그대로 26년 1월~6월 기록이고'.
META_LINE = re.compile(
    r"사진\s?(\d+|한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)\s?장"
    r"|\d+\s?장(을|을\s?다|만)?\s?(나란히|묶|모았|모아|담았|두었|넣었|한\s?번에|연달아|이어)"
    r"|(나란히|옆으로|한\s?줄로|연달아)\s?(담았|담아|두었|뒀|놓았|놨|배치했|배치해|배치할|붙였|붙여|모았|넣었)"
    r"|(콜라주|슬라이드|개별\s?사진)(로|를|에|처럼)"
    r"|사진(을|은|들을|들은)?\s?(묶|모았|모아\s?(봤|뒀|두었)|배치|나란히|한\s?번에)"
    r"|지도\s?(미등록|없음|는\s?빠|가\s?빠|를\s?못|를\s?넣지|가\s?없|는\s?없)"
    r"|(한\s?상|한\s?장|한\s?컷)에\s?(모았|담았|모아)"   # '여러 메뉴를 한 상에 모았어요'(발행 때 사용자가 지운 줄)
    r"|상호를?\s?(몰라|모르)|폴더\s?(이름|명)"   # '이번 1탄은 1번~22번 가게예요'는 사용자가 남긴 줄이라 잡지 않음
)


def meta_lines(blocks: list[dict]) -> list[str]:
    """글(text)·소제목·마무리 상자에서 사진·배치 설명이나 작업 과정이 새어 나온 줄. 추천 문구(fill)는 보지 않습니다."""
    out: list[str] = []
    for b in blocks:
        if b.get("type") in ("text", "subtitle", "quote"):
            for ln in (b.get("text") or "").split("\n"):
                if META_LINE.search(visible(clean_line(ln))):
                    out.append(clean_line(ln))
    return out


def count_placeholders(title: str, blocks: list[dict]) -> dict[str, int]:
    """사용자가 발행 전에 채워야 할 자리 수."""
    texts = [title] + [b.get("text") or b.get("caption") or "" for b in blocks]
    n_fill = sum(1 for b in blocks if b.get("type") == "fill")
    n_sugg = sum(len([s for s in b.get("suggestions") or [] if s.strip()]) for b in blocks if b.get("type") == "fill")
    return {"직접_입력": sum(t.count(PLACEHOLDER) for t in texts) + n_fill,
            "추천_문구_줄": n_sugg + sum(t.count(SUGGESTION_PREFIX) for t in texts),
            "확인필요": sum(len(CHECK_MARK.findall(t)) for t in texts)}
