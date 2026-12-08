"""my_post_links: 글 끝에 넣을 같은 카테고리 내 블로그 다른 글 목록(제목, 주소, 카테고리)과 고정 추천 안내 문구."""

from __future__ import annotations

from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import blog_reader
from naver_blog_writer.core.editor.browser import browser_session
from naver_blog_writer.core.writing import formatting, writing_sources

from ... import config

ANNOTATIONS = ToolAnnotations(title="내 블로그 글 링크 목록", readOnlyHint=True, openWorldHint=True)
_TOPIC_CANDIDATE_MAX = 5


def _to_post(it: dict) -> dict:
    return {
        "title": it["title"],
        "url": f"https://blog.naver.com/{config.BLOG_ID}/{it['log_no']}",
        "category": it.get("category") or "",
        "date": it.get("date") or "",
    }


async def my_post_links(limit: int = 30, guide_ref: str | None = None, topic: str | None = None) -> dict:
    """모든 블로그 글 하단에 같은 카테고리(도메인)의 내 다른 발행글 1개를 추천 링크로 넣기 위해 호출합니다.

    - topic(맛집, 카페, 여행, 해외여행, 데이트, 쇼핑, 결혼준비, 취업준비)을 넘기면 같은 카테고리 발행글만 최신순으로 추려
      최대 5개 후보와 최우선 추천 1건(recommended_post), 고정 안내 문구(intro_text)를 돌려줍니다.
    - topic을 비우면 다른 카테고리 글이 잘못 추천되지 않도록 recommended_post=None을 반환합니다(반드시 topic 지정).
    - 같은 카테고리 발행글이 0건(matched_count=0)이거나 미지원 topic이면 다른 카테고리로 대체하지 않고 하단 추천 링크를 생략합니다.
    - 이번에 작성하는 글과 같은 장소·제목의 글이 recommended_post에 겹치면 후보 중 그다음 글을 고르되, 링크는 항상 1개만 넣습니다.
    - 하단 배치 순서: 마무리 상자(quote) → (하단 협찬 배너가 있으면 banner) → 고정 안내 문구(text, intro_text 그대로) → link 1개.
    """
    if not config.BLOG_ID:
        raise ValueError("NAVER_BLOG_ID가 비어 있습니다.")
    limit = max(1, min(limit, 50))
    async with browser_session() as (_ctx, page):
        items = await blog_reader.list_recent(page, config.BLOG_ID, limit)

    all_posts = [_to_post(it) for it in items]
    cats: dict[str, int] = {}
    for p in all_posts:
        cats[p["category"] or "(카테고리 정보 없음)"] = cats.get(p["category"] or "(카테고리 정보 없음)", 0) + 1

    norm_topic = (topic or "").strip() or None
    intro_text = formatting.own_link_intro_text(norm_topic)
    if norm_topic is not None:
        posts = [_to_post(it) for it in blog_reader.filter_same_topic(items, norm_topic)[:_TOPIC_CANDIDATE_MAX]]
        matched_count = len(posts)
        recommended = posts[0] if posts else None
        note = (
            f"'{norm_topic}' 카테고리의 기존 발행글이 없어 하단 추천 링크를 생략합니다."
            if not posts
            else "마무리 상자(quote) → (하단 배너가 있으면 banner) → intro_text(text) → link 1개 순서로 배치하세요."
        )
    else:
        posts = all_posts
        matched_count = 0
        recommended = None
        note = "topic(맛집·카페·여행·해외여행·데이트·쇼핑·결혼준비·취업준비)을 지정해 다시 호출해야 같은 카테고리 하단 추천 링크를 고를 수 있습니다."

    if guide_ref and posts:
        writing_sources.collection(guide_ref).evidence.append(
            {"kind": "own_link_options", "posts": writing_sources.without_locations(posts)}
        )

    return {
        "blog_id": config.BLOG_ID,
        "topic": norm_topic,
        "count": len(all_posts),
        "matched_count": matched_count,
        "categories": cats,
        "recommended_post": recommended,
        "intro_text": intro_text,
        "posts": posts,
        "note": note,
    }
