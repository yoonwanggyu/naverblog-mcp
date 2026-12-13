"""get_style_guide: 내 블로그 최근 게시물로 '내 스타일'을, 주제별 인기글로 '최신 경향'을 갱신하고 전체 스타일 가이드를 돌려줍니다."""

from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import blog_reader, trends
from naver_blog_writer.core.editor.browser import ProfileBusyError, browser_session
from naver_blog_writer.core.writing import style, writing_sources

from ... import config
from .refresh_trends import Topic

ANNOTATIONS = ToolAnnotations(title="스타일 가이드 읽기 (내 글 5개, 최신 경향 반영)", readOnlyHint=True, openWorldHint=True)


async def get_style_guide(topic: Topic = "맛집", refresh: bool = True, full: bool = False) -> dict:
    """블로그 글쓰기 요청이면 가장 먼저 호출합니다. topic은 맛집·카페·데이트·여행·해외여행·쇼핑·결혼준비·취업준비 중 하나.

    내 블로그 최근 게시물(최대 5편)로 10절 '내 스타일'을 갱신하고, READ_OTHER_BLOGS=true면 부록 B(7일 주기)도 갱신합니다.
    DRAFT_WRITER=gemini일 때는 전체 가이드를 writing_ref로 서버 메모리에 보관해 Gemini 패킷에 직접 주입하고, Claude에게는 충돌 점검·조율용 경량 요약만 반환해 토큰을 절약합니다(전체 원문은 full=True).
    """
    trends.topic_info(topic)
    sync: dict = {"refreshed": False}
    trend: dict = {"refreshed": False}
    if refresh and config.BLOG_ID:
        try:
            async with browser_session() as (_ctx, page):
                try:
                    data = await blog_reader.sync_recent_posts(page, config.BLOG_ID, topic=topic)
                    sync = {"refreshed": True, "topic": topic, "match_note": data.get("match_note", ""),
                            "posts_read": len(data["posts"]), "synced_at": data["synced_at"],
                            "titles": [p["title"] for p in data["posts"]], "errors": data["errors"]}
                    if not data["posts"]:
                        sync["note"] = "아직 읽을 수 있는 게시물이 없어 기본 가이드만 적용합니다."
                except Exception as e:
                    data = blog_reader.record_sync_failure(config.BLOG_ID, str(e))
                    sync = {"refreshed": False, "error": f"최근 게시물을 읽지 못했습니다: {e}",
                            "using_cache_from": data.get("synced_at"), "posts_in_cache": len(data.get("posts", []))}
                if not config.READ_OTHER_BLOGS:
                    trend = {"refreshed": False, "note": "READ_OTHER_BLOGS=false라 주제별 인기글 경향을 쓰지 않습니다."}
                else:
                    try:
                        trend = await trends.refresh(page, topic)
                    except Exception as e:  # 경향 갱신 실패는 글쓰기를 막지 않습니다(이전 결과가 있으면 그대로 씀)
                        old = trends.load(topic)
                        trend = {"refreshed": False, "error": f"최신 경향을 갱신하지 못했습니다: {e}",
                                 "using_cache_from": old.get("updated_at") if old else None}
        except ProfileBusyError:
            raise
        except Exception as e:  # 브라우저를 열지 못한 경우: 이전에 읽어 둔 내 글과 경향을 그대로 씁니다
            data = blog_reader.record_sync_failure(config.BLOG_ID, str(e))
            sync = {"refreshed": False, "error": f"브라우저를 열지 못해 최근 게시물을 읽지 못했습니다: {e}",
                    "using_cache_from": data.get("synced_at"), "posts_in_cache": len(data.get("posts", []))}
    elif not config.BLOG_ID:
        sync = {"refreshed": False, "error": "NAVER_BLOG_ID가 없어 최근 게시물을 읽지 않았습니다."}
    out = style.load_style_guide(topic)
    full_guide = out["guide"]
    out["writing_ref"] = writing_sources.remember("guide", {"topic": topic, "guide": full_guide, "read_other_blogs": config.READ_OTHER_BLOGS})
    out["draft_writer"] = config.DRAFT_WRITER
    out["full_guide_chars"] = len(full_guide)
    if config.DRAFT_WRITER == "gemini" and not full:
        out["guide"] = style.load_coordinator_digest(full_guide_chars=len(full_guide))
        out["guide_mode"] = "coordinator_digest"
    else:
        out["guide_mode"] = "full"
    out["recent_posts_sync"] = sync
    out["trend_sync"] = trend
    return out
