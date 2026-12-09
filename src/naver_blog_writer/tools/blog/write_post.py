"""write_post: 네이버 블로그 에디터에 글을 입력하고 임시저장합니다. 발행 기능은 없습니다."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import Context
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, model_validator

from naver_blog_writer.core.analysis import blog_reader, place_reviews, sponsor_banner
from naver_blog_writer.core.editor import archive, draft_jobs, editor, history
from naver_blog_writer.core.editor.browser import NotLoggedInError, browser_session
from naver_blog_writer.core.writing import draft_review, formatting, gemini_writer, writing_packet

from ... import config
from ...common import media

log = logging.getLogger(__name__)

ANNOTATIONS = ToolAnnotations(
    title="네이버 블로그 임시저장",
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=False,
    openWorldHint=True,
)

NON_TEXT = {"subtitle", "quote", "divider", "image", "gallery", "video", "place", "banner"}
CLOSING_STYLES = ("quotation_bubble", "quotation_postit", "quotation_corner")
TEXTLIKE = {"text", "fill"}
_OWN_POST = re.compile(r"https?://(?:m\.)?blog\.naver\.com/(?:([A-Za-z0-9_-]+)/(\d+)|PostView\.naver\?[^ ]*?blogId=([A-Za-z0-9_-]+)[^ ]*?logNo=(\d+))")
QuoteStyle = Literal["quotation_line", "quotation_underline", "default", "quotation_bubble", "quotation_postit", "quotation_corner"]
OpeningType = Literal["인사형", "상황형", "질문형", "요약형", "감성형"]
EditReason = Literal["타인 문장", "사실 오류", "촬영 시각 추정", "메타 문구", "협찬 표기", "저장 거부 규칙", "사용자 요청"]


class CriticalEdit(BaseModel):
    """Gemini 원고에서 Claude가 바꾸거나 새로 쓴 줄과 그 사유. 사유는 치명 항목만 허용합니다(draft_review.CRITICAL_REASONS)."""

    model_config = ConfigDict(extra="forbid")
    line: str = Field(description="최종 원고에 들어간, Claude가 새로 쓰거나 바꾼 줄 그대로(제목이면 제목)")
    reason: EditReason


class Block(BaseModel):
    """본문 블록. 위에서부터 순서대로 에디터에 들어갑니다."""

    type: Literal["text", "fill", "subtitle", "quote", "divider", "image", "gallery", "video", "place", "link", "banner"] = Field(
        description="text: 글(한 줄 한 호흡, \\n으로 줄 나눔, 빈 줄로 묶음 구분), fill: 주관 평가 자리(직접 입력 문구 + 추천 문구), "
                    "subtitle: 소제목(인용구), quote: 마무리 상자(말풍선, 포스트잇, 프레임 인용구, 여러 줄), "
                    "divider: 구분선, image: 사진 한 장, gallery: 사진 여러 장을 한 블록에(layout: strip 나란히 2~3장, slide 슬라이드 4장 이상), "
                    "video: 동영상(폴더의 영상 파일 업로드), place: 장소 지도, link: 같은 카테고리 내 블로그 다른 글의 링크 카드 1개(마무리 상자·하단 배너 뒤, 같은 카테고리 글이 0건이면 생략), "
                    "banner: 협찬 체험단 배너(fetch_sponsor_banner의 banner_ref 또는 로컬 이미지 path + 선택 link_url; sponsored 직후 blocks[0] 또는 마무리 상자 뒤)"
    )
    text: str | None = Field(default=None, description="text, subtitle, quote의 내용. 줄 안의 **글자**는 굵게 들어갑니다. quote는 \\n으로 2~4줄")
    topic: str | None = Field(default=None, description="fill: 사용자가 채울 내용(예: '가지튀김 맛', '총평'). 보고용")
    suggestions: list[str] | None = Field(default=None, description="fill: 추천 문구 3개. 직접 입력 자리 아래에 머리말 없이 한 줄씩 들어가고 사용자가 골라 고쳐 씁니다")
    style: QuoteStyle | None = Field(default=None, description="subtitle의 인용구 모양(비우면 SUBTITLE_STYLE). "
                                                               "quote는 quotation_bubble(말풍선, 기본), quotation_postit(포스트잇), quotation_corner(프레임) 중 하나")
    path: str | None = Field(default=None, description="image의 사진, video의 영상 절대경로 (scan_media 결과의 path). banner에서는 사용자가 배너 이미지 파일을 직접 제공한 로컬 업로드 백업용으로만 사용")
    video_title: str | None = Field(default=None, description="video의 제목(최대 40자). 비우면 글 제목을 씁니다")
    user_selected: bool = Field(default=False, description="video: 폴더에 영상이 여러 개일 때 사용자가 이 영상을 고른 뒤에만 true")
    caption: str | None = Field(default=None, description="image의 사진 설명 (선택). 전체 사진의 절반 정도에만")
    paths: list[str] | None = Field(default=None, description="gallery의 사진 절대경로, 보일 순서대로. strip 2~3장, slide 2~10장")
    layout: Literal["strip", "collage", "slide"] | None = Field(default=None, description="gallery 배치(필수). strip: 2~3장을 한 줄에 같은 높이로 나란히(넘기지 않고 다 보임), "
                                                                                       "slide: 옆으로 넘겨 보는 한 줄(4장 이상). collage는 쓰지 않음(발행 전에 크기 조절 불가)")
    query: str | None = Field(default=None, description="place의 검색어. find_place 결과의 place_block.query")
    address: str | None = Field(default=None, description="place의 주소. find_place 결과의 place_block.address (같은 이름 지점 구분용)")
    place_id: str | None = Field(default=None, description="place의 네이버 장소 ID. find_place 결과의 place_block.place_id (같은 장소 리뷰 확인용)")
    url: str | None = Field(default=None, description="link의 주소. my_post_links 결과의 url(내 블로그 글만)")
    banner_ref: str | None = Field(default=None, description="banner: fetch_sponsor_banner가 반환한 banner_ref(권장). HEADLESS=false(기본)에서는 로컬 파일 업로드가 아니라 클립보드 HTML 붙여넣기(clipboard_paste)로 원본 외부 추적 img src와 링크를 그대로 유지해 삽입하며 대표사진 배지를 뺏지 않음")
    link_url: str | None = Field(default=None, description="banner(path 지정 시 선택): 배너 클릭 시 이동할 외부 http/https URL")
    alt_text: str | None = Field(default=None, description="banner(선택): 배너 대체 문구")

    @model_validator(mode="after")
    def _check(self) -> Block:
        if self.type in ("text", "subtitle", "quote") and not (self.text and self.text.strip()):
            raise ValueError(f"{self.type} 블록에는 text가 필요합니다. 빈 블록은 만들지 않습니다.")
        if self.type == "fill" and self.suggestions and len(self.suggestions) > 4:
            raise ValueError("fill 블록의 추천 문구는 4개까지입니다.")
        if self.type in ("image", "video") and not self.path:
            raise ValueError(f"{self.type} 블록에는 path가 필요합니다.")
        if self.type == "banner":
            has_ref = bool(self.banner_ref and self.banner_ref.strip())
            has_path = bool(self.path and self.path.strip())
            if has_ref == has_path:
                raise ValueError("banner 블록에는 banner_ref 또는 path 중 정확히 하나만 지정하세요.")
            if self.link_url and self.link_url.strip():
                if not self.link_url.strip().lower().startswith(("http://", "https://")):
                    raise ValueError("banner 블록의 link_url은 http/https 주소만 허용합니다.")
        if self.type == "gallery":
            if not self.layout:
                raise ValueError("gallery 블록에는 layout(strip 또는 slide)이 필요합니다. 같은 곳 사진 2~3장은 strip, 4장 이상은 slide입니다.")
            if self.layout == "collage":
                raise ValueError("콜라주는 발행 전에 사진 크기를 조절할 수 없어 쓰지 않습니다. 2~3장은 strip(나란히), 4장 이상은 slide(슬라이드)로 넣으세요.")
            if self.layout == "slide" and self.paths and len(self.paths) <= media.STRIP_MAX:
                raise ValueError("사진 2~3장은 slide가 아니라 strip(나란히)으로 넣습니다. 슬라이드는 4장 이상일 때만 씁니다(사용자가 발행 때 모두 나란히로 바꿈).")
            most = media.STRIP_MAX if self.layout == "strip" else media.GROUP_MAX
            if not (self.paths and 2 <= len(self.paths) <= most):
                raise ValueError(f"gallery({self.layout})에는 사진 2~{most}장(paths)이 필요합니다(네이버 한도). "
                                 "1장이면 image, 더 많으면 블록을 나눕니다.")
        if self.type == "place" and not (self.query and self.query.strip()):
            raise ValueError("place 블록에는 query가 필요합니다.")
        if self.type == "link":
            m = _OWN_POST.match((self.url or "").strip())
            blog_id, log_no = ((m.group(1), m.group(2)) if m and m.group(1) else (m.group(3), m.group(4)) if m else (None, None))
            if not m or (config.BLOG_ID and blog_id != config.BLOG_ID):
                raise ValueError("link 블록에는 내 블로그 글 주소만 넣습니다(my_post_links 결과의 url).")
            self.url = f"https://blog.naver.com/{blog_id}/{log_no}"
        return self


def _photo_order_warnings(paths: list[Path]) -> list[str]:
    """사진과 영상이 촬영 시각 순서인지 확인합니다(두 사람이 올린 것을 섞어 시간순). 첫 사진(대표 사진)과 영상 장면은 빼고 봅니다."""
    # 핸드폰이 아닌 카메라 사진(필름, DSLR 등)은 마무리 상자 위 '○○ 컷' 구역에 따로 모으므로 시간 순서 검사에서 뺍니다.
    timed = [(p, media.capture_time(p)[0]) for p in paths[1:] if config.CACHE_DIR not in p.parents and not media.camera_kind(p)]
    wrong = [f"{a.name} → {b.name}" for (a, ta), (b, tb) in zip(timed, timed[1:], strict=False) if tb < ta]
    if not wrong:
        return []
    return [f"사진이나 영상이 촬영 시각 순서가 아닌 곳 {len(wrong)}군데: {wrong[:3]}. scan_media의 order 순서대로 넣으세요"
            "(첫 사진인 대표 사진은 예외). 사용자가 다른 순서를 요청했으면 그대로 둡니다."]


def _group_order_warnings(galleries: dict[int, list[Path]]) -> list[str]:
    """이름이 같고 번호만 다른 사진을 한 묶음에 넣었을 때 파일 번호순인지 봅니다(예: 오한수우육면관2 → 1 → 3이면 경고)."""
    out = []
    for files in galleries.values():
        keys = [media.name_stem(f) for f in files]
        if all(keys) and len({k[0] for k in keys}) == 1 and [k[1] for k in keys] != sorted(k[1] for k in keys):
            out.append(f"사진 묶음 안의 순서가 파일 번호순이 아닙니다: {' → '.join(f.stem for f in files)}. 번호순으로 놓으세요.")
    return out


def _quote_lines(b: Block) -> list[str]:
    return [ln for grp in formatting.to_paragraphs(b.text or "") for ln in grp]


def _digest(title: str, blocks: list[Block]) -> str:
    raw = json.dumps([title] + [b.model_dump() for b in blocks], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _require_recent_style_sync() -> None:
    """글을 쓸 때마다 내 블로그 최근 게시물을 먼저 읽었는지 확인합니다(문체 기준이자 겹침 비교 대상)."""
    if not config.BLOG_ID:
        return
    age = blog_reader.sync_age_minutes()
    if age is None or age > config.STYLE_SYNC_MAX_AGE_MIN:
        raise ValueError(
            "내 블로그의 최근 게시물을 아직 읽지 않았습니다. get_style_guide를 먼저 호출해 최근 글 5개의 스타일을 반영하고, "
            "그 가이드대로 글을 쓴 뒤 다시 write_post를 호출하세요."
        )


def _require_writer(packet_id: str | None) -> tuple[str, dict | None]:
    """DRAFT_WRITER=gemini면 그 packet_id의 Gemini 원고가 있어야 하고, 1차 원고에 점검 문제가 있었으면 수정 토의 뒤 2차 집필까지 마쳐야 합니다.
    1차가 실패했으면 Claude가 같은 묶음을 모두 읽은 대체 작성만 받습니다. (작성자, 비교 기준 원고)를 돌려줍니다.
    안내문만으로는 Claude가 Gemini 단계를 건너뛰거나(2026-11-25) Gemini 원고를 다시 써서(2026-12-02) 서버에서 확인합니다."""
    if config.DRAFT_WRITER != "gemini":
        return "claude", None
    if not packet_id:
        raise ValueError(
            "작성자 설정이 gemini입니다(DRAFT_WRITER=gemini). Claude가 바로 쓰지 말고 prepare_writing_packet(Gemini 작성 시작) → "
            "gemini_draft_status로 Gemini 원고를 받은 뒤, 그 packet_id를 write_post에 넣으세요."
        )
    st = gemini_writer.state(packet_id)
    state = st["attempt1"]
    if state is None:
        raise ValueError("이 packet_id로 Gemini 문안을 만든 기록이 없습니다(서버를 다시 시작하면 사라집니다). "
                         "prepare_writing_packet으로 자료를 확정하면 Gemini 작성이 시작됩니다. gemini_draft_status로 결과를 확인하세요.")
    if state == "running":
        raise ValueError("Gemini 문안을 아직 만드는 중입니다. gemini_draft_status(generation_id, wait_seconds=10)로 ready나 failed를 확인하세요.")
    if state == "failed":
        if not writing_packet.fully_read(packet_id):
            raise ValueError("Gemini 문안이 실패했습니다. 같은 packet_id를 read_writing_packet(packet_id, page=0..pages-1)로 "
                             "모두 읽고 Claude가 직접 쓴 뒤 다시 호출하세요.")
        return "claude (Gemini 실패 후 대체)", None
    review1 = st["review1"] or {}
    if st["attempt2"] is None and review1.get("issues"):
        raise ValueError(
            f"Gemini 1차 원고에 점검 문제(치명 {len(review1.get('critical', []))}건, 경미 {len(review1.get('minor', []))}건)가 있습니다. "
            "Claude가 직접 고치지 말고 discuss_draft_revision으로 Gemini와 수정 토의 → revise_gemini_draft로 2차 집필 → "
            "gemini_draft_status로 2차 원고를 받은 뒤 다시 호출하세요.")
    if st["attempt2"] == "running":
        raise ValueError("Gemini 2차 원고를 아직 쓰는 중입니다. gemini_draft_status(generation_id, wait_seconds=10)로 확인하세요.")
    writer = {None: "gemini", "ready": "gemini (2차)", "failed": "gemini (1차, 2차 실패)"}[st["attempt2"]]
    return writer, st["base"]


def _require_place_reviews(blocks: list[Block]) -> list[str]:
    """장소 글은 장소마다 place_reviews로 같은 장소의 최신 리뷰를 먼저 읽어야 합니다(24시간 안).
    읽기에 실패한 기록이 있으면 막지 않고 안내만 돌려줍니다."""
    notes: list[str] = []
    missing: list[str] = []
    if not config.READ_OTHER_BLOGS:
        return notes
    for b in blocks:
        if b.type != "place":
            continue
        rec = place_reviews.find_record(b.place_id, b.query)
        if rec is None:
            missing.append(b.query or "")
        elif rec.get("error"):
            notes.append(f"장소 '{b.query}': 같은 장소 리뷰를 읽지 못해({rec['error'][:60]}) 비교 없이 저장했습니다.")
    if missing:
        raise ValueError(
            f"장소 글은 장소마다 같은 장소의 최신 리뷰를 먼저 읽어야 합니다. 아직 읽지 않은 장소: {missing}. "
            "find_place 결과의 place_id로 place_reviews를 호출한 뒤 다시 write_post를 호출하세요."
        )
    return notes


async def _progress(ctx: Context | None, done: int, total: int, message: str) -> None:
    if ctx is None:
        return
    try:
        await ctx.report_progress(done, total, message)
    except Exception:
        pass


def _media_inputs(blocks: list[Block]) -> tuple[dict[int, Path], dict[int, Path], dict[int, list[Path]]]:
    uploads: dict[int, Path] = {}
    videos: dict[int, Path] = {}
    galleries: dict[int, list[Path]] = {}
    for i, b in enumerate(blocks):
        if b.type == "gallery":
            files = [media.check_allowed(x) for x in b.paths or []]
            bad = [f.name for f in files if f.suffix.lower() not in media.IMAGE_EXT]
            if bad:
                raise ValueError(f"gallery에는 사진만 넣습니다: {bad}")
            galleries[i] = files
            continue
        if b.type not in ("image", "video"):
            continue
        src = media.check_allowed(b.path or "")
        ext = src.suffix.lower()
        if b.type == "image":
            if ext in media.VIDEO_EXT:
                raise ValueError(f"영상은 image가 아니라 video 블록으로 넣습니다(또는 extract_video_frames 장면을 image로): {src}")
            if ext not in media.IMAGE_EXT:
                raise ValueError(f"지원하지 않는 이미지 형식입니다: {src}")
            uploads[i] = src
        else:
            if ext not in media.VIDEO_EXT:
                raise ValueError(f"video 블록에는 영상 파일만 넣습니다: {src}")
            siblings = sorted(p.name for p in src.parent.iterdir() if p.suffix.lower() in media.VIDEO_EXT and not p.name.startswith("."))
            if len(siblings) > 1 and not b.user_selected:
                raise ValueError(f"폴더에 영상이 {len(siblings)}개 있습니다: {siblings}. 사용자에게 먼저 물어보고 "
                                 "고른 영상만 user_selected=true로 넣으세요.")
            videos[i] = src
    photos = list(uploads.values()) + [f for fs in galleries.values() for f in fs]
    if len(set(photos)) != len(photos):
        raise ValueError("같은 사진이 두 번 이상 들어 있습니다. 사진 재사용은 유사문서 위험이 있습니다.")
    if len(set(videos.values())) != len(videos):
        raise ValueError("같은 영상이 두 번 이상 들어 있습니다.")
    return uploads, videos, galleries


async def _resolve_banners(blocks: list[Block]) -> dict[int, dict]:
    """banner 블록을 결정적 단일 실행 계획(clipboard_paste 또는 upload_and_link)으로 해석·검증합니다."""
    out: dict[int, dict] = {}
    for i, b in enumerate(blocks):
        if b.type != "banner":
            continue
        if b.banner_ref:
            rec = await asyncio.to_thread(sponsor_banner.load_banner_ref_sync, b.banner_ref)
            image_url = await sponsor_banner.validate_external_url_async(rec.get("image_url") or "")
            raw_link = (b.link_url or rec.get("link_url") or "").strip()
            link_url = await sponsor_banner.validate_external_url_async(raw_link) if raw_link else None
            entry: dict = {
                "mode": "clipboard_paste",
                "banner_ref": b.banner_ref,
                "image_url": image_url,
                "link_url": link_url,
                "alt_text": (b.alt_text or rec.get("alt_text") or "").strip(),
                "position_hint": (rec.get("position_hint") or "").strip().lower(),
                "image_path": None,
            }
            if config.HEADLESS:
                cached_path = rec.get("cached_image_path")
                if not cached_path:
                    raise ValueError(f"HEADLESS 모드에서 banner_ref({b.banner_ref})를 업로드할 백업 이미지가 없습니다.")
                # 서버 내부 sponsor_banners 캐시 소속 확인 + media.check_allowed(CACHE_DIR 허용) 이중 검증
                src = await asyncio.to_thread(sponsor_banner.resolve_cached_banner_image_sync, cached_path)
                await asyncio.to_thread(media.check_allowed, src)
                if src.suffix.lower() not in media.IMAGE_EXT:
                    raise ValueError(f"지원하지 않는 배너 이미지 형식입니다: {src}")
                entry["mode"] = "upload_and_link"
                entry["image_path"] = await asyncio.to_thread(media.prepare_for_upload, src)
            out[i] = entry
        else:
            src = await asyncio.to_thread(media.check_allowed, b.path or "")
            if src.suffix.lower() not in media.IMAGE_EXT:
                raise ValueError(f"banner 블록의 path에는 이미지 파일만 넣습니다: {src}")
            prepared = await asyncio.to_thread(media.prepare_for_upload, src)
            raw_link = (b.link_url or "").strip()
            link_url = await sponsor_banner.validate_external_url_async(raw_link) if raw_link else None
            out[i] = {
                "mode": "upload_and_link",
                "banner_ref": None,
                "image_url": None,
                "link_url": link_url,
                "alt_text": (b.alt_text or "").strip(),
                "position_hint": "",
                "image_path": prepared,
            }
    return out


def _banner_position_errors(blocks: list[Block], banners: dict[int, dict]) -> list[str]:
    """banner_ref의 캠페인 position_hint('top'/'bottom')와 실제 블록 배치 위치가 어긋난 경우를 차단합니다."""
    errors: list[str] = []
    last_quote = max((i for i, b in enumerate(blocks) if b.type == "quote"), default=-1)
    for idx, bn in sorted(banners.items()):
        if not bn.get("banner_ref"):
            continue
        hint = (bn.get("position_hint") or "").strip().lower()
        if hint == "top":
            if not all(blocks[k].type == "banner" for k in range(idx)):
                errors.append(
                    f"협찬 배너({bn['banner_ref']})는 캠페인 안내 기준 최상단(position_hint='top') 배치 대상이지만 "
                    f"현재 {idx + 1}번 블록에 있습니다. 이미지 파일명('_footer' 등)에 현혹되지 말고 "
                    "blocks[0](sponsored 직후)에 배치하세요."
                )
        elif hint == "bottom":
            if last_quote >= 0:
                ok_bottom = idx > last_quote
            else:
                ok_bottom = all(b.type in ("banner", "text", "link", "divider") for b in blocks[idx + 1 :])
            if not ok_bottom:
                target_note = "마무리 상자(quote) 뒤" if last_quote >= 0 else "글 맨 끝"
                errors.append(
                    f"협찬 배너({bn['banner_ref']})는 캠페인 안내 기준 하단(position_hint='bottom') 배치 대상이지만 "
                    f"현재 {idx + 1}번 블록에 있습니다. {target_note}에 배치하세요."
                )
    return errors


async def write_post(
    title: str,
    blocks: list[Block],
    tags: list[str] | None = None,
    main_keyword: str | None = None,
    hook_pattern: OpeningType | None = None,
    sponsored: str | None = None,
    dry_run: bool = False,
    force: bool = False,
    review_seconds: int = 5,
    packet_id: str | None = None,
    critical_edits: list[CriticalEdit] | None = None,
    ctx: Context | None = None,
) -> list:
    """네이버 블로그 에디터에 제목과 블록을 순서대로 입력하고 임시저장합니다. 발행은 하지 않습니다(코드에서 차단).

    - 먼저 get_style_guide를 호출해야 합니다(최근 게시물을 읽지 않았으면 거부합니다).
    - 장소 글은 장소마다 place_reviews를 먼저 호출해야 합니다(24시간 안의 기록이 없으면 거부, 읽기 실패 기록이면 안내만).
    - critical_edits(gemini 모드): Gemini 원고에서 Claude가 바꾸거나 새로 쓴 줄과 사유. 사유는 치명 항목(타인 문장, 사실 오류, 촬영 시각 추정,
      메타 문구, 협찬 표기, 저장 거부 규칙, 사용자 요청)만 됩니다. 경미한 경고(문체, 줄 길이, 이모지, 제목 길이, 도입 유형 등)는 고치지 않고 그대로 저장합니다.
      사유 없이 바뀐 줄이 있거나 치명 항목이 남아 있으면 실제 저장을 거부합니다(dry_run의 draft_review에 표시).
    - packet_id: prepare_writing_packet의 packet_id. get_style_guide의 draft_writer가 gemini면 필수입니다. 그 묶음의 Gemini 문안이
      ready였거나, failed 뒤 read_writing_packet으로 모든 쪽을 읽었을 때만 받습니다(Claude가 Gemini 단계를 건너뛰면 거부).
    - 맛 평가, 외관 후기, 분위기 감상, 느낀 점, 추천 여부 같은 주관 평가와 사진 속 음식의 이름과 설명은 쓰지 말고
      fill 블록(topic, suggestions 2~3개, 음식은 정식 메뉴명)을 넣습니다.
      '[이 부분에 직접 입력하시기 바랍니다]' 아래에 추천 문구 3줄이 머리말 없이 들어갑니다.
    - text는 한 줄 한 호흡(15~28자)으로 \\n을 넣어 쓰고, 생각이 바뀌는 곳에 빈 줄을 둡니다. 32자가 넘는 줄은 자동으로 나눕니다.
      본문은 TEXT_ALIGN(기본 가운데) 정렬로 들어갑니다.
    - subtitle은 인용구로(style로 모양 선택, 기본 세로선), divider는 구분선으로, place는 지도 첨부로 들어갑니다. place는 find_place의 place_block(place_id 포함)을 그대로 씁니다.
    - quote는 글 맨 끝 마무리 상자입니다(말풍선, 포스트잇, 프레임). 추천 상황 한 줄과 댓글, 공감, 이웃추가 같은 참여 문구를 2~4줄로 씁니다.
    - link는 모든 글 하단에 같은 카테고리(도메인) 내 내 블로그 다른 발행글 1개를 붙이는 카드입니다(my_post_links의 url, 0건이면 생략). 바로 앞 text에
      my_post_links의 intro_text(고정 4줄)를 그대로 둡니다. 주소 줄 아래에 지도처럼 미리보기 카드가 들어갑니다.
    - 사진과 영상은 scan_media의 order(촬영 시각) 순서대로 넣습니다. 첫 사진(대표 사진)만 예외입니다.
      사진 수는 스스로 줄이지 않습니다(흐린 사진, 거의 같은 사진, 개인정보 사진만 빼고 보고). 서버에 장수 제한은 없습니다.
    - gallery는 사진 여러 장을 한 블록으로 넣습니다. layout은 strip(나란히 2~3장, 개별 사진을 옆으로 붙여 크기 조절 가능)과 slide(슬라이드, 4장 이상) 중(콜라주는 쓰지 않음)
      작성자가 고릅니다. 사진 이름 묶음(photo_groups), 글 유형(post_kind), 같은 장소 리뷰·내 글·최신 경향의 photo_layout을 보고
      가독성 있게 정합니다(스타일 가이드 4-6절). dry_run의 layout_preview로 모바일 화면 순서를 확인하고 고친 뒤 저장합니다.
    - video는 폴더의 영상 파일을 그대로 올립니다(위치 정보 제거). 폴더에 영상이 여러 개면 사용자에게 고르게 한 뒤
      고른 영상만 user_selected=true로 넣습니다. 영상 업로드는 크기에 따라 시간이 걸립니다.
    - sponsored: 협찬이면 명확한 대가성 표기 문구를 넣습니다(본문 맨 첫 블록으로 항상 최우선 입력). 제목에는 '[협찬]'을 붙이지 않고,
      '내돈내산'은 쓸 수 없습니다(누락된 협찬 표기·'내돈내산' 제목은 저장 거부). banner 블록은 sponsored 텍스트 표기를 대체하지 않으며,
      상단 배너는 blocks[0](sponsored 직후), 하단 배너는 마무리 상자(quote) 뒤에 둡니다.
      banner_ref를 넘기면 HEADLESS=false(기본)에서 로컬 파일 업로드가 아니라 클립보드 붙여넣기(clipboard_paste)로 원본 외부 추적 img src와 링크를 그대로 유지합니다(path는 사용자가 이미지 파일을 직접 준 백업 업로드용).
    - tags: 최소 10개~최대 30개(네이버 한도). 식당명·위치·커플데이트·핵심 메뉴 등 검색 노출에 유리한 태그를 본문 끝에 #태그로 넣습니다.
    - main_keyword, hook_pattern(도입 유형): 최근 글과 겹치는지 비교하는 데 쓰고, 기록에도 남깁니다. 항상 채웁니다.
    - dry_run=true: 브라우저 없이 정리 결과와 경고(lint, 겹침)만 돌려줍니다. 먼저 한 번 호출하세요.
    - 검증은 저장 직전 텍스트 대조 1회입니다. 불일치가 있어도 저장하고 보고만 합니다. 재시도는 사용자에게 먼저 묻습니다.
    - 실제 저장은 접수 즉시 job_id를 반환합니다(성공 아님). draft_status(job_id, wait_seconds=10)로 완료까지 조회하세요.
      응답을 놓쳤으면 write_post를 다시 호출하지 말고 draft_status()로 확인합니다. review_seconds는 저장 후 창을 열어 두는 시간입니다.
    """
    title = formatting.clean_line(title)
    if not title:
        raise ValueError("제목이 비어 있습니다.")
    if not blocks:
        raise ValueError("본문 블록이 비어 있습니다.")
    digest = _digest(title, blocks)
    if not dry_run:
        active = draft_jobs.running(digest)
        if active:
            return [json.dumps(active.snapshot(), ensure_ascii=False)]
    if any(b.type in ("image", "gallery") for b in blocks) and not any(b.type == "fill" for b in blocks):
        raise ValueError("사진 글에 직접 입력 자리(fill)가 없습니다. 맛, 분위기, 느낀 점, 추천처럼 사진으로 알 수 없는 내용은 "
                         "본문에 추정해 쓰지 말고 fill(직접 입력 자리 + 추천 문구 2~3개)로 넣으세요. 장소·소제목 구역마다 하나 이상이 기본입니다.")
    _require_recent_style_sync()
    writer, base = _require_writer(packet_id)
    packet_obj = writing_packet.get(packet_id) if packet_id else None
    packet_is_sponsored = bool(packet_obj and packet_obj.is_sponsored)
    has_banner = any(b.type == "banner" for b in blocks)
    effective_is_sponsored = packet_is_sponsored or has_banner
    if (effective_is_sponsored or formatting.SPONSOR_PREFIX.match(title)) and not (sponsored and sponsored.strip()):
        raise ValueError("협찬 글은 본문 첫 블록 협찬 표기(sponsored)가 필수입니다(banner 블록으로 대체할 수 없습니다).")
    place_notes = _require_place_reviews(blocks)
    draft_check = None
    if base is not None:   # Gemini 원고 대비 Claude 수정 범위와 남은 치명 항목
        dumped_blocks = [b.model_dump() for b in blocks]
        edits = [e.model_dump() for e in (critical_edits or [])]
        packet_names = packet_obj.place_names if packet_obj is not None else ()
        names = draft_review.place_names(dumped_blocks, packet_names)
        draft_check = {
            "edit_report": draft_review.edit_report(base["title"], base["blocks"], title, dumped_blocks, edits),
            "critical": await asyncio.to_thread(
                draft_review.critical_issues, title, dumped_blocks, names, sponsored=sponsored, is_sponsored=effective_is_sponsored
            ),
        }

    args = (title, blocks, tags, main_keyword, hook_pattern, sponsored, review_seconds, place_notes)
    if dry_run:
        await _progress(ctx, 0, 1, "미디어와 문구 점검")
        plan = {"writer": writer, **await _process(*args, job=None)}
        if draft_check is not None:
            plan["draft_review"] = {**draft_check, "rule": "경미한 경고는 고치지 않고 저장합니다. 치명 항목만 고치고, 바꾼 줄은 critical_edits에 사유와 함께 적습니다."}
        await _progress(ctx, 1, 1, "점검 완료")
        head = ("검증 통과 (dry_run, 브라우저는 열지 않았습니다). gemini 원고입니다: 경미한 경고(lint_warnings, overlap_warnings)는 고치지 않고 "
                "draft_review의 치명 항목만 고친 뒤 critical_edits에 사유를 적으세요." if draft_check is not None else
                "검증 통과 (dry_run, 브라우저는 열지 않았습니다). lint_warnings와 overlap_warnings를 확인하고 고치세요.")
        return [head,
                json.dumps(plan, ensure_ascii=False, indent=1)]

    if draft_check is not None:
        report = draft_check["edit_report"]
        if report["unexplained"]:
            raise ValueError(f"Gemini 원고에서 사유 없이 바꾸거나 새로 쓴 줄이 {len(report['unexplained'])}개 있습니다: {report['unexplained'][:5]}. "
                             "경미한 경고는 고치지 않고 Gemini 원고 그대로 둡니다. 치명 항목을 고친 줄이면 critical_edits에 사유와 함께 적으세요.")
        if draft_check["critical"]:
            raise ValueError(f"치명 항목이 남아 있습니다: {[(c['reason'], c['line'][:30]) for c in draft_check['critical'][:5]]}. "
                             "이 줄만 고치고 critical_edits에 사유와 함께 적은 뒤 다시 저장하세요.")
        log.info("Gemini 원고 대비 Claude 수정: 바뀐 줄 %d, 지운 줄 %d, 유지 %d, 사유 %s", report["changed"], report["removed"], report["kept"],
                 sorted({e["reason"] for e in report["edits"]}))
    meta = formatting.meta_lines([b.model_dump() for b in blocks])
    if meta:
        raise ValueError(f"본문에 독자에게 필요 없는 줄이 {len(meta)}개 있습니다(사진·배치 설명이나 작업 과정): {meta[:5]}. "
                         "이 줄들을 지우고 다시 저장하세요. 사진만으로 충분한 자리는 글을 쓰지 않습니다.")
    if formatting.sponsor_self_paid_title(title, sponsored, is_sponsored=effective_is_sponsored):
        raise ValueError("협찬 글 제목에 '내돈내산'을 쓸 수 없습니다(법적 표기 위반). 협찬 표기는 본문 첫 블록(sponsored)에 둡니다.")
    if formatting.tags_over_limit(tags):
        raise ValueError(f"네이버 블로그 태그는 최대 {formatting.TAG_MAX}개까지입니다(현재 {len(tags or [])}개). 10~30개 사이로 맞춰 주세요.")
    # 만료·잘못된 banner_ref나 비허용 link_url, position_hint 위치 불일치는 백그라운드 접수 전에 즉시 거부합니다.
    resolved_banners = await _resolve_banners(blocks)
    banner_pos_errors = _banner_position_errors(blocks, resolved_banners)
    if banner_pos_errors:
        raise ValueError(" ".join(banner_pos_errors))
    used = history.drafts_today()
    if used >= config.DAILY_DRAFT_LIMIT:
        raise RuntimeError(f"오늘 임시저장 {used}건으로 하루 한도({config.DAILY_DRAFT_LIMIT}건)에 도달했습니다.")
    dup = history.recent_duplicate(digest)
    if dup and not force:
        raise RuntimeError(f"{dup['time']}에 같은 내용을 이미 임시저장했거나 저장 미확인입니다. "
                           "네이버 '저장' 목록 확인 후 정말 다시 하려면 force=true로 호출하세요.")

    async def work(job: draft_jobs.DraftJob) -> None:
        await _process(*args, job=job)

    # 중복/한도 확인부터 작업 등록까지 await가 없어 동시 호출에도 두 번 접수되지 않습니다.
    job = draft_jobs.start(title, digest, work)
    claude_edits = {k: draft_check["edit_report"][k] for k in ("changed", "removed", "kept")} if draft_check else None
    return [json.dumps({**job.snapshot(), "writer": writer, "claude_edits": claude_edits, "message": "임시저장 작업을 접수했습니다. 아직 저장 성공이 아닙니다. "
                        "draft_status(job_id, wait_seconds=10)로 확인하세요."}, ensure_ascii=False)]


async def _process(title: str, blocks: list[Block], tags: list[str] | None, main_keyword: str | None,
                   hook_pattern: OpeningType | None, sponsored: str | None, review_seconds: int,
                   place_notes: list[str], job: draft_jobs.DraftJob | None) -> dict | None:
    total = len(blocks) + 4
    if job:
        job.progress(0, total, "미디어 준비")
    uploads, videos, galleries = await asyncio.to_thread(_media_inputs, blocks)
    banners = await _resolve_banners(blocks)
    # 그룹사진은 첫 사진의 자리로 순서를 봅니다(묶음 안은 파일 번호순).
    media_in_order = [(uploads.get(i) or videos.get(i) or galleries[i][0]) for i in sorted(set(uploads) | set(videos) | set(galleries))]
    order_warnings = await asyncio.to_thread(_photo_order_warnings, media_in_order) + _group_order_warnings(galleries)
    for i, src in list(uploads.items()):
        uploads[i] = await asyncio.to_thread(media.prepare_for_upload, src)
    for i, files in list(galleries.items()):
        galleries[i] = [await asyncio.to_thread(media.prepare_for_upload, f) for f in files]
    for i, src in list(videos.items()):
        videos[i] = await asyncio.to_thread(media.prepare_video_for_upload, src)

    # 텍스트 정리
    paragraphs: dict[int, list[list[str]]] = {
        i: formatting.to_paragraphs(b.text or "") if b.type == "text" else formatting.fill_paragraphs(b.suggestions)
        for i, b in enumerate(blocks) if b.type in TEXTLIKE
    }
    sponsor_paras = formatting.to_paragraphs(sponsored, keep=True) if sponsored else []
    dumped = [b.model_dump() for b in blocks]
    effective_kw = (main_keyword or "").strip() or formatting.infer_keyword(title, dumped)
    warnings = (
        formatting.lint(title, dumped, tags, sponsored, main_keyword=effective_kw)
        + order_warnings
        + _banner_position_errors(blocks, banners)
    )
    to_fill = formatting.count_placeholders(title, dumped)
    subtitles = [formatting.clean_line(b.text or "") for b in blocks if b.type == "subtitle"]
    body_text = "\n".join(
        [ln for p in sponsor_paras for ln in p]
        + [formatting.visible(ln) for i, b in enumerate(blocks) if b.type == "text" for p in paragraphs[i] for ln in p]
    )
    # 추천 문구도 다른 사람 리뷰 문장을 그대로 옮기지 않았는지 겹침 검사에 넣습니다(저장 기록에는 본문만 남김).
    suggestion_text = "\n".join(s for b in blocks if b.type == "fill" for s in (b.suggestions or []))
    place_names = draft_review.place_names(dumped)
    overlaps = await asyncio.to_thread(archive.overlap_warnings, title, main_keyword, hook_pattern, subtitles, body_text + "\n" + suggestion_text,
                                 place_names)

    plan = {
        "title": title,
        "sponsored": sponsored,
        "blocks": [
            {"type": b.type,
             **({"paragraphs": ["\n".join(p) for p in paragraphs[i]]} if b.type in TEXTLIKE else {}),
             **({"topic": b.topic} if b.type == "fill" else {}),
             **({"text": b.text, "style": b.style or config.SUBTITLE_STYLE} if b.type == "subtitle" else {}),
             **({"lines": _quote_lines(b), "style": b.style or CLOSING_STYLES[0]} if b.type == "quote" else {}),
             **({"file": str(uploads[i]), "caption": b.caption} if b.type == "image" else {}),
             **({"files": [str(f) for f in galleries[i]], "layout": b.layout} if b.type == "gallery" else {}),
             **({"file": str(videos[i]), "video_title": (b.video_title or title)[:40]} if b.type == "video" else {}),
             **({"query": b.query, "address": b.address} if b.type == "place" else {}),
             **({"url": b.url} if b.type == "link" else {}),
             **({"banner_ref": banners[i]["banner_ref"], "mode": banners[i]["mode"], "link_url": banners[i]["link_url"],
                 "alt_text": banners[i]["alt_text"],
                 **({"file": str(banners[i]["image_path"])} if banners[i]["image_path"] else {})} if b.type == "banner" else {})}
            for i, b in enumerate(blocks)
        ],
        "tags": tags or [],
        "align": config.TEXT_ALIGN,
        "main_keyword": main_keyword,
        "hook_pattern": hook_pattern,
        "to_fill_before_publish": to_fill,
        "style_sync_topic": blog_reader.load_cache().get("topic"),
        "compared_with": [f"{p['source']}: {p.get('title')}" for p in archive.comparison_posts()],
        **formatting.layout_preview(dumped),
        "lint_warnings": warnings,
        "overlap_warnings": overlaps,
        "place_review_notes": place_notes,
    }
    if job is None:
        return plan

    notes: list[str] = list(place_notes)
    expected: list[str] = [title]
    counts = {"image": 0, "video": 0, "subtitle": 0, "divider": 0, "place": 0, "link": 0}
    layout: list[str] = []

    async with browser_session() as (_ctx, page):
        step = "글쓰기 페이지 열기"
        try:
            job.progress(0, total, step)
            frame = await editor.open_editor(page)
            if any("작성 중인" in c for c in editor.LAST_OPEN_CLOSED):
                notes.append("글쓰기 화면에 저장하지 않고 편집하다 만 내용이 있다는 창이 떠서 '취소'를 누르고 새 글로 시작했습니다. "
                             "네이버 '저장' 목록의 임시저장 글은 그대로 있고, 이 글은 따로 저장됩니다.")
            step = "제목 입력"
            await editor.set_title(frame, title)
            step = "본문 시작 위치 클릭"
            await editor.focus_body_start(frame)
            if sponsor_paras:
                step = "협찬 표기 입력"
                await editor.write_paragraphs(frame, sponsor_paras, align=config.TEXT_ALIGN)
                expected += [ln for p in sponsor_paras for ln in p]
                layout.append("text")
            prev: str | None = None
            for idx, b in enumerate(blocks):
                step = f"{idx + 1}번 블록({b.type})"
                log.info("write_post: %s", step)
                job.progress(idx + 1, total, f"{step} 입력 중")
                await editor.dismiss_popups(frame)
                if prev in NON_TEXT or prev == "link":
                    await editor.move_to_end(frame)
                if b.type in NON_TEXT:
                    await editor.prepare_block_slot(frame)  # 블록 아래에 들어갈 빈 문단을 미리 만듦
                if b.type in TEXTLIKE:
                    await editor.write_paragraphs(frame, paragraphs[idx], align=config.TEXT_ALIGN)
                    expected += [formatting.visible(ln) for p in paragraphs[idx] for ln in p]
                elif b.type == "quote":
                    qlines = _quote_lines(b)
                    await editor.insert_quote(frame, qlines, style=b.style or CLOSING_STYLES[0])
                    expected += [formatting.visible(x) for x in qlines]
                    counts["subtitle"] += 1
                elif b.type == "subtitle":
                    await editor.insert_subtitle(frame, formatting.clean_line(b.text or ""), style=b.style or config.SUBTITLE_STYLE)
                    expected.append(b.text or "")
                    counts["subtitle"] += 1
                elif b.type == "divider":
                    await editor.insert_divider(frame)
                    counts["divider"] += 1
                elif b.type == "image":
                    await editor.insert_image(frame, uploads[idx], caption=formatting.clean_line(b.caption) if b.caption else None)
                    counts["image"] += 1
                    if b.caption:
                        expected.append(b.caption)
                elif b.type == "gallery":
                    step = f"{idx + 1}번 블록(gallery {len(galleries[idx])}장, 업로드 중)"
                    if b.layout == "strip":
                        await editor.insert_strip(frame, galleries[idx])
                    else:
                        await editor.insert_gallery(frame, galleries[idx], layout=b.layout or "slide")
                    counts["image"] += 1   # 나란히(se-imageStrip)와 그룹사진(se-imageGroup)은 에디터에서 사진 블록 하나입니다
                elif b.type == "video":
                    step = f"{idx + 1}번 블록(video, 업로드 중)"
                    await editor.insert_video(frame, videos[idx], title=formatting.clean_line(b.video_title or title))
                    counts["video"] += 1
                elif b.type == "place":
                    try:
                        picked = await editor.insert_place(frame, b.query or "", address=b.address)
                        counts["place"] += 1
                        if picked.get("note"):
                            notes.append(f"장소: {picked['note']}")
                        if b.address and not picked["address_matched"]:
                            notes.append(f"장소 '{b.query}': 주소가 같은 검색 결과가 없어 첫 결과('{picked['picked']}')를 넣었습니다. 발행 전에 확인하세요.")
                    except editor.EditorError as e:
                        notes.append(f"장소 '{b.query}' 첨부 실패: {e}. 자리 표시 문구를 넣었습니다. 발행 전에 직접 지도를 넣으세요.")
                        await editor.move_to_end(frame)
                        line = f"📍 {b.query}" + (f" ({b.address})" if b.address else "")
                        await editor.write_paragraphs(frame, [[line]], align=config.TEXT_ALIGN)
                        expected.append(line)
                        b = Block(type="text", text=line)
                elif b.type == "link":
                    made = await editor.insert_link(frame, b.url or "")
                    expected.append(b.url or "")
                    layout.append("text")  # 카드 위에 남는 주소 줄
                    if made:
                        counts["link"] += 1
                    else:
                        notes.append(f"링크 '{b.url}': 미리보기 카드가 만들어지지 않아 주소 줄(누를 수 있는 링크)만 남았습니다.")
                        b = Block(type="text", text=b.url or "")
                elif b.type == "banner":
                    bn = banners[idx]
                    bn_res = await editor.insert_banner(
                        frame,
                        mode=bn["mode"],
                        image_url=bn["image_url"],
                        link_url=bn["link_url"],
                        alt_text=bn["alt_text"],
                        image_path=bn["image_path"],
                    )
                    counts["image"] += 1
                    if bn_res["method"] == "clipboard_paste":
                        notes.append("협찬 배너를 붙여넣기 방식으로 입력해 클립보드에 배너 HTML이 남아 있을 수 있습니다.")
                    elif bn["banner_ref"]:
                        notes.append("협찬 배너를 업로드+링크 방식으로 입력했습니다(HEADLESS 모드). 외부 트래킹 이미지 URL 검수가 필요한 경우 발행 전 확인해 주세요.")
                if b.type in NON_TEXT:
                    await editor.ensure_text_after(frame, f"{idx + 1}번 블록({b.type})")
                prev = "text" if b.type in TEXTLIKE else "subtitle" if b.type == "quote" else "image" if b.type in ("gallery", "banner") else b.type
                layout.append(prev)
                await editor.dismiss_popups(frame)
            if tags:
                step = "본문 해시태그 입력"
                await editor.write_hashtags(frame, tags)
                layout.append("text")  # 태그는 본문 끝 문단으로 들어갑니다(마무리 상자 뒤에 오면 별도 문단)
            step = "텍스트 검증"
            job.progress(total - 2, total, step)
            check = await editor.verify_text(frame, expected, counts, layout=layout)
            step = "임시저장"
            job.progress(total - 1, total, step)
            await editor.dismiss_popups(frame)
            job.before_save()
            saved = await editor.save_draft(frame)
            if saved["confirmed"]:
                result = {
                    "ok": True,
                    "saved_confirmed": True,
                    "save_signal": saved["signal"],
                    "message": "임시저장했습니다. 평소 쓰는 브라우저에서 글쓰기 화면의 '저장' 목록을 열어 확인하고, "
                               "직접 입력할 자리를 채운 뒤 카테고리를 고르고 직접 발행하세요.",
                }
            else:
                result = {
                    "ok": False,
                    "saved_confirmed": False,
                    "save_signal": saved["signal"],
                    "message": "저장 버튼은 눌렀지만 저장 완료를 확인하지 못했습니다. 사용자가 글쓰기 화면의 '저장' 목록에서 "
                               "글이 있는지 직접 확인해야 합니다. 확인 전에는 다시 시도하지 마세요(중복 저장 위험).",
                }
            result.update({"verify": check, "to_fill_before_publish": to_fill, "notes": notes})
            if to_fill["직접_입력"] or to_fill["확인필요"]:
                topics = [b.topic for b in blocks if b.type == "fill" and b.topic]
                result["user_todo"] = (f"임시저장 글에서 '{formatting.PLACEHOLDER}' {to_fill['직접_입력']}곳을 직접 쓰고"
                                       + (f"({', '.join(topics)})" if topics else "")
                                       + f", 그 아래 추천 문구 {to_fill['추천_문구_줄']}줄은 골라 고쳐 쓰거나 지우고, "
                                       f"[[확인필요]] {to_fill['확인필요']}곳을 확인해 고친 뒤 발행하세요.")
            if not check["ok"]:
                result["next"] = "검증에서 불일치가 있습니다. 자동으로 다시 시도하지 않습니다. 사용자에게 결과를 보여 주고 재시도 여부를 물으세요."
            if saved["confirmed"]:
                try:
                    archive.save({"title": title, "main_keyword": main_keyword, "hook_pattern": hook_pattern,
                                  "subtitles": subtitles, "tags": tags or [], "body": body_text})
                except OSError as e:
                    notes.append(f"임시저장은 확인했지만 겹침 비교용 기록을 쓰지 못했습니다: {e}")
            if overlaps:
                result["overlap_warnings"] = overlaps
            job.progress(total, total, "저장 확인" if saved["confirmed"] else "저장 미확인")
            job.finish("saved" if saved["confirmed"] else "unconfirmed", result)
            if review_seconds > 0:
                await page.wait_for_timeout(min(review_seconds, 600) * 1000)
        except NotLoggedInError as e:
            job.finish("failed", {"ok": False, "message": f"FAILED: {e}"})
        except editor.PublishBlockedError as e:
            log.error("발행 차단: %s", e)
            job.finish("failed", {"ok": False, "message": f"FAILED at step '{step}': {e} 작업을 중단했습니다. 이 동작은 우회하지 마세요."})
        except Exception as e:
            log.exception("write_post 실패 (%s)", step)
            if job.finished.is_set():  # 저장 확인 후 창을 일찍 닫아도 결과를 바꾸지 않습니다.
                return None
            shot_path = config.ERROR_DIR / f"error_{time.strftime('%Y%m%d_%H%M%S')}.png"
            shot: bytes | None = None
            try:
                shot = await page.screenshot(path=str(shot_path))
            except Exception:
                shot_path = None  # type: ignore[assignment]
            job.step = step
            if shot and config.RETURN_ERROR_SCREENSHOT:
                job.screenshot = shot
            job.finish("unconfirmed" if job.save_attempted else "failed", {"ok": False, "saved_confirmed": False, "message":
                f"FAILED at step '{step}': {e}\n"
                f"스크린샷 파일: {shot_path}\n"
                "같은 요청을 바로 반복하지 마세요. 에디터에 작성 중인 내용이 남았을 수 있으니 사용자가 확인해야 합니다. "
                "셀렉터 문제로 보이면 inspect_editor로 진단하세요."})
    return None
