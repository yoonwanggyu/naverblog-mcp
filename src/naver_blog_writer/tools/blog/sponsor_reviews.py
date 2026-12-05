"""sponsor_reviews: 협찬 사이트·플랫폼을 언급한 공개 블로그 글을 분석해 구성·표기 패턴을 참고합니다."""

from mcp.types import ToolAnnotations

from naver_blog_writer.core.analysis import sponsor_reviews as core
from naver_blog_writer.core.editor.browser import ProfileBusyError, browser_session
from naver_blog_writer.core.writing import writing_sources

from ... import config

ANNOTATIONS = ToolAnnotations(title="협찬 사이트 참고 블로그 분석", readOnlyHint=True, openWorldHint=True)


async def sponsor_reviews(platform: str, topic: str = "", guide_ref: str | None = None) -> dict | str:
    """협찬 글을 쓸 때 호출합니다. 협찬 사이트·플랫폼(예: 레뷰, 강남맛집, 서울오빠, 브랜드명)을 언급한
    공개 네이버 블로그 기본 5편(SPONSOR_REVIEWS_LIMIT)을 화면에 보이는 브라우저로 읽어 구성, 소제목, 협찬 표기 위치, 제목 패턴을 분석합니다.
    본문 문장은 가져오지 않고 겹침 검사에만 24시간 보관합니다. guide_ref를 넘기면 토의·집필 자료에 자동 연결됩니다.
    READ_OTHER_BLOGS=false면 읽지 않습니다. 협찬 글 제목에는 '[협찬]'을 붙이지 않고(사용자 직접 요청 시 예외), 본문 첫 블록(sponsored)에 협찬 표기를 반드시 둡니다."""
    if not config.READ_OTHER_BLOGS:
        return {"skipped": True, "platform": platform, "note": "READ_OTHER_BLOGS=false라 협찬 참고 블로그를 읽지 않습니다."}
    try:
        async with browser_session() as (_ctx, page):
            result = await core.analyze_platform(page, platform, topic=topic)
    except (ProfileBusyError, ValueError):
        raise
    except Exception as e:
        return f"FAILED 협찬 참고 블로그 분석 실패({platform}): {e}"

    if guide_ref:
        source = writing_sources.collection(guide_ref)
        clean_summary = core.strip_domains(writing_sources.without_locations(result))
        entry = {"kind": "sponsor_reviews", "platform": platform.strip(), "topic": topic.strip(), "summary": clean_summary}
        source.evidence = [
            e for e in source.evidence
            if not (e.get("kind") == "sponsor_reviews" and e.get("platform") == entry["platform"] and e.get("topic") == entry["topic"])
        ]
        source.evidence.append(entry)
    return result
