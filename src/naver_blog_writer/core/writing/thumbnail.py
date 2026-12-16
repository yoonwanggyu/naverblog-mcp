"""블로그 대표 썸네일 기획·Canva MCP 연동 브리프·일회용 cloudflared 업로드 터널·Canva 내보내기 안전 수령.

- 구글 드라이브 `썸네일_예시` 54장 분석 기반:
  - 사용자 선호 17종(`ref_05`~`ref_41`)을 주력 스타일 카탈로그로 등록하고,
  - 나머지 37장의 레이아웃·폰트·글자 위치·강조 요소를 조합한 오리지널 리믹스 12종(`remix_*`)을 함께 제공합니다.
- 기본 1단계 비교 시트는 **6안(선호 4안 + 조합 2안)**으로 구성하며, 같은 글 폴더에 사진이 2장 이상이면
  폴더 내 보조 사진을 자동 선별해 **6안 중 1안**을 분할/인셋 시안으로 포함합니다.
- `reroll=True` 호출 시 직전 표시 스타일을 제외해 새로운 6안을 추천하며, 최근 확정 이력(`style_history.json`)으로
  글마다 스타일이 자연스럽게 순환합니다.
- Stage 2(`user_confirmed=True`)에서는 자동 재수집을 하지 않으며, 분할/인셋 스타일 확정 시 Stage 1에서
  사용자가 확인한 `extra_source_paths`를 명시적으로 받아 텍스트 없는 GPS 제거 분할 배경 1장을 합성해
  일회용 `cloudflared` 터널(32바이트 비밀 토큰·최대 5회 GET·120초 자동 종료·동일 입력 재사용)로 전달합니다.
- Canva MCP `export-design` 결과 URL은 Canva 공식 HTTPS 도메인 화이트리스트 + SSRF 차단(리다이렉트 매 홉 재검증) +
  Pillow 이미지 검증 + GPS 제거 후 `CACHE_DIR/thumbnails/` 및 `<글 폴더>/썸네일/`에 원자적으로 저장합니다.
"""

from __future__ import annotations

import atexit
import hashlib
import http.server
import io
import ipaddress
import json
import logging
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

from PIL import Image, ImageDraw, ImageFont, ImageOps

from naver_blog_writer import config
from naver_blog_writer.common import media

log = logging.getLogger(__name__)

# ---------------------------------------------------------------- 정책·제한 상수

THUMBNAIL_SIZE = 1080
MAX_THUMBNAIL_BYTES = 10 * 1024 * 1024
MAX_REDIRECTS = 3
MAX_TITLE_LINES = 2
MAX_TITLE_LINE_CHARS = 24
MAX_SUBTITLE_CHARS = 40
MAX_BADGE_CHARS = 18
MAX_CUSTOM_NOTE_CHARS = 200
MAX_EXTRA_PHOTOS = 3

DEFAULT_CANDIDATE_COUNT = 6
DEFAULT_PREFERRED_COUNT = 4
DEFAULT_REMIX_COUNT = 2
RECENT_CONFIRMED_LIMIT = 12
SHOWN_SOURCES_LIMIT = 30

TUNNEL_TTL_SEC = 120
TUNNEL_MAX_GETS = 5
TUNNEL_START_TIMEOUT_SEC = 35.0
TUNNEL_DNS_PROPAGATION_SEC = 3.0
_TRYCLOUDFLARE_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.I)
_DOH_URL = "https://cloudflare-dns.com/dns-query?name={host}&type=A"

# Canva 공식 내보내기 호스트 화이트리스트 (HTTPS 전용)
ALLOWED_CANVA_BASE_DOMAINS = frozenset({"canva.com", "canva-static.com", "canva.cn"})

THUMBNAIL_SUBFOLDER_NAME = "썸네일"
MULTI_PHOTO_LAYOUTS = frozenset({"split_4", "split_hero", "inset_circle"})

_MACOS_KR_GOTHIC = Path("/System/Library/Fonts/AppleSDGothicNeo.ttc")
_MACOS_KR_MYUNGJO = Path("/System/Library/Fonts/Supplemental/AppleMyungjo.ttf")
_FALLBACK_KR_FONTS = (
    Path("/Library/Fonts/Arial Unicode.ttf"),
    Path("/System/Library/Fonts/Supplemental/AppleGothic.ttf"),
)
_REF_ID_RE = re.compile(r"^(?:ref_)?#?0*(\d{1,2})$", re.I)


def _norm_path_key(path: Path) -> str:
    """macOS NFD/NFC 파일명 차이를 제거한 절대 경로 비교 키를 반환합니다."""
    return unicodedata.normalize("NFC", str(path.resolve()))


# ---------------------------------------------------------------- 선호 17종 + 조합 리믹스 12종 카탈로그


@dataclass(frozen=True)
class ThumbnailStyle:
    style_id: str
    name: str
    recommended_topics: tuple[str, ...]
    summary: str
    canva_layout_guide: str
    ref_no: str | None = None
    tier: str = "preferred"  # "preferred" | "remix"
    layout_mode: str = "full"  # full | split_4 | split_hero | inset_circle | bottom_white_bar | side_ribbon | top_frame | soft_veil
    scrim_mode: str = "bottom"  # none | bottom | top | center_vignette | full_soft
    text_position: str = "bottom_left"  # bottom_left | bottom_center | top_center | top_left | center | mid_left | diagonal | bar_bottom
    font_mood: str = "bold_gothic"  # bold_gothic | editorial_sans | myungjo | italic_bold | handwriting
    emphasis_mode: str = "plain"  # plain | two_tone | black_strip | word_highlight | label_tape | outline | underline_rule
    accent_mode: str = "none"  # none | color_tag | double_pill | sticker_bubble | postit_checklist | hashtag_bar | corner_note | vertical_ribbon | editorial_header | sub_color_badge
    accent_color: tuple[int, int, int] = (28, 138, 148)
    remix_sources: tuple[str, ...] = ()

    @property
    def needs_multi_photos(self) -> bool:
        return self.layout_mode in MULTI_PHOTO_LAYOUTS


PREFERRED_STYLES: tuple[ThumbnailStyle, ...] = (
    ThumbnailStyle(
        style_id="ref_05",
        ref_no="05",
        tier="preferred",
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
    ),
    ThumbnailStyle(
        style_id="ref_41",
        ref_no="41",
        tier="preferred",
        name="#41 4분할 먹방 중앙 블랙띠",
        recommended_topics=("맛집", "음식", "데이트", "모음집", "여행", "카페"),
        summary="같은 글 폴더의 사진 2~4장을 깔끔하게 분할한 배경 + 정중앙 블랙 띠 배경 위 순백색 굵은 타이포",
        canva_layout_guide=(
            "1080x1080 정방형 다중 사진 분할 썸네일(#41). 이미 합성된 2~4분할 고화질 사진 배경을 그대로 유지하고, "
            "정중앙에 줄마다 꽉 찬 블랙 직사각 띠 배경을 깐 또렷한 순백색 굵은 고딕 타이틀과 작은 포인트 서브를 배치해 메뉴/코스 다양성을 한눈에 강조."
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

# 나머지 37장(#01~#50 중 미선택 + 사용자 4장)의 디자인·폰트·글자 위치·프레임 요소를 선호 17종과 결합한 오리지널 리믹스 12종
REMIX_STYLES: tuple[ThumbnailStyle, ...] = (
    ThumbnailStyle(
        style_id="remix_minimal_myungjo",
        tier="remix",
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
        name="조합 · 상단메인+하단분할 하이라이트",
        recommended_topics=("맛집", "데이트", "여행", "모음집", "카페"),
        summary="#43 상단 대형 메인+하단 2~3분할 구도 + #32 핵심 단어 옐로우 하이라이트 + #17 컬러 배지를 결합한 분할 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 다중 사진 분할 오리지널 리믹스(#43 상단메인+하단분할 + #32 옐로우 하이라이트). "
            "이미 합성된 상단 메인 + 하단 분할 배경 사진의 경계선 중앙에 다크 소프트 띠를 깔고, "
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
        name="조합 · 원형 인셋 이탤릭 투톤",
        recommended_topics=("맛집", "음식", "카페", "쇼핑", "후기"),
        summary="#27/#38 우상단 원형 보조컷 인셋 + #31 초대형 이탤릭 투톤 + #21 수평선을 결합한 분할 오리지널",
        canva_layout_guide=(
            "1080x1080 정방형 원형 인셋 분할 오리지널 리믹스(#27/#38 원형 보조컷 + #31 이탤릭 투톤 + #21 수평선). "
            "우측 상단에 흰색 테두리 원형 보조 사진이 합성된 배경을 그대로 살리고, 하단 42% 다크 그라데이션 위 좌측 하단에 "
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
        remix_sources=("#36 말풍선·외곽선", "#42 해시태그 화이트바", "#14 상단 배치"),
    ),
    ThumbnailStyle(
        style_id="remix_label_tape_modern",
        tier="remix",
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

# 하위 호환을 위해 THUMBNAIL_STYLES는 주력 선호 17종을 가리키며, 전체 카탈로그는 ALL_STYLES로 제공합니다.
THUMBNAIL_STYLES: tuple[ThumbnailStyle, ...] = PREFERRED_STYLES
ALL_STYLES: tuple[ThumbnailStyle, ...] = PREFERRED_STYLES + REMIX_STYLES
STYLE_BY_ID: dict[str, ThumbnailStyle] = {s.style_id: s for s in ALL_STYLES}

# 기존 7종 style_id 하위 호환 별칭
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
    "맛집": ("ref_31", "ref_10", "ref_17", "ref_41", "ref_20", "ref_32", "ref_13", "ref_24", "ref_30", "ref_09"),
    "음식": ("ref_31", "ref_10", "ref_17", "ref_41", "ref_20", "ref_32", "ref_13", "ref_24", "ref_30", "ref_09"),
    "카페": ("ref_30", "ref_31", "ref_14", "ref_21", "ref_25", "ref_19", "ref_22", "ref_13", "ref_41", "ref_36"),
    "여행": ("ref_20", "ref_13", "ref_21", "ref_36", "ref_24", "ref_05", "ref_14", "ref_09", "ref_17", "ref_32"),
    "국내여행": ("ref_13", "ref_25", "ref_09", "ref_36", "ref_14", "ref_21", "ref_05", "ref_31", "ref_41", "ref_20"),
    "해외여행": ("ref_20", "ref_21", "ref_24", "ref_36", "ref_17", "ref_32", "ref_14", "ref_05", "ref_41", "ref_09"),
    "데이트": ("ref_36", "ref_14", "ref_31", "ref_25", "ref_13", "ref_05", "ref_10", "ref_09", "ref_41", "ref_21"),
    "쇼핑": ("ref_22", "ref_05", "ref_17", "ref_32", "ref_20", "ref_24", "ref_30", "ref_19", "ref_31", "ref_41"),
    "결혼준비": ("ref_19", "ref_17", "ref_32", "ref_22", "ref_14", "ref_30", "ref_21", "ref_09", "ref_36", "ref_41"),
    "취업준비": ("ref_17", "ref_32", "ref_30", "ref_19", "ref_22", "ref_21", "ref_14", "ref_20", "ref_05", "ref_41"),
    "일상": ("ref_14", "ref_19", "ref_30", "ref_21", "ref_25", "ref_22", "ref_36", "ref_13", "ref_09", "ref_41"),
}

_TOPIC_REMIX_PREFERENCE: dict[str, tuple[str, ...]] = {
    "맛집": ("remix_inset_italic", "remix_outline_top_food", "remix_label_tape_modern", "remix_wood_sub_badge", "remix_split_hero_highlight", "remix_top_hook_bar"),
    "음식": ("remix_inset_italic", "remix_outline_top_food", "remix_label_tape_modern", "remix_wood_sub_badge", "remix_split_hero_highlight", "remix_top_hook_bar"),
    "카페": ("remix_cream_polaroid_myungjo", "remix_minimal_myungjo", "remix_wood_sub_badge", "remix_editorial_cover", "remix_inset_italic", "remix_hashtag_bubble"),
    "여행": ("remix_minimal_myungjo", "remix_editorial_cover", "remix_ribbon_italic_poster", "remix_hashtag_bubble", "remix_split_hero_highlight", "remix_top_hook_bar"),
    "국내여행": ("remix_minimal_myungjo", "remix_hashtag_bubble", "remix_editorial_cover", "remix_split_hero_highlight", "remix_ribbon_italic_poster", "remix_inset_italic"),
    "해외여행": ("remix_minimal_myungjo", "remix_ribbon_italic_poster", "remix_editorial_cover", "remix_top_hook_bar", "remix_split_hero_highlight", "remix_hashtag_bubble"),
    "데이트": ("remix_hashtag_bubble", "remix_minimal_myungjo", "remix_wood_sub_badge", "remix_split_hero_highlight", "remix_editorial_cover", "remix_ribbon_italic_poster"),
    "쇼핑": ("remix_label_tape_modern", "remix_cream_polaroid_myungjo", "remix_top_hook_bar", "remix_ribbon_italic_poster", "remix_inset_italic", "remix_editorial_cover"),
    "결혼준비": ("remix_soft_veil_minimal", "remix_cream_polaroid_myungjo", "remix_minimal_myungjo", "remix_editorial_cover", "remix_top_hook_bar", "remix_split_hero_highlight"),
    "취업준비": ("remix_soft_veil_minimal", "remix_top_hook_bar", "remix_label_tape_modern", "remix_minimal_myungjo", "remix_editorial_cover", "remix_split_hero_highlight"),
    "일상": ("remix_minimal_myungjo", "remix_soft_veil_minimal", "remix_cream_polaroid_myungjo", "remix_wood_sub_badge", "remix_hashtag_bubble", "remix_inset_italic"),
}


def normalize_style_id(raw: str) -> str:
    """'05', '#05', '5', 'ref_05', 기존 7종 별칭, 리믹스 ID를 정규 style_id로 변환합니다."""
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
            "name": s.name,
            "recommended_topics": list(s.recommended_topics),
            "needs_multi_photos": s.needs_multi_photos,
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
            valid_remix = ", ".join(s.style_id for s in REMIX_STYLES)
            raise ValueError(
                f"알 수 없는 썸네일 스타일({style_id})입니다. "
                f"선호 17종({valid_pref}, 또는 번호 05~41) 또는 조합 리믹스({valid_remix}) 중 선택해 주세요."
            )
        return STYLE_BY_ID[sid]
    return recommend_style(topic, is_collection=is_collection)


def validate_thumbnail_inputs(
    source_path: str,
    title_lines: list[str],
    subtitle: str = "",
    badge_text: str = "",
    custom_design_note: str = "",
) -> tuple[Path, list[str], str, str, str]:
    """대표 이미지 경로 보안 검증 및 썸네일 문구 유효성 검사."""
    checked = media.check_allowed(source_path)
    if not checked.is_file() or checked.suffix.lower() not in media.IMAGE_EXT:
        raise ValueError(f"대표 이미지는 허용된 이미지 파일이어야 합니다: {checked}")
    clean_lines = [ln.strip() for ln in (title_lines or []) if ln and ln.strip()]
    if not clean_lines:
        raise ValueError("썸네일 메인 문구(title_lines)는 최소 1줄 이상 필요합니다.")
    if len(clean_lines) > MAX_TITLE_LINES:
        raise ValueError(f"썸네일 메인 문구는 가독성을 위해 최대 {MAX_TITLE_LINES}줄까지 지원합니다.")
    for ln in clean_lines:
        if len(ln) > MAX_TITLE_LINE_CHARS:
            raise ValueError(f"썸네일 메인 문구 한 줄은 최대 {MAX_TITLE_LINE_CHARS}자 이내로 줄여 주세요: {ln}")
    clean_sub = (subtitle or "").strip()
    if len(clean_sub) > MAX_SUBTITLE_CHARS:
        raise ValueError(f"보조 문구(subtitle)는 최대 {MAX_SUBTITLE_CHARS}자 이내로 입력해 주세요.")
    clean_badge = (badge_text or "").strip()
    if len(clean_badge) > MAX_BADGE_CHARS:
        raise ValueError(f"뱃지 문구(badge_text)는 최대 {MAX_BADGE_CHARS}자 이내로 입력해 주세요.")
    clean_note = (custom_design_note or "").strip()
    if len(clean_note) > MAX_CUSTOM_NOTE_CHARS:
        raise ValueError(f"추가 디자인 요청(custom_design_note)은 최대 {MAX_CUSTOM_NOTE_CHARS}자 이내로 입력해 주세요.")
    return checked, clean_lines, clean_sub, clean_badge, clean_note


# ---------------------------------------------------------------- 같은 글 폴더 보조 사진 수집 & 검증


def validate_extra_source_paths_sync(source_path: Path, extra_source_paths: list[str] | None) -> list[Path]:
    """사용자가 지정(또는 Stage 1에서 전달)한 분할용 보조 사진 경로를 보안 검증·중복 제거합니다."""
    if not extra_source_paths:
        return []
    main_key = _norm_path_key(source_path)
    seen: set[str] = {main_key}
    out: list[Path] = []
    for raw in extra_source_paths:
        s = (raw or "").strip()
        if not s:
            continue
        checked = media.check_allowed(s)
        if not checked.is_file() or checked.suffix.lower() not in media.IMAGE_EXT:
            raise ValueError(f"분할용 보조 이미지는 허용된 이미지 파일이어야 합니다: {checked}")
        key = _norm_path_key(checked)
        if key in seen:
            continue
        seen.add(key)
        out.append(checked)
        if len(out) >= MAX_EXTRA_PHOTOS:
            break
    return out


def _is_readable_image(path: Path) -> bool:
    try:
        with Image.open(path) as im:
            im.verify()
        return True
    except Exception:
        return False


def collect_sibling_photos_sync(source_path: Path, max_extra: int = MAX_EXTRA_PHOTOS) -> list[Path]:
    """Stage 1 비교 시트 분할 시안용으로 같은 글 폴더(1단계)에서 대표 사진 외 보조 사진을 자동 선별합니다.

    - `썸네일/` 하위 폴더는 1단계 탐색이라 자연 제외되며, `canva_thumbnail_*`·숨김 파일·대표 사진(NFC 기준)을 제외합니다.
    - 모든 후보는 `media.check_allowed()`를 통과하고 실제 Pillow 오픈 가능 여부를 검증합니다.
    - 연속 연사 중복을 피하기 위해 이름순 정렬에서 균등 간격으로 최대 `max_extra`장을 뽑습니다.
    """
    folder = source_path.parent
    if not folder.is_dir():
        return []
    main_key = _norm_path_key(source_path)
    candidates: list[Path] = []
    try:
        entries = list(folder.iterdir())
    except OSError as e:
        log.warning("보조 사진 폴더 탐색 실패(%s): %s", folder, e)
        return []

    for entry in entries:
        nfc_name = unicodedata.normalize("NFC", entry.name)
        if nfc_name.startswith(".") or nfc_name.startswith("canva_thumbnail_"):
            continue
        if not entry.is_file() or entry.suffix.lower() not in media.IMAGE_EXT:
            continue
        try:
            checked = media.check_allowed(entry)
        except Exception:
            continue
        if _norm_path_key(checked) == main_key:
            continue
        candidates.append(checked)

    candidates.sort(key=lambda p: unicodedata.normalize("NFC", p.name))
    if not candidates:
        return []

    # 균등 간격 인덱스로 우선 추출하되, 깨진 이미지가 있으면 인접 정상 이미지로 보충
    n = len(candidates)
    if n <= max_extra:
        ordered = candidates
    else:
        step = n / max_extra
        primary_idx = [min(n - 1, int((i + 0.5) * step)) for i in range(max_extra)]
        seen_idx: set[int] = set()
        ordered = []
        for idx in primary_idx:
            if idx not in seen_idx:
                seen_idx.add(idx)
                ordered.append(candidates[idx])
        for idx in range(n):
            if idx not in seen_idx:
                ordered.append(candidates[idx])

    picked: list[Path] = []
    for p in ordered:
        if _is_readable_image(p):
            picked.append(p)
            if len(picked) >= max_extra:
                break
        else:
            log.warning("손상된 보조 이미지 건너뜀: %s", p)
    return picked


# ---------------------------------------------------------------- 스타일 이력(로테이션 · 리롤) 원자적 저장


def _style_history_file() -> Path:
    return thumbnail_cache_dir() / "style_history.json"


def load_style_history_sync() -> dict[str, Any]:
    """직전 표시 스타일(`shown_by_source`)과 최근 확정 스타일(`recent_confirmed`)을 읽습니다(손상 시 빈 이력)."""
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
    _atomic_write_bytes(
        _style_history_file(),
        json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"),
    )


def get_shown_styles_for_source_sync(source_path: Path, hist: dict[str, Any] | None = None) -> list[str]:
    data = hist if hist is not None else load_style_history_sync()
    key = _norm_path_key(source_path)
    vals = data.get("shown_by_source", {}).get(key)
    return [str(x) for x in vals if isinstance(x, str)] if isinstance(vals, list) else []


def record_shown_styles_sync(source_path: Path, style_ids: list[str], *, reset: bool = False) -> None:
    """해당 대표 사진에 이미 제안한 스타일 ID를 누적 기록합니다(연속 리롤 시 중복 회피)."""
    hist = load_style_history_sync()
    shown_map: dict[str, list[str]] = hist.get("shown_by_source", {})
    key = _norm_path_key(source_path)
    prev = [] if reset else list(shown_map.get(key) or [])
    merged = list(dict.fromkeys([*prev, *style_ids]))
    # 최신 키를 뒤로 이동해 최근 SHOWN_SOURCES_LIMIT개 소스만 보관
    if key in shown_map:
        del shown_map[key]
    shown_map[key] = merged
    while len(shown_map) > SHOWN_SOURCES_LIMIT:
        oldest = next(iter(shown_map))
        del shown_map[oldest]
    hist["shown_by_source"] = shown_map
    _save_style_history_sync(hist)


def record_confirmed_style_sync(style_id: str) -> None:
    """사용자가 최종 확정한 스타일을 기록해 다음 글 추천 시 자연스럽게 후순위로 순환합니다."""
    sid = normalize_style_id(style_id)
    if sid not in STYLE_BY_ID:
        return
    hist = load_style_history_sync()
    recent: list[str] = [x for x in hist.get("recent_confirmed", []) if x != sid]
    recent.insert(0, sid)
    hist["recent_confirmed"] = recent[:RECENT_CONFIRMED_LIMIT]
    _save_style_history_sync(hist)


# ---------------------------------------------------------------- 6안(선호 4 + 조합 2 · 분할 1) 추천 엔진


def _rank_pool(
    pool: tuple[ThumbnailStyle, ...],
    topic_order: tuple[str, ...],
    recent_confirmed: list[str] | None,
) -> list[ThumbnailStyle]:
    """주제 적합도 순으로 정렬하되, 최근 확정 이력이 있는 스타일은 뒤로 밀어 글마다 순환시킵니다."""
    topic_rank = {sid: idx for idx, sid in enumerate(topic_order)}
    recent_list = recent_confirmed or []
    # recent_confirmed[0]이 가장 최근 사용 → 가장 큰 페널티
    recent_len = len(recent_list)
    recent_penalty = {sid: recent_len - idx for idx, sid in enumerate(recent_list)}

    def _key(st: ThumbnailStyle) -> tuple[int, int, int]:
        pen = recent_penalty.get(st.style_id, 0)
        tr = topic_rank.get(st.style_id, 999)
        base_idx = pool.index(st)
        return (1 if pen > 0 else 0, pen, tr * 100 + base_idx)

    return sorted(pool, key=_key)


def _pick_from_ranked(
    ranked: list[ThumbnailStyle],
    count: int,
    *,
    exclude_ids: set[str],
    already_picked: set[str],
    multi_filter: bool | None = None,
) -> tuple[list[ThumbnailStyle], bool]:
    """제외 목록을 피해 count개를 뽑고, 풀이 소진되면 순환 초기화(wrapped=True)해 부족분을 채웁니다."""
    if count <= 0:
        return [], False

    def _matches(st: ThumbnailStyle) -> bool:
        if st.style_id in already_picked:
            return False
        if multi_filter is not None and st.needs_multi_photos != multi_filter:
            return False
        return True

    fresh = [st for st in ranked if _matches(st) and st.style_id not in exclude_ids]
    picked = fresh[:count]
    wrapped = False
    if len(picked) < count:
        wrapped = True
        picked_ids = {s.style_id for s in picked}
        fallback = [st for st in ranked if _matches(st) and st.style_id not in picked_ids]
        picked.extend(fallback[: count - len(picked)])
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
    """후보 스타일 목록과 순환 리셋 여부(wrapped)를 반환합니다.

    - `show_all=True`: 선호 17종 전체를 주제 1순위(또는 지정 style_id)부터 정렬해 반환.
    - `style_ids` 지정 시: 요청한 번호/ID를 앞쪽에 고정하고 부족하면 6안까지 보충(6개 이상이면 최대 12개).
    - 기본(6안): 선호 17종 중 4안 + 조합 리믹스 12종 중 2안.
      `allow_multi_photo=True`이면 6안 중 정확히 1안이 분할/인셋 다중 사진 스타일이 되도록 배정합니다.
    """
    excl = {normalize_style_id(x) for x in (exclude_ids or set()) if x}
    pref_ranked = _rank_pool(PREFERRED_STYLES, _match_topic_list(topic, _TOPIC_PRIMARY_PREFERENCE), recent_confirmed)
    remix_ranked = _rank_pool(REMIX_STYLES, _match_topic_list(topic, _TOPIC_REMIX_PREFERENCE), recent_confirmed)

    if show_all:
        ordered_pref = list(pref_ranked)
        if style_id and style_id.strip():
            primary = resolve_style(topic, style_id=style_id, is_collection=is_collection)
            ordered_pref = [primary, *[s for s in ordered_pref if s.style_id != primary.style_id]]
        return ordered_pref, False

    # 사용자가 특정 번호/ID를 명시한 경우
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
        # 6안 미만이면 나머지를 선호/조합 풀에서 자연스럽게 채움
        has_multi = any(s.needs_multi_photos for s in explicit)
        need_pref = max(0, DEFAULT_PREFERRED_COUNT - sum(1 for s in explicit if s.tier == "preferred"))
        need_remix = max(0, DEFAULT_CANDIDATE_COUNT - len(explicit) - need_pref)
        add_pref, w1 = _pick_from_ranked(
            pref_ranked,
            need_pref,
            exclude_ids=excl,
            already_picked=seen,
            multi_filter=False if (has_multi or not allow_multi_photo) else None,
        )
        seen.update(s.style_id for s in add_pref)
        has_multi = has_multi or any(s.needs_multi_photos for s in add_pref)
        add_remix: list[ThumbnailStyle] = []
        w2 = False
        if allow_multi_photo and not has_multi and need_remix > 0:
            mp, wm = _pick_from_ranked(remix_ranked, 1, exclude_ids=excl, already_picked=seen, multi_filter=True)
            add_remix.extend(mp)
            seen.update(s.style_id for s in mp)
            w2 = w2 or wm
            need_remix -= len(mp)
        sp, ws = _pick_from_ranked(
            remix_ranked,
            need_remix,
            exclude_ids=excl,
            already_picked=seen,
            multi_filter=False,
        )
        add_remix.extend(sp)
        return [*explicit, *add_pref, *add_remix][:DEFAULT_CANDIDATE_COUNT], (w1 or w2 or ws)

    # 기본 6안 구성: 선호 4안 + 조합 2안 (allow_multi_photo=True이면 정확히 1안만 분할/인셋)
    picked_pref: list[ThumbnailStyle] = []
    picked_remix: list[ThumbnailStyle] = []
    seen_ids: set[str] = set()
    wrapped = False

    if style_id and style_id.strip():
        prim = resolve_style(topic, style_id=style_id, is_collection=is_collection)
        seen_ids.add(prim.style_id)
        if prim.tier == "preferred":
            picked_pref.append(prim)
        else:
            picked_remix.append(prim)

    has_multi = any(s.needs_multi_photos for s in (*picked_pref, *picked_remix))

    # 분할 슬롯 1개 확보 전략:
    # 1) 모음집이거나 ref_41이 제외되지 않았으면 선호 4안 중 1안을 ref_41(4분할)로 확보
    # 2) 리롤 등으로 ref_41이 이미 표시되어 제외 상태면 선호 4안은 단일 사진형으로 뽑고,
    #    조합 2안 중 1안을 분할/인셋 리믹스(remix_split_hero / remix_inset_italic)로 확보
    multi_in_pref = False
    if allow_multi_photo and not has_multi:
        ref_41 = STYLE_BY_ID["ref_41"]
        if (is_collection or ref_41.style_id not in excl) and len(picked_pref) < DEFAULT_PREFERRED_COUNT:
            multi_in_pref = True

    if multi_in_pref:
        need_single_pref = DEFAULT_PREFERRED_COUNT - len(picked_pref) - 1
        singles, w_sp = _pick_from_ranked(
            pref_ranked, need_single_pref, exclude_ids=excl, already_picked=seen_ids, multi_filter=False
        )
        picked_pref.extend(singles)
        seen_ids.update(s.style_id for s in singles)
        ref_41 = STYLE_BY_ID["ref_41"]
        if ref_41.style_id not in seen_ids:
            if is_collection and not (style_id and style_id.strip()):
                picked_pref.insert(0, ref_41)
            else:
                picked_pref.append(ref_41)
            seen_ids.add(ref_41.style_id)
        has_multi = True
        wrapped = wrapped or w_sp
    else:
        need_pref = DEFAULT_PREFERRED_COUNT - len(picked_pref)
        singles, w_sp = _pick_from_ranked(
            pref_ranked, need_pref, exclude_ids=excl, already_picked=seen_ids, multi_filter=False
        )
        picked_pref.extend(singles)
        seen_ids.update(s.style_id for s in singles)
        wrapped = wrapped or w_sp

    # 조합 2안 채우기
    need_remix = DEFAULT_REMIX_COUNT - len(picked_remix)
    if allow_multi_photo and not has_multi and need_remix > 0:
        mp_remix, w_mr = _pick_from_ranked(
            remix_ranked, 1, exclude_ids=excl, already_picked=seen_ids, multi_filter=True
        )
        picked_remix.extend(mp_remix)
        seen_ids.update(s.style_id for s in mp_remix)
        if mp_remix:
            has_multi = True
            need_remix -= len(mp_remix)
        wrapped = wrapped or w_mr

    if need_remix > 0:
        sp_remix, w_sr = _pick_from_ranked(
            remix_ranked, need_remix, exclude_ids=excl, already_picked=seen_ids, multi_filter=False
        )
        picked_remix.extend(sp_remix)
        seen_ids.update(s.style_id for s in sp_remix)
        wrapped = wrapped or w_sr

    # 명시된 style_id가 리믹스였다면 1안으로 선두 유지
    if style_id and style_id.strip():
        prim_id = normalize_style_id(style_id)
        combined = [*picked_pref, *picked_remix]
        combined.sort(key=lambda s: 0 if s.style_id == prim_id else 1)
        return combined[:DEFAULT_CANDIDATE_COUNT], wrapped

    return [*picked_pref, *picked_remix][:DEFAULT_CANDIDATE_COUNT], wrapped


# ---------------------------------------------------------------- 다중 폰트 · 분할 합성 · 조합형 미리보기 렌더러


def _load_font(size: int, mood: str = "bold_gothic", bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """스타일 폰트 무드(고딕/명조/에디토리얼/손글씨 폴백)에 맞춰 macOS 한글 폰트를 로드합니다."""
    if mood == "myungjo" and _MACOS_KR_MYUNGJO.is_file():
        try:
            return ImageFont.truetype(str(_MACOS_KR_MYUNGJO), size=size)
        except Exception:
            pass
    if _MACOS_KR_GOTHIC.is_file():
        if mood == "handwriting":
            indices = (2, 1, 3, 0) if bold else (0, 1, 2)
        elif mood == "editorial_sans":
            indices = (4, 3, 2, 0) if bold else (1, 0, 2)
        else:
            indices = (6, 5, 4, 0) if bold else (2, 1, 0)
        for idx in indices:
            try:
                return ImageFont.truetype(str(_MACOS_KR_GOTHIC), size=size, index=idx)
            except Exception:
                continue
    for fp in _FALLBACK_KR_FONTS:
        if fp.is_file():
            try:
                return ImageFont.truetype(str(fp), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _open_rgb_transposed(path: Path) -> Image.Image:
    """EXIF 회전 보정 및 RGB 변환을 수행한 깨끗한 Image 복사본을 반환합니다."""
    with Image.open(path) as raw:
        im = ImageOps.exif_transpose(raw)
        if im.mode != "RGB":
            im = im.convert("RGB")
        return im.copy()


def _cover_crop(im: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """비율을 유지하며 중앙 크롭 후 target_w × target_h로 리사이즈합니다."""
    w, h = im.size
    src_ratio = w / max(1, h)
    dst_ratio = target_w / max(1, target_h)
    if src_ratio > dst_ratio:
        new_w = int(h * dst_ratio)
        left = (w - new_w) // 2
        cropped = im.crop((left, 0, left + new_w, h))
    else:
        new_h = int(w / dst_ratio)
        top = (h - new_h) // 2
        cropped = im.crop((0, top, w, top + new_h))
    return cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)


def _square_crop(im: Image.Image, size: int) -> Image.Image:
    im = ImageOps.exif_transpose(im)
    if im.mode != "RGB":
        im = im.convert("RGB")
    return _cover_crop(im, size, size)


def _compose_split_base(images: list[Image.Image], size: int, layout_mode: str = "split_4") -> Image.Image:
    """대표 사진 + 폴더 내 보조 사진(총 2~4장)으로 텍스트 없는 깔끔한 분할/인셋 정방형 배경을 합성합니다."""
    if not images:
        return Image.new("RGB", (size, size), (40, 42, 48))
    if len(images) == 1:
        return _cover_crop(images[0], size, size)

    gap = max(4, size // 180)
    canvas = Image.new("RGB", (size, size), (255, 255, 255))

    if layout_mode == "inset_circle":
        canvas.paste(_cover_crop(images[0], size, size), (0, 0))
        diam = int(size * 0.34)
        border = max(5, size // 110)
        inset_sq = _cover_crop(images[1], diam, diam)
        mask = Image.new("L", (diam, diam), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, diam - 1, diam - 1], fill=255)
        ox = size - diam - int(size * 0.055)
        oy = int(size * 0.055)
        d = ImageDraw.Draw(canvas)
        d.ellipse([ox - border, oy - border, ox + diam + border, oy + diam + border], fill=(255, 255, 255))
        canvas.paste(inset_sq, (ox, oy), mask)
        return canvas

    if layout_mode == "split_hero":
        top_h = int(size * 0.56)
        bot_h = size - top_h - gap
        canvas.paste(_cover_crop(images[0], size, top_h), (0, 0))
        sub_imgs = images[1:4]
        k = len(sub_imgs)
        cell_w = (size - gap * (k - 1)) // k
        for i, sim in enumerate(sub_imgs):
            cx = i * (cell_w + gap)
            cw = (size - cx) if i == k - 1 else cell_w
            canvas.paste(_cover_crop(sim, cw, bot_h), (cx, top_h + gap))
        return canvas

    # split_4 (2장: 좌우 2분할 / 3장: 상단 1 + 하단 2 / 4장+: 2×2 4분할)
    if len(images) == 2:
        half_w = (size - gap) // 2
        canvas.paste(_cover_crop(images[0], half_w, size), (0, 0))
        canvas.paste(_cover_crop(images[1], size - half_w - gap, size), (half_w + gap, 0))
        return canvas
    if len(images) == 3:
        top_h = (size - gap) // 2
        bot_h = size - top_h - gap
        half_w = (size - gap) // 2
        canvas.paste(_cover_crop(images[0], size, top_h), (0, 0))
        canvas.paste(_cover_crop(images[1], half_w, bot_h), (0, top_h + gap))
        canvas.paste(_cover_crop(images[2], size - half_w - gap, bot_h), (half_w + gap, top_h + gap))
        return canvas

    half_w = (size - gap) // 2
    half_h = (size - gap) // 2
    coords = [
        (0, 0, half_w, half_h),
        (half_w + gap, 0, size - half_w - gap, half_h),
        (0, half_h + gap, half_w, size - half_h - gap),
        (half_w + gap, half_h + gap, size - half_w - gap, size - half_h - gap),
    ]
    for im, (x, y, w, h) in zip(images[:4], coords, strict=True):
        canvas.paste(_cover_crop(im, w, h), (x, y))
    return canvas


def _apply_scrim(im: Image.Image, scrim_mode: str) -> Image.Image:
    if scrim_mode == "none":
        return im
    w, h = im.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    if scrim_mode == "bottom":
        y0 = int(h * 0.44)
        span = max(1, h - y0)
        for y in range(y0, h):
            alpha = int(205 * ((y - y0) / span) ** 1.15)
            od.line([(0, y), (w, y)], fill=(14, 15, 18, alpha))
    elif scrim_mode == "top":
        y1 = int(h * 0.44)
        span = max(1, y1)
        for y in range(0, y1):
            alpha = int(175 * ((y1 - y) / span) ** 1.15)
            od.line([(0, y), (w, y)], fill=(14, 15, 18, alpha))
    elif scrim_mode == "center_vignette":
        for y in range(h):
            dist = abs(y - h * 0.50) / (h * 0.50)
            alpha = int(max(0.0, (1.0 - dist * 1.1)) * 135)
            if alpha > 0:
                od.line([(0, y), (w, y)], fill=(12, 12, 16, alpha))
    else:
        return im
    return Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")


def _draw_text_with_effect(
    tile: Image.Image,
    pos: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int],
    *,
    outline: bool = False,
    italic: bool = False,
    shadow: bool = True,
) -> tuple[int, int]:
    """외곽선/그림자/이탤릭 기울임을 지원하는 텍스트 헬퍼(그린 폭·높이 반환)."""
    d = ImageDraw.Draw(tile)
    bb = d.textbbox((0, 0), text, font=font)
    tw, th = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])

    if italic:
        pad = 24
        tmp = Image.new("RGBA", (tw + pad * 2 + 20, th + pad * 2), (0, 0, 0, 0))
        td = ImageDraw.Draw(tmp)
        tx, ty = pad - bb[0], pad - bb[1]
        if shadow:
            td.text((tx + 3, ty + 3), text, fill=(0, 0, 0, 175), font=font)
        td.text((tx, ty), text, fill=(*fill, 255), font=font)
        sheared = tmp.transform(
            tmp.size,
            Image.Transform.AFFINE,
            (1.0, 0.17, -int(th * 0.17), 0.0, 1.0, 0.0),
            resample=Image.Resampling.BICUBIC,
        )
        tile.paste(sheared, (pos[0] - pad + 4, pos[1] - pad), sheared)
        return tw, th

    x, y = pos
    if outline:
        for ox, oy in ((-2, -2), (2, -2), (-2, 2), (2, 2), (0, -2), (0, 2), (-2, 0), (2, 0)):
            d.text((x + ox, y + oy), text, fill=(18, 20, 24), font=font)
    elif shadow:
        d.text((x + 2, y + 2), text, fill=(0, 0, 0), font=font)
    d.text((x, y), text, fill=fill, font=font)
    return tw, th


def _draw_word_highlight_line(
    tile: Image.Image,
    x: int,
    y: int,
    line: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    *,
    centered: bool = False,
    canvas_w: int = 480,
) -> int:
    """문장 속 핵심 단어 1개에만 밝은 옐로우 형광 박스 + 블랙 글자 하이라이트를 적용합니다(#32)."""
    d = ImageDraw.Draw(tile)
    tokens = line.split(" ")
    target_idx = max(0, len(tokens) - 1) if len(tokens) <= 2 else 1
    total_w = d.textbbox((0, 0), line, font=font)[2]
    cx = max(24, (canvas_w - total_w) // 2) if centered else x
    max_h = 34
    for idx, tok in enumerate(tokens):
        piece = tok + (" " if idx < len(tokens) - 1 else "")
        bb = d.textbbox((0, 0), tok, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        max_h = max(max_h, th)
        if idx == target_idx:
            d.rounded_rectangle([cx - 5, y - 3, cx + tw + 6, y + th + 9], radius=4, fill=(255, 224, 72))
            d.text((cx, y), tok, fill=(22, 22, 26), font=font)
        else:
            d.text((cx + 2, y + 2), tok, fill=(0, 0, 0), font=font)
            d.text((cx, y), tok, fill=(255, 255, 255), font=font)
        cx += d.textbbox((0, 0), piece, font=font)[2]
    return max_h


def _render_style_tile(
    base_sq: Image.Image,
    style: ThumbnailStyle,
    title_lines: list[str],
    subtitle: str,
    badge_text: str,
    extra_images: list[Image.Image] | None = None,
) -> Image.Image:
    """실제 대표사진(및 분할 시 보조 사진) 정방형 타일 위에 구조화 레시피 기반 시각 목업을 렌더링합니다."""
    size = base_sq.size[0]
    lines = title_lines[:2] or ["블로그 썸네일"]
    sub = (subtitle or "").strip()
    badge = (badge_text or "").strip()

    f_title = _load_font(33 if style.font_mood != "italic_bold" else 36, mood=style.font_mood, bold=True)
    f_title_sm = _load_font(28, mood=style.font_mood, bold=True)
    f_sub = _load_font(17, mood="editorial_sans", bold=False)
    f_badge = _load_font(15, mood="bold_gothic", bold=True)

    # 1) 배경 레이아웃 합성
    if style.needs_multi_photos and extra_images:
        tile = _compose_split_base([base_sq, *extra_images], size, layout_mode=style.layout_mode)
    elif style.layout_mode == "bottom_white_bar":
        tile = Image.new("RGB", (size, size), (255, 255, 255))
        pic_h = int(size * 0.76)
        tile.paste(_cover_crop(base_sq, size, pic_h), (0, 0))
    elif style.layout_mode == "top_frame":
        tile = Image.new("RGB", (size, size), (247, 243, 236))
        inner = _cover_crop(base_sq, size - 52, int(size * 0.62))
        tile.paste(inner, (26, 26))
    elif style.layout_mode == "soft_veil":
        veil = Image.new("RGBA", (size, size), (250, 245, 238, 162))
        tile = Image.alpha_composite(base_sq.convert("RGBA"), veil).convert("RGB")
        ImageDraw.Draw(tile).rounded_rectangle([24, 24, size - 24, size - 24], radius=16, outline=style.accent_color, width=3)
    else:
        tile = base_sq.copy()

    # 2) 스크림 적용
    tile = _apply_scrim(tile, style.scrim_mode)
    d = ImageDraw.Draw(tile)

    # 3) 특수 프레임/악센트 전경(세로 띠 · 포스트잇 · 해시태그 바 · 코너 메모 · 매거진 헤더)
    left_x = 28
    if style.layout_mode == "side_ribbon":
        rib_w = 48
        d.rectangle([0, 0, rib_w, size], fill=style.accent_color)
        d.rectangle([rib_w, size - 138, size, size], fill=(20, 20, 26))
        # 세로 영문 포인트 띠 텍스트(회전 붙여넣기)
        v_txt = Image.new("RGBA", (size - 40, rib_w), (0, 0, 0, 0))
        vd = ImageDraw.Draw(v_txt)
        ribbon_label = f"{badge}  ·  BLOG.ZIP" if badge else "BLOG.ZIP"
        vd.text((16, 12), ribbon_label, fill=(255, 255, 255, 235), font=f_badge)
        rot = v_txt.rotate(90, expand=True)
        tile.paste(rot, (0, 20), rot)
        left_x = rib_w + 18

    if style.accent_mode in ("corner_note", "color_tag_and_note"):
        note = badge if (style.accent_mode == "corner_note" and badge) else (sub[:12] if sub else "")
        if note:
            nb = d.textbbox((0, 0), note, font=f_badge)
            nw = nb[2] - nb[0]
            _draw_text_with_effect(tile, (size - nw - 24, 20), note, f_badge, (255, 255, 255), outline=True)

    if style.accent_mode == "editorial_header":
        hdr = f"{badge}  ·  EDITORIAL" if badge else "EDITORIAL"
        hb = d.textbbox((0, 0), hdr, font=f_badge)
        hw = hb[2] - hb[0]
        _draw_text_with_effect(tile, ((size - hw) // 2, 18), hdr, f_badge, (245, 242, 236))

    if style.accent_mode == "postit_checklist":
        # 좌상단 포스트잇 타이틀 카드 + 좌하단 체크리스트 스티커 (#19)
        d.rounded_rectangle([22, 22, min(size - 22, 310), 124], radius=8, fill=style.accent_color, outline=(218, 210, 186), width=2)
        ty = 34
        for ln in lines:
            d.text((36, ty), ln[:14], fill=(42, 38, 34), font=f_title_sm)
            ty += 38
        check_rows = [
            (row_txt, row_font, row_col)
            for row_txt, row_font, row_col in (
                (badge, f_badge, (45, 50, 60)),
                (sub[:14], f_sub, (70, 75, 85)),
            )
            if row_txt
        ]
        if check_rows:
            box_h = 34 + len(check_rows) * 30
            y_top = size - 22 - box_h
            d.rounded_rectangle([22, y_top, 268, size - 22], radius=8, fill=(255, 255, 255), outline=(215, 215, 220), width=2)
            for i, (row_txt, row_font, row_col) in enumerate(check_rows):
                row_y = y_top + 16 + i * 30
                d.rounded_rectangle([34, row_y + 2, 48, row_y + 16], radius=3, outline=(72, 118, 92), width=2)
                d.line([(37, row_y + 9), (40, row_y + 13), (46, row_y + 5)], fill=(72, 118, 92), width=2)
                d.text((56, row_y), row_txt, fill=row_col, font=row_font)
        return tile

    if style.accent_mode == "hashtag_bar":
        pills = [f"#{x}" for x in (badge, sub[:9]) if x]
        if pills:
            d.rectangle([0, size - 68, size, size], fill=(255, 255, 255))
            px = 22
            for pill in pills:
                pb = d.textbbox((0, 0), pill, font=f_badge)
                pw, ph = pb[2] - pb[0], pb[3] - pb[1]
                d.rounded_rectangle([px, size - 52, min(size - 18, px + pw + 22), size - 52 + ph + 12], radius=14, fill=(236, 242, 252))
                d.text((px + 11, size - 47), pill, fill=style.accent_color, font=f_badge)
                px += pw + 30

    # 4) 하단 화이트바 / 크림 프레임 전용 텍스트 배치
    if style.layout_mode in ("bottom_white_bar", "top_frame"):
        if style.layout_mode == "top_frame":
            if badge:
                bb = d.textbbox((0, 0), badge, font=f_badge)
                bw, bh = bb[2] - bb[0], bb[3] - bb[1]
                d.rounded_rectangle([40, 40, 40 + bw + 20, 40 + bh + 12], radius=10, fill=style.accent_color)
                d.text((50, 45), badge, fill=(255, 255, 255), font=f_badge)
            y = int(size * 0.62) + 42
        else:
            y = int(size * 0.76) + 14
        if sub:
            sb = d.textbbox((0, 0), sub, font=f_sub)
            d.text(((size - (sb[2] - sb[0])) // 2, y), sub, fill=(116, 112, 108), font=f_sub)
            y += 26
        for ln in lines:
            tb = d.textbbox((0, 0), ln, font=f_title_sm)
            d.text(((size - (tb[2] - tb[0])) // 2, y), ln, fill=(32, 30, 28), font=f_title_sm)
            y += 35
        return tile

    # 5) 세로 컬러 띠 하단 바 전용 텍스트
    if style.layout_mode == "side_ribbon":
        y = size - 124
        for idx, ln in enumerate(lines):
            col = (255, 255, 255) if (idx == 0 or style.emphasis_mode != "two_tone") else (255, 224, 112)
            _draw_text_with_effect(tile, (left_x, y), ln, f_title_sm, col, italic=(style.font_mood == "italic_bold"))
            y += 38
        if sub:
            d.text((left_x, size - 36), sub, fill=(212, 216, 224), font=f_sub)
        return tile

    # 6) 소프트 베일 중앙 카드
    if style.layout_mode == "soft_veil":
        y = size // 2 - 58
        for ln in lines:
            bb = d.textbbox((0, 0), ln, font=f_title)
            d.text(((size - (bb[2] - bb[0])) // 2, y), ln, fill=(52, 38, 32), font=f_title)
            y += 44
        if sub:
            sb = d.textbbox((0, 0), sub, font=f_sub)
            sw, sh = sb[2] - sb[0], sb[3] - sb[1]
            px0 = max(36, (size - sw) // 2 - 18)
            px1 = min(size - 36, (size + sw) // 2 + 18)
            d.rounded_rectangle([px0, y + 10, px1, y + 10 + sh + 16], radius=16, fill=(255, 255, 255), outline=(210, 178, 160), width=1)
            d.text(((size - sw) // 2, y + 17), sub, fill=(92, 68, 56), font=f_sub)
        return tile

    # 7) 일반 풀블리드/분할 사진 위 위치별(top_center / top_left / center / mid_left / diagonal / bottom_left / bottom_center) 컴포저
    pos = style.text_position
    if pos == "top_center":
        y = 54 if style.accent_mode != "sticker_bubble" else 76
    elif pos == "top_left":
        y = 48
    elif pos == "center":
        y = size // 2 - (44 if len(lines) == 2 else 22)
    elif pos == "mid_left":
        y = int(size * 0.50)
    elif pos == "diagonal":
        y = int(size * 0.44)
    elif pos == "bottom_center":
        y = size - (126 if len(lines) == 2 else 88)
    else:  # bottom_left
        y = size - 168

    # 타이틀 위 배지/말풍선/알약 (badge가 비어 있으면 기본 토픽 폴백 없이 미렌더링)
    if style.accent_mode == "sticker_bubble" and badge:
        bb = d.textbbox((0, 0), badge, font=f_badge)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        bx = size - bw - 48
        d.rounded_rectangle([bx, 22, bx + bw + 26, 22 + bh + 16], radius=14, fill=(255, 255, 255), outline=(40, 42, 48), width=2)
        d.text((bx + 13, 28), badge, fill=(32, 34, 40), font=f_badge)
    elif style.accent_mode in ("color_tag", "color_tag_and_note") and badge:
        bb = d.textbbox((0, 0), badge, font=f_badge)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        d.rounded_rectangle([left_x, y - bh - 20, left_x + bw + 22, y - 6], radius=6, fill=style.accent_color)
        d.text((left_x + 11, y - bh - 15), badge, fill=(255, 255, 255), font=f_badge)
    elif style.accent_mode == "double_pill":
        tags = [x for x in (badge, sub[:8]) if x]
        px = left_x
        for tg in tags:
            pb = d.textbbox((0, 0), tg, font=f_badge)
            pw, ph = pb[2] - pb[0], pb[3] - pb[1]
            d.rounded_rectangle([px, y - ph - 20, min(size - 20, px + pw + 20), y - 6], radius=12, fill=(255, 255, 255))
            d.text((px + 10, y - ph - 15), tg, fill=(34, 36, 42), font=f_badge)
            px += pw + 28

    # 메인 타이틀 렌더링
    centered = pos in ("top_center", "center", "bottom_center")
    italic = style.font_mood == "italic_bold"
    use_outline = style.emphasis_mode == "outline"
    title_y = y

    for idx, ln in enumerate(lines):
        if pos == "diagonal":
            bb = d.textbbox((0, 0), ln, font=f_title)
            tw = bb[2] - bb[0]
            tx = left_x if idx == 0 else max(left_x + 20, size - tw - 28)
            col = style.accent_color if idx == 0 else (255, 255, 255)
            _draw_text_with_effect(tile, (tx, title_y), ln, f_title, col, outline=True)
            title_y += 50
            continue

        if style.emphasis_mode == "black_strip":
            bb = d.textbbox((0, 0), ln, font=f_title)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            bx0 = max(20, (size - tw - 24) // 2) if centered else left_x
            bx1 = min(size - 20, bx0 + tw + 24)
            d.rounded_rectangle([bx0, title_y - 4, bx1, title_y + th + 12], radius=4, fill=(18, 18, 22))
            col = (255, 255, 255) if idx == 0 else (255, 224, 72)
            d.text((bx0 + 12, title_y + 2), ln, fill=col, font=f_title)
            title_y += th + 22
            continue

        if style.emphasis_mode == "label_tape":
            bb = d.textbbox((0, 0), ln, font=f_title)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            bx0 = left_x
            bx1 = min(size - 20, bx0 + tw + 24)
            d.rounded_rectangle([bx0, title_y - 4, bx1, title_y + th + 12], radius=6, fill=(255, 255, 255))
            d.text((bx0 + 12, title_y + 2), ln, fill=(24, 24, 28), font=f_title)
            title_y += th + 22
            continue

        if style.emphasis_mode == "word_highlight" and idx == len(lines) - 1:
            lh = _draw_word_highlight_line(tile, left_x, title_y, ln, f_title, centered=centered, canvas_w=size)
            title_y += lh + 18
            continue

        col = (255, 255, 255)
        if style.emphasis_mode == "two_tone" and idx == 1:
            col = style.accent_color
        bb = d.textbbox((0, 0), ln, font=f_title)
        tw = bb[2] - bb[0]
        tx = max(20, (size - tw) // 2) if centered else left_x
        _draw_text_with_effect(tile, (tx, title_y), ln, f_title, col, outline=use_outline, italic=italic)
        title_y += 46 if not italic else 48

    # 하단 수평선·서브 배지·서브 문구
    if style.emphasis_mode == "underline_rule":
        d.line([(left_x, min(size - 50, title_y + 4)), (left_x + 120, min(size - 50, title_y + 4))], fill=(240, 242, 246), width=2)
        title_y += 14

    if sub and style.accent_mode == "sub_color_badge":
        sb = d.textbbox((0, 0), sub, font=f_badge)
        sw, sh = sb[2] - sb[0], sb[3] - sb[1]
        bx0 = max(24, (size - sw - 26) // 2)
        d.rounded_rectangle([bx0, title_y + 6, bx0 + sw + 26, title_y + 6 + sh + 14], radius=6, fill=style.accent_color)
        d.text((bx0 + 13, title_y + 12), sub, fill=(255, 255, 255), font=f_badge)
    elif sub and style.accent_mode == "sticker_bubble":
        sb = d.textbbox((0, 0), sub, font=f_badge)
        sw, sh = sb[2] - sb[0], sb[3] - sb[1]
        bx0 = max(24, (size - sw - 24) // 2)
        d.rounded_rectangle([bx0, title_y + 4, bx0 + sw + 24, title_y + 4 + sh + 12], radius=12, fill=style.accent_color)
        d.text((bx0 + 12, title_y + 9), sub, fill=(255, 255, 255), font=f_badge)
    elif sub and style.accent_mode != "hashtag_bar" and pos != "diagonal":
        sb = d.textbbox((0, 0), sub, font=f_sub)
        sw = sb[2] - sb[0]
        sx = max(20, (size - sw) // 2) if centered else left_x
        sy = min(size - 34, title_y + 6)
        _draw_text_with_effect(tile, (sx, sy), sub, f_sub, (238, 240, 244), outline=use_outline)

    return tile


def render_style_preview_sheet_sync(
    source_path: Path,
    styles: list[ThumbnailStyle],
    title_lines: list[str],
    subtitle: str = "",
    badge_text: str = "",
    extra_source_paths: list[Path] | None = None,
) -> Path:
    """실제 대표사진(및 분할 시안용 보조 사진)에 후보 스타일(기본 6안 또는 선호 17종 전체)을 입힌 비교 시트 JPEG를 원자 생성합니다."""
    tile_size = 480 if len(styles) <= 6 else 380
    pad = 22
    card_top = 56
    header_h = 84
    cols = 3 if len(styles) <= 6 else 4
    rows = (len(styles) + cols - 1) // cols

    sheet_w = pad + cols * (tile_size + pad)
    sheet_h = header_h + rows * (tile_size + card_top + pad) + pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (245, 247, 250))
    draw = ImageDraw.Draw(sheet)

    f_hdr = _load_font(24, mood="bold_gothic", bold=True)
    f_hdr_sub = _load_font(15, mood="editorial_sans", bold=False)
    f_card = _load_font(18 if tile_size >= 440 else 15, mood="bold_gothic", bold=True)
    f_card_sub = _load_font(13, mood="editorial_sans", bold=False)

    pref_cnt = sum(1 for s in styles if s.tier == "preferred")
    remix_cnt = sum(1 for s in styles if s.tier == "remix")
    title_hdr = (
        f"썸네일 스타일 비교 {len(styles)}안 (선호 {pref_cnt}안 + 조합 {remix_cnt}안 · 번호로 골라 주세요)"
        if remix_cnt > 0
        else f"선호 썸네일 스타일 전체 비교 {len(styles)}종 (번호로 골라 주세요)"
    )
    draw.text((pad, 14), title_hdr, fill=(24, 26, 32), font=f_hdr)
    draw.text(
        (pad, 48),
        "배치·폰트·분위기 비교용 미리보기입니다. 다른 디자인을 원하시면 '다른 디자인 추천해 줘'라고 말씀해 주세요.",
        fill=(92, 98, 112),
        font=f_hdr_sub,
    )

    base_raw = _open_rgb_transposed(source_path)
    base_sq = _cover_crop(base_raw, tile_size, tile_size)
    extra_imgs: list[Image.Image] = []
    extra_paths = list(extra_source_paths or [])
    for ep in extra_paths[:MAX_EXTRA_PHOTOS]:
        try:
            extra_imgs.append(_open_rgb_transposed(ep))
        except Exception as e:
            log.warning("분할 미리보기 보조 이미지 로드 실패(%s): %s", ep, e)

    for idx, st in enumerate(styles):
        r, c = divmod(idx, cols)
        x = pad + c * (tile_size + pad)
        y = header_h + r * (tile_size + card_top + pad)

        tag_parts = []
        if st.tier == "remix":
            tag_parts.append("조합")
        elif idx == 0:
            tag_parts.append("추천")
        if st.needs_multi_photos and extra_imgs:
            cut_cnt = 2 if st.layout_mode == "inset_circle" else min(4, 1 + len(extra_imgs))
            tag_parts.append(f"분할 {cut_cnt}컷")
        prefix = f"{idx + 1}안 ({'·'.join(tag_parts)})" if tag_parts else f"{idx + 1}안"
        display_name = st.name.removeprefix("조합 · ") if st.tier == "remix" else st.name
        label = f"{prefix} · {display_name}"

        if st.needs_multi_photos and extra_imgs:
            pill_fill = (168, 72, 46)
        elif st.tier == "remix":
            pill_fill = (32, 126, 120)
        elif idx == 0:
            pill_fill = (35, 96, 210)
        else:
            pill_fill = (58, 64, 78)

        draw.rounded_rectangle([x, y, x + tile_size, y + card_top - 6], radius=10, fill=pill_fill)
        draw.text((x + 12, y + 7), label[:34], fill=(255, 255, 255), font=f_card)
        sub_note = (
            " + ".join(st.remix_sources[:3])
            if st.remix_sources
            else f"{st.style_id} · {st.font_mood} · {st.text_position}"
        )
        draw.text((x + 12, y + 31), sub_note[:44], fill=(228, 234, 244), font=f_card_sub)

        tile = _render_style_tile(
            base_sq,
            st,
            title_lines,
            subtitle,
            badge_text,
            extra_images=extra_imgs if st.needs_multi_photos else None,
        )
        sheet.paste(tile, (x, y + card_top))
        draw.rectangle([x, y + card_top, x + tile_size - 1, y + card_top + tile_size - 1], outline=(210, 214, 222), width=2)

    buf = io.BytesIO()
    sheet.save(buf, format="JPEG", quality=88)  # EXIF 미전달로 GPS 완전 제거
    jpg_bytes = buf.getvalue()

    stat = source_path.stat()
    key_payload = json.dumps(
        {
            "src": _norm_path_key(source_path),
            "mtime": stat.st_mtime_ns,
            "extras": [_norm_path_key(p) for p in extra_paths],
            "styles": [s.style_id for s in styles],
            "title_lines": title_lines,
            "subtitle": subtitle,
            "badge_text": badge_text,
        },
        ensure_ascii=False,
        sort_keys=True,
    ).encode("utf-8")
    digest = hashlib.sha256(key_payload).hexdigest()[:16]
    dest = thumbnail_cache_dir() / f"preview_{digest}.jpg"
    _atomic_write_bytes(dest, jpg_bytes)
    return dest


def open_preview_in_macos_sync(preview_path: Path) -> bool:
    """실사용(HEADLESS=false) macOS 환경에서 비교 시트를 미리보기(Preview) 앱으로 엽니다."""
    if config.HEADLESS or sys.platform != "darwin" or not preview_path.is_file():
        return False
    try:
        subprocess.Popen(
            ["open", "-a", "Preview", str(preview_path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception as e:
        log.warning("썸네일 미리보기 창 열기 실패(%s): %s", preview_path, e)
        return False


def _last_plan_file() -> Path:
    return thumbnail_cache_dir() / "last_plan.json"


def save_last_plan_sync(source_path: Path) -> None:
    """최근 썸네일 기획 대상의 글 폴더(Google Drive 폴더)를 원자적으로 기록합니다(재시작 후에도 저장 위치 통일)."""
    resolved = source_path.resolve()
    payload = {
        "source_path": str(resolved),
        "source_folder": str(resolved.parent),
        "updated_at": time.time(),
    }
    _atomic_write_bytes(_last_plan_file(), json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))


def load_last_plan_folder_sync() -> Path | None:
    """직전 plan_thumbnail이 기록한 글 폴더 경로를 반환합니다(없거나 손상 시 None)."""
    fp = _last_plan_file()
    if not fp.is_file():
        return None
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
        raw = str(data.get("source_folder") or "").strip()
        if not raw:
            return None
        p = Path(raw).expanduser().resolve()
        return p if p.is_dir() else None
    except Exception:
        return None


def build_thumbnail_proposal(
    *,
    source_path: Path,
    topic: str,
    style: ThumbnailStyle,
    title_lines: list[str],
    subtitle: str,
    badge_text: str,
    candidate_styles: list[ThumbnailStyle] | None = None,
    split_source_paths: list[Path] | None = None,
    custom_design_note: str = "",
    preview_sheet_path: Path | None = None,
    preview_opened: bool = False,
) -> dict[str, Any]:
    """user_confirmed=False일 때 사용자에게 6안(선호 4 + 조합 2) 시각 예시 시트와 함께 되묻기용 시안 제안서를 구성합니다."""
    shown = candidate_styles or [style]
    extra_list = [str(p) for p in (split_source_paths or [])]
    numbered_candidates = [
        {
            "option_no": idx + 1,
            "is_recommended": idx == 0,
            "style_id": s.style_id,
            "ref_no": s.ref_no,
            "tier": s.tier,
            "name": s.name,
            "needs_multi_photos": s.needs_multi_photos,
            "remix_sources": list(s.remix_sources),
            "summary": s.summary,
        }
        for idx, s in enumerate(shown)
    ]
    shown_ids = {s.style_id for s in shown}
    alternatives = [
        {
            "style_id": s.style_id,
            "ref_no": s.ref_no,
            "tier": s.tier,
            "name": s.name,
            "needs_multi_photos": s.needs_multi_photos,
            "summary": s.summary,
        }
        for s in ALL_STYLES
        if s.style_id not in shown_ids
    ]
    title_preview = " / ".join(title_lines)
    badge_part = f" · 뱃지 '{badge_text}'" if badge_text else ""
    sub_part = f" · 서브 '{subtitle}'" if subtitle else ""
    note_part = f" · 추가요청 '{custom_design_note}'" if custom_design_note else ""
    option_summary = ", ".join(f"{c['option_no']}안 {c['name']}" for c in numbered_candidates)
    preview_note = (
        f"실제 대표사진에 적용한 {len(numbered_candidates)}종 예시 비교 시트를 macOS 미리보기(Preview) 창으로 띄워 두었습니다({option_summary}). "
        if preview_opened
        else (
            f"실제 대표사진에 적용한 {len(numbered_candidates)}종 예시 비교 시트를 생성했습니다({preview_sheet_path}). "
            if preview_sheet_path
            else ""
        )
    )
    split_note = (
        f"분할 시안에는 같은 글 폴더의 보조 사진 {len(extra_list)}장({', '.join(Path(p).name for p in extra_list)})을 자동 포함했습니다. "
        "사용자가 분할 시안을 고르면 2단계 plan_thumbnail(..., user_confirmed=True) 호출 시 아래 split_source_paths를 그대로 extra_source_paths로 전달하세요. "
        if extra_list
        else ""
    )
    return {
        "status": "needs_confirmation",
        "action_required": "STOP_AND_ASK_USER_CONFIRMATION",
        "source_path": str(source_path),
        "split_source_paths": extra_list,
        "topic": topic,
        "recommended_style": {
            "style_id": style.style_id,
            "ref_no": style.ref_no,
            "tier": style.tier,
            "name": style.name,
            "summary": style.summary,
        },
        "candidate_styles": numbered_candidates,
        "preview_sheet_path": str(preview_sheet_path) if preview_sheet_path else None,
        "preview_opened": preview_opened,
        "proposed_copy": {
            "title_lines": title_lines,
            "subtitle": subtitle,
            "badge_text": badge_text,
            "custom_design_note": custom_design_note,
        },
        "alternative_styles": alternatives,
        "message": (
            f"대표 이미지({source_path.name})로 썸네일을 만들기 전 사용자 확인이 필요합니다. "
            + preview_note
            + split_note
            + f"임의로 제작하지 말고 아래 제안안과 번호별 예시({option_summary})를 보여 준 뒤 문구와 몇 번 스타일로 진행할지 되물으세요: "
            + f"1안 추천 [{style.name}({style.style_id})], 메인 '{title_preview}'{sub_part}{badge_part}{note_part}. "
            + "(사용자가 '다른 디자인으로 추천해 줘'라고 하면 reroll=True로 이전 안을 제외한 새 6안을 생성하고, "
            + "특정 예시 번호를 원하면 style_ids=['05','31',...] 또는 선호 17종 전체는 show_all_styles=True로 열 수 있습니다.) "
            + "사용자가 번호·문구를 확정하면 plan_thumbnail(..., user_confirmed=True)로 진행합니다."
        ),
    }


def build_canva_prompt(
    *,
    topic: str,
    style: ThumbnailStyle,
    title_lines: list[str],
    subtitle: str,
    badge_text: str,
    custom_design_note: str = "",
    split_photo_count: int = 1,
) -> str:
    """Canva MCP `generate-design` / 편집 도구에 전달할 1080×1080 한글 디자인 브리프를 생성합니다."""
    font_desc = {
        "bold_gothic": "두껍고 선명한 한글 고딕(산세리프 ExtraBold)",
        "editorial_sans": "깔끔하고 정돈된 한글 모던 산세리프",
        "myungjo": "우아하고 감성적인 한글 명조/세리프(나눔명조·마루부리 계열)",
        "italic_bold": "살짝 기울어진(이탤릭) 임팩트 있는 초굵은 한글 고딕",
        "handwriting": "자연스럽고 감성적인 한글 캘리그라피/손글씨(나눔손글씨·교보손글씨 계열)",
    }.get(style.font_mood, "깔끔한 한글 고딕")

    lines = [
        f"네이버 블로그 대표 썸네일 (1080x1080 정방형, 주제: {topic})",
        f"- 스타일: {style.name} ({style.style_id}, {'선호 예시 기반' if style.tier == 'preferred' else '요소 조합 오리지널'})",
        f"- 추천 서체 무드: {font_desc}",
        f"- 글자 위치 · 강조: {style.text_position} / {style.emphasis_mode} / 포인트 {style.accent_mode}",
        f"- 레이아웃 지침: {style.canva_layout_guide}",
    ]
    if style.remix_sources:
        lines.append("- 조합된 디자인 요소: " + " + ".join(style.remix_sources))
    if style.needs_multi_photos and split_photo_count >= 2:
        lines.append(
            f"- 분할 배경 안내: upload-asset-from-url로 업로드한 이미지는 이미 {split_photo_count}장 사진이 "
            "깔끔하게 합성된 1080x1080 분할 배경입니다. 사진을 다시 자르거나 콜라주하지 말고 이 배경 위에 텍스트와 배지만 정교하게 올리세요."
        )
    lines.append(f"- 메인 타이틀 ({len(title_lines)}줄): " + " / ".join(f'"{t}"' for t in title_lines))
    if subtitle:
        lines.append(f'- 보조 문구: "{subtitle}"')
    if badge_text:
        lines.append(f'- 포인트 뱃지: "{badge_text}"')
    if custom_design_note:
        lines.append(f"- 사용자 추가 디자인 요청(최우선 반영): {custom_design_note}")
    lines.append(
        "- 주의: 텍스트가 1:1 정방형 중앙·안전 여백(사방 60px) 밖으로 잘리지 않게 배치하고, "
        "과도한 클릭베이트 원색·복잡한 스티커는 피하며 깔끔하고 세련되게 구성."
    )
    return "\n".join(lines)


# ---------------------------------------------------------------- 일회용 cloudflared 업로드 터널


def find_cloudflared() -> str | None:
    """설치된 cloudflared 실행 파일 경로를 찾습니다(미설치 시 None)."""
    found = shutil.which("cloudflared")
    if found:
        return os.path.abspath(found)
    for cand in ("/opt/homebrew/bin/cloudflared", "/usr/local/bin/cloudflared"):
        p = Path(cand)
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


def prepare_tunnel_jpeg_bytes(
    source_path: Path,
    max_side: int = 2000,
    quality: int = 92,
    extra_paths: list[Path] | None = None,
    layout_mode: str = "full",
) -> bytes:
    """원본 사진(또는 사용자가 확인한 분할 합성 배경)에서 GPS/EXIF를 제거하고 방향을 보정한 JPEG 바이트를 준비합니다."""
    if layout_mode in MULTI_PHOTO_LAYOUTS and extra_paths:
        imgs = [_open_rgb_transposed(source_path)]
        for ep in extra_paths[:MAX_EXTRA_PHOTOS]:
            imgs.append(_open_rgb_transposed(ep))
        composed = _compose_split_base(imgs, min(max_side, 1600), layout_mode=layout_mode)
        buf = io.BytesIO()
        composed.save(buf, format="JPEG", quality=quality)  # EXIF 미전달로 GPS 완전 제거
        return buf.getvalue()

    with Image.open(source_path) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=quality)
        return buf.getvalue()


class OneShotImageServer:
    """단일 비밀 토큰 경로(`/{token}.jpg`)만 최대 max_gets회 서빙하고 자동 종료하는 로컬 HTTP 서버."""

    def __init__(self, image_bytes: bytes, max_gets: int = TUNNEL_MAX_GETS, on_exhausted=None) -> None:
        self.image_bytes = image_bytes
        self.token = secrets.token_urlsafe(24)
        self.expected_path = f"/{self.token}.jpg"
        self.max_gets = max(1, int(max_gets))
        self.get_count = 0
        self._lock = threading.Lock()
        self._on_exhausted = on_exhausted
        self._closed = False

        outer = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                return

            def do_HEAD(self) -> None:
                path = urlparse(self.path).path
                if path != outer.expected_path:
                    log.info("Canva 터널 HEAD 404 (경로 불일치)")
                    self.send_response(404)
                    self.end_headers()
                    return
                with outer._lock:
                    exhausted = outer.get_count >= outer.max_gets
                if exhausted:
                    log.info("Canva 터널 HEAD 410 (쿼터 소진)")
                    self.send_response(410)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(outer.image_bytes)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()

            def do_GET(self) -> None:
                path = urlparse(self.path).path
                if path != outer.expected_path:
                    log.info("Canva 터널 GET 404 (경로 불일치)")
                    self.send_response(404)
                    self.end_headers()
                    return
                with outer._lock:
                    if outer.get_count >= outer.max_gets:
                        log.info("Canva 터널 GET 410 (쿼터 소진: %d/%d)", outer.get_count, outer.max_gets)
                        self.send_response(410)
                        self.end_headers()
                        return
                    outer.get_count += 1
                    cur_cnt = outer.get_count
                    done_now = cur_cnt >= outer.max_gets
                log.info("Canva 터널 GET 200 (%d/%d, %d bytes)", cur_cnt, outer.max_gets, len(outer.image_bytes))
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(outer.image_bytes)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(outer.image_bytes)
                if done_now and outer._on_exhausted is not None:
                    threading.Timer(1.5, outer._on_exhausted).start()

        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    @property
    def local_url(self) -> str:
        return f"http://127.0.0.1:{self.port}{self.expected_path}"

    def reset_quota(self) -> None:
        with self._lock:
            self.get_count = 0

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._httpd.shutdown()
            self._httpd.server_close()
        except Exception:
            pass


def _wait_cloudflare_doh_ready(host: str, deadline: float) -> bool:
    """로컬 macOS DNS(mDNSResponder)에 NXDOMAIN이 캐시되지 않도록 Cloudflare 1.1.1.1 DoH로 글로벌 A 레코드 전파를 먼저 확인합니다."""
    doh_url = _DOH_URL.format(host=host)
    while time.monotonic() < deadline:
        try:
            req = urllib.request.Request(
                doh_url,
                headers={"Accept": "application/dns-json", "User-Agent": "naver-blog-writer/1.0"},
            )
            with urllib.request.urlopen(req, timeout=4) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            if data.get("Status") == 0 and data.get("Answer"):
                return True
        except Exception:
            pass
        time.sleep(1.0)
    return False


def _probe_tunnel_head(url: str, timeout_sec: float = 5.0) -> tuple[bool, str]:
    """일회용 터널 HTTPS URL에 HEAD 요청을 보내 HTTP 200 도달 여부를 확인합니다(GET 쿼터 비소모)."""
    try:
        req = urllib.request.Request(
            url,
            method="HEAD",
            headers={"User-Agent": "naver-blog-writer/1.0"},
        )
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            if resp.status == 200:
                return True, ""
            return False, f"HTTP {resp.status}"
    except Exception as e:
        return False, str(e)


class OneShotCloudflaredTunnel:
    """로컬 대표사진(또는 확인된 분할 배경) 1장을 120초·최대 5회 GET 한정 HTTPS URL로 열어 주는 일회용 cloudflared 터널."""

    def __init__(
        self,
        image_bytes: bytes,
        cloudflared_bin: str,
        ttl_sec: int = TUNNEL_TTL_SEC,
        max_gets: int = TUNNEL_MAX_GETS,
        start_timeout_sec: float = TUNNEL_START_TIMEOUT_SEC,
        source_key: str = "",
    ) -> None:
        self._closed = False
        self._close_lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self._timer: threading.Timer | None = None
        self.source_key = source_key
        self.server = OneShotImageServer(image_bytes, max_gets=max_gets, on_exhausted=self.close)
        self.public_base_url = ""
        self.ttl_sec = ttl_sec
        try:
            self.public_base_url = self._start_cloudflared(cloudflared_bin, start_timeout_sec)
            self._arm_timer(ttl_sec)
        except Exception:
            self.close()
            raise

    def _arm_timer(self, ttl_sec: int) -> None:
        if self._timer is not None:
            self._timer.cancel()
        self.ttl_sec = ttl_sec
        self._timer = threading.Timer(ttl_sec, self.close)
        self._timer.daemon = True
        self._timer.start()

    def is_alive(self) -> bool:
        return (
            not self._closed
            and not self.server._closed
            and self._proc is not None
            and self._proc.poll() is None
            and bool(self.public_base_url)
        )

    def refresh_ttl(self, ttl_sec: int = TUNNEL_TTL_SEC) -> bool:
        with self._close_lock:
            if not self.is_alive():
                return False
            self.server.reset_quota()
            self._arm_timer(ttl_sec)
            return True

    @property
    def upload_url(self) -> str:
        return f"{self.public_base_url}{self.server.expected_path}"

    def _start_cloudflared(self, cloudflared_bin: str, timeout_sec: float) -> str:
        self._proc = subprocess.Popen(
            [
                cloudflared_bin,
                "tunnel",
                "--url",
                f"http://127.0.0.1:{self.server.port}",
                "--no-autoupdate",
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        found_url: list[str] = []
        url_ev = threading.Event()
        reg_ev = threading.Event()
        tail_lines: list[str] = []

        def _reader(stream) -> None:
            if stream is None:
                return
            for line in stream:
                s = line.strip()
                if s:
                    tail_lines.append(s)
                    if len(tail_lines) > 15:
                        tail_lines.pop(0)
                m = _TRYCLOUDFLARE_RE.search(line)
                if m and not found_url:
                    found_url.append(m.group(0))
                    url_ev.set()
                if "Registered tunnel connection" in line:
                    reg_ev.set()

        t_err = threading.Thread(target=_reader, args=(self._proc.stderr,), daemon=True)
        t_out = threading.Thread(target=_reader, args=(self._proc.stdout,), daemon=True)
        t_err.start()
        t_out.start()

        deadline = time.monotonic() + timeout_sec
        exited_early = False
        while time.monotonic() < deadline:
            if url_ev.is_set() and reg_ev.is_set():
                base_url = found_url[0]
                host = (urlparse(base_url).hostname or "").strip()
                wait_dns = min(TUNNEL_DNS_PROPAGATION_SEC, max(0.0, deadline - time.monotonic()))
                if wait_dns > 0:
                    time.sleep(wait_dns)
                if host:
                    _wait_cloudflare_doh_ready(host, min(deadline, time.monotonic() + 12.0))
                probe_url = f"{base_url}{self.server.expected_path}"
                last_probe_err = ""
                while time.monotonic() < deadline:
                    ok, probe_err = _probe_tunnel_head(probe_url, timeout_sec=6.0)
                    if ok:
                        return base_url
                    last_probe_err = probe_err
                    if self._proc.poll() is not None:
                        exited_early = True
                        break
                    rem = deadline - time.monotonic()
                    if rem <= 0:
                        break
                    time.sleep(min(1.5, rem))
                if exited_early:
                    break
                raise RuntimeError(
                    f"cloudflared 일회용 터널 공인 주소 도달 확인 실패({timeout_sec:.0f}초 초과): "
                    f"{(last_probe_err or 'DNS 미전파 또는 HTTP 200 미응답')[:220]}"
                )
            if self._proc.poll() is not None:
                exited_early = True
                break
            time.sleep(0.15)
        if exited_early:
            t_err.join(timeout=1.5)
            t_out.join(timeout=0.5)
        detail = " | ".join(tail_lines[-3:]) if tail_lines else "URL 출력 없음"
        reason = f"조기 종료(code={self._proc.poll()})" if exited_early else f"{timeout_sec:.0f}초 초과"
        raise RuntimeError(f"cloudflared 일회용 터널 시작 실패({reason}): {detail[:220]}")

    def close(self) -> None:
        with self._close_lock:
            if self._closed:
                return
            self._closed = True
        if self._timer is not None:
            self._timer.cancel()
        self.server.close()
        proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass


_active_tunnel_lock = threading.Lock()
_active_tunnel: OneShotCloudflaredTunnel | None = None


def close_active_tunnel() -> None:
    """열려 있는 일회용 cloudflared 사진 터널이 있으면 즉시 종료합니다."""
    global _active_tunnel
    with _active_tunnel_lock:
        t = _active_tunnel
        _active_tunnel = None
    if t is not None:
        t.close()


atexit.register(close_active_tunnel)


def _tunnel_source_key(source_path: Path, extra_paths: list[Path] | None, layout_mode: str) -> str:
    main_k = _norm_path_key(source_path)
    if layout_mode in MULTI_PHOTO_LAYOUTS and extra_paths:
        extra_keys = "|".join(sorted(_norm_path_key(p) for p in extra_paths))
        return f"{layout_mode}::{main_k}::{extra_keys}"
    return f"single::{main_k}"


def start_oneshot_photo_tunnel_sync(
    source_path: Path,
    ttl_sec: int = TUNNEL_TTL_SEC,
    extra_paths: list[Path] | None = None,
    layout_mode: str = "full",
) -> dict[str, Any]:
    """로컬 대표사진(또는 확인된 분할 배경) 1장용 일회용 cloudflared 터널을 시작합니다(동일 구성 재호출 시 기존 터널 재사용으로 429 차단)."""
    global _active_tunnel
    source_key = _tunnel_source_key(source_path, extra_paths, layout_mode)
    is_split = bool(layout_mode in MULTI_PHOTO_LAYOUTS and extra_paths)
    with _active_tunnel_lock:
        existing = _active_tunnel
    if existing is not None and existing.source_key == source_key and existing.refresh_ttl(ttl_sec):
        ok, probe_err = _probe_tunnel_head(existing.upload_url, timeout_sec=5.0)
        if ok:
            log.info("Canva 업로드용 기존 일회용 cloudflared 터널 재사용 (도달성 확인 완료, TTL=%ds 연장, 429 방지)", ttl_sec)
            return {
                "tunnel_mode": "cloudflared_oneshot",
                "upload_url": existing.upload_url,
                "cloudflared_installed": True,
                "reused": True,
                "composed_split": is_split,
                "ttl_sec": ttl_sec,
                "max_gets": TUNNEL_MAX_GETS,
                "note": (
                    f"이미 열려 있는 대표사진 일회용 HTTPS URL을 재사용합니다({ttl_sec}초 연장). "
                    "Canva MCP의 upload-asset-from-url로 업로드하세요."
                ),
            }
        log.warning("기존 cloudflared 터널 도달성 확인 실패(%s) — 종료 후 새 터널로 재시도", probe_err or "응답 없음")

    close_active_tunnel()
    cf_bin = find_cloudflared()
    if not cf_bin:
        return {
            "tunnel_mode": "manual_drag",
            "upload_url": None,
            "cloudflared_installed": False,
            "composed_split": is_split,
            "note": (
                "cloudflared가 설치되어 있지 않아 자동 업로드를 건너뜁니다. "
                "터미널에서 'brew install cloudflared'를 설치하면 다음부터 완전 자동 업로드가 됩니다. "
                "지금은 Canva MCP로 썸네일 틀을 먼저 만든 뒤 사용자가 Canva 창에서 대표 사진을 드래그해 넣어 주세요."
            ),
        }
    jpg_bytes = prepare_tunnel_jpeg_bytes(source_path, extra_paths=extra_paths, layout_mode=layout_mode)
    last_err: Exception | None = None
    tunnel: OneShotCloudflaredTunnel | None = None
    for attempt in range(2):
        try:
            tunnel = OneShotCloudflaredTunnel(jpg_bytes, cf_bin, ttl_sec=ttl_sec, source_key=source_key)
            break
        except Exception as e:
            last_err = e
            if attempt == 0 and "429" in str(e):
                log.warning("cloudflared 429 속도 제한 감지 — 4초 대기 후 1회 재시도: %s", e)
                time.sleep(4.0)
                continue
            break
    if tunnel is None:
        log.warning("cloudflared 일회용 터널 시작 실패(수동 드래그 폴백): %s", last_err)
        return {
            "tunnel_mode": "manual_drag",
            "upload_url": None,
            "cloudflared_installed": True,
            "composed_split": is_split,
            "note": f"일회용 업로드 터널 시작에 실패했습니다({last_err}). Canva MCP로 썸네일 틀을 만든 뒤 사용자가 대표 사진을 드래그해 넣어 주세요.",
        }
    with _active_tunnel_lock:
        _active_tunnel = tunnel
    log.info("Canva 업로드용 일회용 cloudflared 터널 시작 (TTL=%ds, max_gets=%d, split=%s)", ttl_sec, TUNNEL_MAX_GETS, is_split)
    label = "확인된 분할 합성 배경" if is_split else "대표사진"
    return {
        "tunnel_mode": "cloudflared_oneshot",
        "upload_url": tunnel.upload_url,
        "cloudflared_installed": True,
        "reused": False,
        "composed_split": is_split,
        "ttl_sec": ttl_sec,
        "max_gets": TUNNEL_MAX_GETS,
        "note": (
            f"GPS가 제거된 {label} 일회용 HTTPS URL을 열었습니다({ttl_sec}초 또는 업로드 완료 후 자동 종료). "
            "Canva MCP의 upload-asset-from-url로 즉시 업로드해 asset_id를 받은 뒤 썸네일 디자인에 반영하세요."
        ),
    }


# ---------------------------------------------------------------- Canva 내보내기 안전 다운로드 (화이트리스트 + SSRF 차단)

_NAT64_WELL_KNOWN_PREFIX = ipaddress.IPv6Network("64:ff9b::/96")


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.ipv4_mapped is not None:
            addr = addr.ipv4_mapped
        elif addr in _NAT64_WELL_KNOWN_PREFIX:
            # RFC 6052 Well-Known Prefix(64:ff9b::/96)는 Python ipaddress에서 is_reserved=True로 분류되므로 하위 32비트 IPv4로 재판정
            addr = ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF)
    return bool(
        not addr.is_global
        or addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    )


def _resolve_host_ips(host: str, port: int) -> list[str]:
    try:
        ipaddress.ip_address(host.strip("[]"))
        return [host.strip("[]")]
    except ValueError:
        pass
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(info[4][0] for info in infos if info[4]))


def _is_allowed_canva_host(host: str) -> bool:
    norm = (host or "").strip().lower().rstrip(".")
    if not norm:
        return False
    return any(norm == d or norm.endswith("." + d) for d in ALLOWED_CANVA_BASE_DOMAINS)


def validate_canva_export_url_sync(url: str) -> str:
    """Canva 공식 내보내기 HTTPS URL만 허용하고 타 도메인·사설·루프백·메타데이터 IP를 차단합니다."""
    raw = (url or "").strip()
    if not raw or any(ch in raw for ch in ("\r", "\n", "\x00")):
        raise ValueError("올바른 Canva 내보내기 주소가 아닙니다.")
    parsed = urlparse(raw)
    if parsed.scheme.lower() != "https":
        raise ValueError(f"Canva 내보내기 주소는 https만 허용합니다(입력 스킴: {parsed.scheme or '없음'}).")
    if parsed.username or parsed.password:
        raise ValueError("인증 정보가 포함된 URL은 허용하지 않습니다.")
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise ValueError("URL에 호스트 이름이 없습니다.")
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError(f"로컬/내부 호스트는 접근할 수 없습니다: {host}")
    if not _is_allowed_canva_host(host):
        raise ValueError(
            f"Canva 공식 도메인(*.canva.com, *.canva-static.com, *.canva.cn)이 아닌 주소는 내려받을 수 없습니다: {host}"
        )
    port = parsed.port or 443
    try:
        ips = _resolve_host_ips(host, port)
    except OSError as e:
        raise ValueError(f"호스트 주소를 확인할 수 없습니다({host}): {e}") from None
    if not ips:
        raise ValueError(f"호스트의 IP 주소를 확인할 수 없습니다: {host}")
    for ip in ips:
        if _is_forbidden_ip(ip):
            log.warning("Canva SSRF 차단: host=%s, ip=%s", host, ip)
            raise ValueError(f"보안상 사설·로컬·메타데이터 주소에는 접근할 수 없습니다: {host}")
    return raw


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _atomic_write_bytes(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(dest.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp_name, dest)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def thumbnail_cache_dir() -> Path:
    d = config.CACHE_DIR / "thumbnails"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _read_bounded(resp, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = resp.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise ValueError(f"썸네일 이미지 크기가 {max_bytes // (1024 * 1024)}MiB를 초과합니다.")
        chunks.append(chunk)
    return b"".join(chunks)


def _fetch_validated_bytes(export_url: str, timeout_sec: float = 20.0) -> bytes:
    """수동 리다이렉트(최대 3회)마다 Canva 도메인 + SSRF IP를 재검증하며 이미지를 내려받습니다."""
    cur_url = validate_canva_export_url_sync(export_url)
    opener = urllib.request.build_opener(_NoRedirectHandler())
    for hop in range(MAX_REDIRECTS + 1):
        req = urllib.request.Request(cur_url, headers={"User-Agent": "naver-blog-writer/1.0"})
        try:
            with opener.open(req, timeout=timeout_sec) as resp:
                clen = resp.headers.get("Content-Length")
                if clen and clen.strip().isdigit() and int(clen.strip()) > MAX_THUMBNAIL_BYTES:
                    raise ValueError(f"썸네일 이미지 크기가 {MAX_THUMBNAIL_BYTES // (1024 * 1024)}MiB를 초과합니다.")
                return _read_bounded(resp, MAX_THUMBNAIL_BYTES)
        except urllib.error.HTTPError as e:
            if 300 <= e.code < 400:
                loc = e.headers.get("Location") or e.headers.get("location")
                if not loc or hop >= MAX_REDIRECTS:
                    raise ValueError(f"Canva 내보내기 리다이렉트가 허용 한도({MAX_REDIRECTS}회)를 초과했거나 대상이 없습니다.") from None
                cur_url = validate_canva_export_url_sync(urljoin(cur_url, loc.strip()))
                continue
            raise ValueError(f"Canva 썸네일 다운로드 실패(HTTP {e.code}).") from None
        except urllib.error.URLError as e:
            raise ValueError(f"Canva 썸네일 다운로드 연결 실패: {e.reason}") from None
    raise ValueError("Canva 썸네일 리다이렉트 처리에 실패했습니다.")


def download_canva_thumbnail_sync(export_url: str, save_to_folder: str | None = None) -> dict[str, Any]:
    """Canva export-design URL을 검증·다운로드해 GPS를 제거한 JPEG로 CACHE_DIR/thumbnails/에 원자 저장합니다."""
    close_active_tunnel()
    raw = _fetch_validated_bytes(export_url)
    if not raw:
        raise ValueError("Canva 썸네일 응답이 비어 있습니다.")
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im.verify()
        with Image.open(io.BytesIO(raw)) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            width, height = im.size
            out_buf = io.BytesIO()
            im.save(out_buf, format="JPEG", quality=93)  # exif 미전달로 GPS/메타데이터 완전 제거
            clean_jpg = out_buf.getvalue()
            prev_im = im.copy()
            prev_im.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            prev_buf = io.BytesIO()
            prev_im.save(prev_buf, format="JPEG", quality=85)
            preview_jpg = prev_buf.getvalue()
    except Exception as e:
        raise ValueError(f"유효한 썸네일 이미지 파일이 아닙니다: {e}") from None

    digest = hashlib.sha256(clean_jpg).hexdigest()[:16]
    dest = thumbnail_cache_dir() / f"canva_{digest}.jpg"
    _atomic_write_bytes(dest, clean_jpg)

    saved_copy: str | None = None
    target_folder: Path | None = None
    if save_to_folder and save_to_folder.strip():
        folder = media.check_allowed(save_to_folder)
        if not folder.is_dir():
            raise ValueError(f"save_to_folder는 허용된 폴더 경로여야 합니다: {folder}")
        target_folder = folder
    else:
        planned = load_last_plan_folder_sync()
        if planned is not None:
            try:
                checked_planned = media.check_allowed(planned)
                if checked_planned.is_dir():
                    target_folder = checked_planned
            except Exception as e:
                log.warning("직전 plan_thumbnail 글 폴더(%s) 접근 불가 — 캐시만 저장: %s", planned, e)

    if target_folder is not None:
        if unicodedata.normalize("NFC", target_folder.name) == THUMBNAIL_SUBFOLDER_NAME:
            thumb_dir = target_folder
        else:
            thumb_dir = target_folder / THUMBNAIL_SUBFOLDER_NAME
            thumb_dir.mkdir(parents=True, exist_ok=True)
        copy_dest = thumb_dir / f"canva_thumbnail_{digest[:8]}.jpg"
        _atomic_write_bytes(copy_dest, clean_jpg)
        saved_copy = str(copy_dest)

    log.info("Canva 썸네일 저장 완료: cache=%s, drive_copy=%s (%dx%d)", dest, saved_copy, width, height)
    return {
        "thumbnail_path": str(dest),
        "saved_copy_path": saved_copy,
        "width": width,
        "height": height,
        "size_kb": round(len(clean_jpg) / 1024),
        "preview_jpeg": preview_jpg,
    }
