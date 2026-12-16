"""블로그 대표 썸네일 기획 · Canva MCP 멀티 시안 브리프 · 일회용 cloudflared 다중 경로 터널 · Canva 내보내기 안전 수령.

- 스타일 카탈로그 및 반반(3+3) 추천 엔진은 `thumbnail_styles.py`, 로컬 Pillow 미리보기 렌더링은 `thumbnail_render.py`로 분리합니다.
- Stage 2(`user_confirmed=True`)에서는 1~3개 복수 스타일 또는 외부 레퍼런스(`reference_image_path`)를 지원하며,
  단일 `cloudflared` 터널의 독립 192비트 난수 경로(`/token.jpg`, 경로별 최대 5회 GET)로 대표사진 + 보조사진 2~4장 개별 원본 에셋(GPS 제거)을 동시 서빙합니다.
- `reference_image_path`는 `media.check_allowed()` 검증 후 브리프/비전 참조용으로만 사용하며 터널에 절대 업로드하지 않습니다.
"""

from __future__ import annotations

import atexit
import hashlib
import http.server
import io
import json
import logging
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

from PIL import Image, ImageOps

from naver_blog_writer import config
from naver_blog_writer.common import media, net_guard
from naver_blog_writer.core.writing.thumbnail_render import (
    MAX_EXTRA_PHOTOS,
    render_reference_sheet_sync,
    render_style_preview_sheet_sync,
)
from naver_blog_writer.core.writing.thumbnail_render import compose_split_base as _compose_split_base
from naver_blog_writer.core.writing.thumbnail_render import cover_crop as _cover_crop
from naver_blog_writer.core.writing.thumbnail_render import open_rgb_transposed as _open_rgb_transposed
from naver_blog_writer.core.writing.thumbnail_render import render_style_tile as _render_style_tile
from naver_blog_writer.core.writing.thumbnail_render import square_crop as _square_crop
from naver_blog_writer.core.writing.thumbnail_styles import (
    ALL_STYLES,
    DEFAULT_CANDIDATE_COUNT,
    DEFAULT_DYNAMIC_COUNT,
    DEFAULT_PREFERRED_COUNT,
    DYNAMIC_AND_REMIX_STYLES,
    DYNAMIC_STYLES,
    LEGACY_STYLE_ALIASES,
    MULTI_PHOTO_LAYOUTS,
    PREFERRED_STYLES,
    RECENT_CONFIRMED_LIMIT,
    REMIX_STYLES,
    SHOWN_SOURCES_LIMIT,
    STYLE_BY_ID,
    THUMBNAIL_STYLES,
    ThumbnailStyle,
    _style_history_file,
    get_shown_styles_for_source_sync,
    list_styles,
    load_style_history_sync,
    normalize_style_id,
    recommend_style,
    recommend_style_candidates,
    record_confirmed_style_sync,
    record_shown_styles_sync,
    resolve_style,
    thumbnail_cache_dir,
)
from naver_blog_writer.core.writing.thumbnail_styles import norm_path_key as _norm_path_key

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
MAX_STAGE2_STYLES = 3

TUNNEL_TTL_SEC = 120
TUNNEL_MAX_GETS = 5
TUNNEL_START_TIMEOUT_SEC = 35.0
TUNNEL_DNS_PROPAGATION_SEC = 3.0
_TRYCLOUDFLARE_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.I)
_DOH_URL = "https://cloudflare-dns.com/dns-query?name={host}&type=A"

ALLOWED_CANVA_BASE_DOMAINS = frozenset({"canva.com", "canva-static.com", "canva.cn"})
THUMBNAIL_SUBFOLDER_NAME = "썸네일"

__all__ = [
    "ALL_STYLES",
    "ALLOWED_CANVA_BASE_DOMAINS",
    "DEFAULT_CANDIDATE_COUNT",
    "DEFAULT_DYNAMIC_COUNT",
    "DEFAULT_PREFERRED_COUNT",
    "DYNAMIC_AND_REMIX_STYLES",
    "DYNAMIC_STYLES",
    "LEGACY_STYLE_ALIASES",
    "MAX_STAGE2_STYLES",
    "MULTI_PHOTO_LAYOUTS",
    "PREFERRED_STYLES",
    "RECENT_CONFIRMED_LIMIT",
    "REMIX_STYLES",
    "SHOWN_SOURCES_LIMIT",
    "STYLE_BY_ID",
    "THUMBNAIL_STYLES",
    "THUMBNAIL_SUBFOLDER_NAME",
    "TUNNEL_MAX_GETS",
    "TUNNEL_TTL_SEC",
    "OneShotCloudflaredTunnel",
    "OneShotImageServer",
    "ThumbnailStyle",
    "build_canva_briefs",
    "build_canva_prompt",
    "build_thumbnail_proposal",
    "close_active_tunnel",
    "collect_sibling_photos_sync",
    "download_canva_thumbnail_sync",
    "find_cloudflared",
    "get_shown_styles_for_source_sync",
    "list_styles",
    "load_last_plan_folder_sync",
    "load_style_history_sync",
    "normalize_style_id",
    "open_preview_in_macos_sync",
    "prepare_single_jpeg_bytes",
    "prepare_tunnel_jpeg_bytes",
    "recommend_style",
    "recommend_style_candidates",
    "record_confirmed_style_sync",
    "record_shown_styles_sync",
    "render_reference_sheet_sync",
    "render_style_preview_sheet_sync",
    "resolve_style",
    "save_last_plan_sync",
    "start_oneshot_photo_tunnel_sync",
    "thumbnail_cache_dir",
    "validate_canva_export_url_sync",
    "validate_extra_source_paths_sync",
    "validate_reference_image_path_sync",
    "validate_thumbnail_inputs",
    "_compose_split_base",
    "_cover_crop",
    "_is_forbidden_ip",
    "_norm_path_key",
    "_open_rgb_transposed",
    "_render_style_tile",
    "_resolve_host_ips",
    "_square_crop",
    "_style_history_file",
]


# ---------------------------------------------------------------- 입력 · 보조 사진 · 참고 이미지 검증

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


def validate_reference_image_path_sync(reference_image_path: str | None) -> Path | None:
    """외부 레퍼런스(구글 드라이브 '썸네일 예시' 저장본 등) 경로를 검증합니다(터널 업로드 금지, 브리프 참조 전용)."""
    raw = (reference_image_path or "").strip()
    if not raw:
        return None
    checked = media.check_allowed(raw)
    if not checked.is_file() or checked.suffix.lower() not in media.IMAGE_EXT:
        raise ValueError(f"참고 레퍼런스 이미지는 허용된 이미지 파일이어야 합니다: {checked}")
    return checked


def _is_readable_image(path: Path) -> bool:
    try:
        with Image.open(path) as im:
            im.verify()
        return True
    except Exception:
        return False


def collect_sibling_photos_sync(source_path: Path, max_extra: int = MAX_EXTRA_PHOTOS) -> list[Path]:
    """Stage 1 비교 시트 다중사진 시안용으로 같은 글 폴더(1단계)에서 대표 사진 외 보조 사진을 자동 선별합니다."""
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


# ---------------------------------------------------------------- 미리보기 창 오픈 · 직전 폴더 기록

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
    resolved = source_path.resolve()
    payload = {
        "source_path": str(resolved),
        "source_folder": str(resolved.parent),
        "updated_at": time.time(),
    }
    net_guard.atomic_write_bytes(_last_plan_file(), json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))


def load_last_plan_folder_sync() -> Path | None:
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


# ---------------------------------------------------------------- 제안서 & Canva 브리프 조립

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
    """user_confirmed=False일 때 반반(선호 3 + 역동/조합 3) 시각 예시 시트와 되묻기용 제안서를 구성합니다."""
    shown = candidate_styles or [style]
    extra_list = [str(p) for p in (split_source_paths or [])]
    numbered_candidates = [
        {
            "option_no": idx + 1,
            "is_recommended": idx == 0,
            "style_id": s.style_id,
            "ref_no": s.ref_no,
            "tier": s.tier,
            "archetype": s.archetype,
            "name": s.name,
            "needs_multi_photos": s.needs_multi_photos,
            "target_photo_count": s.target_photo_count,
            "emoji_accents": list(s.emoji_accents),
            "deco_mode": s.deco_mode,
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
            "archetype": s.archetype,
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
        f"실제 대표사진에 적용한 {len(numbered_candidates)}종 비교 시트(선호+역동 반반)를 macOS 미리보기(Preview) 창으로 띄워 두었습니다({option_summary}). "
        if preview_opened
        else (
            f"실제 대표사진에 적용한 {len(numbered_candidates)}종 비교 시트를 생성했습니다({preview_sheet_path}). "
            if preview_sheet_path
            else ""
        )
    )
    split_note = (
        f"다중 사진 시안에는 같은 글 폴더의 보조 사진 {len(extra_list)}장({', '.join(Path(p).name for p in extra_list)})을 포함했습니다. "
        "사용자가 다중 사진 시안을 고르면 2단계 plan_thumbnail(..., user_confirmed=True) 호출 시 아래 split_source_paths를 그대로 extra_source_paths로 전달하세요(Canva에 2~4장 개별 에셋으로 올려 직접 편집 가능). "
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
            "archetype": style.archetype,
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
            + f"임의로 제작하지 말고 아래 제안안과 번호별 예시({option_summary})를 보여 준 뒤 문구와 마음에 드는 번호(1~3개 복수 선택 가능)를 되물으세요: "
            + f"1안 추천 [{style.name}({style.style_id})], 메인 '{title_preview}'{sub_part}{badge_part}{note_part}. "
            + "(사용자가 마음에 안 들어 '다시 추천해 줘 / 새 디자인 찾아줘'라고 하면 discover_thumbnail_refs로 웹 썸네일 레퍼런스 10개를 검색해 보여 주고, "
            + "외부 검색 불가 시 plan_thumbnail(reroll=True)로 새 6안을 추천하세요. 특정 예시 번호는 style_ids, 선호 17종 전체는 show_all_styles=True로 열 수 있습니다.) "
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
    upload_individual: bool = True,
    reference_image_name: str = "",
) -> str:
    """Canva MCP `generate-design` / 편집 도구에 전달할 1080×1080 한글 디자인 브리프를 생성합니다."""
    font_desc = {
        "bold_gothic": "두껍고 선명한 한글 고딕(산세리프 ExtraBold)",
        "editorial_sans": "깔끔하고 정돈된 한글 모던 산세리프",
        "myungjo": "우아하고 감성적인 한글 명조/세리프(나눔명조·마루부리 계열)",
        "italic_bold": "살짝 기울어진(이탤릭) 임팩트 있는 초굵은 한글 고딕",
        "handwriting": "자연스럽고 감성적인 한글 캘리그라피/손글씨(나눔손글씨·교보손글씨 계열)",
    }.get(style.font_mood, "깔끔한 한글 고딕")

    tier_label = {"preferred": "선호 예시 기반", "dynamic": "역동·이모지 스타일", "remix": "요소 조합 오리지널"}.get(style.tier, style.tier)
    lines = [
        f"네이버 블로그 대표 썸네일 (1080x1080 정방형, 주제: {topic})",
        f"- 스타일: {style.name} ({style.style_id}, {tier_label}, 아키타입: {style.archetype})",
        f"- 추천 서체 무드: {font_desc}",
        f"- 글자 위치 · 강조: {style.text_position} / {style.emphasis_mode} / 포인트 {style.accent_mode}",
        f"- 레이아웃 지침: {style.canva_layout_guide}",
    ]
    if style.emoji_accents or style.deco_mode != "none":
        em_txt = " ".join(style.emoji_accents) if style.emoji_accents else "주제 맞춤 아이콘"
        lines.append(
            f"- 역동적 이모지 · 그래픽 스티커: {em_txt} (데코: {style.deco_mode}). "
            "모든 텍스트·이모지·스티커·말풍선·배지·화살표는 배경에 합치지 말고 사용자가 Canva에서 클릭 한 번으로 "
            "삭제·이동·크기 조절할 수 있는 개별 독립 레이어로 배치하세요."
        )
    if style.remix_sources:
        lines.append("- 조합된 디자인 요소: " + " + ".join(style.remix_sources))
    if reference_image_name:
        lines.append(
            f"- 외부 참고 레퍼런스 재현({reference_image_name}): 직전 discover_thumbnail_refs에서 눈으로 확인한 "
            "레퍼런스의 사진 분할 구도·타이포 계층·색감·이모지/스티커 위치를 충실히 재현하되, "
            "사진과 문구는 100% 아래 업로드된 사용자 본인 사진 에셋과 문구만 사용하세요(타인 원본 이미지 사용 금지)."
        )
    if (style.needs_multi_photos or reference_image_name) and split_photo_count >= 2:
        if upload_individual:
            lines.append(
                f"- 다중 사진 개별 에셋 배치 ({split_photo_count}장): tunnel.upload_assets의 {split_photo_count}장 사진을 "
                "각각 upload-asset-from-url로 올려 별도 asset_id를 받은 뒤, Canva 네이티브 그리드/프레임/폴라로이드 레이어에 "
                "개별 배치해 사용자가 Canva에서 사진별 위치·크롭·교체를 직접 수정할 수 있게 구성하세요."
            )
        else:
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
        "- 편집성·여백 주의: 텍스트가 1:1 정방형 안전 여백(사방 60px) 밖으로 잘리지 않게 배치하고, "
        "사용자가 Canva에서 원하지 않는 스티커·배지·문구만 바로 지울 수 있도록 모든 요소를 개별 레이어로 분리하세요."
    )
    return "\n".join(lines)


def build_canva_briefs(
    *,
    topic: str,
    styles: list[ThumbnailStyle],
    title_lines: list[str],
    subtitle: str,
    badge_text: str,
    custom_design_note: str = "",
    available_photo_count: int = 1,
    upload_individual: bool = True,
    reference_image_name: str = "",
) -> list[dict[str, Any]]:
    """선택한 1~3개 스타일 각각에 대한 Canva 디자인 브리프 목록을 반환합니다."""
    briefs: list[dict[str, Any]] = []
    for idx, st in enumerate(styles[:MAX_STAGE2_STYLES], start=1):
        if st.needs_multi_photos:
            photo_cnt = min(st.target_photo_count, available_photo_count)
        elif reference_image_name and available_photo_count >= 2:
            photo_cnt = available_photo_count
        else:
            photo_cnt = 1
        prompt = build_canva_prompt(
            topic=topic,
            style=st,
            title_lines=title_lines,
            subtitle=subtitle,
            badge_text=badge_text,
            custom_design_note=custom_design_note,
            split_photo_count=photo_cnt,
            upload_individual=upload_individual,
            reference_image_name=reference_image_name,
        )
        briefs.append({
            "design_no": idx,
            "style_id": st.style_id,
            "name": st.name,
            "tier": st.tier,
            "archetype": st.archetype,
            "needs_multi_photos": st.needs_multi_photos,
            "photo_count": photo_cnt,
            "canva_prompt": prompt,
        })
    return briefs


# ---------------------------------------------------------------- 일회용 cloudflared 다중 경로 업로드 터널

def find_cloudflared() -> str | None:
    """설치된 cloudflared 실행 파일 경로를 찾습니다(미설치 시 None)."""
    found = shutil.which("cloudflared")
    if found:
        return os.path.abspath(found)
    for cand in ("/opt/homebrew/bin/cloudflared", "/usr/local/bin/cloudflared"):
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def prepare_single_jpeg_bytes(source_path: Path, max_side: int = 1600) -> bytes:
    """단일 원본 사진을 EXIF 회전 보정·리사이즈하고 GPS/메타데이터를 완전히 제거한 JPEG 바이트로 변환합니다."""
    im = _open_rgb_transposed(source_path)
    im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def prepare_tunnel_jpeg_bytes(
    source_path: Path,
    max_side: int = 1600,
    extra_paths: list[Path] | None = None,
    layout_mode: str = "full",
) -> bytes:
    """단일 사진 또는 확인된 분할 합성 배경 1장을 GPS 제거 JPEG 바이트로 변환합니다(하위 호환 + compose_split=True)."""
    if layout_mode in MULTI_PHOTO_LAYOUTS and extra_paths:
        main_im = _open_rgb_transposed(source_path)
        extra_imgs: list[Image.Image] = []
        for ep in extra_paths[:MAX_EXTRA_PHOTOS]:
            try:
                extra_imgs.append(_open_rgb_transposed(ep))
            except Exception as e:
                log.warning("분할 배경 합성용 보조 사진 열기 실패(%s): %s", ep, e)
        if extra_imgs:
            composed = _compose_split_base([main_im, *extra_imgs], max_side, layout_mode=layout_mode)
            buf = io.BytesIO()
            composed.save(buf, format="JPEG", quality=92)
            return buf.getvalue()
    return prepare_single_jpeg_bytes(source_path, max_side=max_side)


class OneShotImageServer:
    """로컬 127.0.0.1에서 1~4장 GPS 제거 이미지를 각각 독립 192비트 난수 경로·경로별 최대 N회 GET으로 서빙합니다."""

    def __init__(
        self,
        image_bytes: bytes | None = None,
        max_gets: int = TUNNEL_MAX_GETS,
        on_exhausted=None,
        *,
        route_images: list[tuple[str, bytes]] | None = None,
    ) -> None:
        if route_images:
            raw_entries = list(route_images)
        elif image_bytes is not None:
            raw_entries = [("main", image_bytes)]
        else:
            raise ValueError("OneShotImageServer에는 image_bytes 또는 route_images가 필요합니다.")

        self.max_gets = max(1, int(max_gets))
        self._lock = threading.Lock()
        self._on_exhausted = on_exhausted
        self._closed = False

        # 경로마다 독립된 192비트 난수 토큰 + 독립 GET 카운터
        self._routes: dict[str, dict[str, Any]] = {}
        self.route_entries: list[dict[str, str]] = []
        for label, data in raw_entries:
            path = f"/{secrets.token_urlsafe(24)}.jpg"
            self._routes[path] = {"label": label, "bytes": data, "get_count": 0}
            self.route_entries.append({"label": label, "path": path})

        # 1장 모드 하위 호환 속성
        self.expected_path = self.route_entries[0]["path"]
        self.image_bytes = raw_entries[0][1]

        outer = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                return

            def do_HEAD(self) -> None:
                path = urlparse(self.path).path
                entry = outer._routes.get(path)
                if entry is None:
                    log.info("Canva 터널 HEAD 404 (경로 불일치)")
                    self.send_response(404)
                    self.end_headers()
                    return
                with outer._lock:
                    exhausted = entry["get_count"] >= outer.max_gets
                if exhausted:
                    log.info("Canva 터널 HEAD 410 (쿼터 소진: %s)", entry["label"])
                    self.send_response(410)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(entry["bytes"])))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()

            def do_GET(self) -> None:
                path = urlparse(self.path).path
                entry = outer._routes.get(path)
                if entry is None:
                    log.info("Canva 터널 GET 404 (경로 불일치)")
                    self.send_response(404)
                    self.end_headers()
                    return
                with outer._lock:
                    if entry["get_count"] >= outer.max_gets:
                        log.info("Canva 터널 GET 410 (쿼터 소진: %s %d/%d)", entry["label"], entry["get_count"], outer.max_gets)
                        self.send_response(410)
                        self.end_headers()
                        return
                    entry["get_count"] += 1
                    cur_cnt = entry["get_count"]
                    all_done = all(r["get_count"] >= outer.max_gets for r in outer._routes.values())
                data = entry["bytes"]
                log.info("Canva 터널 GET 200 (%s, %d/%d, %d bytes)", entry["label"], cur_cnt, outer.max_gets, len(data))
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                if all_done and outer._on_exhausted is not None:
                    threading.Timer(1.5, outer._on_exhausted).start()

        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    @property
    def get_count(self) -> int:
        with self._lock:
            return int(self._routes[self.expected_path]["get_count"])

    @property
    def local_url(self) -> str:
        return f"http://127.0.0.1:{self.port}{self.expected_path}"

    def local_urls(self) -> list[dict[str, str]]:
        return [
            {"label": e["label"], "url": f"http://127.0.0.1:{self.port}{e['path']}"}
            for e in self.route_entries
        ]

    def reset_quota(self) -> None:
        with self._lock:
            for r in self._routes.values():
                r["get_count"] = 0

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
    """로컬 대표사진(또는 개별 2~4장 에셋)을 120초·경로별 최대 5회 GET 한정 HTTPS URL로 열어 주는 일회용 cloudflared 터널."""

    def __init__(
        self,
        image_bytes: bytes | None,
        cloudflared_bin: str,
        ttl_sec: int = TUNNEL_TTL_SEC,
        max_gets: int = TUNNEL_MAX_GETS,
        start_timeout_sec: float = TUNNEL_START_TIMEOUT_SEC,
        source_key: str = "",
        *,
        route_images: list[tuple[str, bytes]] | None = None,
    ) -> None:
        self._closed = False
        self._close_lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self._timer: threading.Timer | None = None
        self.source_key = source_key
        self.server = OneShotImageServer(
            image_bytes,
            max_gets=max_gets,
            on_exhausted=self.close,
            route_images=route_images,
        )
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

    @property
    def upload_assets(self) -> list[dict[str, str]]:
        return [
            {"label": e["label"], "upload_url": f"{self.public_base_url}{e['path']}"}
            for e in self.server.route_entries
        ]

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


def _tunnel_source_key(
    source_path: Path,
    extra_paths: list[Path] | None,
    layout_mode: str,
    *,
    upload_individual: bool = True,
    compose_split: bool = False,
) -> str:
    main_k = _norm_path_key(source_path)
    extras = list(extra_paths or [])[:MAX_EXTRA_PHOTOS]
    use_composed = bool(compose_split and layout_mode in MULTI_PHOTO_LAYOUTS and extras)
    use_individual = bool(upload_individual and not use_composed and extras)
    if use_composed:
        extra_keys = "|".join(_norm_path_key(p) for p in extras)
        return f"composed::{layout_mode}::{main_k}::{extra_keys}"
    if use_individual:
        extra_keys = "|".join(_norm_path_key(p) for p in extras)
        return f"indiv::{main_k}::{extra_keys}"
    return f"single::{main_k}"


def _build_tunnel_assets_payload(tunnel: Any, filenames: list[str]) -> list[dict[str, str]]:
    raw_assets = getattr(tunnel, "upload_assets", None)
    if isinstance(raw_assets, list) and raw_assets:
        out: list[dict[str, str]] = []
        for idx, item in enumerate(raw_assets):
            out.append({
                "role": item.get("label", f"photo_{idx + 1}"),
                "filename": filenames[idx] if idx < len(filenames) else "",
                "upload_url": item["upload_url"],
            })
        return out
    return [{"role": "main", "filename": filenames[0] if filenames else "", "upload_url": tunnel.upload_url}]


def start_oneshot_photo_tunnel_sync(
    source_path: Path,
    ttl_sec: int = TUNNEL_TTL_SEC,
    extra_paths: list[Path] | None = None,
    layout_mode: str = "full",
    *,
    upload_individual: bool = True,
    compose_split: bool = False,
) -> dict[str, Any]:
    """대표사진(및 보조사진 1~3장 개별 에셋 또는 합성 분할 배경 1장)용 일회용 cloudflared 터널을 시작합니다."""
    global _active_tunnel
    extras = list(extra_paths or [])[:MAX_EXTRA_PHOTOS]
    use_composed = bool(compose_split and layout_mode in MULTI_PHOTO_LAYOUTS and extras)
    use_individual = bool(upload_individual and not use_composed and extras)
    source_key = _tunnel_source_key(
        source_path,
        extras,
        layout_mode,
        upload_individual=upload_individual,
        compose_split=compose_split,
    )
    filenames = [source_path.name] if not use_individual else [source_path.name, *(p.name for p in extras)]

    with _active_tunnel_lock:
        existing = _active_tunnel
    if existing is not None and existing.source_key == source_key and existing.refresh_ttl(ttl_sec):
        ok, probe_err = _probe_tunnel_head(existing.upload_url, timeout_sec=5.0)
        if ok:
            assets = _build_tunnel_assets_payload(existing, filenames)
            log.info("Canva 업로드용 기존 일회용 cloudflared 터널 재사용 (도달성 확인 완료, assets=%d, TTL=%ds)", len(assets), ttl_sec)
            return {
                "tunnel_mode": "cloudflared_oneshot",
                "upload_mode": "individual_assets" if use_individual else ("composed_split" if use_composed else "single"),
                "upload_url": existing.upload_url,
                "upload_assets": assets,
                "cloudflared_installed": True,
                "reused": True,
                "composed_split": use_composed,
                "ttl_sec": ttl_sec,
                "max_gets": TUNNEL_MAX_GETS,
                "note": (
                    f"이미 열려 있는 일회용 HTTPS URL {len(assets)}건을 재사용합니다({ttl_sec}초 연장). "
                    "Canva MCP의 upload-asset-from-url로 각 에셋을 업로드하세요."
                ),
            }
        log.warning("기존 cloudflared 터널 도달성 확인 실패(%s) — 종료 후 새 터널로 재시도", probe_err or "응답 없음")

    close_active_tunnel()
    cf_bin = find_cloudflared()
    if not cf_bin:
        return {
            "tunnel_mode": "manual_drag",
            "upload_mode": "manual_drag",
            "upload_url": None,
            "upload_assets": [],
            "cloudflared_installed": False,
            "composed_split": use_composed,
            "note": (
                "cloudflared가 설치되어 있지 않아 자동 업로드를 건너뜁니다. "
                "터미널에서 'brew install cloudflared'를 설치하면 다음부터 완전 자동 업로드가 됩니다. "
                "지금은 Canva MCP로 썸네일 틀을 먼저 만든 뒤 사용자가 Canva 창에서 대표 사진을 드래그해 넣어 주세요."
            ),
        }

    route_images: list[tuple[str, bytes]] | None = None
    jpg_bytes: bytes | None = None
    if use_individual:
        route_images = [("main", prepare_single_jpeg_bytes(source_path))]
        for idx, ep in enumerate(extras, start=1):
            route_images.append((f"extra_{idx}", prepare_single_jpeg_bytes(ep)))
        jpg_bytes = route_images[0][1]
    else:
        jpg_bytes = prepare_tunnel_jpeg_bytes(source_path, extra_paths=extras if use_composed else None, layout_mode=layout_mode)

    last_err: Exception | None = None
    tunnel: OneShotCloudflaredTunnel | None = None
    for attempt in range(2):
        try:
            if route_images is not None and len(route_images) > 1:
                tunnel = OneShotCloudflaredTunnel(
                    jpg_bytes,
                    cf_bin,
                    ttl_sec=ttl_sec,
                    source_key=source_key,
                    route_images=route_images,
                )
            else:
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
            "upload_mode": "manual_drag",
            "upload_url": None,
            "upload_assets": [],
            "cloudflared_installed": True,
            "composed_split": use_composed,
            "note": f"일회용 업로드 터널 시작에 실패했습니다({last_err}). Canva MCP로 썸네일 틀을 만든 뒤 사용자가 대표 사진을 드래그해 넣어 주세요.",
        }

    with _active_tunnel_lock:
        _active_tunnel = tunnel
    assets = _build_tunnel_assets_payload(tunnel, filenames)
    log.info(
        "Canva 업로드용 일회용 cloudflared 터널 시작 (TTL=%ds, max_gets=%d, assets=%d, composed=%s)",
        ttl_sec,
        TUNNEL_MAX_GETS,
        len(assets),
        use_composed,
    )
    if use_individual and len(assets) >= 2:
        label = f"대표+보조 개별 원본 사진 {len(assets)}장"
    elif use_composed:
        label = "확인된 분할 합성 배경"
    else:
        label = "대표사진"
    return {
        "tunnel_mode": "cloudflared_oneshot",
        "upload_mode": "individual_assets" if use_individual else ("composed_split" if use_composed else "single"),
        "upload_url": tunnel.upload_url,
        "upload_assets": assets,
        "cloudflared_installed": True,
        "reused": False,
        "composed_split": use_composed,
        "ttl_sec": ttl_sec,
        "max_gets": TUNNEL_MAX_GETS,
        "note": (
            f"GPS가 제거된 {label} 일회용 HTTPS URL을 열었습니다({ttl_sec}초 또는 업로드 완료 후 자동 종료). "
            "Canva MCP의 upload-asset-from-url로 upload_assets의 각 URL을 업로드해 개별 asset_id를 받은 뒤 디자인에 배치하세요."
        ),
    }


# ---------------------------------------------------------------- Canva 내보내기 안전 다운로드 (화이트리스트 + SSRF 차단)

_NAT64_WELL_KNOWN_PREFIX = net_guard.NAT64_WELL_KNOWN_PREFIX


def _is_forbidden_ip(ip_str: str) -> bool:
    return net_guard.is_forbidden_ip(ip_str)


def _resolve_host_ips(host: str, port: int) -> list[str]:
    return net_guard.resolve_host_ips(host, port)


def validate_canva_export_url_sync(url: str) -> str:
    """Canva 공식 내보내기 HTTPS URL만 허용하고 타 도메인·사설·루프백·메타데이터·CGNAT IP를 차단합니다."""
    return net_guard.validate_http_url_sync(
        url,
        allowed_schemes=("https",),
        allowed_base_domains=ALLOWED_CANVA_BASE_DOMAINS,
        domain_err_msg=(
            "Canva 공식 도메인(*.canva.com, *.canva-static.com, *.canva.cn)이 아닌 주소는 내려받을 수 없습니다"
        ),
        resolve_fn=_resolve_host_ips,
        forbidden_ip_fn=_is_forbidden_ip,
        log_prefix="Canva SSRF 차단",
    )


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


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
            im.save(out_buf, format="JPEG", quality=93)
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
    net_guard.atomic_write_bytes(dest, clean_jpg)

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
        net_guard.atomic_write_bytes(copy_dest, clean_jpg)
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
