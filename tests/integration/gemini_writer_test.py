"""가짜 agy 프로세스로 Gemini 도구 → 검증된 문안 회수 → 기존 dry_run까지 확인합니다. 외부 연결 없음."""

import asyncio
import base64
import hashlib
import json
import os
import sys
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock, patch

from PIL import Image


def fake_agy():
    args = sys.argv[2:]
    assert args[0] == "acp" and "--sandbox" in args and "--include-default-customizations=false" in args
    settings = Path.home()/".gemini/antigravity-cli"/args[args.index("--cli_dir_name")+1]/"settings.json"
    assert "mcp(*)" in json.loads(settings.read_text())["permissions"]["deny"]
    assert "--dangerously-skip-permissions" not in args and "MEDIA_ROOTS" not in os.environ
    assert not list(Path.cwd().iterdir()), "글감과 사진은 작업 폴더로 전달하면 안 됨"
    def request(method):
        msg = json.loads(sys.stdin.readline())
        assert msg["method"] == method
        return msg

    def send(data):
        print(json.dumps({"jsonrpc": "2.0", **data}), flush=True)

    feature = args[args.index("--feature") + 1]
    init = request("initialize")
    send({"id": init["id"], "result": {"protocolVersion": 1, "agentCapabilities": {"promptCapabilities": {"image": feature != "no_images"}}}})
    if feature == "no_images":
        assert not sys.stdin.readline()
        return
    new = request("session/new")
    assert not new["params"]["mcpServers"]
    send({"id": new["id"], "result": {"sessionId": "s", "models": {"availableModels": [{"modelId": "gemini-test"}] if feature != "no_model" else []}}})
    if feature == "no_model":
        assert not sys.stdin.readline()
        return
    model = request("session/set_model")
    assert model["params"] == {"sessionId": "s", "modelId": "gemini-test"}
    send({"id": model["id"], "result": {}})
    req = request("session/prompt")
    content = req["params"]["prompt"]
    prompt = content[0]["text"]
    if "[현재 토의 라운드]" in prompt:
        # 토의 단계는 항상 텍스트 전용(이미지 0장)입니다.
        assert len(content) == 1, f"토의 단계에 이미지가 포함됐습니다: {len(content) - 1}장"
        if "원문 자막 발췌" in prompt or "전체 통합 요약집" in prompt:   # 유튜브 수익화 전문가 토의(직접 또는 Reduce, 최대 3라운드)
            time.sleep(0.03)
            if feature == "yt_bad_json":
                send({"method": "session/update", "params": {"sessionId": "s", "update": {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "깨진 유튜브 응답"}}}})
                send({"id": req["id"], "result": {"stopReason": "end_turn"}})
                return
            yt_r = 3 if "Round 3/3" in prompt else 2 if "Round 2/3" in prompt else 1
            if "전체 통합 요약집" in prompt:
                if yt_r == 1:
                    assert "full_corpus_reduce" in prompt and "REDUCE_DIGEST_SENTINEL" in prompt
                else:
                    assert "REDUCE_DIGEST_SENTINEL" not in prompt, "Reduce Round 2~3에는 요약집 본문을 재전송하면 안 됨"
                rec_items = [
                    {"bucket": "guide", "topic_key": f"g_{i:02d}", "rule": f"통합 가이드 규칙 {i}", "video_id": "v_01", "published_at": "2026-12-01", "replaces_id": None}
                    for i in range(20)
                ] + [
                    {"bucket": "issue", "topic_key": f"i_{i:02d}", "rule": f"통합 이슈 노트 {i}", "video_id": "v_02", "published_at": "2026-12-01", "replaces_id": None}
                    for i in range(12)
                ]
                yt_fb = {
                    "round": yt_r,
                    "consensus_ready": True,
                    "keep_highlights": [f"전체 종합 핵심 {yt_r}"],
                    "drop_fluff": ["일상 영상 제외"],
                    "critique": [],
                    "recommended_items": rec_items,
                }
            else:
                if yt_r == 1:
                    assert "원문자막_SENTINEL" in prompt
                else:
                    assert "원문자막_SENTINEL" not in prompt, "Round 2~3에는 자막 원문을 재전송하면 안 됨"
                    assert f"[Round {yt_r - 1} Gemini 의견]" in prompt
                yt_fb = {
                    "round": yt_r,
                    "consensus_ready": yt_r == 3 or feature != "yt_3rounds",
                    "keep_highlights": [f"R{yt_r} 핵심: 상호명을 제목 앞에 두고 보조 키워드는 뒤에 배치"],
                    "drop_fluff": ["강의 홍보 문구 제거"],
                    "critique": [f"R{yt_r} 비평"],
                    "recommended_items": [{
                        "bucket": "guide",
                        "topic_key": "title_keyword_order",
                        "rule": "제목 앞에 상호명을 두고 검색 키워드는 뒤에 자연스럽게 배치합니다",
                        "video_id": "vid_01",
                        "published_at": "2026-12-01",
                        "replaces_id": None,
                    }],
                }
            send({"method": "session/update", "params": {"sessionId": "s", "update": {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": json.dumps(yt_fb, ensure_ascii=False)}}}})
            send({"id": req["id"], "result": {"stopReason": "end_turn"}})
            return
        assert all(s in prompt for s in ("내본문예시_SENTINEL", "개인규칙_SENTINEL", "최신경향_SENTINEL", "가지구이가 달달했어요"))
        assert not any(s in prompt for s in ("비공개비교_SENTINEL", "https://blog.naver.com/testblog/123"))
        time.sleep(0.05)
        if feature == "council_permission":
            send({"id": 121, "method": "session/request_permission", "params": {"sessionId": "s"}})
            assert json.loads(sys.stdin.readline())["result"]["outcome"]["outcome"] == "cancelled"
            return
        if feature == "council_bad_json":
            send({"method": "session/update", "params": {"sessionId": "s", "update": {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": "깨진 응답입니다"}}}})
            send({"id": req["id"], "result": {"stopReason": "end_turn"}})
            return
        rnum = 2 if "Round 2/2" in prompt else 1
        if "1차 원고를 두고 2차 집필 방향" in prompt:   # 1차 원고 수정 토의(텍스트 전용)
            assert "first_draft" in prompt and "first_review" in prompt and "claude_notes" in prompt
            rev = {"round": rnum, "consensus_ready": True,
                   "fixes": [{"target": "1번 자리", "problem": "도입이 짧음", "direction": "전시 동선을 한 줄 더"}],
                   "keep": [{"target": "제목", "reason": "경미한 경고라 유지"}],
                   "recommended_revision": {"instructions": ["1번 자리 도입 보강"], "keep_policy": "나머지 문장과 사진 배치는 유지"}}
            send({"method": "session/update", "params": {"sessionId": "s", "update": {"sessionUpdate": "agent_message_chunk",
                  "content": {"type": "text", "text": json.dumps(rev, ensure_ascii=False)}}}})
            send({"id": req["id"], "result": {"stopReason": "end_turn"}})
            return
        if rnum == 2:
            assert "[Round 1 Gemini 의견]" in prompt and "[Round 2 Claude 수정안·반론]" in prompt
        plan_obj = {
            "target_keywords": {"main": "종이동 전시 종이학", "sub": ["종이학 전시", "주말 데이트"]},
            "title_direction": "💑 DATE.zip | 종이동, 종이학 전시 주말 데이트 기록",
            "hook_strategy": {"pattern": "상황형", "direction": "주말에 종이학 전시를 찾은 계기로 짧게 시작"},
            "tone_and_vocab": {"keep_style": ["~했어요 부드러운 구어체"], "avoid_cliches": ["완벽한 조화"]},
            "differentiation": ["타 리뷰에 없는 2관 공사 안내 반영"],
            "structure_plan": ["도입 → 1관 동선 → 전시 감상(fill) → 마무리 상자"],
            "photo_layout_strategy": "같은 공간 2~3장 나란히, 5장 묶음 슬라이드",
            "discussion_summary": "토의요약_SENTINEL_GEMINI",
        }
        fb = {
            "round": rnum,
            "consensus_ready": rnum == 2 or feature != "council_pingpong",
            "critique": ["제목에 지역과 핵심 전시 포인트를 앞으로 당기세요"],
            "keyword_and_title": ["DATE.zip 형식에 맞춰 메인 키워드를 앞에 배치"],
            "hook_and_structure": ["도입을 상황형으로 최근 글과 차별화"],
            "tone_and_vocab": ["10절 구어체 유지"],
            "differentiation": ["공사 중인 2관 정보로 실용성 강조"],
            "photo_layout_advice": ["대표 컷 이후 나란히·슬라이드 혼합"],
            "must_avoid": ["타 리뷰 문구 중복 금지"],
            "recommended_plan": plan_obj,
        }
        text = json.dumps(fb, ensure_ascii=False)
        send({"method": "session/update", "params": {"sessionId": "s", "update": {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": text}}}})
        send({"id": req["id"], "result": {"stopReason": "end_turn"}})
        return
    second = "\n\n[2차 집필 지시]" in prompt
    if second:   # 2차 집필: 같은 자료 묶음 텍스트 + 1차 원고 + 점검 + 합의한 수정 방향, 같은 사진
        assert "first_draft" in prompt and "revision_plan" in prompt and "1번 자리 도입 보강" in prompt
        prompt = prompt[:prompt.index("\n\n[2차 집필 지시]")]
    assert hashlib.sha256(prompt.encode()).hexdigest() == args[args.index("--expected-text")+1]
    assert all(b["type"] == "image" and b["mimeType"] == "image/jpeg" for b in content[1:])
    hashes = [hashlib.sha256(base64.b64decode(b["data"], validate=True)).hexdigest() for b in content[1:]]
    assert hashes == args[args.index("--expected-images")+1].split(",")
    assert all(s in prompt for s in ("시범 자료", "내본문예시_SENTINEL", "개인규칙_SENTINEL", "최신경향_SENTINEL",
                                     "사용자 개요", "500자이후메모", "가지구이가 달달했어요", "확정한 지점"))
    assert not any(s in prompt for s in ("비공개비교_SENTINEL", "다른지점_SENTINEL", "다른글가이드_SENTINEL", "127.987654", "https://blog.naver.com/testblog/123"))
    time.sleep(0.15)
    if "인증실패" in prompt:
        sys.exit(1)
    if feature == "permission":
        send({"id": 120, "method": "session/request_permission", "params": {"sessionId": "s"}})
        assert json.loads(sys.stdin.readline())["result"]["outcome"]["outcome"] == "cancelled"
        return
    # 실제 Gemini 원고처럼 text 자리에 문단 사이 빈 줄("")을 넣고, 앞뒤에 설명과 코드 울타리를 붙입니다.
    # 사진 배치도 Gemini가 정합니다: V1(사진), V3~V4는 나란히, V5~V9는 슬라이드, V10은 흐려서 뺌, V11은 놓지 않음. V2는 영상 장면.
    data = {"title": "[전시] 종이학 후기 🕊", "parts": [
            {"slot": 1, "visuals": ["V1", "V3", "V4"], "layout": "strip", "lines": ["", "1관에 종이학이 있어요", "", "", "2관은 공사 중이었어요", ""]},
            {"slot": 2, "visuals": ["V5", "V6", "V7", "V8", "V9"], "layout": "slide", "lines": ["종이학이 눈에 들어왔어요", "접힌 선이 기억에 남아요"]},
            {"slot": 3, "lines": ["궁금한 점 있으세요?", "댓글 남겨 주세요"]}],
            "skipped": [{"visual": "V10", "reason": "흐림"}]}
    if "영상자리" in prompt:
        data["parts"][1]["visuals"] = ["V2", "V5", "V6"]
    if "중복사진" in prompt:
        data["parts"][1]["visuals"] = ["V1", "V6"]
    if "나란히한장" in prompt:
        data["parts"][0]["visuals"] = ["V1"]
    if second:
        data["parts"][0]["lines"] = ["2차에서 전시 동선을 먼저 적었어요"] + data["parts"][0]["lines"]
    if "잘못된자리" in prompt:
        data["parts"][1]["slot"] = 3
    if "권한필드" in prompt:
        data.update(path="사진.jpg", force=True)
    text = "원고입니다.\n```json\n" + json.dumps(data, ensure_ascii=False) + "\n```\n"
    send({"method": "session/update", "params": {"sessionId": "s", "update": {"sessionUpdate": "agent_message_chunk", "content": {"type": "text", "text": text}}}})
    send({"id": req["id"], "result": {"stopReason": "end_turn"}})


async def test():
    from naver_blog_writer import config
    from naver_blog_writer.common import notes
    from naver_blog_writer.core.analysis import blog_reader, post_analysis, trends
    from naver_blog_writer.core.writing import editorial_council, gemini_writer, writing_packet, writing_sources
    from naver_blog_writer.core.writing.editorial_council import (
        AgreedPlan,
        DiscussionProposal,
        YoutubeStrategyProposal,
        YoutubeVideoDigest,
    )
    from naver_blog_writer.core.writing.writing_packet import Brief, Slot
    from naver_blog_writer.core.writing.writing_rules import COPY_RULES, PRIORITIES
    from naver_blog_writer.prompts.write import write
    from naver_blog_writer.server import INSTRUCTIONS, build_server
    from naver_blog_writer.tools.blog import extract_video_frames, find_place, place_reviews, sponsor_reviews
    from naver_blog_writer.tools.blog.get_style_guide import get_style_guide
    from naver_blog_writer.tools.blog.load_research import load_research
    from naver_blog_writer.tools.blog.view_images import view_images
    from naver_blog_writer.tools.blog.write_post import Block, CriticalEdit, write_post
    from naver_blog_writer.tools.system.check_setup import check_setup
    from naver_blog_writer.tools.writing.discuss_draft_revision import discuss_draft_revision
    from naver_blog_writer.tools.writing.discuss_post_plan import discuss_post_plan
    from naver_blog_writer.tools.writing.discussion_status import discussion_status
    from naver_blog_writer.tools.writing.gemini_draft_status import gemini_draft_status
    from naver_blog_writer.tools.writing.prepare_writing_packet import prepare_writing_packet
    from naver_blog_writer.tools.writing.read_writing_packet import read_writing_packet
    from naver_blog_writer.tools.writing.revise_gemini_draft import revise_gemini_draft
    from naver_blog_writer.tools.youtube.discuss_youtube_strategy import discuss_youtube_strategy
    from naver_blog_writer.tools.youtube.save_youtube_guide_updates import save_youtube_guide_updates

    blog_reader.save_cache({"blog_id": "testblog", "synced_ts": time.time(), "posts": []})
    config.MY_STYLE_PATH.write_text("내본문예시_SENTINEL\n주소: https://blog.naver.com/testblog/123", encoding="utf-8")
    personal = config.HOME / "rules.md"
    personal.write_text("- 개인규칙_SENTINEL", encoding="utf-8")
    with patch.object(config, "STYLE_GUIDE_PATH", personal), patch.object(trends, "load", return_value={
        "aggregate": {"posts": 2}, "directory_name": "여행", "updated_at": "test"}), patch.object(trends, "render", return_value="최신경향_SENTINEL"):
        guide = await get_style_guide(topic="여행", refresh=False)
    assert guide["draft_writer"] == "gemini"
    config.MY_STYLE_PATH.write_text("다른글가이드_SENTINEL", encoding="utf-8")
    await get_style_guide(topic="카페", refresh=False)  # 중간에 다른 글 요청이 와도 첫 요청에는 첫 가이드가 갑니다.

    @asynccontextmanager
    async def browser_stub():
        yield None, None

    wrong = {"place_id": "1", "name": "다른지점_SENTINEL", "address": "다른동"}
    selected = {"place_id": "2", "name": "확정한 지점", "category": "전시장", "address": "종이동", "phone": "번호",
                "lon": 127.987654, "distance_m": 5}
    with patch.object(find_place, "browser_session", browser_stub), patch.object(find_place.place, "search_places", return_value={
        "best": wrong, "candidates": [wrong, selected], "confident": False}):
        found = await find_place.find_place("전시")
    public = "가지구이가 달달했어요"
    analysis = post_analysis.analyze({"title": "공개 리뷰 제목", "blocks": [{"k": "text", "paras": [
        {"t": "비공개비교_SENTINEL"}, {"t": public}, {"t": "런치 12,000원"}]}]})
    listed = [{"blog_id": "reviewer", "log_no": "123", "date": "2026-11-20", "title": "공개 리뷰 제목", "url": "https://blog.naver.com/reviewer/123"}]
    with patch.object(place_reviews, "browser_session", browser_stub), patch.object(place_reviews.core, "list_reviews", return_value=listed), \
            patch.object(post_analysis, "read_post", return_value=analysis):
        reviews = await place_reviews.place_reviews("2", "확정한 지점")
    assert "비공개비교_SENTINEL" in (config.HOME / "place_reviews/2.json").read_text(encoding="utf-8")
    ref = guide["writing_ref"]
    media_root = config.MEDIA_ROOTS[0]
    photo, frame, video = media_root/"test.jpg", media_root/"frame.jpg", media_root/"test.mp4"
    Image.new("RGB", (100, 100), "blue").save(photo)
    Image.new("RGB", (80, 40), "red").save(frame)
    video.touch()
    seen = (await view_images([str(photo)], ref))[-1].data
    with patch.object(extract_video_frames.media, "extract_frames", return_value=[frame]):
        seen_frame = (await extract_video_frames.extract_video_frames(str(video), ref, 1))[-1].data
    # 같은 사진을 다시 보면(한 호출 안의 반복 포함) 새로 담지 않고 같은 V번호를 돌려줍니다.
    again = await view_images([str(photo)] * 3, ref)
    assert [x for x in again if isinstance(x, str) and "(A1/V1)" in x] and len(writing_sources.collection(ref).images) == 2
    # 10장 초과 페이지 경계: 서로 다른 사진 9장을 더 봅니다.
    others = [media_root / f"other{n}.jpg" for n in range(9)]
    for n, other in enumerate(others):
        Image.new("RGB", (60 + n, 60), "green").save(other)
    seen_others = [i.data for i in await view_images([str(o) for o in others], ref) if not isinstance(i, str)]
    expected = [seen, seen_frame, *seen_others]
    for f in (photo, frame, *others):
        f.unlink()  # 집필 시 원본 재읽기 금지
    notes.save("네이버 AI 브리핑", "구버전 요약 https://example.org/ai-briefing-old")
    await load_research("네이버 AI 브리핑", guide_ref=ref)
    notes.save("네이버 AI 브리핑", "소제목 직후 짧은 줄 완결 단락에 핵심 사실 선배치 https://example.org/ai-briefing")
    await load_research("네이버 AI 브리핑", guide_ref=ref)  # 동일 노트 재로드 시 중복 적재 없이 최신 본문으로 교체
    notes.save("전시노트", "종이학 확인: 가상박물관 https://example.org/exhibit")
    await load_research("전시노트", guide_ref=ref)
    ai_ev = [e for e in writing_sources.collection(ref).evidence if e.get("kind") == "research" and "AI_브리핑" in e["name"]]
    assert len(ai_ev) == 1 and "짧은 줄 완결 단락" in ai_ev[0]["content"] and "구버전" not in ai_ev[0]["content"], ai_ev
    # 웹 리서치 2종('네이버 AI 브리핑' 키워드)이 5개 지침 지점에 모두 동기화됐는지 확인
    from naver_blog_writer import server as server_mod
    from naver_blog_writer.core.writing import writing_rules
    from naver_blog_writer.prompts import write as write_prompt_mod
    for label, text_src in (
        ("server.INSTRUCTIONS", server_mod.INSTRUCTIONS),
        ("prompts.write", str(write_prompt_mod.write())),
        ("writing_rules.COPY_RULES", writing_rules.COPY_RULES),
        ("editorial_council.COUNCIL_OUTPUT", editorial_council.COUNCIL_OUTPUT),
        ("style/default.md", config.DEFAULT_STYLE_GUIDE.read_text(encoding="utf-8")),
    ):
        assert "네이버 AI 브리핑" in text_src, f"{label}에 '네이버 AI 브리핑' 리서치 지침이 누락됨"
    brief = Brief(request="시범 자료: 전시", title="지정 제목", outline="사용자 개요", memo="기억해요\n" * 110 + "500자이후메모",
                    facts=["1관에 종이학이 있음"], guide_ref=guide["writing_ref"], place_refs=[found["candidates"][1]["writing_ref"]],
                    user_updates=["정정: 전시명은 종이학"], web_findings=["박물관 공식 안내: 종이학 전시"], visual_count=len(expected),
                    review_refs=[reviews["writing_ref"]], slots=[Slot(kind="text", hint="동선"),
                    Slot(kind="fill", hint="전시 감상"), Slot(kind="quote", hint="마무리")])
    # 사진 글인데 직접 입력 자리(fill)가 없으면 확정하지 않습니다. 소제목 구역에 fill이 없으면 경고합니다.
    try:
        brief.model_copy(update={"slots": [Slot(kind="text", hint="동선"), Slot(kind="quote", hint="마무리")]}).model_validate(
            {**brief.model_dump(), "slots": [{"kind": "text", "hint": "동선"}, {"kind": "quote", "hint": "마무리"}]})
    except ValueError as e:
        assert "fill" in str(e), str(e)
    else:
        raise AssertionError("fill 없는 사진 글 자료가 확정됐습니다")
    sec = brief.model_copy(update={"slots": [Slot(kind="text", hint="도입"), Slot(kind="subtitle", hint="1관"), Slot(kind="text", hint="1관 사실"),
                                             Slot(kind="subtitle", hint="2관"), Slot(kind="fill", hint="2관 감상"), Slot(kind="quote", hint="마무리")]})
    assert sec.sections_without_fill() == ["1관"], sec.sections_without_fill()
    # 소제목 자리에 놓은 사진은 소제목 바로 아래로 갑니다('필름카메라 컷' 같은 사진 구역). 글 자리 없는 구역은 fill 경고에서 뺍니다.
    cam = writing_packet.Packet("p", "", (b"x", b"y", b"z"), (Slot(kind="text", hint="본문"), Slot(kind="fill", hint="감상"),
                                Slot(kind="subtitle", hint="필름카메라 컷"), Slot(kind="quote", hint="마무리")), (),
                                (("photo", "/a/IMG_1.jpg"), ("photo", "/a/필름_01.jpg"), ("photo", "/a/필름_02.jpg")), 0)
    out = gemini_writer.assemble(cam, json.dumps({"title": "[여행 기록] 춘천 여행 🚞", "parts": [
        {"slot": 1, "visuals": ["V1"], "lines": ["춘천에 다녀왔어요"]}, {"slot": 2, "lines": ["좋았어요", "또 갈래요"]},
        {"slot": 3, "visuals": ["V2", "V3"], "layout": "slide", "lines": ["필름카메라 컷"]}, {"slot": 4, "lines": ["끝", "댓글 주세요"]}]}))
    assert [b["type"] for b in out["blocks"]] == ["image", "text", "fill", "subtitle", "gallery", "quote"], out["blocks"]
    # 사진만 놓는 text 자리는 글을 비워 두면 사진 블록만 들어갑니다. 사진·배치 설명 줄은 remove_lines로 알려 줍니다.
    bare = gemini_writer.assemble(cam, json.dumps({"title": "[여행 기록] 춘천 여행 🚞", "parts": [
        {"slot": 1, "visuals": ["V1"], "lines": []}, {"slot": 2, "lines": ["좋았어요", "또 갈래요"]},
        {"slot": 3, "visuals": ["V2", "V3"], "layout": "strip", "lines": ["필름카메라 컷"]}, {"slot": 4, "lines": ["필름 사진 2장을 나란히 두었어요", "댓글 주세요"]}]}))
    assert [b["type"] for b in bare["blocks"]] == ["image", "fill", "subtitle", "gallery", "quote"], bare["blocks"]
    assert bare["remove_lines"] == ["필름 사진 2장을 나란히 두었어요"], bare["remove_lines"]
    # 한 자리에 한도보다 많이 놓으면 같은 배치로 고르게 나눕니다(필름 사진 12장 슬라이드 → 6+6, 나란히 4장 → 2+2).
    many = writing_packet.Packet("p", "", (b"x",) * 16, (Slot(kind="text", hint="본문"), Slot(kind="fill", hint="감상"), Slot(kind="subtitle", hint="필름카메라 컷"),
                                 Slot(kind="quote", hint="끝")), (), tuple(("photo", f"/a/f{i}.jpg") for i in range(16)), 0)
    split = gemini_writer.assemble(many, json.dumps({"title": "[여행 기록] 춘천 여행 🚞", "parts": [
        {"slot": 1, "visuals": [f"V{i}" for i in range(1, 5)], "layout": "strip", "lines": ["춘천에 다녀왔어요"]}, {"slot": 2, "lines": ["좋았어요", "또 갈래요"]},
        {"slot": 3, "visuals": [f"V{i}" for i in range(5, 17)], "layout": "slide", "lines": ["필름카메라 컷"]}, {"slot": 4, "lines": ["끝", "댓글 주세요"]}]}))
    assert [(b["type"], len(b.get("paths") or [])) for b in split["blocks"]] == [
        ("gallery", 2), ("gallery", 2), ("text", 0), ("fill", 0), ("subtitle", 0), ("gallery", 6), ("gallery", 6), ("quote", 0)], split["blocks"]
    # Gemini가 콜라주를 골라도 쓰지 않습니다: 2~3장은 나란히, 4장 이상은 슬라이드로 바뀝니다(발행 전 크기 조절 불가).
    col = gemini_writer.assemble(many, json.dumps({"title": "[여행 기록] 춘천 여행 🚞", "parts": [
        {"slot": 1, "visuals": ["V1", "V2", "V3"], "layout": "collage", "lines": []}, {"slot": 2, "lines": ["좋았어요", "또 갈래요"]},
        {"slot": 3, "visuals": [f"V{i}" for i in range(4, 9)], "layout": "collage", "lines": ["필름카메라 컷"]}, {"slot": 4, "lines": ["끝", "댓글 주세요"]}]}))
    two = gemini_writer.assemble(many, json.dumps({"title": "[여행 기록] 춘천 여행 🚞", "parts": [
        {"slot": 1, "visuals": ["V1", "V2"], "layout": "slide", "lines": []}, {"slot": 2, "lines": ["좋았어요", "또 갈래요"]},
        {"slot": 3, "lines": ["필름카메라 컷"]}, {"slot": 4, "lines": ["끝", "댓글 주세요"]}]}))
    assert two["blocks"][0]["layout"] == "strip", two["blocks"][0]   # 2~3장 슬라이드는 나란히로(사용자가 발행 때 바꾼 방식)
    assert [(b["type"], b.get("layout")) for b in col["blocks"]] == [
        ("gallery", "strip"), ("fill", None), ("subtitle", None), ("gallery", "slide"), ("quote", None)], col["blocks"]
    assert brief.model_copy(update={"slots": [Slot(kind="text", hint="본문"), Slot(kind="fill", hint="감상"), Slot(kind="subtitle", hint="필름카메라 컷"),
                                              Slot(kind="quote", hint="끝")]}).sections_without_fill() == []
    # 묶음 내용 점검은 Claude 모드로 합니다(gemini 모드의 prepare는 Gemini 작성을 바로 시작하므로 아래에서 가짜 agy로 확인).
    with patch.object(place_reviews.core, "load_recent_for_overlap", side_effect=AssertionError("본문 캐시 접근")), \
            patch.object(config, "DRAFT_WRITER", "claude"):
        info = await prepare_writing_packet(brief)
        assert info["writer"] == "claude" and "generation_id" not in info
        pid = info["packet_id"]
        prompt, = await read_writing_packet(pid, 0)
        pages = [await read_writing_packet(pid, n) for n in range(1, info["pages"])]
        assert [len(page) for page in pages] == [10, 1] and [i.data for page in pages for i in page] == expected
    for rules in (PRIORITIES, COPY_RULES):
        assert all(rules in instructions for instructions in (INSTRUCTIONS, write(), prompt))
    data = json.loads(prompt.rsplit("\n\n", 1)[1])
    assert guide["guide_mode"] == "coordinator_digest" and len(guide["guide"]) < guide["full_guide_chars"]
    assert "내본문예시_SENTINEL" in data["guide"] and "개인규칙_SENTINEL" in data["guide"] and "최신경향_SENTINEL" in data["guide"]
    assert "https://blog.naver.com/testblog/123" not in data["guide"] and "[URL 생략]" in data["guide"]
    assert data["topic"] == "여행" and (data["request"], data["title"], data["outline"], data["memo"]) == (brief.request, brief.title, brief.outline, brief.memo)
    assert data["places"][0]["phone"] == "번호" and data["place_reviews"][0]["reviews"][0]["info_lines"] == ["런치 12,000원"]
    assert data["user_updates"] == brief.user_updates and data["web_findings"] == brief.web_findings
    assert "종이학 확인: 가상박물관" in data["evidence"][-1]["content"] and data["evidence"][1]["kind"] == "video_frame"
    assert any("짧은 줄 완결 단락" in e.get("content", "") for e in data["evidence"] if e.get("kind") == "research")
    with patch.object(config, "DRAFT_WRITER", "claude"):
        assert (await prepare_writing_packet(brief))["packet_id"] == pid
    # 별도 글의 미리보기 개수는 이 글과 섞이지 않습니다.
    assert not writing_sources.collection((await get_style_guide(refresh=False))["writing_ref"]).images
    print("PASS  두 모델의 작성 지침과 가이드 일치, 긴 메모 보존, 확정 지점과 공개 분석만 연결")
    ordered_names = [t.name for t in await build_server().list_tools()]
    expected_tools = [
        "get_style_guide", "recent_posts", "read_my_posts", "list_folders", "scan_media", "view_images", "extract_video_frames",
        "plan_thumbnail", "discover_thumbnail_refs", "import_canva_thumbnail",
        "find_place", "place_reviews", "search_keywords", "search_keywords_status", "sponsor_reviews", "fetch_sponsor_banner", "load_research", "save_research",
        "manage_youtube_channels", "fetch_youtube_updates", "youtube_sync_status", "discuss_youtube_strategy", "save_youtube_guide_updates",
        "discuss_post_plan", "discussion_status", "prepare_writing_packet", "read_writing_packet", "gemini_draft_status",
        "discuss_draft_revision", "revise_gemini_draft", "write_post", "draft_status",
        "plan_instagram_post", "render_instagram_post", "my_post_links", "refresh_trends",
        "check_setup", "login_status", "open_login_window", "inspect_editor",
    ]
    assert ordered_names == expected_tools and "generate_gemini_draft" not in ordered_names, ordered_names

    # Windows에서도 실행 가능한 가짜 CLI: 실제 파이프·argv·cwd 처리는 그대로 두고 실행 파일만 대체합니다.
    spawn = asyncio.create_subprocess_exec
    calls = []
    expected_text = prompt
    feature = "ok"

    async def fake_exec(exe, *args, **kwargs):
        calls.append(exe)
        return await spawn(sys.executable, str(Path(__file__).resolve()), "--fake-agy", *args,
                           "--expected-text", hashlib.sha256(expected_text.encode()).hexdigest(), "--feature", feature,
                           "--expected-images", ",".join(hashlib.sha256(b).hexdigest() for b in expected), **kwargs)

    async def rejected(packet_id, words, blocks=None):
        blocks = blocks or [Block(type="text", text="Claude가 바로 쓴 글이에요")]
        try:
            await write_post("제목", blocks, dry_run=True, packet_id=packet_id)
        except ValueError as e:
            assert words in str(e), str(e)
        else:
            raise AssertionError(f"Gemini 단계 없이 write_post가 통과했습니다({packet_id})")

    # Gemini 모드에서 Claude가 Gemini 단계를 건너뛰면 서버가 거부합니다(2026-11-25 Desktop 실행 재현).
    await rejected(None, "작성자 설정이 gemini")
    await rejected(pid, "기록이 없습니다")
    with patch.object(asyncio, "create_subprocess_exec", fake_exec):
        receipt = await prepare_writing_packet(brief)  # gemini 모드: 자료 확정과 동시에 Gemini 작성 시작
        assert receipt["packet_id"] == pid and receipt["writer"] == "gemini" and receipt["status"] == "running", receipt
        assert (await prepare_writing_packet(brief))["generation_id"] == receipt["generation_id"]
        try:
            await read_writing_packet(pid, 0)
        except ValueError as e:
            assert "Gemini가 씁니다" in str(e)
        else:
            raise AssertionError("Gemini 모드에서 Claude가 묶음을 읽고 직접 쓸 수 있습니다")
        state = await gemini_draft_status(wait_seconds=5)
        assert state["status"] == "ready", state
        draft = state["draft"]
        assert (await prepare_writing_packet(brief))["status"] == "ready" and len(calls) == 1
        kinds = [(b["type"], b.get("layout")) for b in draft["blocks"]]
        assert kinds == [("gallery", "strip"), ("text", None), ("gallery", "slide"), ("fill", None), ("quote", None)], kinds
        assert draft["blocks"][1]["text"] == "1관에 종이학이 있어요\n\n2관은 공사 중이었어요", draft["blocks"][1]
        assert draft["blocks"][0]["paths"] == [str(photo), str(others[0]), str(others[1])], draft["blocks"][0]
        assert draft["photo_layout"] == {"strip": 1, "slide": 1} and draft["unplaced_photos"] == ["V11"] \
            and draft["skipped_photos"] == [{"visual": "V10", "reason": "흐림"}], draft
        for f in (photo, *others):   # 원고를 받은 뒤 dry_run 점검을 위해 사진 파일을 다시 둡니다(묶음은 원본을 다시 읽지 않음)
            Image.new("RGB", (60, 60), "green").save(f)
        blocks = [Block(**b) for b in draft["blocks"]]
        # 1차 원고에 점검 문제가 있으면 Claude가 고쳐 저장하지 못하고 수정 토의 → 2차 집필로 갑니다(2026-12-02 더타코부스: Claude가 56줄 재작성).
        assert state["attempt"] == 1 and state["review"]["issues"] > 0 and "discuss_draft_revision" in state["next"], state["review"]
        await rejected(pid, "discuss_draft_revision", blocks)
        with patch.object(config, "EDITORIAL_DISCUSSION", True):   # 수정 토의 게이트 확인
            rev = await discuss_draft_revision(packet_id=pid, claude_notes="도입이 짧아요. 사실 오류는 없습니다.")
            assert rev["stage"] == "revision" and rev["discussion_id"].startswith("rev_"), rev
            try:
                await prepare_writing_packet(brief.model_copy(update={"discussion_id": rev["discussion_id"]}))
            except ValueError as e:
                assert "수정 토의" in str(e), str(e)
            else:
                raise AssertionError("수정 토의 ID로 자료를 확정했습니다")
            rs = await discussion_status(rev["discussion_id"], wait_seconds=5)
            assert rs["status"] == "ready" and rs["stage"] == "revision" and "revise_gemini_draft" in rs["next"], rs
            try:
                await revise_gemini_draft(pid, "1번 자리 도입 보강", discussion_id="disc_없는토의")
            except ValueError as e:
                assert "수정 토의" in str(e), str(e)
            else:
                raise AssertionError("수정 토의 없이 2차 집필을 맡겼습니다")
            g2 = await revise_gemini_draft(pid, "1번 자리 도입 보강", discussion_id=rev["discussion_id"])
            assert g2["attempt"] == 2 and g2["status"] == "running", g2
            state2 = await gemini_draft_status(g2["generation_id"], 5)
            assert state2["status"] == "ready" and state2["attempt"] == 2 and "copy" not in state2["draft"], state2
        third = await revise_gemini_draft(pid, "한 번 더", discussion_id=rev["discussion_id"])
        assert third["generation_id"] == g2["generation_id"] and "2회" in third["note"], third   # 묶음당 2차까지
        try:
            await read_writing_packet(pid, 0)   # 1차가 성공했으므로 Claude 대체 작성은 열리지 않습니다
        except ValueError as e:
            assert "Gemini가 씁니다" in str(e)
        else:
            raise AssertionError("2차 집필 뒤에 Claude가 묶음을 읽을 수 있습니다")
        draft = state2["draft"]
        blocks = [Block(**b) for b in draft["blocks"]]
        plan = json.loads((await write_post(draft["title"], blocks, dry_run=True, packet_id=pid))[1])
        assert plan["writer"] == "gemini (2차)", plan["writer"]
        er = plan["draft_review"]["edit_report"]
        assert er["changed"] == 0 and er["unexplained"] == [] and er["kept"] > 0, er
        # 경미한 경고는 그대로 두고, Claude가 사유 없이 바꾼 줄은 실제 저장을 거부합니다. 치명 사유를 적으면 통과합니다.
        edited = [b.model_copy(update={"text": b.text.replace("1관에 종이학이 있어요", "1관에는 종이학 작품이 있어요")}) if b.type == "text" else b
                  for b in blocks]
        try:
            await write_post(draft["title"], edited, packet_id=pid, review_seconds=0)
        except ValueError as e:
            assert "사유 없이" in str(e) and "1관에는 종이학 작품이 있어요" in str(e), str(e)
        else:
            raise AssertionError("사유 없는 Claude 수정이 저장됐습니다")
        ok_edit = [CriticalEdit(line="1관에는 종이학 작품이 있어요", reason="사실 오류")]
        plan_e = json.loads((await write_post(draft["title"], edited, dry_run=True, packet_id=pid, critical_edits=ok_edit))[1])
        assert plan_e["draft_review"]["edit_report"]["changed"] == 1 and plan_e["draft_review"]["edit_report"]["unexplained"] == [], plan_e["draft_review"]
        from typing import get_args

        from naver_blog_writer.core.writing import draft_review
        from naver_blog_writer.tools.blog.write_post import EditReason
        assert set(get_args(EditReason)) == set(draft_review.CRITICAL_REASONS)   # 수정 사유 목록은 두 곳이 같아야 함
        print("PASS  1차 점검 문제 → 저장 거부 → 수정 토의(텍스트 전용) → Gemini 2차 집필(묶음당 2회) → 사유 없는 Claude 수정 거부, 치명 사유는 허용")
        assert plan["blocks"][3]["topic"] == "전시 감상" and plan["to_fill_before_publish"]["추천_문구_줄"] == 2
        assert plan["photo_layout"] == "나란히 1블록 3장 · 슬라이드 1블록 5장" and plan["layout_preview"][0].startswith("[나란히 3장"), plan["layout_preview"]
        print("PASS  Gemini 단계 건너뛰기 거부 → 작성 자료와 문안 자리 → 접수·중복 방지 → 결과 회수(사진 배치 포함) → dry_run(writer=gemini, 배치 미리보기)")

        for case in ("잘못된자리", "권한필드", "인증실패", "no_images", "no_model", "permission", "영상자리", "중복사진", "나란히한장"):
            feature = case
            r = await prepare_writing_packet(brief.model_copy(update={"request": "시범 자료 " + case}))
            fail_id = r["packet_id"]
            expected_text = writing_packet.get(fail_id).text  # 가짜 agy가 시작되기 전(다음 await 전)에 대조값을 정합니다.
            state = await gemini_draft_status(r["generation_id"], 5)
            assert state["status"] == "failed" and "draft" not in state, (case, state)
            need = {"no_images": "이미지 입력", "no_model": "지정 모델", "permission": "권한 요청", "영상자리": "영상 장면",
                    "중복사진": "두 번", "나란히한장": "2장 이상"}.get(case)
            assert not need or need in state["message"], state
            assert state["packet_id"] == fail_id and "read_writing_packet" in state["fallback"], state
            if case == "잘못된자리":  # 실패 뒤에는 같은 묶음을 모두 읽은 Claude 원고만 받습니다.
                await rejected(fail_id, "read_writing_packet", blocks)
                assert (await prepare_writing_packet(brief.model_copy(update={"request": "시범 자료 " + case})))["status"] == "failed"
                for n in range(r["pages"]):  # 실패 뒤에는 열립니다. 같은 묶음을 다시 확정해도 Gemini에 재요청하지 않습니다.
                    await read_writing_packet(fail_id, n)
                fb = json.loads((await write_post(draft["title"], blocks, dry_run=True, packet_id=fail_id))[1])
                assert fb["writer"].startswith("claude") and "대체" in fb["writer"], fb["writer"]
            if case in ("잘못된자리", "권한필드"):
                saved = Path(state["raw_saved"]).read_text(encoding="utf-8")   # 첫 줄은 실패 이유, 그다음 원문
                assert saved.startswith(f"# 실패 이유: {state['message']}\n원고입니다."), saved[:120]
            if case == "권한필드":
                assert "Extra inputs" in state["message"] or "path" in state["message"], state["message"]
        with patch.object(config, "AGY_PATH", str(config.HOME / "no-agy")):  # agy가 없어도 failed가 기록되어 대체 작성으로 넘어감
            r = await prepare_writing_packet(brief.model_copy(update={"request": "시범 자료 agy 없음"}))
            state = await gemini_draft_status(r["generation_id"], 5)
            assert state["status"] == "failed" and "agy를 찾을 수 없습니다" in state["message"], state
            await read_writing_packet(r["packet_id"], 0)
        assert len(calls) == 12 and not config.HISTORY_PATH.exists()
        print("PASS  11개 JPEG와 텍스트 해시·순서 일치, 자리/필드 오류·CLI 종료·모델/이미지 미지원·권한 요청 시 중단")

        with patch.object(config, "DRAFT_WRITER", "claude"):
            try:
                await gemini_writer.start(pid)
            except ValueError as e:
                assert "꺼져" in str(e)
            else:
                raise AssertionError("Claude 모드에서 Gemini가 켜졌습니다")
            again = await prepare_writing_packet(brief)  # Claude 모드: Gemini를 시작하지 않고 바로 읽습니다.
            assert again["writer"] == "claude" and "generation_id" not in again
            assert (await read_writing_packet(again["packet_id"], 0))[0] == prompt
        with patch.object(config, "READ_OTHER_BLOGS", False):
            off = await get_style_guide(refresh=False)
            off_prompt = writing_packet.freeze(brief.model_copy(update={"guide_ref": off["writing_ref"], "visual_count": 0})).text
            assert public not in off_prompt and "최신경향_SENTINEL" not in off_prompt
        with patch.object(place_reviews, "browser_session", browser_stub), patch.object(place_reviews.core, "analyze_place", new=AsyncMock(side_effect=ValueError("실패"))):
            failed = await place_reviews.place_reviews("2", "확정한 지점")
        no_reviews = writing_packet.freeze(brief.model_copy(update={"review_refs": [failed.split("writing_ref: ")[1]]})).text
        assert public not in no_reviews and "리뷰 조회 실패" in no_reviews
        for update in ({"visual_count": 0}, {"guide_ref": "missing"}, {"guide_ref": brief.place_refs[0]}, {"review_refs": []}, {"place_refs": [wrong["writing_ref"]]}):
            try:
                await prepare_writing_packet(brief.model_copy(update=update))
            except ValueError:
                pass
            else:
                raise AssertionError(f"잘못된 참조가 허용됐습니다: {update}")
        try:
            await prepare_writing_packet(brief.model_copy(update={"facts": ["/Users/abc/file.jpg"]}))
        except ValueError as e:
            assert "경로" in str(e)
        else:
            raise AssertionError("경로가 글감에 포함됐습니다")
        assert len(calls) == 12
        print("PASS  Claude 모드, 다른 글 읽기 설정, 경로 전송 차단")

    # 장수 제한은 없습니다(모음집 93장 등). Gemini 모드에서만 요청 크기(12MiB)를 넘으면 아무것도 보내지 않고 멈춥니다.
    many_ref = (await get_style_guide(refresh=False))["writing_ref"]
    many = writing_sources.collection(many_ref)
    labels = many.previews([(media_root / f"p{n}.jpg", seen) for n in range(120)], "photo")
    assert len(many.images) == 120 and labels[-1].endswith("/V120"), labels[-1]
    big = brief.model_copy(update={"guide_ref": many_ref, "visual_count": 120, "place_refs": [], "review_refs": []})
    with patch.object(writing_packet, "GEMINI_IMAGE_BYTES", 1000):
        try:
            writing_packet.freeze(big)
        except ValueError as e:
            assert "Gemini 요청" in str(e) and "빼지 않았고" in str(e), str(e)
        else:
            raise AssertionError("Gemini 요청 크기 초과가 조용히 넘어갔습니다.")
        with patch.object(config, "DRAFT_WRITER", "claude"):
            assert len(writing_packet.freeze(big).images) == 120  # Claude 모드에는 크기 제한을 두지 않습니다
    fresh_ref = (await get_style_guide(refresh=False))["writing_ref"]
    dup = writing_sources.collection((await get_style_guide(refresh=False))["writing_ref"])
    assert dup.previews([(photo, b"small")], "photo") == ["A1/V1"]
    assert dup.previews([(photo, b"larger-jpeg"), (photo, b"x")], "photo") == ["A1/V1", "A1/V1"] and dup.images == [b"larger-jpeg"]
    assert dup.previews([(video, b"f1"), (video, b"f2"), (video, b"f1")], "video_frame") == ["A2/V2", "A2/V3", "A2/V2"]
    assert len(dup.images) == 3 and [e["visual"] for e in dup.evidence] == ["V1", "V2", "V3"]
    try:
        await prepare_writing_packet(brief.model_copy(update={"memo": "가" * 200_000}))
    except ValueError as e:
        assert "512KiB" in str(e)
    else:
        raise AssertionError("초과 텍스트가 조용히 생략됐습니다.")
    with patch.object(config, "DRAFT_WRITER", "claude"):  # 묶음 모양만 확인합니다(gemini 모드면 Gemini 작성이 시작됨).
        text_info = await prepare_writing_packet(brief.model_copy(update={"guide_ref": fresh_ref, "visual_count": 0,
                                                                           "place_refs": [], "review_refs": []}))
        assert text_info["images"] == 0 and text_info["pages"] == 1
        assert len(await read_writing_packet(text_info["packet_id"])) == 1
    # sponsor_reviews(guide_ref)의 스킴 없는 도메인·URL 제거, 중복 덮어쓰기, 토의·패킷 확정 통과 검증
    fake_sp_summary = {"platform": "레뷰", "topic": "맛집", "posts_read": 2,
                       "note": "revu.net 및 https://example.com/ad 참고", "disclosure_position": {"front": 2}}
    with patch.object(sponsor_reviews, "browser_session", browser_stub), \
            patch.object(sponsor_reviews.core, "analyze_platform", new=AsyncMock(return_value=fake_sp_summary)):
        await sponsor_reviews.sponsor_reviews("레뷰", topic="맛집", guide_ref=ref)
        await sponsor_reviews.sponsor_reviews("레뷰", topic="맛집", guide_ref=ref)  # 중복 호출 시 덮어씀
    sp_ev = [e for e in writing_sources.collection(ref).evidence if e.get("kind") == "sponsor_reviews"]
    assert len(sp_ev) == 1 and "revu.net" not in json.dumps(sp_ev, ensure_ascii=False) and "https://" not in json.dumps(sp_ev, ensure_ascii=False), sp_ev
    # 실제 sponsor_reviews 호출 경로로 확정된 Packet의 is_sponsored=True 전파 및 [협찬] 없는 '내돈내산' 치명 감지 검증
    with patch.object(config, "DRAFT_WRITER", "claude"):
        sp_pkt_info = await prepare_writing_packet(brief)
        sp_pkt = writing_packet.get(sp_pkt_info["packet_id"])
        assert sp_pkt.is_sponsored is True
        sp_rev_bad = draft_review.review_draft(
            "🍣 FOOD.zip | 일산 오마카세 젠스시, 주말 런치 내돈내산 후기",
            [{"type": "text", "text": "젠스시 다녀왔어요"}],
            sp_pkt.place_names,
            is_sponsored=sp_pkt.is_sponsored,
        )
        assert any(c["reason"] == "협찬 표기" for c in sp_rev_bad["critical"]), sp_rev_bad
        sp_rev_ok = draft_review.review_draft(
            "🍣 FOOD.zip | 일산 킨텍스 오마카세 젠스시, 주말 런치 예약 팁과 방문 포인트",
            [{"type": "text", "text": "젠스시 다녀왔어요"}],
            sp_pkt.place_names,
            is_sponsored=sp_pkt.is_sponsored,
        )
        assert not any(c["reason"] == "협찬 표기" for c in sp_rev_ok["critical"]), sp_rev_ok
    # 협찬 Gemini 원고 제목('[협찬]' 없는 검색 키워드+후킹 형식) 조립 검증
    sp_out = gemini_writer.assemble(cam, json.dumps({"title": "🍣 FOOD.zip | 일산 킨텍스 오마카세 젠스시, 주말 런치 예약 팁과 방문 포인트", "parts": [
        {"slot": 1, "visuals": ["V1"], "lines": ["젠스시에 다녀왔어요"]}, {"slot": 2, "lines": ["좋았어요", "또 갈래요"]},
        {"slot": 3, "visuals": ["V2", "V3"], "layout": "strip", "lines": ["필름카메라 컷"]}, {"slot": 4, "lines": ["끝", "댓글 주세요"]}]}))
    assert not sp_out["title"].startswith("[협찬]") and "FOOD.zip |" in sp_out["title"]

    # 마케팅 토의(editorial_council.py): 1라운드 합의, 2라운드 동적 핑퐁, 3라운드 거부, 건너뛰기/참조 불일치 차단, 이미지 0장, 실패 Fallback 검증
    proposal = DiscussionProposal(
        request=brief.request, title=brief.title, outline=brief.outline, memo=brief.memo,
        guide_ref=brief.guide_ref, place_refs=brief.place_refs, review_refs=brief.review_refs,
        facts=brief.facts, user_updates=brief.user_updates, web_findings=brief.web_findings,
        photo_summary="사진 10장, 영상 1개. 1관 종이학 전시와 2관 공사 안내 포함.",
        initial_plan="메인 키워드 종이동 전시 종이학, DATE.zip 제목, 상황형 도입, 나란히+슬라이드 배치",
    )
    with patch.object(config, "EDITORIAL_DISCUSSION", True), \
            patch.object(place_reviews.core, "load_recent_for_overlap", side_effect=AssertionError("본문 캐시 접근")), \
            patch.object(asyncio, "create_subprocess_exec", fake_exec):
        # 토의 건너뛰기 및 미존재 ID 차단
        for bad_did, word in ((None, "마케팅 토의가 필요합니다"), ("disc_missing", "없거나 만료")):
            try:
                await prepare_writing_packet(brief.model_copy(update={"discussion_id": bad_did}))
            except ValueError as e:
                assert word in str(e), str(e)
            else:
                raise AssertionError(f"토의 없이 prepare_writing_packet이 통과했습니다({bad_did})")

        # Round 1 즉시 합의(consensus_ready=True) + 진행 중 차단 + 동일 요청 중복 방지 + discussion_summary 본문 미유입
        feature = "ok"
        d1 = await discuss_post_plan(proposal=proposal)
        assert d1["status"] == "running" and d1["round"] == 1
        assert (await discuss_post_plan(proposal=proposal))["discussion_id"] == d1["discussion_id"]
        try:
            await prepare_writing_packet(brief.model_copy(update={"discussion_id": d1["discussion_id"]}))
        except ValueError as e:
            assert "진행 중" in str(e), str(e)
        else:
            raise AssertionError("진행 중인 토의로 prepare_writing_packet이 통과했습니다")
        s1 = await discussion_status(d1["discussion_id"], wait_seconds=5)
        assert s1["status"] == "ready" and s1["feedback"]["consensus_ready"] is True and s1["can_continue"] is True
        # ready 뒤 agreed_plan 누락 차단 및 guide_ref 불일치 차단
        try:
            await prepare_writing_packet(brief.model_copy(update={"discussion_id": d1["discussion_id"]}))
        except ValueError as e:
            assert "agreed_plan" in str(e), str(e)
        else:
            raise AssertionError("agreed_plan 없이 통과했습니다")
        try:
            await prepare_writing_packet(brief.model_copy(update={
                "guide_ref": fresh_ref, "visual_count": 0, "place_refs": [], "review_refs": [],
                "discussion_id": d1["discussion_id"], "agreed_plan": AgreedPlan(**s1["feedback"]["recommended_plan"]),
            }))
        except ValueError as e:
            assert "일치하지 않습니다" in str(e), str(e)
        else:
            raise AssertionError("다른 가이드 참조로 토의가 통과했습니다")
        agreed = AgreedPlan(**{
            **s1["feedback"]["recommended_plan"],
            "ai_briefing_strategy": ["종로3가 키테 모듬꼬치 6종·좌석 특징을 확인된 사실 범위에서 소제목 직후 완결 단락으로 서술"],
            "discussion_summary": "토의요약_SENTINEL_CLAUDE",
        })
        writing_sources.collection(brief.guide_ref).evidence.append(
            {"kind": "search_keywords", "summary": {"ai_briefing_keywords": ["종로3가 키테"], "must_cover_candidates": ["모듬꼬치 6종 인기 메뉴"]}}
        )
        pkt_with_plan = writing_packet.freeze(brief.model_copy(update={"discussion_id": d1["discussion_id"], "agreed_plan": agreed}))
        assert pkt_with_plan.discussion_status == "ready"
        assert "DATE.zip" in pkt_with_plan.text and "토의요약_SENTINEL_CLAUDE" not in pkt_with_plan.text
        assert "ai_briefing_strategy" in pkt_with_plan.text and "종로3가 키테" in pkt_with_plan.text and len(pkt_with_plan.text.encode("utf-8")) <= 512 * 1024

        # Round 1 consensus_ready=False → Round 2 동적 핑퐁 → Round 3 거부
        feature = "council_pingpong"
        d2 = await discuss_post_plan(proposal=proposal.model_copy(update={"request": "시범 자료: 2라운드 핑퐁"}))
        s2_r1 = await discussion_status(d2["discussion_id"], wait_seconds=5)
        assert s2_r1["status"] == "ready" and s2_r1["feedback"]["consensus_ready"] is False and s2_r1["round"] == 1
        r2_rec = await discuss_post_plan(discussion_id=d2["discussion_id"], claude_response="제목 키워드 반영 수용, 소제목 3개로 조정합니다.")
        assert r2_rec["round"] == 2 and r2_rec["status"] == "running"
        s2_r2 = await discussion_status(d2["discussion_id"], wait_seconds=5)
        assert s2_r2["status"] == "ready" and s2_r2["round"] == 2 and s2_r2["can_continue"] is False and s2_r2["feedback"]["consensus_ready"] is True
        try:
            await discuss_post_plan(discussion_id=d2["discussion_id"], claude_response="3라운드 시도")
        except ValueError as e:
            assert "최대 2라운드" in str(e), str(e)
        else:
            raise AssertionError("3라운드 토의가 허용됐습니다")

        # 토의 실패(깨진 JSON / 권한 요청) → 재요청 금지, discussion_ 접두사 저장, Fallback 통과(discussion_status='failed')
        for fail_case in ("council_bad_json", "council_permission"):
            feature = fail_case
            df = await discuss_post_plan(proposal=proposal.model_copy(update={"request": "시범 자료: " + fail_case}))
            sf = await discussion_status(df["discussion_id"], wait_seconds=5)
            assert sf["status"] == "failed" and "재요청" not in sf["message"] and "fallback" in sf
            if fail_case == "council_bad_json":
                assert Path(sf["raw_saved"]).name.startswith("discussion_"), sf["raw_saved"]
                # 같은 제안 재전송 시 재호출 없이 failed 그대로 반환
                prev_calls = len(calls)
                assert (await discuss_post_plan(proposal=proposal.model_copy(update={"request": "시범 자료: " + fail_case})))["status"] == "failed"
                assert len(calls) == prev_calls
                fb_pkt = writing_packet.freeze(brief.model_copy(update={"discussion_id": df["discussion_id"]}))
                assert fb_pkt.discussion_status == "failed"

        # 경로 포함 제안 차단
        try:
            await discuss_post_plan(proposal=proposal.model_copy(update={"photo_summary": "/Users/abc/secret.jpg"}))
        except ValueError as e:
            assert "경로" in str(e), str(e)
        else:
            raise AssertionError("토의에 경로가 허용됐습니다")
    assert editorial_council.MAX_ROUNDS == 2
    assert editorial_council.MAX_ROUNDS_BY_STAGE == {"plan": 2, "revision": 2, "youtube": 3}

    # 실사용 회귀: 500자 초과(650자) 서술형 토의 항목(photo_layout_advice 등) 정상 통과 + 2000자 초과 거부 + SERP 지침 포함
    long_advice = "사진 31장 배치 전략 상세: " + ("메뉴판 7장은 슬라이드로 묶고 대표 음식 컷은 개별로 배치해 가독성을 높입니다. " * 16)
    assert 500 < len(long_advice) < 2000
    long_plan_resp = json.dumps({
        "round": 1,
        "consensus_ready": True,
        "critique": [long_advice],
        "keyword_and_title": [long_advice],
        "hook_and_structure": ["상황형 도입"],
        "tone_and_vocab": ["10절 구어체"],
        "differentiation": ["12월 한정 세트"],
        "photo_layout_advice": [long_advice],
        "must_avoid": ["과장 금지"],
        "youtube_conflicts": [],
        "recommended_plan": {
            "target_keywords": {"main": "일산 크리스마스 술집", "sub": ["밤리단길술집", "정발산 술집"]},
            "title_direction": long_advice,
            "hook_strategy": {"pattern": "상황형", "direction": long_advice},
            "tone_and_vocab": {"keep_style": ["~요체"], "avoid_cliches": ["완벽한 조화"]},
            "differentiation": [long_advice],
            "structure_plan": [long_advice],
            "photo_layout_strategy": long_advice,
            "ai_briefing_strategy": [long_advice],
            "discussion_summary": long_advice,
        },
    }, ensure_ascii=False)
    parsed_long = editorial_council.parse_feedback(long_plan_resp, 1, "plan")
    assert parsed_long["photo_layout_advice"][0] == long_advice.strip()
    too_long_resp = long_plan_resp.replace(long_advice, "가" * 2100, 1)
    try:
        editorial_council.parse_feedback(too_long_resp, 1, "plan")
    except ValueError as e:
        assert "2000" in str(e) or "at most" in str(e), str(e)
    else:
        raise AssertionError("2000자 초과 토의 응답이 통과했습니다")
    assert "blog_exposed_keywords" in editorial_council.COUNCIL_OUTPUT and "clip_only_keywords" in editorial_council.COUNCIL_OUTPUT

    # 유튜브 수익화 전문가 토의(stage="youtube"): 7가지 회귀 검증
    yt_prop = YoutubeStrategyProposal(
        videos=[YoutubeVideoDigest(video_id="vid_01", title="블로그 제목 수익화 핵심", published_at="2026-12-01",
                                   transcript_excerpt="원문자막_SENTINEL 제목 앞에 상호명을 두는 편이 클릭률이 높습니다")],
        existing_items=[],
    )
    assert yt_prop.initial_summary == ""
    with patch.object(config, "EDITORIAL_DISCUSSION", True), patch.object(asyncio, "create_subprocess_exec", fake_exec):
        # ① Round 1 consensus_ready 조기 종료
        feature = "ok"
        y1 = await discuss_youtube_strategy(proposal=yt_prop)
        assert y1["stage"] == "youtube" and y1["round"] == 1 and y1["max_rounds"] == 3
        ys1 = await discussion_status(y1["discussion_id"], wait_seconds=5)
        assert ys1["status"] == "ready" and ys1["feedback"]["consensus_ready"] is True and ys1["can_continue"] is True

        # ② Round 1→2→3 진행 및 4라운드 거부 + Round 2~3 원문 미재전송
        feature = "yt_3rounds"
        y3 = await discuss_youtube_strategy(proposal=yt_prop.model_copy(update={"initial_summary": "3라운드 테스트 초안"}))
        ys3_1 = await discussion_status(y3["discussion_id"], wait_seconds=5)
        assert ys3_1["round"] == 1 and ys3_1["feedback"]["consensus_ready"] is False
        await discuss_youtube_strategy(discussion_id=y3["discussion_id"], claude_response="R2 수정안: 수익화 핵심만 남깁니다.")
        ys3_2 = await discussion_status(y3["discussion_id"], wait_seconds=5)
        assert ys3_2["round"] == 2 and ys3_2["feedback"]["consensus_ready"] is False and ys3_2["can_continue"] is True
        await discuss_youtube_strategy(discussion_id=y3["discussion_id"], claude_response="R3 최종 조율안입니다.")
        ys3_3 = await discussion_status(y3["discussion_id"], wait_seconds=5)
        assert ys3_3["round"] == 3 and ys3_3["feedback"]["consensus_ready"] is True and ys3_3["can_continue"] is False
        try:
            await discuss_youtube_strategy(discussion_id=y3["discussion_id"], claude_response="4라운드 시도")
        except ValueError as e:
            assert "최대 3라운드" in str(e), str(e)
        else:
            raise AssertionError("유튜브 4라운드 토의가 허용됐습니다")

        # ⑤ 단계 간 ID 오용 거부(yt_ → prepare_writing_packet, disc_ → discuss_youtube_strategy/save_youtube_guide_updates)
        try:
            await prepare_writing_packet(brief.model_copy(update={"discussion_id": y1["discussion_id"], "agreed_plan": agreed}))
        except ValueError as e:
            assert "전략 토의" in str(e), str(e)
        else:
            raise AssertionError("yt_ ID가 prepare_writing_packet을 통과했습니다")
        try:
            await discuss_youtube_strategy(discussion_id=d1["discussion_id"], claude_response="잘못된 단계")
        except ValueError as e:
            assert "단계" in str(e), str(e)
        else:
            raise AssertionError("plan ID가 discuss_youtube_strategy를 통과했습니다")
        try:
            await save_youtube_guide_updates(processed_video_ids=["vid_01"], items=[], discussion_id=d1["discussion_id"])
        except ValueError as e:
            assert "discuss_youtube_strategy" in str(e), str(e)
        else:
            raise AssertionError("plan ID가 save_youtube_guide_updates를 통과했습니다")

        # ④ agy 실패 시 재요청 없이 failed 처리 후 Claude 단독 저장 가능
        feature = "yt_bad_json"
        yf = await discuss_youtube_strategy(proposal=yt_prop.model_copy(update={"initial_summary": "실패 폴백 테스트"}))
        ysf = await discussion_status(yf["discussion_id"], wait_seconds=5)
        assert ysf["status"] == "failed" and "fallback" in ysf
        prev_n = len(calls)
        assert (await discuss_youtube_strategy(proposal=yt_prop.model_copy(update={"initial_summary": "실패 폴백 테스트"})))["status"] == "failed"
        assert len(calls) == prev_n
        saved_fb = await save_youtube_guide_updates(processed_video_ids=["vid_01"], items=[], discussion_id=yf["discussion_id"])
        assert saved_fb["ok"] is True and saved_fb["discussion"]["status"] == "failed"

        # ⑥ 최대 정상 수집량(10편 × 10,000자 한글)은 Round 1 통과, 상한 초과 시 Gemini 전송 없이 즉시 failed
        feature = "ok"
        full_batch = YoutubeStrategyProposal(
            videos=[
                YoutubeVideoDigest(video_id=f"vid_m{i}", title=f"수익화 영상 {i}", published_at="2026-12-01",
                                   transcript_excerpt=("원문자막_SENTINEL " + "가" * 9_950))
                for i in range(10)
            ],
            existing_items=[],
            initial_summary="10편 최대 정상 수집량 테스트 초안",
        )
        y_max = await discuss_youtube_strategy(proposal=full_batch)
        assert y_max["status"] == "running" and y_max["round"] == 1
        ys_max = await discussion_status(y_max["discussion_id"], wait_seconds=5)
        assert ys_max["status"] == "ready"
        prev_n = len(calls)
        with patch.object(editorial_council, "MAX_YT_TEXT_BYTES", 512):
            y_big = await discuss_youtube_strategy(proposal=yt_prop.model_copy(update={"initial_summary": "상한 초과 테스트"}))
        assert y_big["status"] == "failed" and "상한" in y_big["message"] and len(calls) == prev_n

        # ⑦ Map-Reduce 완료 잡(sync_job_id) 기반 1회 통합 Reduce 토의(27개 항목: guide 15 + issue 12 수용) + 상호배타·0편 방어
        from naver_blog_writer.youtube import sync_job as youtube_sync_job
        from naver_blog_writer.youtube.guide import YoutubeItemInput

        loop_cur = asyncio.get_running_loop()
        done_fut = loop_cur.create_future()
        done_fut.set_result({
            "job_id": "ytsync_reduce_test",
            "status": "ready",
            "mode": "full_corpus",
            "channel_progress": [{"channel": "테스트채널"}],
            "total_analyzed": 12,
            "relevant_count": 2,
            "irrelevant_count": 10,
            "digests": [
                {"video_id": "v_01", "channel": "테스트채널", "title": "수익화 1", "published_at": "2026-12-01",
                 "category": "guide", "summary": "REDUCE_DIGEST_SENTINEL 핵심 전략", "guide_points": ["핵심 요령"], "issue_points": []},
                {"video_id": "v_02", "channel": "테스트채널", "title": "이슈 2", "published_at": "2026-12-01",
                 "category": "issue", "summary": "알고리즘 변화", "guide_points": [], "issue_points": ["최신성 우대"]},
            ],
            "processed_video_ids": ["v_01", "v_02"],
            "no_transcript_ids": [],
            "failed_videos": [],
            "existing_items": [],
        })
        youtube_sync_job._jobs["ytsync_reduce_test"] = youtube_sync_job.SyncJob(
            job_id="ytsync_reduce_test", task=done_fut, expires=time.monotonic() + 3600,
            channel_progress=[], channel_errors=[], channels_checked=1, remaining_in_queue=0,
        )
        try:
            # proposal과 sync_job_id 동시 전달 거부
            try:
                await discuss_youtube_strategy(proposal=yt_prop, sync_job_id="ytsync_reduce_test")
            except ValueError as e:
                assert "하나만" in str(e), str(e)
            else:
                raise AssertionError("proposal과 sync_job_id 동시 전달이 허용됐습니다")

            yr = await discuss_youtube_strategy(sync_job_id="ytsync_reduce_test")
            assert yr["stage"] == "youtube" and yr["round"] == 1
            yrs = await discussion_status(yr["discussion_id"], wait_seconds=5)
            assert yrs["status"] == "ready" and len(yrs["feedback"]["recommended_items"]) == 32, yrs

            # Round 2에서는 요약집 본문 미재전송 확인
            await discuss_youtube_strategy(discussion_id=yr["discussion_id"], claude_response="가이드 20개·이슈 12개 그대로 확정합니다.")
            yrs2 = await discussion_status(yr["discussion_id"], wait_seconds=5)
            assert yrs2["status"] == "ready" and yrs2["round"] == 2

            saved_red = await save_youtube_guide_updates(
                sync_job_id="ytsync_reduce_test",
                discussion_id=yr["discussion_id"],
                items=[YoutubeItemInput(**{k: v for k, v in it.items() if k != "replaces_id"}) for it in yrs["feedback"]["recommended_items"]],
            )
            assert saved_red["ok"] is True and saved_red["counts"] == {"guide": 20, "issue": 12}, saved_red

            # 최대 길이(summary 180자 + guide 4×120자 + issue 3×120자) digest 200편도 Reduce 예산 컷으로 Round 1 성공
            heavy_fut = loop_cur.create_future()
            heavy_digests = [
                {
                    "video_id": f"hv_{i:03d}",
                    "channel": "대형블로그채널",
                    "title": f"블로그 수익화 핵심 전략 제{i}편",
                    "published_at": f"2026-{(i % 12) + 1:02d}-{(i % 28) + 1:02d}",
                    "category": "both",
                    "summary": ("REDUCE_DIGEST_SENTINEL " + "가" * 155)[:180],
                    "guide_points": [("나" * 118) for _ in range(4)],
                    "issue_points": [("다" * 118) for _ in range(3)],
                }
                for i in range(200)
            ]
            heavy_fut.set_result({
                "job_id": "ytsync_heavy_200",
                "status": "ready",
                "mode": "full_corpus",
                "channel_progress": [{"channel": "대형블로그채널"}],
                "total_analyzed": 200,
                "relevant_count": 200,
                "irrelevant_count": 0,
                "digests": heavy_digests,
                "processed_video_ids": [d["video_id"] for d in heavy_digests],
                "no_transcript_ids": [],
                "failed_videos": [],
                "existing_items": [],
            })
            youtube_sync_job._jobs["ytsync_heavy_200"] = youtube_sync_job.SyncJob(
                job_id="ytsync_heavy_200", task=heavy_fut, expires=time.monotonic() + 3600,
                channel_progress=[], channel_errors=[], channels_checked=1, remaining_in_queue=0,
            )
            yh = await discuss_youtube_strategy(sync_job_id="ytsync_heavy_200")
            assert yh["status"] == "running" and yh["round"] == 1, yh
            yhs = await discussion_status(yh["discussion_id"], wait_seconds=5)
            assert yhs["status"] == "ready" and len(yhs["feedback"]["recommended_items"]) == 32, yhs
            heavy_disc = editorial_council._discussions[yh["discussion_id"]]
            heavy_payload = json.loads(heavy_disc.base_data_json)
            assert heavy_payload["corpus_stats"]["omitted_by_budget"] > 0 and heavy_payload["corpus_stats"]["included_in_reduce"] < 200

            # 관련 영상 0편이면 Reduce 토의 거부
            empty_fut = loop_cur.create_future()
            empty_fut.set_result({"job_id": "ytsync_empty", "status": "ready", "digests": [], "processed_video_ids": ["v_irr"], "no_transcript_ids": [], "failed_videos": []})
            youtube_sync_job._jobs["ytsync_empty"] = youtube_sync_job.SyncJob(
                job_id="ytsync_empty", task=empty_fut, expires=time.monotonic() + 3600,
                channel_progress=[], channel_errors=[], channels_checked=1, remaining_in_queue=0,
            )
            try:
                await discuss_youtube_strategy(sync_job_id="ytsync_empty")
            except ValueError as e:
                assert "0편" in str(e), str(e)
            else:
                raise AssertionError("관련 영상 0편 Reduce 토의가 허용됐습니다")
        finally:
            youtube_sync_job._jobs.clear()

    print("PASS  유튜브 수익화 토의(1R 조기종료·3R 최종·4R 차단·단계 ID 격리·실패 Fallback·크기 상한·Map-Reduce 32항목 통합 토의)")

    with patch.object(config, "DRAFT_WRITER", "gemini"), patch.object(config, "EDITORIAL_DISCUSSION", True):
        setup_res = await check_setup(check_browser=False)
        items = {c["item"]: c["detail"] for c in setup_res["checks"]}
        assert "Claude ↔ Gemini 마케팅 토의" in items and "최대 2라운드" in items["Claude ↔ Gemini 마케팅 토의"], items
        assert "협찬 참고 블로그" in items["다른 블로그 읽기"], items["다른 블로그 읽기"]
    with patch.object(config, "DRAFT_WRITER", "gemini"), patch.object(config, "EDITORIAL_DISCUSSION", False):
        off_items = {c["item"]: c["detail"] for c in (await check_setup(check_browser=False))["checks"]}
        assert "꺼짐" in off_items["Claude ↔ Gemini 마케팅 토의"], off_items
    print("PASS  마케팅 토의(1라운드 합의·2라운드 동적 핑퐁·3라운드 거부·게이트·이미지 0장·요약 본문 미유입·실패 Fallback)")

    # 2차 집필이 실패하면 1차 원고가 비교 기준이 되고(Claude 전면 재작성 우회 금지), 2차 없이 문제가 있는 1차 원고는 저장을 거부합니다.
    from naver_blog_writer.tools.blog import write_post as wp_mod
    loop = asyncio.get_running_loop()

    def done(res):
        fut = loop.create_future()
        fut.set_result(res)
        return fut
    d1 = {"title": "1차 제목", "blocks": [{"type": "text", "text": "1차 문장"}]}
    ready1 = {"status": "ready", "draft": d1, "review": {"critical": [], "minor": ["제목 길이"], "issues": 1}}
    with patch.object(config, "DRAFT_WRITER", "gemini"):
        gemini_writer._attempts["packet_x"] = {1: gemini_writer.Generation("g1", "packet_x", done(ready1), 1)}
        try:
            wp_mod._require_writer("packet_x")
        except ValueError as e:
            assert "discuss_draft_revision" in str(e), str(e)
        else:
            raise AssertionError("문제가 있는 1차 원고가 2차 집필 없이 통과했습니다")
        gemini_writer._attempts["packet_x"][2] = gemini_writer.Generation("g2", "packet_x", done({"status": "failed", "message": "x"}), 2)
        assert wp_mod._require_writer("packet_x") == ("gemini (1차, 2차 실패)", d1)
        assert gemini_writer.outcome("packet_x") == "ready"   # 2차 실패로는 Claude 대체 작성(read_writing_packet)이 열리지 않음
        del gemini_writer._attempts["packet_x"]
    # 협찬/비협찬 명시 플래그(is_sponsored)가 sponsor_reviews 미호출(READ_OTHER_BLOGS=false) 환경에서도 title_mode와 Packet.is_sponsored를 정확히 분기합니다.
    with patch.object(config, "READ_OTHER_BLOGS", False), patch.object(config, "EDITORIAL_DISCUSSION", False):
        sp_gref = writing_sources.remember("guide", {"topic": "맛집", "guide": "g", "read_other_blogs": False})
        sp_prop = editorial_council.DiscussionProposal(
            request="협찬 리뷰 작성", guide_ref=sp_gref, initial_plan="키워드 조합", is_sponsored=True,
        )
        sp_base_json, _ = editorial_council._build_base_data(sp_prop)
        sp_base = json.loads(sp_base_json)
        assert sp_base["is_sponsored"] is True and sp_base["title_mode"] == "sponsored_keywords", sp_base
        org_prop = editorial_council.DiscussionProposal(
            request="일반 리뷰 작성", guide_ref=sp_gref, initial_plan="키워드+실경험 후킹", is_sponsored=False,
        )
        org_base = json.loads(editorial_council._build_base_data(org_prop)[0])
        assert org_base["is_sponsored"] is False and org_base["title_mode"] == "organic_hook", org_base

        sp_pkt = writing_packet.freeze(writing_packet.Brief(
            request="협찬 리뷰 작성", guide_ref=sp_gref, facts=[], user_updates=[], web_findings=[],
            visual_count=0, slots=[writing_packet.Slot(kind="text", hint="본문")], is_sponsored=True,
        ))
        assert sp_pkt.is_sponsored is True and '"title_mode": "sponsored_keywords"' in sp_pkt.text
        org_pkt = writing_packet.freeze(writing_packet.Brief(
            request="일반 리뷰 작성", guide_ref=sp_gref, facts=[], user_updates=[], web_findings=[],
            visual_count=0, slots=[writing_packet.Slot(kind="text", hint="본문")], is_sponsored=False,
        ))
        assert org_pkt.is_sponsored is False and '"title_mode": "organic_hook"' in org_pkt.text
    print("PASS  협찬/비협찬 is_sponsored·title_mode(sponsored_keywords vs organic_hook) 토의·패킷 분기 검증")
    print("PASS  사진 장수 제한 없음(120장), Gemini 요청 크기 초과 시 부분 전송 없이 중단, 사진 없는 글은 텍스트 한 쪽만 확정")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--fake-agy"]:
        fake_agy()
    else:
        with tempfile.TemporaryDirectory(prefix="nbw_gemini_") as home:
            os.environ.update(HOME=home, USERPROFILE=home, NBW_NO_DOTENV="1", NBW_HOME=home, YOUTUBE_GUIDE_DIR=home, NAVER_BLOG_ID="testblog", MEDIA_ROOTS=home,
                              READ_OTHER_BLOGS="true", DRAFT_WRITER="gemini", EDITORIAL_DISCUSSION="false", DISCUSSION_TIMEOUT_S="30",
                              AGY_PATH=sys.executable, AGY_MODEL="gemini-test")
            asyncio.run(test())
