"""네이버 검색 SERP에서 주제별 블로그 썸네일 참고 예시 10건을 수집하고 선택 시 구글 드라이브 '썸네일 예시' 폴더에 저장합니다.

- 타인 블로그 본문에 들어가지 않고 네이버 검색 결과(SERP) 썸네일 이미지 카드만 읽기 전용 수집합니다.
- READ_OTHER_BLOGS=false이면 외부 검색을 수행하지 않고 로컬 카탈로그 재추천(reroll=True)으로 폴백 안내합니다.
- CAPTCHA / HTTP 403·429 감지 시 우회 없이 즉시 중단합니다.
- 모든 이미지 URL은 common.net_guard(SSRF+NAT64+리다이렉트 매 홉 재검증+스트리밍 5MiB 상한)와 Pillow 재인코딩(GPS 제거)을 거칩니다.
- 수집된 타인 이미지는 디자인 구도·색감·이모지 참고용으로만 '썸네일 예시' 폴더에 저장하며, Canva 제작 시에는 내 사진과 문구로 새로 디자인합니다.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import hashlib
import io
import json
import logging
import re
import shutil
import threading
import time
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus
from uuid import uuid4

from PIL import Image, ImageOps
from playwright.async_api import Page

from naver_blog_writer import config
from naver_blog_writer.common import media, net_guard
from naver_blog_writer.core.writing import thumbnail, thumbnail_render

log = logging.getLogger(__name__)

NAVER_IMAGE_SEARCH_URL = "https://search.naver.com/search.naver?where=image&sm=tab_jum&query={query}"
NAVER_BLOG_SEARCH_URL = "https://search.naver.com/search.naver?where=blog&sm=tab_jum&query={query}"

TARGET_REF_COUNT = 10
MIN_REF_SIDE = 300
MAX_REF_BYTES = 5 * 1024 * 1024
DOWNLOAD_BUDGET_SEC = 25.0
PER_IMAGE_TIMEOUT_SEC = 6.0
CACHE_TTL_SEC = 86400
_SEARCH_ID_RE = re.compile(r"^tref_[0-9a-f]{12}$")
_NUM_PREFIX_RE = re.compile(r"^(\d+)")
_SAFE_TOPIC_RE = re.compile(r"[^가-힣a-zA-Z0-9_-]+")

_BLOCK_PATTERNS = (
    "자동입력 방지",
    "비정상적인 접근",
    "보안문자",
    "캡차",
    "captcha",
    "access denied",
)
_EXCLUDED_IMG_URL_RE = re.compile(
    r"(?:\.svg(?:[?#]|$)|favicon|sprite|sp_[a-z0-9_]+|ico_[a-z0-9_]+|btn_|logo_|profile_default|blank\.gif|1x1)",
    re.I,
)
_REF_FOLDER_CANDIDATES = ("썸네일 예시", "썸네일_예시")


def _is_forbidden_ip(ip_str: str) -> bool:
    return net_guard.is_forbidden_ip(ip_str)


def _resolve_host_ips(host: str, port: int) -> list[str]:
    return net_guard.resolve_host_ips(host, port)


def refs_cache_root() -> Path:
    d = config.CACHE_DIR / "thumbnail_refs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _cleanup_expired_sessions_sync(now: float) -> None:
    root = refs_cache_root()
    for d in root.iterdir():
        if not d.is_dir() or not _SEARCH_ID_RE.match(d.name):
            continue
        meta_fp = d / "meta.json"
        try:
            if not meta_fp.is_file():
                continue
            rec = json.loads(meta_fp.read_text(encoding="utf-8"))
            if float(rec.get("expires_at", 0)) <= now:
                shutil.rmtree(d, ignore_errors=True)
        except Exception:
            continue


def _detect_block(http_status: int | None, final_url: str, title: str, body_text: str) -> str | None:
    if http_status in (403, 429):
        return f"HTTP {http_status} 접근 제한"
    low_url = (final_url or "").lower()
    if "captcha" in low_url or "nidlogin" in low_url:
        return "네이버 보안 확인 페이지 감지"
    hay = f"{title}\n{body_text[:1200]}".lower()
    for pat in _BLOCK_PATTERNS:
        if pat in hay:
            return f"차단 신호 감지({pat})"
    return None


_EXTRACT_SERP_IMAGES_JS = """
() => {
  const seen = new Set();
  const out = [];
  const push = (url, title) => {
    const u = (url || '').trim();
    if (!u || !/^https?:\\/\\//i.test(u)) return;
    if (seen.has(u)) return;
    seen.add(u);
    out.push({ url: u, title: (title || '').replace(/\\s+/g, ' ').trim().slice(0, 40) });
  };
  for (const img of document.querySelectorAll('img')) {
    if (img.closest('header, nav, footer, .atcmp_wrap, .search_area')) continue;
    const rect = img.getBoundingClientRect();
    const w = img.naturalWidth || Math.round(rect.width) || 0;
    const h = img.naturalHeight || Math.round(rect.height) || 0;
    if (w > 0 && w < 120) continue;
    if (h > 0 && h < 120) continue;
    const cand = img.getAttribute('data-source') || img.getAttribute('data-lazy-src') || img.currentSrc || img.src || '';
    const card = img.closest('li, article, .tile_item, .thumb_box, .view_wrap, .detail_box');
    const title = img.alt || (card && (card.getAttribute('title') || '')) || '';
    push(cand, title);
    if (out.length >= 40) break;
  }
  return {
    finalUrl: location.href,
    title: (document.title || '').trim(),
    bodyText: (document.body ? document.body.innerText : '').slice(0, 1500),
    candidates: out,
  };
}
"""


def _download_and_clean_one_sync(
    item: dict[str, str],
    deadline: float,
    stop_ev: threading.Event | None = None,
) -> dict[str, Any] | None:
    if (stop_ev is not None and stop_ev.is_set()) or time.monotonic() >= deadline:
        return None
    url = (item.get("url") or "").strip()
    if not url or _EXCLUDED_IMG_URL_RE.search(url):
        return None
    rem = max(1.0, min(PER_IMAGE_TIMEOUT_SEC, deadline - time.monotonic()))
    try:
        raw, _final_url = net_guard.download_external_bytes_sync(
            url,
            max_bytes=MAX_REF_BYTES,
            max_redirects=3,
            timeout_sec=rem,
            referer="https://search.naver.com/",
            resolve_fn=_resolve_host_ips,
            forbidden_ip_fn=_is_forbidden_ip,
        )
    except Exception as e:
        log.debug("썸네일 레퍼런스 다운로드 건너뜀(%s): %s", url[:80], e)
        return None
    if not raw or (stop_ev is not None and stop_ev.is_set()):
        return None
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im.verify()
        with Image.open(io.BytesIO(raw)) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode != "RGB":
                im = im.convert("RGB")
            w, h = im.size
            if w < MIN_REF_SIDE or h < MIN_REF_SIDE:
                return None
            ratio = w / max(1, h)
            if ratio < 0.5 or ratio > 2.0:
                return None
            im.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=90)  # EXIF 미전달로 GPS/메타데이터 완전 제거
            clean_jpg = buf.getvalue()
            w2, h2 = im.size
    except Exception:
        return None
    return {
        "jpeg_bytes": clean_jpg,
        "sha256": hashlib.sha256(clean_jpg).hexdigest(),
        "width": w2,
        "height": h2,
        "title": (item.get("title") or "").strip()[:40],
    }


def _collect_clean_images_sync(
    candidates: list[dict[str, str]],
    *,
    target_count: int = TARGET_REF_COUNT,
    budget_sec: float = DOWNLOAD_BUDGET_SEC,
) -> list[dict[str, Any]]:
    """최대 4스레드 병렬·하드 데드라인(25초) 안에서 고품질 비중복 썸네일 10장을 수집하고 즉시 잔여 작업을 취소합니다."""
    deadline = time.monotonic() + budget_sec
    picked: list[dict[str, Any]] = []
    seen_hash: set[str] = set()
    pool = candidates[:32]
    if not pool:
        return []

    stop_ev = threading.Event()
    ex = concurrent.futures.ThreadPoolExecutor(max_workers=4)
    futs = [ex.submit(_download_and_clean_one_sync, cand, deadline, stop_ev) for cand in pool]
    try:
        for fut in concurrent.futures.as_completed(futs, timeout=max(1.0, budget_sec + 1.0)):
            try:
                rec = fut.result()
            except Exception:
                continue
            if not rec or rec["sha256"] in seen_hash:
                continue
            seen_hash.add(rec["sha256"])
            picked.append(rec)
            if len(picked) >= target_count or time.monotonic() >= deadline:
                break
    except concurrent.futures.TimeoutError:
        log.warning("썸네일 레퍼런스 수집 시간 제한 도달(%.1fs) — 확보된 %d건 반환", budget_sec, len(picked))
    finally:
        stop_ev.set()
        for f in futs:
            f.cancel()
        ex.shutdown(wait=False, cancel_futures=True)
    return picked[:target_count]


def _save_search_session_sync(
    *,
    topic: str,
    query: str,
    cleaned_images: list[dict[str, Any]],
) -> dict[str, Any]:
    now = time.time()
    _cleanup_expired_sessions_sync(now)
    search_id = f"tref_{uuid4().hex[:12]}"
    sess_dir = refs_cache_root() / search_id
    sess_dir.mkdir(parents=True, exist_ok=True)

    items: list[dict[str, Any]] = []
    for idx, rec in enumerate(cleaned_images, start=1):
        img_path = sess_dir / f"ref_{idx:02d}.jpg"
        net_guard.atomic_write_bytes(img_path, rec["jpeg_bytes"])
        items.append({
            "index": idx,
            "cached_path": str(img_path),
            "sha256": rec["sha256"],
            "width": rec["width"],
            "height": rec["height"],
            "title": rec["title"] or f"예시 {idx}",
        })

    sheet_path = thumbnail_render.render_reference_sheet_sync(
        items,
        topic=topic,
        dest_path=sess_dir / "sheet_10.jpg",
    )
    meta = {
        "search_id": search_id,
        "topic": topic,
        "query": query,
        "created_at": now,
        "expires_at": now + CACHE_TTL_SEC,
        "sheet_path": str(sheet_path),
        "items": items,
    }
    net_guard.atomic_write_bytes(sess_dir / "meta.json", json.dumps(meta, ensure_ascii=False, indent=2).encode("utf-8"))
    opened = thumbnail.open_preview_in_macos_sync(sheet_path)
    return {
        "status": "ok",
        "action_required": "STOP_AND_ASK_USER_REF_SELECTION",
        "search_id": search_id,
        "topic": topic,
        "query": query,
        "count": len(items),
        "preview_sheet_path": str(sheet_path),
        "preview_opened": opened,
        "items": [
            {"index": it["index"], "title": it["title"], "width": it["width"], "height": it["height"]}
            for it in items
        ],
    }


async def search_naver_thumbnail_refs(
    page: Page,
    *,
    topic: str,
    query: str | None = None,
    target_count: int = TARGET_REF_COUNT,
) -> dict[str, Any]:
    """네이버 검색 SERP에서 주제별 블로그 썸네일 참고 예시 최대 10개를 수집해 비교 시트를 생성합니다."""
    if not config.READ_OTHER_BLOGS:
        return {
            "status": "disabled",
            "count": 0,
            "message": (
                "READ_OTHER_BLOGS=false 설정이라 외부 웹 썸네일 검색을 생략했습니다. "
                "대신 plan_thumbnail(..., reroll=True)로 로컬 스타일 카탈로그의 새로운 6안을 추천해 주세요."
            ),
        }

    clean_topic = (topic or "맛집").strip() or "맛집"
    primary_query = (query or "").strip() or f"{clean_topic} 네이버 블로그 썸네일"
    urls_to_scan = [
        NAVER_IMAGE_SEARCH_URL.format(query=quote_plus(primary_query)),
        NAVER_BLOG_SEARCH_URL.format(query=quote_plus(f"{clean_topic} 블로그 썸네일 디자인")),
    ]

    all_candidates: list[dict[str, str]] = []
    seen_urls: set[str] = set()
    for scan_url in urls_to_scan:
        try:
            resp = await page.goto(scan_url, wait_until="domcontentloaded", timeout=20000)
            http_status = resp.status if resp is not None else None
            await page.wait_for_timeout(1200)
            dom = await page.evaluate(_EXTRACT_SERP_IMAGES_JS)
        except Exception as e:
            log.warning("썸네일 레퍼런스 SERP 탐색 실패(%s): %s", scan_url[:80], e)
            continue

        blocked = _detect_block(http_status, dom.get("finalUrl", ""), dom.get("title", ""), dom.get("bodyText", ""))
        if blocked:
            return {
                "status": "blocked",
                "count": 0,
                "reason": blocked,
                "message": (
                    f"네이버 검색이 일시 차단되어({blocked}) 외부 썸네일 레퍼런스 검색을 중단했습니다. "
                    "우회하지 않고 plan_thumbnail(..., reroll=True)로 로컬 스타일 카탈로그의 새로운 6안을 추천해 주세요."
                ),
            }

        for cand in dom.get("candidates") or []:
            u = (cand.get("url") or "").strip()
            if u and u not in seen_urls:
                seen_urls.add(u)
                all_candidates.append(cand)
        if len(all_candidates) >= 24:
            break

    if not all_candidates:
        return {
            "status": "empty",
            "count": 0,
            "message": (
                f"'{primary_query}' 검색 결과에서 적합한 썸네일 이미지를 찾지 못했습니다. "
                "다른 검색어로 다시 찾거나 plan_thumbnail(..., reroll=True)로 로컬 새 6안을 추천해 주세요."
            ),
        }

    cleaned = await asyncio.to_thread(
        _collect_clean_images_sync,
        all_candidates,
        target_count=target_count,
        budget_sec=DOWNLOAD_BUDGET_SEC,
    )
    if not cleaned:
        return {
            "status": "empty",
            "count": 0,
            "message": (
                "보안·해상도(300px 이상) 검증을 통과한 썸네일 예시를 수집하지 못했습니다. "
                "plan_thumbnail(..., reroll=True)로 로컬 새 6안을 추천해 주세요."
            ),
        }

    res = await asyncio.to_thread(
        _save_search_session_sync,
        topic=clean_topic,
        query=primary_query,
        cleaned_images=cleaned,
    )
    res["message"] = (
        f"'{primary_query}' 기준 웹 썸네일 레퍼런스 {res['count']}개를 수집해 5×2 번호표 비교 시트를 "
        + ("macOS 미리보기(Preview) 창으로 띄워 두었습니다. " if res["preview_opened"] else f"생성했습니다({res['preview_sheet_path']}). ")
        + "사용자가 마음에 드는 번호(1~10)를 고르면 discover_thumbnail_refs(search_id=..., select_index=번호)를 호출해 "
        + "구글 드라이브 '썸네일 예시' 폴더에 저장하고 그 구도대로 Canva에 제작하세요."
    )
    return res


# ---------------------------------------------------------------- 구글 드라이브 '썸네일 예시' 폴더 탐색 및 순번 저장

def resolve_thumbnail_ref_dir_sync() -> Path:
    """구글 드라이브의 기존 '썸네일 예시' 폴더 경로를 NFC 정규화 기준으로 찾아 반환합니다(media.check_allowed 강제)."""
    if config.THUMBNAIL_REF_DIR is not None:
        cand = Path(config.THUMBNAIL_REF_DIR).expanduser().resolve()
        if cand.exists():
            checked = media.check_allowed(cand)
            if not checked.is_dir():
                raise ValueError(f"THUMBNAIL_REF_DIR는 폴더 경로여야 합니다: {checked}")
            return checked
        # 아직 없는 폴더면 상위 경로가 MEDIA_ROOTS 안인지 먼저 검증한 뒤 생성
        media.check_allowed(cand.parent)
        cand.mkdir(parents=True, exist_ok=True)
        return media.check_allowed(cand)

    if not config.MEDIA_ROOTS:
        raise ValueError("MEDIA_ROOTS가 비어 있어 구글 드라이브 '썸네일 예시' 폴더를 찾을 수 없습니다.")

    for target_name in _REF_FOLDER_CANDIDATES:
        target_nfc = unicodedata.normalize("NFC", target_name)
        for root in config.MEDIA_ROOTS:
            if not root.is_dir():
                continue
            try:
                entries = list(root.iterdir())
            except OSError:
                continue
            for entry in entries:
                if not entry.is_dir():
                    continue
                if unicodedata.normalize("NFC", entry.name) == target_nfc:
                    return media.check_allowed(entry)

    # 기존 폴더가 없으면 첫 번째 MEDIA_ROOTS 아래에 '썸네일 예시' 폴더 생성
    base_root = media.check_allowed(config.MEDIA_ROOTS[0])
    fallback = base_root / _REF_FOLDER_CANDIDATES[0]
    fallback.mkdir(parents=True, exist_ok=True)
    return media.check_allowed(fallback)


def _next_ref_number_sync(ref_dir: Path) -> int:
    max_no = 0
    try:
        entries = list(ref_dir.iterdir())
    except OSError:
        return 1
    for entry in entries:
        if not entry.is_file():
            continue
        nfc_name = unicodedata.normalize("NFC", entry.name)
        m = _NUM_PREFIX_RE.match(nfc_name)
        if m:
            try:
                max_no = max(max_no, int(m.group(1)))
            except ValueError:
                pass
    return max_no + 1


def _sanitize_topic_token(topic: str) -> str:
    nfc = unicodedata.normalize("NFC", (topic or "").strip())
    cleaned = _SAFE_TOPIC_RE.sub("", nfc)[:16]
    return cleaned or "ref"


def save_reference_to_gdrive_sync(search_id: str, select_index: int) -> dict[str, Any]:
    """검색 세션에서 사용자가 고른 번호의 레퍼런스를 구글 드라이브 '썸네일 예시' 폴더에 저장하고 512px 미리보기를 반환합니다."""
    sid = (search_id or "").strip()
    if not _SEARCH_ID_RE.match(sid):
        raise ValueError(f"올바르지 않은 search_id 형식입니다: {sid}")
    sess_dir = refs_cache_root() / sid
    meta_fp = sess_dir / "meta.json"
    if not meta_fp.is_file():
        raise ValueError(f"썸네일 레퍼런스 검색 세션({sid})을 찾을 수 없습니다. discover_thumbnail_refs를 다시 호출해 주세요.")
    try:
        meta = json.loads(meta_fp.read_text(encoding="utf-8"))
    except Exception as e:
        raise ValueError(f"검색 세션 파일이 손상되었습니다({sid}): {e}") from None
    if float(meta.get("expires_at", 0)) <= time.time():
        shutil.rmtree(sess_dir, ignore_errors=True)
        raise ValueError(f"검색 세션({sid})이 만료되었습니다(24시간). discover_thumbnail_refs를 다시 호출해 주세요.")

    items: list[dict[str, Any]] = meta.get("items") or []
    idx = int(select_index)
    if idx < 1 or idx > len(items):
        raise ValueError(f"select_index는 1~{len(items)} 사이의 번호여야 합니다(입력: {select_index}).")

    chosen = items[idx - 1]
    cached_path = Path(chosen["cached_path"]).expanduser().resolve()
    if not cached_path.is_file() or not cached_path.is_relative_to(sess_dir.resolve()):
        raise ValueError("선택한 레퍼런스 캐시 파일을 찾을 수 없습니다.")
    jpg_bytes = cached_path.read_bytes()

    ref_dir = resolve_thumbnail_ref_dir_sync()
    next_no = _next_ref_number_sync(ref_dir)
    safe_topic = _sanitize_topic_token(meta.get("topic") or "ref")
    digest = str(chosen.get("sha256") or hashlib.sha256(jpg_bytes).hexdigest())[:6]
    dest = (ref_dir / f"{next_no:02d}_{safe_topic}_{digest}.jpg").resolve()
    if dest.parent != ref_dir.resolve():
        raise ValueError(f"허용되지 않은 저장 경로입니다: {dest}")
    net_guard.atomic_write_bytes(dest, jpg_bytes)
    dest = media.check_allowed(dest)

    # Claude 비전 분석용 512px 미리보기 JPEG 생성
    with Image.open(io.BytesIO(jpg_bytes)) as im:
        prev = im.convert("RGB")
        prev.thumbnail((512, 512), Image.Resampling.LANCZOS)
        pbuf = io.BytesIO()
        prev.save(pbuf, format="JPEG", quality=84)
        preview_jpeg = pbuf.getvalue()

    log.info("선택 썸네일 레퍼런스 저장 완료: %s (search_id=%s, index=%d)", dest, sid, idx)
    return {
        "status": "saved_reference",
        "search_id": sid,
        "selected_index": idx,
        "saved_reference_path": str(dest),
        "ref_folder": str(ref_dir),
        "ref_number": next_no,
        "width": chosen.get("width", 0),
        "height": chosen.get("height", 0),
        "preview_jpeg": preview_jpeg,
        "message": (
            f"선택하신 {idx}번 레퍼런스를 구글 드라이브 '{ref_dir.name}' 폴더에 '{dest.name}'로 저장했습니다. "
            "함께 반환된 512px 이미지를 보고 레이아웃·사진 분할·폰트·색감·이모지/스티커 배치를 정확히 파악한 뒤, "
            f"plan_thumbnail(..., user_confirmed=True, reference_image_path='{dest}')를 호출해 "
            "내 사진(2~4장 개별 에셋)과 내 문구로 그 구도대로 Canva에 제작하세요(타인 원본 이미지는 업로드하지 않습니다)."
        ),
    }
