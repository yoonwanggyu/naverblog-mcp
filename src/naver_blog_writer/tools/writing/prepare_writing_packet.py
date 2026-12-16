from mcp.types import ToolAnnotations

from naver_blog_writer.core.writing import gemini_writer, writing_packet
from naver_blog_writer.core.writing.writing_packet import Brief

from ... import config

ANNOTATIONS = ToolAnnotations(title="블로그 작성 자료 확정", readOnlyHint=False, destructiveHint=False, openWorldHint=True)


async def prepare_writing_packet(brief: Brief) -> dict:
    """글감 수집과 마케팅 토의를 마친 뒤 호출합니다. 가이드, 이번 글에 연결한 미리보기·리서치, 합의 전략서(agreed_plan)를 한 번 확정합니다.
    협찬·체험단 글은 brief.is_sponsored=True로 전달해 순수 검색 키워드 조합 3단 파이프 제목 트랙과 협찬 안전 가드를 활성화하세요(READ_OTHER_BLOGS=false여도 적용).
    작성자가 gemini이고 EDITORIAL_DISCUSSION=true면 먼저 discuss_post_plan → discussion_status를 마친 discussion_id가 필수입니다.
    확정과 동시에 Gemini 본문 작성을 바로 시작해 generation_id를 돌려주므로 gemini_draft_status(generation_id, wait_seconds=45)로 조회만 합니다.
    작성자가 claude면 read_writing_packet(packet_id, page=0..pages-1)로 모두 읽고 씁니다. 네이버 저장은 없습니다."""
    p = writing_packet.freeze(brief)
    out = {
        "packet_id": p.packet_id,
        "images": len(p.images),
        "pages": 1 + len(p.pages),
        "writer": config.DRAFT_WRITER,
        "discussion_status": p.discussion_status,
    }
    missing = brief.sections_without_fill()
    if missing:
        out["slot_warnings"] = (f"직접 입력 자리(fill)가 없는 소제목 구역 {len(missing)}곳: {missing[:5]}. 그 구역에 사진이 있으면 "
                                "fill 자리를 넣어 다시 확정하세요(추천 문구 자리 없이 맡기면 사진으로 경험을 추정해 씁니다).")
    if config.DRAFT_WRITER != "gemini":
        return {**out, "next": "read_writing_packet(packet_id, page=0..pages-1)로 모두 읽고 Claude가 씁니다."}
    receipt = await gemini_writer.start(p.packet_id)
    return {**out, **receipt, "next": "Gemini가 쓰는 중입니다. Claude는 쓰지 말고 gemini_draft_status(generation_id, wait_seconds=45)로 "
            "ready나 failed가 나올 때까지 조회만 반복합니다."}
