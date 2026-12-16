"""썸네일 스타일 카탈로그(선호 17종 + 역동/이모지 6종 + 조합 리믹스 12종) 및 반반(3+3) 추천·이력 엔진.

- 기본 1단계 6안은 **역동·다중사진/조합 3안 + 기존 선호 예시 3안(반반)**으로 구성합니다.
- 같은 글 폴더에 사진이 2장 이상이면 6안 중 **2~3안**을 서로 다른 다중 사진 구도(좌우/상하 2분할·3분할·4분할·폴라로이드 겹침·원형 인셋)로 배정하고,
  단일 사진 슬롯도 아키타입(`archetype`)과 글자 위치가 겹치지 않게 분산해 "글씨 위치만 다른 비슷한 6장"을 구조적으로 차단합니다.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from naver_blog_writer import config
from naver_blog_writer.common import net_guard

DEFAULT_CANDIDATE_COUNT = 6
DEFAULT_PREFERRED_COUNT = 3
DEFAULT_DYNAMIC_COUNT = 3
RECENT_CONFIRMED_LIMIT = 12
SHOWN_SOURCES_LIMIT = 30

MULTI_PHOTO_LAYOUTS = frozenset({
    "split_2_lr",
    "split_2_tb",
    "split_4",
    "split_hero",
    "inset_circle",
    "polaroid_stack",
})

_REF_ID_RE = re.compile(r"^(?:ref_)?#?0*(\d{1,2})$", re.I)


def norm_path_key(path: Path) -> str:
    """macOS NFD/NFC 파일명 차이를 제거한 절대 경로 비교 키를 반환합니다."""
    return unicodedata.normalize("NFC", str(path.resolve()))


def thumbnail_cache_dir() -> Path:
    d = config.CACHE_DIR / "thumbnails"
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclass(frozen=True)
class ThumbnailStyle:
    style_id: str
    name: str
    recommended_topics: tuple[str, ...]
    summary: str
    canva_layout_guide: str
    ref_no: str | None = None
    tier: str = "preferred"  # "preferred" | "dynamic" | "remix"
    archetype: str = "clean_typo"  # "dynamic_sticker" | "multi_photo" | "editorial_poster" | "scrapbook" | "clean_typo"
    layout_mode: str = "full"  # full | split_2_lr | split_2_tb | split_4 | split_hero | inset_circle | polaroid_stack | bottom_white_bar | side_ribbon | top_frame | soft_veil
    scrim_mode: str = "bottom"  # none | bottom | top | center_vignette | full_soft
    text_position: str = "bottom_left"  # bottom_left | bottom_center | top_center | top_left | center | mid_left | diagonal | bar_bottom
    font_mood: str = "bold_gothic"  # bold_gothic | editorial_sans | myungjo | italic_bold | handwriting
    emphasis_mode: str = "plain"  # plain | two_tone | black_strip | word_highlight | label_tape | outline | underline_rule
    accent_mode: str = "none"  # none | color_tag | color_tag_and_note | double_pill | sticker_bubble | postit_checklist | hashtag_bar | corner_note | vertical_ribbon | editorial_header | sub_color_badge
    accent_color: tuple[int, int, int] = (28, 138, 148)
    emoji_accents: tuple[str, ...] = ()
    deco_mode: str = "none"  # none | tape | stamp | speech_tail | arrow_callout | star_rating
    remix_sources: tuple[str, ...] = ()

    @property
    def needs_multi_photos(self) -> bool:
        return self.layout_mode in MULTI_PHOTO_LAYOUTS

    @property
    def target_photo_count(self) -> int:
        if self.layout_mode in ("split_2_lr", "split_2_tb", "inset_circle"):
            return 2
        if self.layout_mode in ("split_hero", "polaroid_stack"):
            return 3
        if self.layout_mode == "split_4":
            return 4
        return 1


# ---------------------------------------------------------------- 선호 17종 카탈로그

PREFERRED_STYLES: tuple[ThumbnailStyle, ...] = (
    ThumbnailStyle(
        style_id="ref_05",
        ref_no="05",
        tier="preferred",
        archetype="editorial_poster",
        name="#05 세로 컬러띠 매거진",
        recommended_topics=("여행", "축제", "쇼핑", "데이트", "특집"),
        summary="좌측 강렬한 마젠타 세로 영문 컬러 띠 + 상단 감성 포인트 + 하단 블랙 바 깔끔한 화이트 2줄 고딕",
        canva_layout_guide=(
            "1080x1080 정방형 잡지 포스터 스타일(#05). 좌측 끝 110px 폭에 비비드 마젠타/버건디 세로 컬러 띠와 세로 방향 굵은 영문 포인트 타이틀, "
            "우측 사진 상단에 작은 감성 손글씨 포인트, 하단에 깔끔한 블랙 바(높이 240px)를 깔고 순백색 산세리프 2줄 메인 타이틀 배치."
        ),
        layout_mode="side_ribbon",
        scrim_mode="bottom",
        text_position="bar_bottom",
        font_mood="bold_gothic",
        emphasis_mode="plain",
        accent_mode="vertical_ribbon",
        accent_color=(204, 24, 96),
    ),
    ThumbnailStyle(
        style_id="ref_09",
        ref_no="09",
        tier="preferred",
        archetype="clean_typo",
        name="#09 하단 그라데이션 더블필",
        recommended_topics=("숙소", "여행", "국내여행", "데이트", "맛집"),
        summary="풀블리드 사진 + 하단 딥 그라데이션 + 둥근 화이트 알약 태그 2개 나란히 + 외곽선 있는 굵은 화이트 2줄 고딕",
        canva_layout_guide=(
            "1080x1080 정방형 풀블리드 배경 사진(#09). 하단 42% 은은한 다크 그라데이션 스크림 처리. "
            "좌측 하단 타이틀 바로 위에 깔끔한 화이트 둥근 알약(Pill) 태그 2개를 가로로 나란히 배치하고, "
            "아래에 가독성 높은 굵은 순백색 2줄 고딕 타이틀(얇은 다크 외곽선/그림자) 배치."
        ),
        layout_mode="full",
        scrim_mode="bottom",
        text_position="bottom_left",
        font_mood="bold_gothic",
        emphasis_mode="outline",
        accent_mode="double_pill",
        accent_color=(245, 246, 250),
    ),
    ThumbnailStyle(
        style_id="ref_10",
        ref_no="10",
        tier="preferred",
        archetype="clean_typo",
        name="#10 다크 감성 중앙 캘리",
        recommended_topics=("맛집", "술집", "이자카야", "음식", "데이트"),
        summary="음식 클로즈업 중앙 은은한 비네팅 + 붓글씨/캘리그라피 대형 타이틀 + 우상단 작은 손글씨·하트 포인트",
        canva_layout_guide=(
            "1080x1080 정방형 음식/술집 풀블리드 클로즈업(#10). 사진 정중앙에 부드러운 원형 다크 비네팅을 깔아 글자 대비 확보. "
            "정중앙에 임팩트 있는 한글 붓글씨·캘리그라피 서체(예: 나눔손글씨 붓/교보손글씨/카페24 빛나는별 느낌)로 메인 타이틀을 크게 배치하고, "
            "바로 위·아래에 작은 화이트 산세리프 서브 문구, 우상단에 작은 손글씨 포인트와 하트 일러스트 추가."
        ),
        layout_mode="full",
        scrim_mode="center_vignette",
        text_position="center",
        font_mood="handwriting",
        emphasis_mode="plain",
        accent_mode="corner_note",
        accent_color=(255, 224, 160),
    ),
    ThumbnailStyle(
        style_id="ref_13",
        ref_no="13",
        tier="preferred",
        archetype="editorial_poster",
        name="#13 노을 컬러태그 · 코너 메모",
        recommended_topics=("국내여행", "여행", "데이트", "카페", "맛집"),
        summary="감성 풍경 풀블리드 + 하단 그라데이션 + 좌하단 그린 사각 태그·화이트 2줄 고딕 + 우상단 작은 손글씨 메모",
        canva_layout_guide=(
            "1080x1080 정방형 감성 풍경/장소 사진(#13). 하단 40% 부드러운 다크 그라데이션. "
            "좌측 하단 위에 선명한 그린 사각 지역/키워드 태그 배지, 바로 아래 굵은 순백색 2줄 고딕 타이틀 배치. "
            "우측 상단 여백에는 얇은 검은 테두리의 작은 감성 손글씨 한 줄 포인트 메모 추가."
        ),
        layout_mode="full",
        scrim_mode="bottom",
        text_position="bottom_left",
        font_mood="bold_gothic",
        emphasis_mode="plain",
        accent_mode="color_tag_and_note",
        accent_color=(36, 178, 72),
    ),
    ThumbnailStyle(
        style_id="ref_14",
        ref_no="14",
        tier="preferred",
        archetype="clean_typo",
        name="#14 브이로그 상단 미니멀",
        recommended_topics=("여행", "데이트", "일상", "카페", "해외여행"),
        summary="박스·그라데이션 없이 사진 상단 여백에 순백색 둥근 고딕 2줄만 미니멀하게 올린 브이로그 감성",
        canva_layout_guide=(
            "1080x1080 정방형 브이로그 감성 풀블리드 사진(#14). 인위적인 박스나 짙은 그라데이션 없이 사진 원본의 자연스러운 색감을 살림. "
            "상단 중앙 여백(상단 18~32% 지점)에 깔끔하고 부드러운 둥근 고딕 순백색 2줄 타이틀과 은은한 드롭섀도만 미니멀하게 배치."
        ),
        layout_mode="full",
        scrim_mode="none",
        text_position="top_center",
        font_mood="editorial_sans",
        emphasis_mode="plain",
        accent_mode="none",
        accent_color=(255, 255, 255),
    ),
    ThumbnailStyle(
        style_id="ref_17",
        ref_no="17",
        tier="preferred",
        archetype="editorial_poster",
        name="#17 블랙띠 옐로우 고대비",
        recommended_topics=("정보", "여행", "취업준비", "결혼준비", "맛집", "쇼핑"),
        summary="풀블리드 사진 좌측 중단 코랄 작은 배지 + 블랙 띠 박스 위 화이트·옐로우 고대비 굵은 고딕 2줄 + 서브 띠",
        canva_layout_guide=(
            "1080x1080 정방형 정보·후킹형 풀블리드 사진(#17). 좌측 중단~하단에 코랄/레드 둥근 사각 작은 포인트 배지를 올리고, "
            "바로 아래 줄마다 선명한 블랙 직사각 띠 배경을 깐 초대형 굵은 고딕 2줄(1줄 순백색, 2줄 밝은 옐로우)과 작은 옐로우 서브 띠 배치."
        ),
        layout_mode="full",
        scrim_mode="bottom",
        text_position="mid_left",
        font_mood="bold_gothic",
        emphasis_mode="black_strip",
        accent_mode="color_tag",
        accent_color=(235, 92, 68),
    ),
    ThumbnailStyle(
        style_id="ref_19",
        ref_no="19",
        tier="preferred",
        archetype="scrapbook",
        name="#19 포스트잇 체크리스트",
        recommended_topics=("일상", "맛집", "카페", "결혼준비", "취업준비"),
        summary="감성 탑뷰 사진 모서리에 종이 포스트잇·체크리스트 메모 스티커를 얹은 다이어리 기록형 썸네일",
        canva_layout_guide=(
            "1080x1080 정방형 다이어리·기록형 풀블리드 사진(#19). 사진 중앙 피사체를 가리지 않도록 "
            "좌측 상단에 찢어진 크림 메모지/포스트잇 스티커 스타일의 타이틀 박스를 살짝 기울여 올리고, "
            "좌측 하단에는 체크박스(☑)가 들어간 작은 흰색 메모지 스티커에 서브 문구를 적는 아기자기한 기록 감성으로 구성."
        ),
        layout_mode="full",
        scrim_mode="none",
        text_position="top_left",
        font_mood="handwriting",
        emphasis_mode="plain",
        accent_mode="postit_checklist",
        accent_color=(252, 248, 228),
    ),
    ThumbnailStyle(
        style_id="ref_20",
        ref_no="20",
        tier="preferred",
        archetype="clean_typo",
        name="#20 딥그라데이션 투톤 타이틀",
        recommended_topics=("해외여행", "숙소", "여행", "맛집", "쇼핑"),
        summary="풀블리드 사진 + 하단 딥 그라데이션 + 상단 작은 서브줄 + 굵은 화이트·옐로우 투톤 메인 + 하단 요약줄",
        canva_layout_guide=(
            "1080x1080 정방형 풀블리드 장소/숙소 사진(#20). 하단 45% 깊은 다크 그라데이션. "
            "좌측 하단 정렬로 맨 위에 작은 흰색 서브 문구, 가운데에 가장 큰 굵은 고딕 메인 타이틀(핵심 키워드 또는 둘째 줄은 옐로우 포인트), "
            "바로 아래에 정돈된 굵은 화이트 보조 문구를 3단 위계로 배치."
        ),
        layout_mode="full",
        scrim_mode="bottom",
        text_position="bottom_left",
        font_mood="bold_gothic",
        emphasis_mode="two_tone",
        accent_mode="none",
        accent_color=(255, 212, 82),
    ),
    ThumbnailStyle(
        style_id="ref_21",
        ref_no="21",
        tier="preferred",
        archetype="clean_typo",
        name="#21 감성 풍경 수평선 에디토리얼",
        recommended_topics=("해외여행", "여행", "카페", "데이트", "일상"),
        summary="여백 있는 감성 사진 + 하단 소프트 그라데이션 + 좌하단 화이트 타이틀·얇은 수평 구분선·미니 서브 캡션",
        canva_layout_guide=(
            "1080x1080 정방형 감성 풍경/카페 사진(#21). 하단 38% 부드러운 다크 그라데이션. "
            "좌측 하단에 정갈한 순백색 산세리프 1줄 메인 + 조금 얇은 2줄 보조 타이틀, 그 아래 짧은 얇은 흰색 수평선 1줄과 미니멀한 하단 캡션 배치."
        ),
        layout_mode="full",
        scrim_mode="bottom",
        text_position="bottom_left",
        font_mood="editorial_sans",
        emphasis_mode="underline_rule",
        accent_mode="none",
        accent_color=(255, 255, 255),
    ),
    ThumbnailStyle(
        style_id="ref_22",
        ref_no="22",
        tier="preferred",
        archetype="scrapbook",
        name="#22 심플 폴라로이드 하단 화이트바",
        recommended_topics=("쇼핑", "리뷰", "제품", "카페", "결혼준비", "맛집"),
        summary="상단 78% 선명한 사진 + 하단 순백색 깔끔한 바 영역에 중앙 정렬 작은 서브와 굵은 블랙 메인 캡션",
        canva_layout_guide=(
            "1080x1080 정방형 심플 리뷰 카드(#22). 상단 78%는 군더더기 없는 선명한 사진, 하단 22%는 깨끗한 순백색 바 영역으로 분할. "
            "하단 화이트 바 정중앙에 작은 회색 서브 문구와 굵고 또렷한 블랙 고딕 메인 타이틀을 정갈하게 배치."
        ),
        layout_mode="bottom_white_bar",
        scrim_mode="none",
        text_position="bar_bottom",
        font_mood="bold_gothic",
        emphasis_mode="plain",
        accent_mode="none",
        accent_color=(32, 34, 40),
    ),
    ThumbnailStyle(
        style_id="ref_24",
        ref_no="24",
        tier="preferred",
        archetype="editorial_poster",
        name="#24 퍼플 태그 스트리트 고딕",
        recommended_topics=("해외여행", "여행", "데이트", "쇼핑", "맛집"),
        summary="거리·장소 풀블리드 + 하단 그라데이션 + 선명한 퍼플 사각 태그 배지 + 굵은 화이트 2줄 강조 타이포",
        canva_layout_guide=(
            "1080x1080 정방형 스트리트/여행 풀블리드 사진(#24). 하단 42% 다크 그라데이션. "
            "좌측 하단 위에 감각적인 퍼플(보라) 사각 라운드 태그 배지, 바로 아래 두껍고 임팩트 있는 순백색 2줄 고딕 타이틀 배치."
        ),
        layout_mode="full",
        scrim_mode="bottom",
        text_position="bottom_left",
        font_mood="bold_gothic",
        emphasis_mode="plain",
        accent_mode="color_tag",
        accent_color=(128, 74, 178),
    ),
    ThumbnailStyle(
        style_id="ref_25",
        ref_no="25",
        tier="preferred",
        archetype="dynamic_sticker",
        name="#25 계단식 감성 손글씨",
        recommended_topics=("숙소", "국내여행", "카페", "데이트", "여행"),
        summary="감성 배경 위 작은 화이트 알약 태그 2~3개 + 좌측에서 우측으로 계단식 배치한 민트/화이트 감성 손글씨",
        canva_layout_guide=(
            "1080x1080 정방형 감성 숙소/카페 풀블리드 사진(#25). 중단 좌측에 작은 화이트 알약 키워드 태그 2~3개를 나란히 올리고, "
            "1줄은 좌측 중단, 2줄은 우측 하단으로 어긋난 계단식(대각선) 구도로 청량한 민트/화이트 감성 손글씨 서체(얇은 다크 테두리)를 크게 배치."
        ),
        layout_mode="full",
        scrim_mode="center_vignette",
        text_position="diagonal",
        font_mood="handwriting",
        emphasis_mode="outline",
        accent_mode="double_pill",
        accent_color=(96, 206, 178),
    ),
    ThumbnailStyle(
        style_id="ref_30",
        ref_no="30",
        tier="preferred",
        archetype="clean_typo",
        name="#30 하단 중앙 클린 화이트",
        recommended_topics=("카페", "일상", "정보", "취업준비", "맛집"),
        summary="감성 사진 하단 중앙에 배지·박스 없이 큼직하고 깔끔한 화이트 둥근 고딕과 은은한 그림자만 배치",
        canva_layout_guide=(
            "1080x1080 정방형 감성 카페/일상 풀블리드 사진(#30). 하단 28%만 아주 은은한 다크 그라데이션. "
            "불필요한 배지·선·박스 없이 하단 중앙에 또렷한 순백색 둥근 고딕 타이틀(1~2줄)과 자연스러운 드롭섀도만 미니멀하게 배치."
        ),
        layout_mode="full",
        scrim_mode="bottom",
        text_position="bottom_center",
        font_mood="editorial_sans",
        emphasis_mode="plain",
        accent_mode="none",
        accent_color=(255, 255, 255),
    ),
    ThumbnailStyle(
        style_id="ref_31",
        ref_no="31",
        tier="preferred",
        archetype="editorial_poster",
        name="#31 초대형 이탤릭 투톤",
        recommended_topics=("카페", "맛집", "데이트", "여행", "후기"),
        summary="풀블리드 사진 하단 그라데이션 + 상단 작은 태그줄 + 살짝 기울어진(이탤릭) 초대형 화이트→옐로우 투톤 타이포",
        canva_layout_guide=(
            "1080x1080 정방형 풀블리드 카페/맛집 사진(#31). 하단 44% 다크 그라데이션. "
            "좌측 하단에 작은 화이트 상단 라벨줄, 바로 아래 살짝 기울어진(이탤릭) 초굵은 초대형 2줄 타이포(1줄 순백색, 2줄 밝은 옐로우 강조), "
            "맨 아래 얇은 서브 캡션 1줄로 강렬한 시선 집중."
        ),
        layout_mode="full",
        scrim_mode="bottom",
        text_position="bottom_left",
        font_mood="italic_bold",
        emphasis_mode="two_tone",
        accent_mode="none",
        accent_color=(255, 224, 92),
    ),
    ThumbnailStyle(
        style_id="ref_32",
        ref_no="32",
        tier="preferred",
        archetype="editorial_poster",
        name="#32 핵심 단어 옐로우 하이라이트",
        recommended_topics=("정보", "여행", "쇼핑", "결혼준비", "취업준비", "맛집"),
        summary="좌측 중단 오렌지 작은 배지 + 화이트 굵은 고딕 속 핵심 단어 1개에만 옐로우 형광 박스 하이라이트",
        canva_layout_guide=(
            "1080x1080 정방형 실용 꿀팁·정보 풀블리드 사진(#32). 배경 중앙부에 은은한 다크 비네팅. "
            "좌측 중단에 선명한 오렌지 작은 뱃지, 그 아래 굵은 순백색 2줄 고딕 타이틀을 두되 가장 핵심이 되는 단어 1개 뒤에만 "
            "밝은 옐로우 형광 박스(블랙 글자) 하이라이트를 적용하고 하단에 얇은 옐로우 서브 캡션 배치."
        ),
        layout_mode="full",
        scrim_mode="center_vignette",
        text_position="mid_left",
        font_mood="bold_gothic",
        emphasis_mode="word_highlight",
        accent_mode="color_tag",
        accent_color=(238, 114, 52),
    ),
    ThumbnailStyle(
        style_id="ref_36",
        ref_no="36",
        tier="preferred",
        archetype="dynamic_sticker",
        name="#36 커플 감성 말풍선 · 스티커",
        recommended_topics=("데이트", "여행", "해외여행", "국내여행"),
        summary="상단 여백에 손글씨 말풍선 배지 + 굵은 블랙 외곽선 화이트 타이틀 + 코랄 알약 서브 + 하단 2줄 안내 자막",
        canva_layout_guide=(
            "1080x1080 정방형 커플 여행/데이트 풀블리드 사진(#36). 인물/주인공을 가리지 않도록 상단 여백에 "
            "우상단 손글씨 말풍선 배지(예: 3박 4일 / 커플 데이트), 좌측 작은 여행 스티커 포인트, 중앙에 두꺼운 블랙 외곽선이 들어간 "
            "둥근 순백색 메인 타이틀과 코랄/레드 알약 서브 배지를 올리고, 맨 하단에 작은 화이트 자막 1~2줄 배치."
        ),
        layout_mode="full",
        scrim_mode="top",
        text_position="top_center",
        font_mood="handwriting",
        emphasis_mode="outline",
        accent_mode="sticker_bubble",
        accent_color=(226, 78, 86),
        emoji_accents=("💛", "✨"),
        deco_mode="speech_tail",
    ),
    ThumbnailStyle(
        style_id="ref_41",
        ref_no="41",
        tier="preferred",
        archetype="multi_photo",
        name="#41 4분할 먹방 중앙 블랙띠",
        recommended_topics=("맛집", "음식", "데이트", "모음집", "여행", "카페"),
        summary="같은 글 폴더의 사진 2~4장을 깔끔하게 분할한 배경 + 정중앙 블랙 띠 배경 위 순백색 굵은 타이포",
        canva_layout_guide=(
            "1080x1080 정방형 다중 사진 4분할 썸네일(#41). 개별 업로드된 2~4장 사진을 Canva 2×2(또는 3컷) 그리드 프레임에 깔끔하게 배치하고, "
            "정중앙에 줄마다 꽉 찬 블랙 직사각 띠 배경을 깐 또렷한 순백색 굵은 고딕 타이틀과 작은 포인트 서브를 분리 레이어로 배치."
        ),
        layout_mode="split_4",
        scrim_mode="none",
        text_position="center",
        font_mood="bold_gothic",
        emphasis_mode="black_strip",
        accent_mode="none",
        accent_color=(255, 212, 82),
    ),
)

# ---------------------------------------------------------------- 신규 역동 · 이모지 · 다중사진 6종 카탈로그

DYNAMIC_STYLES: tuple[ThumbnailStyle, ...] = (
    ThumbnailStyle(
        style_id="dyn_split2_contrast",
        tier="dynamic",
        archetype="multi_photo",
        name="역동 · 좌우 2분할 이모지 팝",
        recommended_topics=("맛집", "카페", "데이트", "여행", "쇼핑", "후기"),
        summary="사진 2장을 좌우 5:5 대비 배치 + 중앙 외곽선 볼드 타이틀 + 별점/이모지 스티커로 시선을 확 끄는 다중 컷",
        canva_layout_guide=(
            "1080x1080 정방형 좌우 2분할 역동 썸네일. 개별 업로드된 사진 2장을 Canva 좌우 2분할 프레임(가운데 얇은 화이트 구분선)에 각각 배치해 "
            "사용자가 사진 위치·크롭을 자유롭게 고칠 수 있게 구성. 중앙에 두꺼운 다크 외곽선 화이트+옐로우 2줄 타이틀을 올리고, "
            "상단·코너에 개별 삭제 가능한 이모지 스티커(🔥·✨)와 별점/포인트 배지를 생동감 있게 배치."
        ),
        layout_mode="split_2_lr",
        scrim_mode="center_vignette",
        text_position="center",
        font_mood="bold_gothic",
        emphasis_mode="outline",
        accent_mode="sub_color_badge",
        accent_color=(242, 96, 56),
        emoji_accents=("🔥", "✨"),
        deco_mode="star_rating",
    ),
    ThumbnailStyle(
        style_id="dyn_polaroid_tape",
        tier="dynamic",
        archetype="scrapbook",
        name="역동 · 폴라로이드 겹침 · 테이프",
        recommended_topics=("데이트", "카페", "여행", "국내여행", "맛집", "일상"),
        summary="기울어진 폴라로이드 사진 2~3장 겹침 + 상단 마스킹테이프 + 감성 손글씨와 이모지 스티커를 얹은 스크랩북형",
        canva_layout_guide=(
            "1080x1080 정방형 폴라로이드 스크랩북 다중 컷 썸네일. 밝은 크림/웜베이지 배경 위에 개별 업로드된 사진 2~3장을 "
            "흰색 폴라로이드 프레임에 넣어 살짝 서로 다른 각도(-5°/+6°)로 자연스럽게 겹쳐 배치하고, 위 모서리에 반투명 마스킹테이프 그래픽을 부착. "
            "하단 여백에 감성 손글씨/굵은 고딕 타이틀과 개별 편집 가능한 이모지 스티커(📸·💛)를 배치."
        ),
        layout_mode="polaroid_stack",
        scrim_mode="none",
        text_position="bottom_center",
        font_mood="handwriting",
        emphasis_mode="label_tape",
        accent_mode="corner_note",
        accent_color=(232, 136, 98),
        emoji_accents=("📸", "💛"),
        deco_mode="tape",
    ),
    ThumbnailStyle(
        style_id="dyn_emoji_pop",
        tier="dynamic",
        archetype="dynamic_sticker",
        name="역동 · 이모지 말풍선 콜아웃",
        recommended_topics=("맛집", "술집", "카페", "데이트", "쇼핑", "정보"),
        summary="꼬리 달린 말풍선 배지 + 핵심 단어 옐로우 형광 하이라이트 + 큼직한 이모지 스티커로 클릭률을 높이는 역동형",
        canva_layout_guide=(
            "1080x1080 정방형 역동적 이모지·말풍선 썸네일. 대표사진을 풀블리드로 깔고 상·하단 대비를 확보한 뒤, "
            "우상단에 꼬리가 달린 화이트 말풍선 배지와 큼직한 주제 맞춤 이모지/아이콘 스티커(🔥·📍)를 독립 레이어로 배치. "
            "메인 타이틀은 굵은 산세리프 2줄에 핵심 단어 1개에만 밝은 옐로우 형광 박스를 적용해 시선을 즉시 고정."
        ),
        layout_mode="full",
        scrim_mode="bottom",
        text_position="bottom_left",
        font_mood="bold_gothic",
        emphasis_mode="word_highlight",
        accent_mode="sticker_bubble",
        accent_color=(255, 198, 52),
        emoji_accents=("🔥", "📍"),
        deco_mode="speech_tail",
    ),
    ThumbnailStyle(
        style_id="dyn_stamp_food",
        tier="dynamic",
        archetype="dynamic_sticker",
        name="역동 · 원형 스탬프 · 투톤 포인트",
        recommended_topics=("맛집", "음식", "디저트", "카페", "여행", "후기"),
        summary="우상단 살짝 기울어진 원형 추천 도장 스탬프 + 이모지 스티커 + 초대형 이탤릭 투톤 타이포",
        canva_layout_guide=(
            "1080x1080 정방형 원형 도장 스탬프 역동 썸네일. 대표사진 풀블리드 우상단에 살짝 기울어진 원형 스탬프(이중 테두리 도장 뱃지)와 "
            "주제 이모지 스티커(🍽️·👍)를 독립 편집 레이어로 올리고, 하단 다크 그라데이션 위에 살짝 기울어진 초대형 화이트→옐로우 투톤 2줄 타이틀을 배치."
        ),
        layout_mode="full",
        scrim_mode="bottom",
        text_position="bottom_left",
        font_mood="italic_bold",
        emphasis_mode="two_tone",
        accent_mode="color_tag",
        accent_color=(255, 212, 74),
        emoji_accents=("🍽️", "👍"),
        deco_mode="stamp",
    ),
    ThumbnailStyle(
        style_id="dyn_split2_tb_sticker",
        tier="dynamic",
        archetype="multi_photo",
        name="역동 · 상하 2분할 · 화살표 콜아웃",
        recommended_topics=("맛집", "여행", "숙소", "데이트", "카페", "쇼핑"),
        summary="상단(외관/분위기) + 하단(메뉴/디테일) 상하 2분할 + 중앙 블랙 띠 타이틀 + 손그림 화살표·이모지 포인트",
        canva_layout_guide=(
            "1080x1080 정방형 상하 2분할 역동 썸네일. 개별 업로드된 사진 2장을 상단 50% / 하단 50% Canva 그리드 프레임에 각각 배치하고, "
            "경계선 중앙에 선명한 블랙 띠 + 화이트/옐로우 2줄 타이포를 올린 뒤, 손그림 화살표 콜아웃과 이모지 스티커(✨·📍)를 독립 레이어로 추가."
        ),
        layout_mode="split_2_tb",
        scrim_mode="none",
        text_position="center",
        font_mood="bold_gothic",
        emphasis_mode="black_strip",
        accent_mode="color_tag",
        accent_color=(46, 178, 128),
        emoji_accents=("✨", "📍"),
        deco_mode="arrow_callout",
    ),
    ThumbnailStyle(
        style_id="dyn_hero3_emoji",
        tier="dynamic",
        archetype="multi_photo",
        name="역동 · 3컷 히어로 · 라벨·별점",
        recommended_topics=("맛집", "데이트", "여행", "모음집", "카페", "결혼준비"),
        summary="상단 큰 대표컷 1 + 하단 보조컷 2의 3분할 구도 + 깔끔한 화이트 라벨 테이프 + 별점/이모지 스티커",
        canva_layout_guide=(
            "1080x1080 정방형 3컷 히어로 다중 사진 썸네일. 개별 업로드된 사진 3장을 상단 큰 1컷(56%) + 하단 2컷(44%) Canva 프레임에 각각 배치하고, "
            "좌측 중단 경계에 화이트 라벨 테이프 2줄 블랙 타이틀과 우상단 이모지(😋·⭐)·별점 스티커를 개별 편집 가능한 레이어로 배치."
        ),
        layout_mode="split_hero",
        scrim_mode="none",
        text_position="mid_left",
        font_mood="bold_gothic",
        emphasis_mode="label_tape",
        accent_mode="color_tag",
        accent_color=(236, 98, 66),
        emoji_accents=("😋", "⭐"),
        deco_mode="star_rating",
    ),
)

# ---------------------------------------------------------------- 조합 리믹스 12종 카탈로그 (기존 하위 호환 유지)

REMIX_STYLES: tuple[ThumbnailStyle, ...] = (
    ThumbnailStyle(
        style_id="remix_minimal_myungjo",
        tier="remix",
        archetype="clean_typo",
        name="조합 · 상단 여백 감성 명조",
        recommended_topics=("여행", "카페", "데이트", "일상", "결혼준비"),
        summary="#14 상단 여백 미니멀 배치 + #40/#45 우아한 감성 명조 폰트 + #13 우상단 손글씨 포인트를 결합한 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 오리지널 리믹스(#14 상단 여백 + #40 감성 명조 + #13 코너 포인트). "
            "사진 상단 30%에 아주 부드러운 소프트 스크림만 깔고, 상단 중앙에 우아한 한글 명조/세리프 서체(예: 나눔명조/리디바탕/마루부리) "
            "순백색 2줄 타이틀 + 얇은 가로 포인트선, 우상단에 작은 감성 메모 추가."
        ),
        layout_mode="full",
        scrim_mode="top",
        text_position="top_center",
        font_mood="myungjo",
        emphasis_mode="underline_rule",
        accent_mode="corner_note",
        accent_color=(244, 214, 152),
        remix_sources=("#14 상단 여백 배치", "#40 감성 명조", "#13 코너 메모"),
    ),
    ThumbnailStyle(
        style_id="remix_split_hero_highlight",
        tier="remix",
        archetype="multi_photo",
        name="조합 · 상단메인+하단분할 하이라이트",
        recommended_topics=("맛집", "데이트", "여행", "모음집", "카페"),
        summary="#43 상단 대형 메인+하단 2~3분할 구도 + #32 핵심 단어 옐로우 하이라이트 + #17 컬러 배지를 결합한 분할 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 다중 사진 분할 오리지널 리믹스(#43 상단메인+하단분할 + #32 옐로우 하이라이트). "
            "개별 업로드된 3~4장 사진을 상단 메인 + 하단 분할 Canva 그리드 프레임에 배치하고, 경계선 중앙에 다크 소프트 띠를 깐 뒤 "
            "작은 컬러 배지와 순백색 굵은 고딕 2줄 중 핵심 단어 1개에만 밝은 옐로우 형광 하이라이트 적용."
        ),
        layout_mode="split_hero",
        scrim_mode="center_vignette",
        text_position="center",
        font_mood="bold_gothic",
        emphasis_mode="word_highlight",
        accent_mode="color_tag",
        accent_color=(235, 92, 68),
        remix_sources=("#43 상단메인+하단분할", "#32 단어 하이라이트", "#17 컬러 배지"),
    ),
    ThumbnailStyle(
        style_id="remix_inset_italic",
        tier="remix",
        archetype="multi_photo",
        name="조합 · 원형 인셋 이탤릭 투톤",
        recommended_topics=("맛집", "음식", "카페", "쇼핑", "후기"),
        summary="#27/#38 우상단 원형 보조컷 인셋 + #31 초대형 이탤릭 투톤 + #21 수평선을 결합한 분할 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 원형 인셋 분할 오리지널 리믹스(#27/#38 원형 보조컷 + #31 이탤릭 투톤 + #21 수평선). "
            "대표사진 풀블리드 우측 상단에 두 번째 개별 에셋을 흰색 테두리 원형 프레임으로 겹쳐 배치하고, 하단 42% 다크 그라데이션 위 좌측 하단에 "
            "살짝 기울어진 초대형 화이트→옐로우 이탤릭 2줄 타이틀과 얇은 가로선·서브 문구 배치."
        ),
        layout_mode="inset_circle",
        scrim_mode="bottom",
        text_position="bottom_left",
        font_mood="italic_bold",
        emphasis_mode="two_tone",
        accent_mode="none",
        accent_color=(255, 224, 92),
        remix_sources=("#27 원형 인셋", "#31 이탤릭 투톤", "#21 수평선"),
    ),
    ThumbnailStyle(
        style_id="remix_editorial_cover",
        tier="remix",
        archetype="editorial_poster",
        name="조합 · 매거진 커버 명조 에디토리얼",
        recommended_topics=("카페", "여행", "쇼핑", "결혼준비", "데이트"),
        summary="#07 매거진 상단 영문 미니 헤더 + #40 중앙 감성 명조 + #09 하단 더블 알약을 결합한 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 매거진 커버 오리지널 리믹스(#07 상단 영문 헤더 + #40 감성 명조 + #09 더블 알약). "
            "상단 중앙에 자간 넓은 미니 영문 헤더(예: COUPLE DATE MAGAZINE)와 상단 소프트 스크림 위 세련된 한글 명조 2줄, "
            "하단에는 깔끔한 화이트 알약 키워드 태그 2개를 정갈하게 배치."
        ),
        layout_mode="full",
        scrim_mode="top",
        text_position="top_center",
        font_mood="myungjo",
        emphasis_mode="plain",
        accent_mode="editorial_header",
        accent_color=(245, 240, 232),
        remix_sources=("#07 매거진 영문 헤더", "#40 감성 명조", "#09 알약 포인트"),
    ),
    ThumbnailStyle(
        style_id="remix_wood_sub_badge",
        tier="remix",
        archetype="clean_typo",
        name="조합 · 센터 볼드 + 컬러 서브배지",
        recommended_topics=("카페", "맛집", "데이트", "일상"),
        summary="#35 중앙 굵은 타이틀·바로 아래 컬러 서브 직사각 배지 + #30 클린 여백 감성을 결합한 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 센터 포인트 오리지널 리믹스(#35 중앙 타이틀+컬러 서브배지 + #30 클린 감성). "
            "사진 정중앙에 은은한 비네팅만 주고 굵고 선명한 순백색 중앙 정렬 메인 타이틀을 배치한 뒤, "
            "바로 아래 테라코타/코랄 직사각 컬러 박스 안에 깔끔한 화이트 서브 문구를 넣어 시선을 집중."
        ),
        layout_mode="full",
        scrim_mode="center_vignette",
        text_position="center",
        font_mood="bold_gothic",
        emphasis_mode="outline",
        accent_mode="sub_color_badge",
        accent_color=(196, 88, 62),
        remix_sources=("#35 중앙 컬러 서브배지", "#30 클린 화이트", "#09 외곽선"),
    ),
    ThumbnailStyle(
        style_id="remix_hashtag_bubble",
        tier="remix",
        archetype="dynamic_sticker",
        name="조합 · 커플 말풍선 + 해시태그 화이트바",
        recommended_topics=("데이트", "여행", "국내여행", "해외여행", "카페"),
        summary="#36 상단 말풍선·외곽선 감성 타이틀 + #42 하단 화이트 바·해시태그 알약을 결합한 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 데이트 코스 오리지널 리믹스(#36 상단 말풍선 + #42 하단 해시태그 화이트바). "
            "상단 여백에 감성 말풍선 배지와 깔끔한 외곽선 화이트 메인 타이틀을 올리고, "
            "하단 18%에 화이트 바 + 파스텔 해시태그 알약 2~3개와 코스 요약 문구 배치."
        ),
        layout_mode="full",
        scrim_mode="top",
        text_position="top_center",
        font_mood="handwriting",
        emphasis_mode="outline",
        accent_mode="hashtag_bar",
        accent_color=(72, 118, 178),
        emoji_accents=("✨",),
        deco_mode="speech_tail",
        remix_sources=("#36 말풍선·외곽선", "#42 해시태그 화이트바", "#14 상단 배치"),
    ),
    ThumbnailStyle(
        style_id="remix_label_tape_modern",
        tier="remix",
        archetype="scrapbook",
        name="조합 · 화이트 라벨 테이프 + 컬러 태그",
        recommended_topics=("맛집", "음식", "쇼핑", "정보", "리뷰"),
        summary="사용자 화이트 라벨 테이프 + #24 퍼플/컬러 사각 태그 + #21 하단 얇은 수평선을 결합한 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 모던 라벨 오리지널 리믹스(화이트 라벨 테이프 + #24 컬러 태그 + #21 수평선). "
            "선명한 풀블리드 사진 좌측 하단에 선명한 컬러 태그 배지를 올리고, 그 아래 줄마다 순백색 직사각 라벨 배경을 깐 "
            "굵은 블랙 둥근 고딕 2줄 타이틀, 하단 얇은 흰색 수평선과 서브 문구 배치."
        ),
        layout_mode="full",
        scrim_mode="bottom",
        text_position="bottom_left",
        font_mood="bold_gothic",
        emphasis_mode="label_tape",
        accent_mode="color_tag",
        accent_color=(128, 74, 178),
        remix_sources=("사용자 화이트 라벨", "#24 컬러 태그", "#21 수평선"),
    ),
    ThumbnailStyle(
        style_id="remix_cream_polaroid_myungjo",
        tier="remix",
        archetype="scrapbook",
        name="조합 · 크림 폴라로이드 감성 명조",
        recommended_topics=("카페", "베이커리", "결혼준비", "쇼핑", "일상"),
        summary="#01/#08 크림 폴라로이드 프레임 + #45 웜베이지 우아한 명조 + #22 중앙 캡션을 결합한 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 크림 폴라로이드 오리지널 리믹스(#01/#08 폴라로이드 프레임 + #45 감성 명조 + #22 하단 캡션). "
            "부드러운 웜크림 배경에 사방 여백을 둔 상단 사진 프레임을 올리고, 좌상단 작은 컬러 배지와 하단 크림 여백 중앙에 "
            "우아한 다크 브라운 명조 서체 메인 타이틀 + 얇은 산세리프 서브 문구 배치."
        ),
        layout_mode="top_frame",
        scrim_mode="none",
        text_position="bar_bottom",
        font_mood="myungjo",
        emphasis_mode="plain",
        accent_mode="color_tag",
        accent_color=(138, 98, 72),
        remix_sources=("#01/#08 폴라로이드 프레임", "#45 우아한 명조", "#22 하단 캡션"),
    ),
    ThumbnailStyle(
        style_id="remix_soft_veil_minimal",
        tier="remix",
        archetype="clean_typo",
        name="조합 · 소프트 베일 명조 카드",
        recommended_topics=("결혼준비", "취업준비", "일상", "정보", "에세이"),
        summary="#48 소프트 베일 + 사용자 얇은 라인 테두리 + #45 우아한 명조 + #09 화이트 알약 서브를 결합한 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 소프트 베일 카드 오리지널 리믹스(#48 소프트 베일 + #45 명조 + #09 화이트 알약). "
            "배경 사진 위에 62% 웜화이트 반투명 베일과 사방 40px 안쪽 얇은 샴페인 베이지 라운드 테두리, "
            "정중앙에 또렷한 다크 브라운 한글 명조 2줄 타이틀과 바로 아래 화이트 알약 서브 문구 배치."
        ),
        layout_mode="soft_veil",
        scrim_mode="none",
        text_position="center",
        font_mood="myungjo",
        emphasis_mode="plain",
        accent_mode="none",
        accent_color=(186, 134, 112),
        remix_sources=("#48 소프트 베일", "#45 우아한 명조", "#09 화이트 알약"),
    ),
    ThumbnailStyle(
        style_id="remix_top_hook_bar",
        tier="remix",
        archetype="editorial_poster",
        name="조합 · 상단 다크바 후킹 + 단어 강조",
        recommended_topics=("정보", "맛집", "쇼핑", "취업준비", "여행"),
        summary="#11 상단 다크바 질문 후킹 구도 + #32 핵심 단어 옐로우 하이라이트를 결합한 고클릭 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 상단 후킹 오리지널 리믹스(#11 상단 다크바 + #32 옐로우 단어 하이라이트). "
            "상단 30%에 깔끔한 반투명 다크 바를 깔고 좌측 정렬 굵은 순백색 2줄 후킹 타이틀을 배치하되, "
            "핵심 단어 1개에만 밝은 옐로우 형광 박스 하이라이트를 넣어 시선을 즉시 고정하고 하단 70% 사진은 온전히 노출."
        ),
        layout_mode="full",
        scrim_mode="top",
        text_position="top_left",
        font_mood="bold_gothic",
        emphasis_mode="word_highlight",
        accent_mode="color_tag",
        accent_color=(238, 114, 52),
        remix_sources=("#11 상단 다크바 후킹", "#32 단어 하이라이트"),
    ),
    ThumbnailStyle(
        style_id="remix_outline_top_food",
        tier="remix",
        archetype="dynamic_sticker",
        name="조합 · 상단 아웃라인 + 하단 투톤 서브",
        recommended_topics=("맛집", "음식", "디저트", "카페", "후기"),
        summary="#06 상단 아웃라인 깔끔 타이포 + #31 투톤 컬러감 + #10 코너 손글씨를 결합한 먹방 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 음식 주인공 강조 오리지널 리믹스(#06 상단 아웃라인 + #31 투톤 컬러 + #10 코너 포인트). "
            "중앙 음식 피사체를 전혀 가리지 않도록 상단 중앙에 두꺼운 다크 외곽선의 화이트+옐로우 투톤 굵은 타이포를 올리고, "
            "하단에는 미니멀한 흰색 서브 캡션과 우상단 감성 포인트를 배치."
        ),
        layout_mode="full",
        scrim_mode="top",
        text_position="top_center",
        font_mood="bold_gothic",
        emphasis_mode="outline",
        accent_mode="corner_note",
        accent_color=(255, 224, 92),
        remix_sources=("#06 상단 아웃라인", "#31 투톤 감성", "#10 코너 메모"),
    ),
    ThumbnailStyle(
        style_id="remix_ribbon_italic_poster",
        tier="remix",
        archetype="editorial_poster",
        name="조합 · 딥그린 컬러띠 + 이탤릭 포스터",
        recommended_topics=("여행", "쇼핑", "데이트", "맛집", "특집"),
        summary="#05 좌측 세로 컬러 띠 구도 + #31 이탤릭 투톤 타이포 + #13 딥그린 포인트 컬러를 결합한 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 에디토리얼 포스터 오리지널 리믹스(#05 세로 컬러띠 + #31 이탤릭 투톤 + #13 딥그린 컬러). "
            "좌측 끝에 차분한 딥그린/에메랄드 세로 영문 포인트 띠를 두고, 하단 다크 그라데이션 바 위에 "
            "살짝 기울어진 화이트+소프트 옐로우 이탤릭 2줄 타이틀과 서브 문구를 깔끔하게 배치."
        ),
        layout_mode="side_ribbon",
        scrim_mode="bottom",
        text_position="bar_bottom",
        font_mood="italic_bold",
        emphasis_mode="two_tone",
        accent_mode="vertical_ribbon",
        accent_color=(24, 124, 98),
        remix_sources=("#05 세로 컬러띠", "#31 이탤릭 투톤", "#13 그린 포인트"),
    ),
)

THUMBNAIL_STYLES: tuple[ThumbnailStyle, ...] = PREFERRED_STYLES
DYNAMIC_AND_REMIX_STYLES: tuple[ThumbnailStyle, ...] = DYNAMIC_STYLES + REMIX_STYLES
ALL_STYLES: tuple[ThumbnailStyle, ...] = PREFERRED_STYLES + DYNAMIC_STYLES + REMIX_STYLES
STYLE_BY_ID: dict[str, ThumbnailStyle] = {s.style_id: s for s in ALL_STYLES}

LEGACY_STYLE_ALIASES: dict[str, str] = {
    "food_label_tape": "remix_label_tape_modern",
    "food_bold_typo": "ref_31",
    "travel_editorial": "ref_21",
    "cafe_minimal_frame": "remix_cream_polaroid_myungjo",
    "wedding_soft_veil": "remix_soft_veil_minimal",
    "date_collage_grid": "ref_41",
    "magazine_poster": "ref_05",
}

_TOPIC_PRIMARY_PREFERENCE: dict[str, tuple[str, ...]] = {
    "맛집": ("ref_31", "ref_10", "ref_17", "ref_41", "ref_19", "ref_22", "ref_32", "ref_13", "ref_05", "ref_20", "ref_24", "ref_30", "ref_09"),
    "음식": ("ref_31", "ref_10", "ref_17", "ref_41", "ref_19", "ref_22", "ref_32", "ref_13", "ref_05", "ref_20", "ref_24", "ref_30", "ref_09"),
    "카페": ("ref_30", "ref_19", "ref_22", "ref_31", "ref_25", "ref_14", "ref_21", "ref_13", "ref_41", "ref_36", "ref_05"),
    "여행": ("ref_05", "ref_13", "ref_36", "ref_21", "ref_41", "ref_20", "ref_24", "ref_14", "ref_09", "ref_17", "ref_32"),
    "국내여행": ("ref_13", "ref_25", "ref_36", "ref_05", "ref_41", "ref_09", "ref_14", "ref_21", "ref_31", "ref_20"),
    "해외여행": ("ref_05", "ref_20", "ref_36", "ref_21", "ref_41", "ref_24", "ref_17", "ref_32", "ref_14", "ref_09"),
    "데이트": ("ref_36", "ref_19", "ref_31", "ref_25", "ref_05", "ref_41", "ref_14", "ref_13", "ref_10", "ref_09", "ref_21"),
    "쇼핑": ("ref_22", "ref_05", "ref_17", "ref_32", "ref_20", "ref_24", "ref_30", "ref_19", "ref_31", "ref_41"),
    "결혼준비": ("ref_19", "ref_22", "ref_17", "ref_32", "ref_14", "ref_30", "ref_21", "ref_09", "ref_36", "ref_41"),
    "취업준비": ("ref_17", "ref_32", "ref_19", "ref_22", "ref_30", "ref_21", "ref_14", "ref_20", "ref_05", "ref_41"),
    "일상": ("ref_19", "ref_14", "ref_25", "ref_22", "ref_30", "ref_21", "ref_36", "ref_13", "ref_09", "ref_41"),
}

_TOPIC_DYNAMIC_PREFERENCE: dict[str, tuple[str, ...]] = {
    "맛집": ("dyn_split2_contrast", "dyn_emoji_pop", "dyn_polaroid_tape", "dyn_stamp_food", "dyn_hero3_emoji", "dyn_split2_tb_sticker", "remix_inset_italic", "remix_split_hero_highlight", "remix_outline_top_food", "remix_label_tape_modern"),
    "음식": ("dyn_split2_contrast", "dyn_stamp_food", "dyn_hero3_emoji", "dyn_emoji_pop", "dyn_polaroid_tape", "dyn_split2_tb_sticker", "remix_inset_italic", "remix_outline_top_food"),
    "카페": ("dyn_polaroid_tape", "dyn_split2_contrast", "dyn_emoji_pop", "dyn_split2_tb_sticker", "dyn_stamp_food", "dyn_hero3_emoji", "remix_cream_polaroid_myungjo", "remix_inset_italic", "remix_hashtag_bubble"),
    "여행": ("dyn_split2_tb_sticker", "dyn_polaroid_tape", "dyn_emoji_pop", "dyn_hero3_emoji", "dyn_split2_contrast", "dyn_stamp_food", "remix_split_hero_highlight", "remix_ribbon_italic_poster", "remix_hashtag_bubble"),
    "국내여행": ("dyn_polaroid_tape", "dyn_split2_tb_sticker", "dyn_emoji_pop", "dyn_hero3_emoji", "dyn_split2_contrast", "dyn_stamp_food", "remix_hashtag_bubble", "remix_split_hero_highlight"),
    "해외여행": ("dyn_split2_tb_sticker", "dyn_hero3_emoji", "dyn_emoji_pop", "dyn_polaroid_tape", "dyn_split2_contrast", "dyn_stamp_food", "remix_ribbon_italic_poster", "remix_top_hook_bar"),
    "데이트": ("dyn_polaroid_tape", "dyn_split2_contrast", "dyn_emoji_pop", "dyn_hero3_emoji", "dyn_split2_tb_sticker", "dyn_stamp_food", "remix_hashtag_bubble", "remix_inset_italic"),
    "쇼핑": ("dyn_split2_contrast", "dyn_emoji_pop", "dyn_stamp_food", "dyn_split2_tb_sticker", "dyn_polaroid_tape", "dyn_hero3_emoji", "remix_label_tape_modern", "remix_top_hook_bar"),
    "결혼준비": ("dyn_polaroid_tape", "dyn_hero3_emoji", "dyn_emoji_pop", "dyn_split2_tb_sticker", "dyn_split2_contrast", "dyn_stamp_food", "remix_soft_veil_minimal", "remix_cream_polaroid_myungjo"),
    "취업준비": ("dyn_emoji_pop", "dyn_split2_tb_sticker", "dyn_stamp_food", "dyn_split2_contrast", "dyn_hero3_emoji", "dyn_polaroid_tape", "remix_top_hook_bar", "remix_soft_veil_minimal"),
    "일상": ("dyn_polaroid_tape", "dyn_emoji_pop", "dyn_split2_contrast", "dyn_stamp_food", "dyn_split2_tb_sticker", "dyn_hero3_emoji", "remix_minimal_myungjo", "remix_hashtag_bubble"),
}


def normalize_style_id(raw: str) -> str:
    """'05', '#05', '5', 'ref_05', 기존 7종 별칭, 역동/리믹스 ID를 정규 style_id로 변환합니다."""
    s = (raw or "").strip()
    if not s:
        return ""
    if s in STYLE_BY_ID:
        return s
    low = s.lower()
    if low in STYLE_BY_ID:
        return low
    if low in LEGACY_STYLE_ALIASES:
        return LEGACY_STYLE_ALIASES[low]
    m = _REF_ID_RE.match(low)
    if m:
        cand = f"ref_{int(m.group(1)):02d}"
        if cand in STYLE_BY_ID:
            return cand
    return s


def list_styles(include_remixes: bool = True) -> list[dict[str, Any]]:
    pool = ALL_STYLES if include_remixes else PREFERRED_STYLES
    return [
        {
            "style_id": s.style_id,
            "ref_no": s.ref_no,
            "tier": s.tier,
            "archetype": s.archetype,
            "name": s.name,
            "recommended_topics": list(s.recommended_topics),
            "needs_multi_photos": s.needs_multi_photos,
            "target_photo_count": s.target_photo_count,
            "emoji_accents": list(s.emoji_accents),
            "deco_mode": s.deco_mode,
            "remix_sources": list(s.remix_sources),
            "summary": s.summary,
        }
        for s in pool
    ]


def _match_topic_list(topic: str, table: dict[str, tuple[str, ...]]) -> tuple[str, ...]:
    norm = (topic or "").strip()
    if norm in table:
        return table[norm]
    for kw, ids in table.items():
        if kw in norm:
            return ids
    return table["맛집"]


def recommend_style(topic: str, is_collection: bool = False) -> ThumbnailStyle:
    """블로그 주제와 모음집 여부로 1순위 기본 추천 스타일을 고릅니다."""
    if is_collection:
        return STYLE_BY_ID["ref_41"]
    top_ids = _match_topic_list(topic, _TOPIC_PRIMARY_PREFERENCE)
    return STYLE_BY_ID[top_ids[0]]


def resolve_style(topic: str, style_id: str | None = None, is_collection: bool = False) -> ThumbnailStyle:
    if style_id and style_id.strip():
        sid = normalize_style_id(style_id)
        if sid not in STYLE_BY_ID:
            valid_pref = ", ".join(s.style_id for s in PREFERRED_STYLES)
            valid_dyn = ", ".join(s.style_id for s in DYNAMIC_STYLES)
            valid_remix = ", ".join(s.style_id for s in REMIX_STYLES)
            raise ValueError(
                f"알 수 없는 썸네일 스타일({style_id})입니다. "
                f"선호 17종({valid_pref}, 또는 번호 05~41), 역동 6종({valid_dyn}), 조합 리믹스({valid_remix}) 중 선택해 주세요."
            )
        return STYLE_BY_ID[sid]
    return recommend_style(topic, is_collection=is_collection)


# ---------------------------------------------------------------- 스타일 이력(로테이션 · 리롤) 원자적 저장

def _style_history_file() -> Path:
    return thumbnail_cache_dir() / "style_history.json"


def load_style_history_sync() -> dict[str, Any]:
    fp = _style_history_file()
    if not fp.is_file():
        return {"shown_by_source": {}, "recent_confirmed": []}
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"shown_by_source": {}, "recent_confirmed": []}
        shown = data.get("shown_by_source")
        recent = data.get("recent_confirmed")
        return {
            "shown_by_source": shown if isinstance(shown, dict) else {},
            "recent_confirmed": [str(x) for x in recent if isinstance(x, str)] if isinstance(recent, list) else [],
        }
    except Exception:
        return {"shown_by_source": {}, "recent_confirmed": []}


def _save_style_history_sync(data: dict[str, Any]) -> None:
    net_guard.atomic_write_bytes(
        _style_history_file(),
        json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"),
    )


def get_shown_styles_for_source_sync(source_path: Path, hist: dict[str, Any] | None = None) -> list[str]:
    data = hist if hist is not None else load_style_history_sync()
    key = norm_path_key(source_path)
    vals = data.get("shown_by_source", {}).get(key)
    return [str(x) for x in vals if isinstance(x, str)] if isinstance(vals, list) else []


def record_shown_styles_sync(source_path: Path, style_ids: list[str], *, reset: bool = False) -> None:
    hist = load_style_history_sync()
    shown_map: dict[str, list[str]] = hist.get("shown_by_source", {})
    key = norm_path_key(source_path)
    prev = [] if reset else list(shown_map.get(key) or [])
    merged = list(dict.fromkeys([*prev, *style_ids]))
    if key in shown_map:
        del shown_map[key]
    shown_map[key] = merged
    while len(shown_map) > SHOWN_SOURCES_LIMIT:
        oldest = next(iter(shown_map))
        del shown_map[oldest]
    hist["shown_by_source"] = shown_map
    _save_style_history_sync(hist)


def record_confirmed_style_sync(style_id: str) -> None:
    sid = normalize_style_id(style_id)
    if sid not in STYLE_BY_ID:
        return
    hist = load_style_history_sync()
    recent: list[str] = [x for x in hist.get("recent_confirmed", []) if x != sid]
    recent.insert(0, sid)
    hist["recent_confirmed"] = recent[:RECENT_CONFIRMED_LIMIT]
    _save_style_history_sync(hist)


# ---------------------------------------------------------------- 반반(3+3) 아키타입 분산 6안 추천 엔진

def _rank_pool(
    pool: tuple[ThumbnailStyle, ...],
    topic_order: tuple[str, ...],
    recent_confirmed: list[str] | None,
) -> list[ThumbnailStyle]:
    topic_rank = {sid: idx for idx, sid in enumerate(topic_order)}
    recent_list = recent_confirmed or []
    recent_len = len(recent_list)
    recent_penalty = {sid: recent_len - idx for idx, sid in enumerate(recent_list)}

    def _key(st: ThumbnailStyle) -> tuple[int, int, int]:
        pen = recent_penalty.get(st.style_id, 0)
        tr = topic_rank.get(st.style_id, 999)
        base_idx = pool.index(st)
        return (1 if pen > 0 else 0, pen, tr * 100 + base_idx)

    return sorted(pool, key=_key)


def _pick_diverse(
    ranked: list[ThumbnailStyle],
    count: int,
    *,
    exclude_ids: set[str],
    already_picked: set[str],
    used_archetypes: set[str],
    used_multi_layouts: set[str],
    multi_filter: bool | None = None,
    prefer_archetypes: set[str] | None = None,
) -> tuple[list[ThumbnailStyle], bool]:
    """아키타입·다중사진 레이아웃 중복을 피해 count개를 뽑고, 풀이 소진되면 순환 초기화(wrapped=True)합니다."""
    if count <= 0:
        return [], False

    def _base_ok(st: ThumbnailStyle) -> bool:
        if st.style_id in already_picked:
            return False
        if multi_filter is not None and st.needs_multi_photos != multi_filter:
            return False
        return True

    def _select_pass(candidates: list[ThumbnailStyle], strict_diversity: bool) -> list[ThumbnailStyle]:
        out: list[ThumbnailStyle] = []
        local_arch = set(used_archetypes)
        local_ml = set(used_multi_layouts)
        ordered = candidates
        if prefer_archetypes:
            ordered = sorted(candidates, key=lambda s: 0 if s.archetype in prefer_archetypes else 1)
        for st in ordered:
            if len(out) >= count:
                break
            if st.style_id in already_picked or any(x.style_id == st.style_id for x in out):
                continue
            if strict_diversity:
                if st.needs_multi_photos and st.layout_mode in local_ml:
                    continue
                if not st.needs_multi_photos and st.archetype in local_arch:
                    continue
            out.append(st)
            local_arch.add(st.archetype)
            if st.needs_multi_photos:
                local_ml.add(st.layout_mode)
        return out

    fresh = [st for st in ranked if _base_ok(st) and st.style_id not in exclude_ids]
    picked = _select_pass(fresh, strict_diversity=True)
    if len(picked) < count:
        for st in _select_pass(fresh, strict_diversity=False):
            if st.style_id not in {x.style_id for x in picked}:
                picked.append(st)
                if len(picked) >= count:
                    break

    wrapped = False
    if len(picked) < count:
        wrapped = True
        picked_ids = {x.style_id for x in picked}
        fallback = [st for st in ranked if _base_ok(st) and st.style_id not in picked_ids]
        for strict in (True, False):
            for st in _select_pass(fallback, strict_diversity=strict):
                if st.style_id not in picked_ids:
                    picked.append(st)
                    picked_ids.add(st.style_id)
                    if len(picked) >= count:
                        break
            if len(picked) >= count:
                break

    for st in picked:
        already_picked.add(st.style_id)
        used_archetypes.add(st.archetype)
        if st.needs_multi_photos:
            used_multi_layouts.add(st.layout_mode)
    return picked, wrapped


def recommend_style_candidates(
    topic: str,
    style_id: str | None = None,
    style_ids: list[str] | None = None,
    is_collection: bool = False,
    show_all: bool = False,
    allow_multi_photo: bool = True,
    exclude_ids: set[str] | None = None,
    recent_confirmed: list[str] | None = None,
) -> tuple[list[ThumbnailStyle], bool]:
    """반반(역동/조합 3안 + 기존 선호 3안 = 6안) 아키타입 분산 후보 목록을 반환합니다.

    - `show_all=True`: 선호 17종 전체를 주제 1순위(또는 지정 style_id)부터 정렬해 반환.
    - `style_ids` 지정 시: 요청한 번호/ID를 앞쪽에 고정하고 부족하면 6안까지 보충(6개 이상이면 최대 12개).
    - 기본 6안(반반):
      - `allow_multi_photo=True`(폴더 사진 2장+)이면 서로 다른 다중 사진 레이아웃 **2~3안**을 포함하고,
        단일 사진 슬롯도 `dynamic_sticker` · `editorial_poster` · `scrapbook` · `clean_typo`로 분산합니다.
      - `allow_multi_photo=False`(단일 사진)이면 다중 사진 0안, 역동/조합 3안 + 선호 3안으로 분산합니다.
    """
    excl = {normalize_style_id(x) for x in (exclude_ids or set()) if x}
    pref_ranked = _rank_pool(PREFERRED_STYLES, _match_topic_list(topic, _TOPIC_PRIMARY_PREFERENCE), recent_confirmed)
    dyn_ranked = _rank_pool(DYNAMIC_AND_REMIX_STYLES, _match_topic_list(topic, _TOPIC_DYNAMIC_PREFERENCE), recent_confirmed)

    if show_all:
        ordered_pref = list(pref_ranked)
        if style_id and style_id.strip():
            primary = resolve_style(topic, style_id=style_id, is_collection=is_collection)
            ordered_pref = [primary, *[s for s in ordered_pref if s.style_id != primary.style_id]]
        return ordered_pref, False

    if style_ids:
        explicit: list[ThumbnailStyle] = []
        seen: set[str] = set()
        for raw in style_ids:
            if not (raw or "").strip():
                continue
            st = resolve_style(topic, style_id=raw, is_collection=is_collection)
            if st.style_id not in seen:
                seen.add(st.style_id)
                explicit.append(st)
        if style_id and style_id.strip():
            prim = resolve_style(topic, style_id=style_id, is_collection=is_collection)
            explicit = [prim, *[s for s in explicit if s.style_id != prim.style_id]]
            seen.add(prim.style_id)
        if len(explicit) >= DEFAULT_CANDIDATE_COUNT:
            return explicit[:12], False

        used_arch = {s.archetype for s in explicit}
        used_ml = {s.layout_mode for s in explicit if s.needs_multi_photos}
        need_pref = max(0, DEFAULT_PREFERRED_COUNT - sum(1 for s in explicit if s.tier == "preferred"))
        need_dyn = max(0, DEFAULT_CANDIDATE_COUNT - len(explicit) - need_pref)
        add_pref, w1 = _pick_diverse(
            pref_ranked,
            need_pref,
            exclude_ids=excl,
            already_picked=seen,
            used_archetypes=used_arch,
            used_multi_layouts=used_ml,
            multi_filter=False if not allow_multi_photo else None,
        )
        add_dyn: list[ThumbnailStyle] = []
        w2 = False
        cur_multi = sum(1 for s in (*explicit, *add_pref) if s.needs_multi_photos)
        if allow_multi_photo and cur_multi < 2 and need_dyn > 0:
            want_m = min(need_dyn, 2 - cur_multi)
            mp, wm = _pick_diverse(
                dyn_ranked,
                want_m,
                exclude_ids=excl,
                already_picked=seen,
                used_archetypes=used_arch,
                used_multi_layouts=used_ml,
                multi_filter=True,
            )
            add_dyn.extend(mp)
            need_dyn -= len(mp)
            w2 = w2 or wm
        sp, w3 = _pick_diverse(
            dyn_ranked,
            need_dyn,
            exclude_ids=excl,
            already_picked=seen,
            used_archetypes=used_arch,
            used_multi_layouts=used_ml,
            multi_filter=False if not allow_multi_photo else None,
        )
        add_dyn.extend(sp)
        return [*explicit, *add_pref, *add_dyn][:DEFAULT_CANDIDATE_COUNT], (w1 or w2 or w3)

    # 기본 반반 6안: 선호 3안 + 역동/조합 3안 (사진 2장+ 시 다중사진 2~3안 강제)
    picked_pref: list[ThumbnailStyle] = []
    picked_dyn: list[ThumbnailStyle] = []
    seen_ids: set[str] = set()
    used_arch: set[str] = set()
    used_ml: set[str] = set()
    wrapped = False

    if style_id and style_id.strip():
        prim = resolve_style(topic, style_id=style_id, is_collection=is_collection)
        seen_ids.add(prim.style_id)
        used_arch.add(prim.archetype)
        if prim.needs_multi_photos:
            used_ml.add(prim.layout_mode)
        if prim.tier == "preferred":
            picked_pref.append(prim)
        else:
            picked_dyn.append(prim)

    # 1) 선호 3안 선정: 아키타입을 분산하고, 모음집이거나 ref_41이 미제외면 선호 쪽에 분할 1안(ref_41) 포함 가능
    need_pref = DEFAULT_PREFERRED_COUNT - len(picked_pref)
    if allow_multi_photo and need_pref > 0 and "ref_41" not in seen_ids and (is_collection or "ref_41" not in excl):
        ref_41 = STYLE_BY_ID["ref_41"]
        singles_pref, w_p = _pick_diverse(
            pref_ranked,
            need_pref - 1,
            exclude_ids=excl,
            already_picked=seen_ids,
            used_archetypes=used_arch,
            used_multi_layouts=used_ml,
            multi_filter=False,
        )
        picked_pref.extend(singles_pref)
        if is_collection and not (style_id and style_id.strip()):
            picked_pref.insert(0, ref_41)
        else:
            picked_pref.append(ref_41)
        seen_ids.add(ref_41.style_id)
        used_arch.add(ref_41.archetype)
        used_ml.add(ref_41.layout_mode)
        wrapped = wrapped or w_p
    elif need_pref > 0:
        singles_pref, w_p = _pick_diverse(
            pref_ranked,
            need_pref,
            exclude_ids=excl,
            already_picked=seen_ids,
            used_archetypes=used_arch,
            used_multi_layouts=used_ml,
            multi_filter=False,
        )
        picked_pref.extend(singles_pref)
        wrapped = wrapped or w_p

    # 2) 역동/조합 3안 선정:
    #    - allow_multi_photo=True: 다중사진 2안(서로 다른 layout_mode — 예: 2분할 + 폴라로이드/3분할) + 역동 이모지 단일 1안
    #      (선호 쪽에 ref_41이 이미 있으면 총 다중사진 3안, 없으면 총 다중사진 2안!)
    #    - allow_multi_photo=False: 단일 역동/조합 3안(아키타입 분산)
    need_dyn = DEFAULT_DYNAMIC_COUNT - len(picked_dyn)
    if allow_multi_photo and need_dyn > 0:
        cur_dyn_multi = sum(1 for s in picked_dyn if s.needs_multi_photos)
        target_dyn_multi = min(need_dyn, max(0, 2 - cur_dyn_multi))
        if target_dyn_multi > 0:
            mp_dyn, w_dm = _pick_diverse(
                dyn_ranked,
                target_dyn_multi,
                exclude_ids=excl,
                already_picked=seen_ids,
                used_archetypes=used_arch,
                used_multi_layouts=used_ml,
                multi_filter=True,
            )
            picked_dyn.extend(mp_dyn)
            need_dyn -= len(mp_dyn)
            wrapped = wrapped or w_dm
        if need_dyn > 0:
            sp_dyn, w_ds = _pick_diverse(
                dyn_ranked,
                need_dyn,
                exclude_ids=excl,
                already_picked=seen_ids,
                used_archetypes=used_arch,
                used_multi_layouts=used_ml,
                multi_filter=False,
                prefer_archetypes={"dynamic_sticker"},
            )
            picked_dyn.extend(sp_dyn)
            wrapped = wrapped or w_ds
    elif need_dyn > 0:
        sp_dyn, w_ds = _pick_diverse(
            dyn_ranked,
            need_dyn,
            exclude_ids=excl,
            already_picked=seen_ids,
            used_archetypes=used_arch,
            used_multi_layouts=used_ml,
            multi_filter=False,
            prefer_archetypes={"dynamic_sticker"},
        )
        picked_dyn.extend(sp_dyn)
        wrapped = wrapped or w_ds

    # 3) 교차 배치(역동 1 / 선호 1 교대로 보여 주되, 명시 style_id는 항상 1안 선두)
    combined: list[ThumbnailStyle] = []
    if style_id and style_id.strip():
        prim_id = normalize_style_id(style_id)
        raw_all = [*picked_pref, *picked_dyn]
        raw_all.sort(key=lambda s: 0 if s.style_id == prim_id else 1)
        combined = raw_all[:DEFAULT_CANDIDATE_COUNT]
    else:
        for i in range(max(len(picked_pref), len(picked_dyn))):
            if i < len(picked_pref):
                combined.append(picked_pref[i])
            if i < len(picked_dyn):
                combined.append(picked_dyn[i])
        combined = combined[:DEFAULT_CANDIDATE_COUNT]

    return combined, wrapped
