"""협찬 사이트·플랫폼을 언급한 공개 네이버 블로그 글 분석.

협찬 글 작성 전 같은 체험단·협찬 플랫폼을 언급한 공개 블로그 최대 SPONSOR_REVIEWS_LIMIT편을
화면에 보이는 브라우저로 천천히 읽어 구성·분량·소제목·협찬 표기 위치·제목 패턴만 요약합니다.
- 본문 문장은 반환하지 않고 NBW_HOME/sponsor_reviews/에 24시간만 보관해 겹침 검사에만 씁니다(글 주소 미저장).
- 24시간 만료 삭제와 겹침 로드는 core/analysis/place_reviews.py의 일반화 함수를 그대로 재사용합니다.
- READ_OTHER_BLOGS=false면 읽지 않습니다.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

from playwright.async_api import Page

from naver_blog_writer.core.writing import formatting

from ... import config
from . import place_reviews, post_analysis

log = logging.getLogger(__name__)

SEARCH_URL = ("https://section.blog.naver.com/ajax/SearchList.naver"
              "?countPerPage=15&currentPage=1&keyword={query}&orderBy=sim&type=post")
SEARCH_REFERER = "https://section.blog.naver.com/Search/Post.naver"

_HTML_TAG = re.compile(r"<[^>]+>")
_BARE_DOMAIN = re.compile(r"\b(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|co\.kr|kr|org|io|me|shop|store)(?:/[^\s\"'`<>)\]]*)?", re.I)


def cache_dir() -> Path:
    d = config.HOME / "sponsor_reviews"
    d.mkdir(parents=True, exist_ok=True)
    return d


def strip_domains(value: Any) -> Any:
    """스킴 없는 도메인(예: revu.net)까지 제거해 패킷의 URL 검사와 충돌하지 않게 합니다."""
    if isinstance(value, str):
        return _BARE_DOMAIN.sub("[사이트]", value)
    if isinstance(value, list):
        return [strip_domains(v) for v in value]
    if isinstance(value, dict):
        return {k: strip_domains(v) for k, v in value.items() if k != "url"}
    return value


def _json(text: str) -> Any:
    return json.loads(re.sub(r"^\)\]\}',?\s*", "", text))


async def list_sponsor_posts(page: Page, query: str, limit: int) -> list[dict[str, Any]]:
    """네이버 블로그 공개 검색 결과에서 블로그당 1편씩 최대 limit편의 (blog_id, log_no, title) 목록을 뽑습니다."""
    r = await page.context.request.get(
        SEARCH_URL.format(query=quote_plus(query)),
        headers={"Referer": SEARCH_REFERER},
        timeout=15000,
    )
    if not r.ok:
        raise RuntimeError(f"네이버 블로그 검색 응답 {r.status}")
    data = _json(await r.text())
    rows = (data.get("result") or {}).get("searchList") if isinstance(data, dict) else None
    if rows is None and isinstance(data, dict):
        rows = data.get("searchList")
    if not isinstance(rows, list):
        raise RuntimeError("검색 결과 형식이 예상과 다릅니다.")
    out: list[dict[str, Any]] = []
    seen_blogs: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        bid = str(row.get("domainIdOrBlogId") or row.get("blogId") or "").strip()
        log_no = str(row.get("logNo") or "").strip()
        if not bid or not log_no or bid in seen_blogs or (config.BLOG_ID and bid == config.BLOG_ID):
            continue
        seen_blogs.add(bid)
        title = _HTML_TAG.sub("", str(row.get("title") or "")).strip()
        out.append({"blog_id": bid, "log_no": log_no, "title": title})
        if len(out) >= limit:
            break
    return out


def _disclosure_position(body_lines: list[str]) -> str:
    """협찬 표기 문구가 본문 앞·중간·끝 중 어디에 있는지 위치만 분류합니다."""
    if not body_lines:
        return "none"
    hits = [i for i, ln in enumerate(body_lines) if any(w in ln for w in formatting.SPONSOR_WORDS)]
    if not hits:
        return "none"
    ratio = hits[0] / max(len(body_lines), 1)
    if ratio <= 0.25:
        return "front"
    if ratio >= 0.75:
        return "back"
    return "middle"


def summarize(platform: str, topic: str, posts: list[dict[str, Any]]) -> dict[str, Any]:
    """본문 문장과 글 주소 없이 협찬 글의 구성·형식·표기 위치 패턴만 요약합니다."""
    stats = [p["analysis"] for p in posts]
    agg = post_analysis.aggregate(stats)
    n = len(posts)
    positions = {"front": 0, "middle": 0, "back": 0, "none": 0}
    title_tagged = 0
    for p in posts:
        positions[_disclosure_position(p["analysis"].get("body_lines", []))] += 1
        if re.search(r"\[(협찬|광고|제공)\]|협찬", p.get("title", "")):
            title_tagged += 1
    return {
        "platform": platform,
        "topic": topic,
        "posts_read": n,
        "rules": [
            "참고한 협찬 글의 문장, 제목, 소제목을 그대로 쓰거나 바꿔 쓰지 않는다. write_post가 겹침을 검사한다.",
            "이 글의 제목에는 '[협찬]'을 붙이지 않고(사용자 직접 요청 시 예외) 실제 네이버 검색 어순 핵심 키워드와 클릭하고 싶은 경험·이득 후킹을 자연스럽게 섞는다(업체 지정 키워드만 기계 나열 금지). 협찬 표기는 sponsored 문구로 본문 맨 첫 블록에 반드시 넣는다.",
            "협찬 글 제목에 '내돈내산' 표현은 절대 쓰지 않는다(저장 거부).",
        ],
        "format_summary": agg,
        "photo_layout": post_analysis.layout_text(agg.get("photo_layout", {})),
        "disclosure_position": positions,
        "title_sponsor_marked": f"{title_tagged}/{n}" if n else "0/0",
        "samples": [{
            "title": p["title"],
            "chars": p["analysis"]["chars"],
            "images": p["analysis"]["images"],
            "subtitles": p["analysis"]["subtitles"][:8],
            "place_position": p["analysis"]["place_position"],
            "disclosure_position": _disclosure_position(p["analysis"].get("body_lines", [])),
            "tone": p["analysis"]["tone"],
        } for p in posts],
    }


def _save_for_overlap(platform: str, topic: str, posts: list[dict[str, Any]]) -> Path:
    """겹침 검사용 본문 줄을 NBW_HOME/sponsor_reviews/에 24시간 보관합니다(글 주소 미저장)."""
    folder = cache_dir()
    place_reviews.purge_expired(folder)
    key = hashlib.sha256(f"{platform}|{topic}".encode()).hexdigest()[:12]
    path = folder / f"sponsor_{key}.json"
    data = {
        "platform": platform,
        "topic": topic,
        "analyzed_ts": time.time(),
        "posts": [{
            "title": p["title"],
            "subtitles": p["analysis"]["subtitles"],
            "body": "\n".join(p["analysis"]["body_lines"]),
        } for p in posts],
    }
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


async def analyze_platform(page: Page, platform: str, topic: str = "", limit: int | None = None) -> dict[str, Any]:
    platform_clean = platform.strip()
    if not platform_clean:
        raise ValueError("협찬 사이트·플랫폼 이름(platform)을 입력하세요.")
    topic_clean = topic.strip()
    limit = limit or config.SPONSOR_REVIEWS_LIMIT
    query_parts = [platform_clean]
    if "협찬" not in platform_clean and "체험단" not in platform_clean:
        query_parts.append("협찬")
    if topic_clean:
        query_parts.append(topic_clean)
    query = " ".join(query_parts)

    listed = await list_sponsor_posts(page, query, limit)
    posts: list[dict[str, Any]] = []
    errors: list[str] = []
    for item in listed:
        if len(posts) >= limit:
            break
        try:
            a = await post_analysis.read_post(page, item["blog_id"], item["log_no"])
        except Exception as e:
            errors.append(f"{item['title'][:30] or item['log_no']}: {str(e).splitlines()[0][:80]}")
            continue
        if a is None:
            continue
        posts.append({**item, "analysis": a})
    _save_for_overlap(platform_clean, topic_clean, posts)
    out = summarize(platform_clean, topic_clean, posts)
    out["query"] = query
    out["listed"] = len(listed)
    if errors:
        out["errors"] = errors[:5]
    if not posts:
        out["note"] = f"'{query}'로 읽을 수 있는 공개 블로그 글을 찾지 못했습니다. 기본 협찬 규칙만 따릅니다."
    return out
