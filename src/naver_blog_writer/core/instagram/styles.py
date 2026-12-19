"""인스타 캐러셀 디자인 패밀리 정의와 로테이션(최근 사용 패밀리 회피).

고정 브랜드 요소(워드마크 `FOOD.zip | 지역`, Pretendard + 명조, 미세 그레인)는 모든 패밀리가 공유하고,
레이아웃(배지 위치·정렬·종이/풀블리드·프레임)만 패밀리마다 바꿔 피드가 지루하지 않게 합니다.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class InstaStyle:
    style_id: str
    name: str
    desc: str
    best_for: str


STYLES: tuple[InstaStyle, ...] = (
    InstaStyle("editorial_scrim", "에디토리얼 스크림",
               "풀블리드 사진 + 하단 은은한 그라데이션 위 워드마크·2줄 제목. 본문은 무텍스트 화보 + 작은 워드마크.",
               "맛집·공간 전반 (daytrip형)"),
    InstaStyle("pill_curation", "알약 배지 큐레이션",
               "좌상단 색 알약 배지 + 좌측 정렬 굵은 2줄 제목. 본문 라벨은 작은 알약 스티커.",
               "메뉴가 많은 맛집·모음 (catchtable형)"),
    InstaStyle("paper_gallery", "종이 갤러리",
               "웜 오프화이트 종이 + 여백 프레임 사진 + 사진 아래 명조 캡션(사진 위 글자 0자).",
               "카페·디저트·전시·감성 데이트"),
    InstaStyle("film_contact", "필름 컨택트",
               "딥 차콜 바탕 + 얇은 테두리 프레임 + 필름 번호(01A) + 크림색 명조 한 줄.",
               "저녁·술집·여행·필름카메라 컷"),
    InstaStyle("handnote", "손메모 카드",
               "풀블리드 사진 위 살짝 기운 크림 메모지 + 손글씨 제목. 본문은 무텍스트 또는 작은 메모.",
               "커플 데이트·기념일·소소한 일상"),
)
STYLE_IDS: tuple[str, ...] = tuple(s.style_id for s in STYLES)
RECENT_AVOID = 3   # 최근 N개 게시물에 쓴 패밀리는 후보에서 뺍니다(남는 게 부족하면 가장 오래전에 쓴 순으로 채움)


def get_style(style_id: str) -> InstaStyle:
    for s in STYLES:
        if s.style_id == style_id:
            return s
    raise ValueError(f"알 수 없는 style_id입니다: {style_id} (가능: {', '.join(STYLE_IDS)})")


def pick_candidates(recent_style_ids: list[str], n: int = 3, exclude: set[str] | None = None) -> list[InstaStyle]:
    """최근 사용 이력(오래된 → 최신 순)을 받아, 최근 RECENT_AVOID개와 겹치지 않는 패밀리를 우선해 n개 고릅니다.

    exclude(같은 폴더에서 이미 보여 준 후보)는 다시 고르지 않으며, 다 보여 줬으면 처음부터 다시 돕니다.
    """
    exclude = set(exclude or ())
    pool = [s for s in STYLES if s.style_id not in exclude] or list(STYLES)
    recent = recent_style_ids[-RECENT_AVOID:]
    last_used = {sid: i for i, sid in enumerate(recent_style_ids)}
    fresh = [s for s in pool if s.style_id not in recent]
    stale = sorted((s for s in pool if s.style_id in recent), key=lambda s: last_used.get(s.style_id, -1))
    return (fresh + stale)[: max(1, n)]
