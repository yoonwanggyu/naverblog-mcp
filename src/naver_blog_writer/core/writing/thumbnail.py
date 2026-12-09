"""블로그 대표 썸네일 기획·Canva MCP 연동 브리프·일회용 cloudflared 업로드 터널·Canva 내보내기 안전 수령.

- 54장(사용자 예시 4장 + 네이버 인기 예시 50장) 분석 기반 주제별 7종 썸네일 디자인 프리셋을 제공합니다.
- 로컬 대표사진은 원격 Canva MCP(`mcp.canva.com`)가 직접 읽을 수 없으므로, `cloudflared` 일회용 터널(32바이트 비밀 토큰·
  최대 5회 GET·120초 자동 종료·동일 사진 재사용·GPS 제거 JPEG 메모리 서빙)로 안전하게 Canva `upload-asset-from-url`에 전달합니다.
- `cloudflared` 미설치/실패 시에도 에러로 중단하지 않고 수동 1-드래그 폴백 안내를 반환합니다.
- Canva MCP `export-design` 결과 URL은 Canva 공식 HTTPS 도메인 화이트리스트 + SSRF 차단(리다이렉트 매 홉 재검증) +
  Pillow 이미지 검증 + GPS 제거 후 `CACHE_DIR/thumbnails/`에 원자적으로 저장합니다.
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

TUNNEL_TTL_SEC = 120
TUNNEL_MAX_GETS = 5
TUNNEL_START_TIMEOUT_SEC = 35.0
TUNNEL_DNS_PROPAGATION_SEC = 3.0
_TRYCLOUDFLARE_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.I)
_DOH_URL = "https://cloudflare-dns.com/dns-query?name={host}&type=A"

# Canva 공식 내보내기 호스트 화이트리스트 (HTTPS 전용)
ALLOWED_CANVA_BASE_DOMAINS = frozenset({"canva.com", "canva-static.com", "canva.cn"})

THUMBNAIL_SUBFOLDER_NAME = "썸네일"
_MACOS_KR_FONT = Path("/System/Library/Fonts/AppleSDGothicNeo.ttc")
_FALLBACK_KR_FONTS = (
    Path("/Library/Fonts/Arial Unicode.ttf"),
    Path("/System/Library/Fonts/Supplemental/AppleGothic.ttf"),
)

# ---------------------------------------------------------------- 주제별 7종 썸네일 스타일 프리셋


@dataclass(frozen=True)
class ThumbnailStyle:
    style_id: str
    name: str
    recommended_topics: tuple[str, ...]
    summary: str
    canva_layout_guide: str


THUMBNAIL_STYLES: tuple[ThumbnailStyle, ...] = (
    ThumbnailStyle(
        style_id="food_label_tape",
        name="화이트 라벨 테이프",
        recommended_topics=("맛집", "음식", "식당", "후기"),
        summary="선명한 음식 사진 위 좌측 정렬 2줄 화이트 박스 라벨 + 굵은 블랙 폰트, 하단 깔끔한 흰색 서브카피와 얇은 가로 포인트선",
        canva_layout_guide=(
            "1080x1080 정방형 풀블리드 배경 사진(색감 선명, 과도한 어둡기 금지). "
            "좌측 중단~하단에 줄마다 흰색 직사각 라벨 배경을 깐 굵은 검은색 둥근 고딕 2줄 메인 타이틀. "
            "그 바로 아래 깔끔한 흰색 산세리프 서브 문구와 하단 얇은 흰색 수평선 1줄."
        ),
    ),
    ThumbnailStyle(
        style_id="food_bold_typo",
        name="풀블리드 굵은 타이포",
        recommended_topics=("술집", "이자카야", "클로즈업", "디저트"),
        summary="음식 클로즈업 하단에 은은한 다크 그라데이션만 깔고 좌측 하단에 굵고 선명한 화이트 2줄 타이포 배치",
        canva_layout_guide=(
            "1080x1080 정방형 풀블리드 음식 클로즈업. 음식 주인공을 가리지 않도록 하단 35%만 은은한 블랙 그라데이션 스크림 처리. "
            "좌측 하단에 두껍고 가독성 높은 순백색 한글 2줄 타이틀(필요 시 상단 작은 컬러 포인트 뱃지)."
        ),
    ),
    ThumbnailStyle(
        style_id="travel_editorial",
        name="트래블 에디토리얼",
        recommended_topics=("여행", "국내여행", "해외여행", "숙소"),
        summary="풍경·숙소 사진 + 하단 딥 그라데이션 + 좌측 컬러 지역 태그 뱃지 + 화이트/포인트 투톤 2줄 + 수평선·서브 문구",
        canva_layout_guide=(
            "1080x1080 정방형 감성 여행/숙소 사진. 하단 40% 부드러운 다크 그라데이션. "
            "좌측 하단 위에 선명한 컬러 사각/라운드 지역 태그 뱃지(예: FUKUOKA, 강릉), "
            "바로 아래 화이트 + 소프트 옐로우/포인트 투톤 산세리프 2줄 타이틀, 얇은 수평 구분선과 작은 서브 문구."
        ),
    ),
    ThumbnailStyle(
        style_id="cafe_minimal_frame",
        name="카페 폴라로이드 · 미니멀 프레임",
        recommended_topics=("카페", "베이커리", "브런치", "핫플"),
        summary="깨끗한 크림/화이트 캔버스 + 상단 둥근 프레임 또는 우드 감성 사진 + 컬러 카테고리 태그와 미니멀 캡션",
        canva_layout_guide=(
            "1080x1080 정방형 깨끗한 웜화이트/크림 배경에 여백을 둔 상단 라운드(또는 폴라로이드형) 사진 프레임. "
            "좌상단 작은 컬러 카테고리 뱃지(예: CAFE)와 하단 화이트 바 영역에 깔끔한 산세리프/감성 캡션."
        ),
    ),
    ThumbnailStyle(
        style_id="wedding_soft_veil",
        name="소프트 베일 프레임",
        recommended_topics=("결혼준비", "취업준비", "일상", "에세이", "정보"),
        summary="사진 위 은은한 크림 반투명 베일 + 얇은 테라코타/베이지 라운드 테두리 + 중앙 굵은 명조/고딕 타이틀 + 화이트 알약 서브",
        canva_layout_guide=(
            "1080x1080 정방형 배경 사진 위에 65% 불투명도의 부드러운 웜화이트/크림 베일 레이어. "
            "사방 여백 40px 안쪽에 얇은 테라코타 또는 샴페인 베이지 둥근 직사각 선 테두리. "
            "정중앙에 굵고 또렷한 다크 브라운/블랙 2줄 타이틀, 그 아래 흰색 둥근 알약(Pill) 박스 안 서브 문구."
        ),
    ),
    ThumbnailStyle(
        style_id="date_collage_grid",
        name="데이트 코스 · 그리드 카드",
        recommended_topics=("데이트", "코스", "모음집"),
        summary="감성 풍경·야경 사진 또는 2~4분할 구도 + 하단 해시태그 알약 또는 중앙 깔끔한 배지 타이틀",
        canva_layout_guide=(
            "1080x1080 정방형 데이트 코스/모음집용 레이아웃. 메인 감성 사진(또는 2~4분할 균형 그리드) 위에 "
            "중앙 반투명 다크/화이트 타이틀 배지 또는 하단 화이트 바 + 해시태그 2~3개 알약 포인트."
        ),
    ),
    ThumbnailStyle(
        style_id="magazine_poster",
        name="매거진 포스터 · 컬러 띠",
        recommended_topics=("쇼핑", "리뷰", "제품", "인테리어", "특집"),
        summary="좌측 세로 영문 포인트 컬러 띠(예: SHOP.zip) + 상단 에디토리얼 라벨 + 하단 다크 바 투톤 타이틀",
        canva_layout_guide=(
            "1080x1080 정방형 잡지 표지(Editorial Poster) 스타일. 좌측 끝에 세로 방향 영문 포인트 컬러 띠(예: SHOP.zip / FOOD.zip), "
            "상단 미니 영문 헤더, 하단 깔끔한 다크/컬러 바 위에 화이트+포인트 컬러 2줄 타이틀."
        ),
    ),
)

STYLE_BY_ID: dict[str, ThumbnailStyle] = {s.style_id: s for s in THUMBNAIL_STYLES}

_TOPIC_DEFAULT_STYLE: dict[str, str] = {
    "맛집": "food_label_tape",
    "음식": "food_label_tape",
    "카페": "cafe_minimal_frame",
    "여행": "travel_editorial",
    "국내여행": "travel_editorial",
    "해외여행": "travel_editorial",
    "데이트": "date_collage_grid",
    "쇼핑": "magazine_poster",
    "결혼준비": "wedding_soft_veil",
    "취업준비": "wedding_soft_veil",
    "일상": "wedding_soft_veil",
}


def list_styles() -> list[dict[str, Any]]:
    return [
        {
            "style_id": s.style_id,
            "name": s.name,
            "recommended_topics": list(s.recommended_topics),
            "summary": s.summary,
        }
        for s in THUMBNAIL_STYLES
    ]


def recommend_style(topic: str, is_collection: bool = False) -> ThumbnailStyle:
    """블로그 주제와 모음집 여부로 기본 추천 썸네일 스타일을 고릅니다."""
    if is_collection:
        return STYLE_BY_ID["date_collage_grid"]
    norm = (topic or "").strip()
    if norm in _TOPIC_DEFAULT_STYLE:
        return STYLE_BY_ID[_TOPIC_DEFAULT_STYLE[norm]]
    for kw, sid in _TOPIC_DEFAULT_STYLE.items():
        if kw in norm:
            return STYLE_BY_ID[sid]
    return STYLE_BY_ID["food_label_tape"]


def resolve_style(topic: str, style_id: str | None = None, is_collection: bool = False) -> ThumbnailStyle:
    if style_id and style_id.strip():
        sid = style_id.strip()
        if sid not in STYLE_BY_ID:
            valid = ", ".join(STYLE_BY_ID)
            raise ValueError(f"알 수 없는 썸네일 스타일({sid})입니다. 사용 가능한 스타일: {valid}")
        return STYLE_BY_ID[sid]
    return recommend_style(topic, is_collection=is_collection)


def validate_thumbnail_inputs(
    source_path: str,
    title_lines: list[str],
    subtitle: str = "",
    badge_text: str = "",
) -> tuple[Path, list[str], str, str]:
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
    return checked, clean_lines, clean_sub, clean_badge


_TOPIC_STYLE_TRIO: dict[str, tuple[str, str, str]] = {
    "맛집": ("food_label_tape", "food_bold_typo", "magazine_poster"),
    "음식": ("food_label_tape", "food_bold_typo", "magazine_poster"),
    "카페": ("cafe_minimal_frame", "wedding_soft_veil", "food_label_tape"),
    "여행": ("travel_editorial", "food_bold_typo", "cafe_minimal_frame"),
    "국내여행": ("travel_editorial", "food_bold_typo", "cafe_minimal_frame"),
    "해외여행": ("travel_editorial", "food_bold_typo", "cafe_minimal_frame"),
    "데이트": ("date_collage_grid", "travel_editorial", "cafe_minimal_frame"),
    "쇼핑": ("magazine_poster", "food_label_tape", "cafe_minimal_frame"),
    "결혼준비": ("wedding_soft_veil", "cafe_minimal_frame", "magazine_poster"),
    "취업준비": ("wedding_soft_veil", "cafe_minimal_frame", "magazine_poster"),
    "일상": ("wedding_soft_veil", "cafe_minimal_frame", "magazine_poster"),
}


def recommend_style_candidates(
    topic: str,
    style_id: str | None = None,
    is_collection: bool = False,
    show_all: bool = False,
) -> list[ThumbnailStyle]:
    """주제에 맞는 추천 스타일 3종(또는 전체 7종)을 1순위 추천부터 순서대로 반환합니다."""
    primary = resolve_style(topic, style_id=style_id, is_collection=is_collection)
    if show_all:
        return [primary, *[s for s in THUMBNAIL_STYLES if s.style_id != primary.style_id]]
    trio_ids: tuple[str, str, str] = ("food_label_tape", "food_bold_typo", "magazine_poster")
    if is_collection:
        trio_ids = ("date_collage_grid", "travel_editorial", "magazine_poster")
    else:
        norm = (topic or "").strip()
        if norm in _TOPIC_STYLE_TRIO:
            trio_ids = _TOPIC_STYLE_TRIO[norm]
        else:
            for kw, ids in _TOPIC_STYLE_TRIO.items():
                if kw in norm:
                    trio_ids = ids
                    break
    picked: list[ThumbnailStyle] = [primary]
    for sid in trio_ids:
        st = STYLE_BY_ID[sid]
        if st.style_id != primary.style_id and len(picked) < 3:
            picked.append(st)
    for st in THUMBNAIL_STYLES:
        if len(picked) >= 3:
            break
        if all(x.style_id != st.style_id for x in picked):
            picked.append(st)
    return picked


def _load_korean_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """macOS 기본 한글 고딕 폰트를 우선 로드하고, 비-macOS 환경에서는 기본 폰트로 안전 폴백합니다."""
    if _MACOS_KR_FONT.is_file():
        indices = (6, 5, 4, 0) if bold else (0, 1, 2)
        for idx in indices:
            try:
                return ImageFont.truetype(str(_MACOS_KR_FONT), size=size, index=idx)
            except Exception:
                continue
    for fp in _FALLBACK_KR_FONTS:
        if fp.is_file():
            try:
                return ImageFont.truetype(str(fp), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _square_crop(im: Image.Image, size: int) -> Image.Image:
    im = ImageOps.exif_transpose(im)
    if im.mode != "RGB":
        im = im.convert("RGB")
    w, h = im.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    return im.crop((left, top, left + side, top + side)).resize((size, size), Image.Resampling.LANCZOS)


def _apply_bottom_scrim(im: Image.Image, start_ratio: float = 0.52, max_alpha: int = 185) -> Image.Image:
    w, h = im.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    y0 = int(h * start_ratio)
    span = max(1, h - y0)
    for y in range(y0, h):
        alpha = int(max_alpha * ((y - y0) / span) ** 1.15)
        od.line([(0, y), (w, y)], fill=(15, 15, 18, alpha))
    return Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")


def _render_style_tile(
    base_sq: Image.Image,
    style: ThumbnailStyle,
    title_lines: list[str],
    subtitle: str,
    badge_text: str,
) -> Image.Image:
    """실제 대표사진 정방형 타일(520x520) 위에 스타일별 시각 목업을 렌더링합니다."""
    size = base_sq.size[0]
    f_title = _load_korean_font(34, bold=True)
    f_title_sm = _load_korean_font(30, bold=True)
    f_sub = _load_korean_font(19, bold=False)
    f_badge = _load_korean_font(17, bold=True)
    sid = style.style_id
    lines = title_lines[:2] or ["블로그 썸네일"]
    sub = subtitle or "직접 다녀온 솔직 후기"
    badge = badge_text or (style.recommended_topics[0].upper() if style.recommended_topics else "REVIEW")

    if sid == "food_label_tape":
        tile = _apply_bottom_scrim(base_sq.copy(), start_ratio=0.62, max_alpha=120)
        d = ImageDraw.Draw(tile)
        y = size - 195
        for ln in lines:
            bbox = d.textbbox((0, 0), ln, font=f_title)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            d.rounded_rectangle([26, y, min(size - 26, 26 + tw + 26), y + th + 18], radius=6, fill=(255, 255, 255))
            d.text((39, y + 7), ln, fill=(24, 24, 28), font=f_title)
            y += th + 26
        d.text((30, min(size - 56, y + 6)), sub, fill=(255, 255, 255), font=f_sub)
        d.line([(30, size - 22), (size - 30, size - 22)], fill=(255, 255, 255), width=2)
        return tile

    if sid == "food_bold_typo":
        tile = _apply_bottom_scrim(base_sq.copy(), start_ratio=0.48, max_alpha=205)
        d = ImageDraw.Draw(tile)
        y = size - 180
        if badge:
            bb = d.textbbox((0, 0), badge, font=f_badge)
            bw, bh = bb[2] - bb[0], bb[3] - bb[1]
            d.rounded_rectangle([30, y - bh - 22, 30 + bw + 22, y - 8], radius=12, fill=(235, 95, 55))
            d.text((41, y - bh - 16), badge, fill=(255, 255, 255), font=f_badge)
        for ln in lines:
            d.text((32, y + 2), ln, fill=(0, 0, 0), font=f_title)
            d.text((30, y), ln, fill=(255, 255, 255), font=f_title)
            y += 46
        d.text((30, min(size - 38, y + 6)), sub, fill=(230, 230, 235), font=f_sub)
        return tile

    if sid == "travel_editorial":
        tile = _apply_bottom_scrim(base_sq.copy(), start_ratio=0.45, max_alpha=215)
        d = ImageDraw.Draw(tile)
        bb = d.textbbox((0, 0), badge, font=f_badge)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        d.rounded_rectangle([30, size - 222, 30 + bw + 24, size - 222 + bh + 14], radius=6, fill=(28, 138, 148))
        d.text((42, size - 216), badge, fill=(255, 255, 255), font=f_badge)
        y = size - 172
        for idx, ln in enumerate(lines):
            color = (255, 255, 255) if idx == 0 else (255, 226, 132)
            d.text((30, y), ln, fill=color, font=f_title)
            y += 45
        d.line([(30, size - 62), (size - 30, size - 62)], fill=(220, 225, 230), width=1)
        d.text((30, size - 48), sub, fill=(235, 240, 245), font=f_sub)
        return tile

    if sid == "cafe_minimal_frame":
        tile = Image.new("RGB", (size, size), (247, 243, 236))
        inner = base_sq.resize((size - 56, int(size * 0.60)), Image.Resampling.LANCZOS)
        tile.paste(inner, (28, 28))
        d = ImageDraw.Draw(tile)
        bb = d.textbbox((0, 0), badge, font=f_badge)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        d.rounded_rectangle([42, 42, 42 + bw + 22, 42 + bh + 12], radius=12, fill=(116, 86, 62))
        d.text((53, 47), badge, fill=(255, 255, 255), font=f_badge)
        y = int(size * 0.60) + 46
        for ln in lines:
            d.text((32, y), ln, fill=(42, 36, 32), font=f_title_sm)
            y += 40
        d.text((32, min(size - 34, y + 6)), sub, fill=(120, 108, 96), font=f_sub)
        return tile

    if sid == "wedding_soft_veil":
        veil = Image.new("RGBA", (size, size), (250, 245, 238, 160))
        tile = Image.alpha_composite(base_sq.convert("RGBA"), veil).convert("RGB")
        d = ImageDraw.Draw(tile)
        d.rounded_rectangle([26, 26, size - 26, size - 26], radius=18, outline=(186, 134, 112), width=3)
        y = size // 2 - 58
        for ln in lines:
            bb = d.textbbox((0, 0), ln, font=f_title)
            tw = bb[2] - bb[0]
            d.text(((size - tw) // 2, y), ln, fill=(52, 38, 32), font=f_title)
            y += 46
        sb = d.textbbox((0, 0), sub, font=f_sub)
        sw, sh = sb[2] - sb[0], sb[3] - sb[1]
        px0 = max(40, (size - sw) // 2 - 18)
        px1 = min(size - 40, (size + sw) // 2 + 18)
        d.rounded_rectangle([px0, y + 12, px1, y + 12 + sh + 16], radius=16, fill=(255, 255, 255), outline=(210, 178, 160), width=1)
        d.text(((size - sw) // 2, y + 19), sub, fill=(92, 68, 56), font=f_sub)
        return tile

    if sid == "date_collage_grid":
        tile = base_sq.copy().convert("RGBA")
        box = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        bd = ImageDraw.Draw(box)
        bd.rounded_rectangle([38, size // 2 - 74, size - 38, size // 2 + 64], radius=16, fill=(255, 255, 255, 215))
        bd.rectangle([0, size - 62, size, size], fill=(255, 255, 255, 235))
        tile = Image.alpha_composite(tile, box).convert("RGB")
        d = ImageDraw.Draw(tile)
        y = size // 2 - 54
        for ln in lines:
            bb = d.textbbox((0, 0), ln, font=f_title_sm)
            tw = bb[2] - bb[0]
            d.text(((size - tw) // 2, y), ln, fill=(32, 32, 38), font=f_title_sm)
            y += 42
        pills = [f"#{badge}", f"#{sub[:10]}"] if sub else [f"#{badge}"]
        px = 28
        for pill in pills:
            pb = d.textbbox((0, 0), pill, font=f_badge)
            pw, ph = pb[2] - pb[0], pb[3] - pb[1]
            d.rounded_rectangle([px, size - 46, min(size - 20, px + pw + 22), size - 46 + ph + 12], radius=14, fill=(242, 234, 248))
            d.text((px + 11, size - 41), pill, fill=(94, 58, 128), font=f_badge)
            px += pw + 32
        return tile

    # magazine_poster
    tile = base_sq.copy()
    d = ImageDraw.Draw(tile)
    d.rectangle([0, 0, 44, size], fill=(122, 30, 58))
    d.rectangle([44, size - 156, size, size], fill=(24, 24, 30))
    d.text((58, 22), badge, fill=(255, 255, 255), font=f_badge)
    y = size - 140
    for idx, ln in enumerate(lines):
        color = (255, 255, 255) if idx == 0 else (245, 206, 122)
        d.text((62, y), ln, fill=color, font=f_title_sm)
        y += 42
    d.text((62, size - 42), sub, fill=(208, 208, 216), font=f_sub)
    return tile


def render_style_preview_sheet_sync(
    source_path: Path,
    styles: list[ThumbnailStyle],
    title_lines: list[str],
    subtitle: str = "",
    badge_text: str = "",
) -> Path:
    """사용자의 실제 대표사진에 후보 스타일(3종 또는 7종)을 입힌 비교 시트 JPEG를 원자적으로 생성합니다."""
    tile_size = 520
    pad = 26
    card_top = 48
    header_h = 84
    cols = 3 if len(styles) <= 3 else 4
    rows = (len(styles) + cols - 1) // cols

    sheet_w = pad + cols * (tile_size + pad)
    sheet_h = header_h + rows * (tile_size + card_top + pad) + pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (246, 247, 250))
    draw = ImageDraw.Draw(sheet)

    f_hdr = _load_korean_font(26, bold=True)
    f_hdr_sub = _load_korean_font(16, bold=False)
    f_card = _load_korean_font(21, bold=True)

    draw.text((pad, 16), "썸네일 스타일 예시 비교 (내 대표사진 기준 · 번호로 골라 주세요)", fill=(24, 26, 32), font=f_hdr)
    draw.text(
        (pad, 52),
        "배치·분위기를 고르는 미리보기입니다. 선택하시면 Canva에서 실제 고화질로 제작하고 최종 검토를 요청드립니다.",
        fill=(96, 102, 114),
        font=f_hdr_sub,
    )

    with Image.open(source_path) as raw_im:
        base_sq = _square_crop(raw_im, tile_size)

    for idx, st in enumerate(styles):
        r, c = divmod(idx, cols)
        x = pad + c * (tile_size + pad)
        y = header_h + r * (tile_size + card_top + pad)
        label = f"{idx + 1}안 (추천) · {st.name}" if idx == 0 else f"{idx + 1}안 · {st.name}"
        pill_fill = (35, 96, 210) if idx == 0 else (64, 70, 82)
        draw.rounded_rectangle([x, y, x + tile_size, y + card_top - 8], radius=10, fill=pill_fill)
        draw.text((x + 16, y + 9), label, fill=(255, 255, 255), font=f_card)
        tile = _render_style_tile(base_sq, st, title_lines, subtitle, badge_text)
        sheet.paste(tile, (x, y + card_top))
        draw.rectangle([x, y + card_top, x + tile_size - 1, y + card_top + tile_size - 1], outline=(210, 214, 222), width=2)

    buf = io.BytesIO()
    sheet.save(buf, format="JPEG", quality=88)  # EXIF 미전달로 GPS 완전 제거
    jpg_bytes = buf.getvalue()

    stat = source_path.stat()
    key_payload = json.dumps(
        {
            "src": str(source_path.resolve()),
            "mtime": stat.st_mtime_ns,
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
    preview_sheet_path: Path | None = None,
    preview_opened: bool = False,
) -> dict[str, Any]:
    """user_confirmed=False일 때 사용자에게 시각 예시 시트와 함께 되묻기용 썸네일 시안 제안서를 구성합니다."""
    shown = candidate_styles or [style]
    numbered_candidates = [
        {
            "option_no": idx + 1,
            "is_recommended": idx == 0,
            "style_id": s.style_id,
            "name": s.name,
            "summary": s.summary,
        }
        for idx, s in enumerate(shown)
    ]
    alternatives = [
        {"style_id": s.style_id, "name": s.name, "summary": s.summary}
        for s in THUMBNAIL_STYLES
        if s.style_id != style.style_id
    ]
    title_preview = " / ".join(title_lines)
    badge_part = f" · 뱃지 '{badge_text}'" if badge_text else ""
    sub_part = f" · 서브 '{subtitle}'" if subtitle else ""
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
    return {
        "status": "needs_confirmation",
        "action_required": "STOP_AND_ASK_USER_CONFIRMATION",
        "source_path": str(source_path),
        "topic": topic,
        "recommended_style": {
            "style_id": style.style_id,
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
        },
        "alternative_styles": alternatives,
        "message": (
            f"대표 이미지({source_path.name})로 썸네일을 만들기 전 사용자 확인이 필요합니다. "
            + preview_note
            + f"임의로 제작하지 말고 아래 제안안과 번호별 예시({option_summary})를 보여 준 뒤 문구와 몇 번 스타일로 진행할지 되물으세요: "
            + f"1안 추천 [{style.name}({style.style_id})], 메인 '{title_preview}'{sub_part}{badge_part}. "
            + "(다른 스타일도 보고 싶다면 show_all_styles=True로 7종 전체 비교 시트를 열 수 있습니다.) "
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
) -> str:
    """Canva MCP `generate-design` / 편집 도구에 전달할 1080×1080 한글 디자인 브리프를 생성합니다."""
    lines = [
        f"네이버 블로그 대표 썸네일 (1080x1080 정방형, 주제: {topic})",
        f"- 스타일: {style.name} ({style.style_id})",
        f"- 레이아웃 지침: {style.canva_layout_guide}",
        f"- 메인 타이틀 ({len(title_lines)}줄): " + " / ".join(f'"{t}"' for t in title_lines),
    ]
    if subtitle:
        lines.append(f'- 보조 문구: "{subtitle}"')
    if badge_text:
        lines.append(f'- 포인트 뱃지: "{badge_text}"')
    lines.append("- 주의: 텍스트가 1:1 정방형 중앙·안전 여백(사방 60px) 밖으로 잘리지 않게 배치하고, 과도한 클릭베이트 원색·복잡한 스티커는 피하며 깔끔하고 세련되게 구성.")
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


def prepare_tunnel_jpeg_bytes(source_path: Path, max_side: int = 2000, quality: int = 92) -> bytes:
    """원본 사진에서 GPS/EXIF를 제거하고 방향을 보정한 깨끗한 JPEG 바이트를 메모리에 준비합니다."""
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


class OneShotCloudflaredTunnel:
    """로컬 대표사진 1장을 120초·최대 5회 GET 한정 HTTPS URL로 열어 주는 일회용 cloudflared 터널."""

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
                # 1) Cloudflare 1.1.1.1 DoH로 글로벌 DNS A 레코드 전파를 먼저 확인(로컬 mDNSResponder NXDOMAIN 캐시 방지)
                if host:
                    _wait_cloudflare_doh_ready(host, min(deadline, time.monotonic() + 12.0))
                time.sleep(TUNNEL_DNS_PROPAGATION_SEC)
                # 2) 쿼터를 소모하지 않는 HEAD 200 자가 확인
                probe_url = f"{base_url}{self.server.expected_path}"
                while time.monotonic() < deadline:
                    try:
                        req = urllib.request.Request(
                            probe_url,
                            method="HEAD",
                            headers={"User-Agent": "naver-blog-writer/1.0"},
                        )
                        with urllib.request.urlopen(req, timeout=6) as resp:
                            if resp.status == 200:
                                return base_url
                    except Exception:
                        time.sleep(1.5)
                return base_url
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


def start_oneshot_photo_tunnel_sync(source_path: Path, ttl_sec: int = TUNNEL_TTL_SEC) -> dict[str, Any]:
    """로컬 대표사진 1장용 일회용 cloudflared 터널을 시작합니다(동일 사진 재호출 시 기존 터널 재사용으로 429 차단)."""
    global _active_tunnel
    source_key = str(source_path.resolve())
    with _active_tunnel_lock:
        existing = _active_tunnel
    if existing is not None and existing.source_key == source_key and existing.refresh_ttl(ttl_sec):
        log.info("Canva 업로드용 기존 일회용 cloudflared 터널 재사용 (TTL=%ds 연장, 429 방지)", ttl_sec)
        return {
            "tunnel_mode": "cloudflared_oneshot",
            "upload_url": existing.upload_url,
            "cloudflared_installed": True,
            "reused": True,
            "ttl_sec": ttl_sec,
            "max_gets": TUNNEL_MAX_GETS,
            "note": (
                f"이미 열려 있는 대표사진 일회용 HTTPS URL을 재사용합니다({ttl_sec}초 연장). "
                "Canva MCP의 upload-asset-from-url로 업로드하세요."
            ),
        }

    close_active_tunnel()
    cf_bin = find_cloudflared()
    if not cf_bin:
        return {
            "tunnel_mode": "manual_drag",
            "upload_url": None,
            "cloudflared_installed": False,
            "note": (
                "cloudflared가 설치되어 있지 않아 자동 업로드를 건너뜁니다. "
                "터미널에서 'brew install cloudflared'를 설치하면 다음부터 완전 자동 업로드가 됩니다. "
                "지금은 Canva MCP로 썸네일 틀을 먼저 만든 뒤 사용자가 Canva 창에서 대표 사진을 드래그해 넣어 주세요."
            ),
        }
    jpg_bytes = prepare_tunnel_jpeg_bytes(source_path)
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
            "note": f"일회용 업로드 터널 시작에 실패했습니다({last_err}). Canva MCP로 썸네일 틀을 만든 뒤 사용자가 대표 사진을 드래그해 넣어 주세요.",
        }
    with _active_tunnel_lock:
        _active_tunnel = tunnel
    log.info("Canva 업로드용 일회용 cloudflared 터널 시작 (TTL=%ds, max_gets=%d)", ttl_sec, TUNNEL_MAX_GETS)
    return {
        "tunnel_mode": "cloudflared_oneshot",
        "upload_url": tunnel.upload_url,
        "cloudflared_installed": True,
        "reused": False,
        "ttl_sec": ttl_sec,
        "max_gets": TUNNEL_MAX_GETS,
        "note": (
            f"GPS가 제거된 대표사진 일회용 HTTPS URL을 열었습니다({ttl_sec}초 또는 업로드 완료 후 자동 종료). "
            "Canva MCP의 upload-asset-from-url로 즉시 업로드해 asset_id를 받은 뒤 썸네일 디자인에 반영하세요."
        ),
    }


# ---------------------------------------------------------------- Canva 내보내기 안전 다운로드 (화이트리스트 + SSRF 차단)


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    return bool(
        addr.is_private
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
