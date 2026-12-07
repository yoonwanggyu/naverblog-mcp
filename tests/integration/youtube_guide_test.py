"""유튜브 채널 관리, `/videos` 탭 1년 백필→3개월 증분 전환·잘림 감지·라운드 로빈, VTT 파싱,
중복 교체·오래된 순 삭제, 부록 C 조립을 로컬 픽스처로 검증합니다. 외부 네트워크에 접속하지 않습니다.

    uv run python tests/integration/youtube_guide_test.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path

tmp = Path(tempfile.mkdtemp(prefix="nbw_yt_"))
os.environ["NBW_NO_DOTENV"] = "1"
os.environ.update(
    NBW_HOME=str(tmp / "home"),
    YOUTUBE_GUIDE_DIR=str(tmp / "home"),
    NAVER_BLOG_ID="testblog",
    MEDIA_ROOTS=str(tmp),
)

from naver_blog_writer import config  # noqa: E402
from naver_blog_writer.core.writing import style  # noqa: E402
from naver_blog_writer.tools.system.check_setup import check_setup  # noqa: E402
from naver_blog_writer.tools.youtube.manage_youtube_channels import manage_youtube_channels  # noqa: E402
from naver_blog_writer.tools.youtube.save_youtube_guide_updates import save_youtube_guide_updates  # noqa: E402
from naver_blog_writer.youtube import guide as youtube_guide  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


SAMPLE_VTT = """WEBVTT
Kind: captions
Language: ko

00:00:01.000 --> 00:00:03.000
안녕하세요 <c>블퇴기</c>입니다

00:00:03.000 --> 00:00:05.000
안녕하세요 블퇴기입니다
제목 앞에 상호명을 두는 게 좋습니다

00:00:05.000 --> 00:00:07.000
제목 앞에 상호명을 두는 게 좋습니다
"""


async def main() -> None:
    now = 1_796_280_000.0  # 기준 시각
    day = 86400.0

    # 1) 채널 기본 시드(@블퇴기, backfill_done=False), URL/한글 퍼센트 인코딩 정규화, 추가·중복·삭제
    listed = await manage_youtube_channels(action="list")
    check("최초 실행 시 @블퇴기 1회 자동 시드(backfill_done=False)",
          listed["count"] == 1 and listed["channels"][0]["handle"] == "@블퇴기" and listed["channels"][0]["backfill_done"] is False,
          str(listed))
    dup = await youtube_guide.add_channel("https://www.youtube.com/@%EB%B8%94%ED%87%B4%EA%B8%B0/videos", resolve=False)
    check("한글 퍼센트 인코딩 동일 채널 중복 차단", dup["added"] is False and len(dup["channels"]) == 1)
    added = await youtube_guide.add_channel("https://www.youtube.com/@testcreator/videos", resolve=False)
    check("신규 채널 링크 추가(backfill_done=False)",
          added["added"] is True and len(added["channels"]) == 2 and added["channel"]["backfill_done"] is False)
    removed = await manage_youtube_channels(action="remove", url="@testcreator")
    check("채널 삭제 동작", removed["removed"] is True and len(removed["channels"]) == 1)
    try:
        youtube_guide.parse_channel_input("https://example.com/@notyt")
        check("비유튜브 URL 거부", False)
    except ValueError:
        check("비유튜브 URL 거부", True)

    # 2) VTT 파싱 및 연속 중복 제거 + wrap_transcript URL 치환
    vtt_clean = youtube_guide.parse_vtt_text(SAMPLE_VTT)
    check("VTT 타임스탬프·태그·연속 중복 줄 제거",
          vtt_clean == "안녕하세요 블퇴기입니다\n제목 앞에 상호명을 두는 게 좋습니다", repr(vtt_clean))
    wrapped_url, _ = youtube_guide.wrap_transcript("자막 속 링크 https://example.com/abc 를 제거합니다")
    check("wrap_transcript가 자막 속 URL을 자동 치환", "https://" not in wrapped_url and "[링크제외]" in wrapped_url, wrapped_url)

    # 3) topic_key 정규화 및 입력 검증(120자 초과, URL, META_LINE, 존재하지 않는 replaces_id 거부)
    check("topic_key snake_case 정규화(40자)", youtube_guide.normalize_topic_key("  Title - Keyword / 순서!! ") == "title_keyword_순서")
    for label, bad_item in (
        ("120자 초과 rule 거부", {"bucket": "guide", "topic_key": "k1", "rule": "가" * 121, "video_id": "v1"}),
        ("URL 포함 rule 거부", {"bucket": "guide", "topic_key": "k2", "rule": "참고 https://example.com 보세요", "video_id": "v1"}),
        ("META_LINE rule 거부", {"bucket": "guide", "topic_key": "k3", "rule": "사진 2장을 나란히 넣으세요", "video_id": "v1"}),
        ("없는 replaces_id 거부", {"bucket": "guide", "topic_key": "k4", "rule": "정상 규칙입니다", "video_id": "v1", "replaces_id": "yt_nonexistent"}),
    ):
        try:
            await save_youtube_guide_updates(items=[youtube_guide.YoutubeItemInput.model_validate(bad_item)])
            check(label, False)
        except Exception:
            check(label, True)

    # 4) /videos 탭 수집: 고정 옛 영상(400일 전) 제외, 1년 내(200일 전·30일 전) 포함, 한글 제목·정확한 게시일 보강
    tab_entries = [
        {"video_id": "vid_pinned_old", "title": "Old Pinned Video", "timestamp": now - 400 * day, "published_at": "2025-10-01", "view_count": 99000},
        {"video_id": "vid_new_1", "title": "English Auto Title", "timestamp": now - 30 * day, "published_at": "2026-11-01", "view_count": 15000},
        {"video_id": "vid_mid_200d", "title": "200 Days Ago Video", "timestamp": now - 200 * day, "published_at": "2026-05-15", "view_count": 8000},
        {"video_id": "vid_no_sub", "title": "자막 없는 브이로그", "timestamp": now - 20 * day, "published_at": "2026-11-12", "view_count": 1200},
        {"video_id": "vid_fail_1", "title": "일시 오류 테스트 영상", "timestamp": now - 10 * day, "published_at": "2026-11-22", "view_count": 900},
        {"video_id": "vid_too_old", "title": "Over 1 Year Old", "timestamp": now - 420 * day, "published_at": "2025-09-01", "view_count": 5000},
    ]

    def fake_tab_lister(url: str, max_entries: int) -> tuple[dict[str, str], list[dict]]:
        return {"channel_id": "UC1234567890123456789012", "name": "블퇴기"}, tab_entries[:max_entries]

    def fake_sub(vid: str) -> tuple[str, dict[str, str]]:
        if vid == "vid_new_1":
            return "ok", {"text": "가" * 12_000, "title": "원본 한국어 제목 2026", "published_at": "2026-11-03"}
        if vid == "vid_mid_200d":
            return "ok", {"text": "200일 전 영상 자막입니다", "title": "200일 전 한국어 제목", "published_at": "2026-05-17"}
        if vid == "vid_no_sub":
            return "no_transcript", {"error": "없음"}
        return "failed", {"error": "HTTP 429"}

    fetched = await youtube_guide.fetch_updates(now_ts=now, tab_lister=fake_tab_lister, transcript_fetcher=fake_sub)
    got_ids = [v["video_id"] for v in fetched["videos"]]
    check("/videos 1년 백필: 고정·1년초과 제외, 200일전·30일전 포함 + 한국어 제목·게시일 보강 + 10,000자 발췌",
          got_ids == ["vid_new_1", "vid_mid_200d"]
          and fetched["videos"][0]["title"] == "원본 한국어 제목 2026"
          and fetched["videos"][0]["published_at"] == "2026-11-03"
          and fetched["videos"][0]["truncated"] is True
          and fetched["videos"][0]["transcript"].startswith("<<<TRANSCRIPT_DATA>>>")
          and fetched["no_transcript_ids"] == ["vid_no_sub"] and len(fetched["failed_videos"]) == 1,
          str(got_ids))
    check("fetch_updates는 ledger.json을 바꾸지 않음", not youtube_guide.ledger_path().exists())
    check("해석한 channel_id를 channels.json에 캐시(backfill_done은 아직 False)",
          youtube_guide.load_channels()[0]["channel_id"] == "UC1234567890123456789012"
          and youtube_guide.load_channels()[0]["backfill_done"] is False)

    # 5) save_updates: guide/issue 저장, 중복 topic_key 교체, 상한(guide 20 / issue 12) 초과 시 오래된 순 삭제
    seed_items = [
        {"bucket": "guide", "topic_key": f"g_{i:02d}", "rule": f"작성 요령 {i}번입니다", "video_id": f"v{i}",
         "channel": "블퇴기", "published_at": f"2026-11-{i + 1:02d}"}
        for i in range(20)
    ] + [
        {"bucket": "issue", "topic_key": f"i_{i:02d}", "rule": f"블로그 이슈 {i}번입니다", "video_id": f"vi{i}",
         "channel": "블퇴기", "published_at": f"2026-11-{i + 1:02d}"}
        for i in range(12)
    ]
    res1 = youtube_guide.save_updates(
        processed_video_ids=["vid_new_1", "vid_mid_200d"],
        items=seed_items,
        no_transcript_ids=["vid_no_sub"],
        failed_videos=[{"video_id": "vid_fail_1", "error": "429"}],
    )
    check("초기 저장 및 두 마크다운 파일 생성",
          res1["counts"] == {"guide": 20, "issue": 12}
          and youtube_guide.guide_path().is_file() and youtube_guide.issues_path().is_file())

    res2 = youtube_guide.save_updates(
        items=[
            {"bucket": "guide", "topic_key": "g_05", "rule": "작성 요령 5번 최신 개정판입니다", "video_id": "v_upd", "channel": "블퇴기", "published_at": "2026-12-02"},
            {"bucket": "guide", "topic_key": "g_new", "rule": "신규 수익화 팁입니다", "video_id": "v_new", "channel": "블퇴기", "published_at": "2026-12-03"},
            {"bucket": "issue", "topic_key": "i_new", "rule": "12월 홈판 로직 변화 이슈입니다", "video_id": "vi_new", "channel": "블퇴기", "published_at": "2026-12-03"},
        ],
    )
    check("중복 topic_key 교체 및 상한 초과 시 가장 오래된 항목 자동 삭제",
          len(res2["replaced"]) == 1 and res2["replaced"][0]["topic_key"] == "g_05"
          and {e["topic_key"] for e in res2["evicted"]} == {"g_00", "i_00"}
          and res2["counts"] == {"guide": 20, "issue": 12})

    # 6) ledger 재시도 정책 + 다음 fetch에서 서버 주도 backfill_done=True 자동 전환 + 90일 증분 창 적용
    fetched2 = await youtube_guide.fetch_updates(now_ts=now, tab_lister=fake_tab_lister, transcript_fetcher=fake_sub)
    check("failed 1회 영상은 재시도(이때는 아직 backfill_done=False)",
          [x["video_id"] for x in fetched2["failed_videos"]] == ["vid_fail_1"]
          and youtube_guide.load_channels()[0]["backfill_done"] is False)
    youtube_guide.save_updates(failed_videos=[{"video_id": "vid_fail_1", "error": "429 again"}])
    # 모든 365일 영상이 processed/no_transcript/failed(2회)로 종결 → 다음 fetch에서 서버가 backfill_done=True 자동 전환!
    fetched3 = await youtube_guide.fetch_updates(now_ts=now, tab_lister=fake_tab_lister, transcript_fetcher=fake_sub)
    check("365일 영상 모두 종결 시 다음 fetch에서 서버가 backfill_done=True 자동 전환",
          not fetched3["videos"] and not fetched3["failed_videos"]
          and youtube_guide.load_channels()[0]["backfill_done"] is True
          and fetched3["channel_progress"][0].get("backfill_completed") is True
          and fetched3["channel_progress"][0]["mode"] == "incremental_3m",
          str(fetched3["channel_progress"]))

    # 90일 증분 모드 검증: 200일 전 새 미처리 영상은 무시하고, 30일 전 새 영상만 수집!
    inc_entries = [
        {"video_id": "vid_inc_30d", "title": "30d New", "timestamp": now - 30 * day, "published_at": "2026-11-03", "view_count": 500},
        {"video_id": "vid_inc_200d", "title": "200d Unseen", "timestamp": now - 200 * day, "published_at": "2026-05-15", "view_count": 500},
    ]
    fetched_inc = await youtube_guide.fetch_updates(
        now_ts=now,
        tab_lister=lambda u, m: ({"channel_id": "UC1234567890123456789012", "name": "블퇴기"}, inc_entries),
        transcript_fetcher=lambda vid: ("ok", {"text": "증분 자막", "title": f"한글_{vid}", "published_at": "2026-11-03"}),
    )
    check("backfill_done=True 이후 최근 3개월(90일) 창만 수집(200일 전 영상 제외)",
          [v["video_id"] for v in fetched_inc["videos"]] == ["vid_inc_30d"]
          and fetched_inc["channel_progress"][0]["window_days"] == 90,
          str([v["video_id"] for v in fetched_inc["videos"]]))

    # 7) 빈 목록 반환 시 backfill_done=False 유지 + 백필 목록 잘림 시 전환 금지 + 라운드 로빈 10편 분배
    await youtube_guide.add_channel("https://www.youtube.com/@heavychannel/videos", resolve=False)
    empty_res = await youtube_guide.fetch_updates(
        now_ts=now,
        tab_lister=lambda u, m: ({"channel_id": "UC_HEAVY_000000000000001", "name": "헤비채널"}, []) if "heavychannel" in u else ({"channel_id": "UC1234567890123456789012", "name": "블퇴기"}, []),
        transcript_fetcher=fake_sub,
    )
    heavy_after_empty = next(c for c in youtube_guide.load_channels() if "heavychannel" in c["url"])
    check("빈 목록 반환(일시 차단/오류) 시 backfill_done=False 유지",
          heavy_after_empty["backfill_done"] is False and not empty_res["videos"])
    orig_lim = youtube_guide.BACKFILL_PLAYLIST_LIMIT
    youtube_guide.BACKFILL_PLAYLIST_LIMIT = 2
    try:
        trunc_res = await youtube_guide.fetch_updates(
            now_ts=now,
            tab_lister=lambda u, m: (
                ({"channel_id": "UC_HEAVY_000000000000001", "name": "헤비채널"},
                 [{"video_id": "vid_new_1", "title": "t1", "timestamp": now - 5 * day, "published_at": "2026-11-28", "view_count": 10},
                  {"video_id": "vid_mid_200d", "title": "t2", "timestamp": now - 10 * day, "published_at": "2026-11-23", "view_count": 10}])
                if "heavychannel" in u
                else ({"channel_id": "UC1234567890123456789012", "name": "블퇴기"}, [])
            ),
            transcript_fetcher=fake_sub,
        )
    finally:
        youtube_guide.BACKFILL_PLAYLIST_LIMIT = orig_lim
    heavy_ch = next(c for c in youtube_guide.load_channels() if "heavychannel" in c["url"])
    heavy_prog = next(p for p in trunc_res["channel_progress"] if p["channel"] == "헤비채널")
    check("백필 목록 잘림(listing_truncated=True)이면 미처리 0편이어도 backfill_done=False 유지 및 안내 표시",
          heavy_ch["backfill_done"] is False and heavy_prog["listing_truncated"] is True and "수동 확인" in heavy_prog.get("note", ""),
          str(heavy_prog))

    # 라운드 로빈 균등 분배(2채널 각 8편 → max_total=10 시 5+5 분배, remaining=6)
    rr_res = await youtube_guide.fetch_updates(
        max_total=10,
        now_ts=now,
        tab_lister=lambda u, m: (
            ({"channel_id": "UC_HEAVY_000000000000001", "name": "헤비채널"},
             [{"video_id": f"h_{i}", "title": f"H{i}", "timestamp": now - (i + 1) * day, "published_at": "2026-11-20", "view_count": 10} for i in range(8)])
            if "heavychannel" in u
            else ({"channel_id": "UC1234567890123456789012", "name": "블퇴기"},
                  [{"video_id": f"b_{i}", "title": f"B{i}", "timestamp": now - (i + 1) * day, "published_at": "2026-11-20", "view_count": 10} for i in range(8)])
        ),
        transcript_fetcher=lambda vid: ("ok", {"text": "라운드 로빈 자막", "title": vid, "published_at": "2026-11-20"}),
    )
    rr_ids = [v["video_id"] for v in rr_res["videos"]]
    check("2채널 라운드 로빈 균등 배치(10편 = 5+5, remaining=6)",
          len(rr_ids) == 10 and sum(1 for x in rr_ids if x.startswith("b_")) == 5
          and sum(1 for x in rr_ids if x.startswith("h_")) == 5 and rr_res["remaining_in_queue"] == 6,
          str((rr_ids, rr_res["remaining_in_queue"])))
    youtube_guide.remove_channel("@heavychannel")

    # 8) core/writing/style.py 조립: youtube_guide.md는 부록 C로 10절 뒤·11절 앞에 부착, youtube_issues.md는 절대 미주입, READ_YOUTUBE=false 시 미부착
    config.MY_STYLE_PATH.write_text("내 최근 글 말투 샘플입니다.", encoding="utf-8")
    personal_file = tmp / "personal_style.md"
    personal_file.write_text("## 규칙\n- 인사는 항상 반갑게 시작합니다\n", encoding="utf-8")
    orig_personal = config.STYLE_GUIDE_PATH
    config.STYLE_GUIDE_PATH = personal_file
    try:
        sg = style.load_style_guide()
    finally:
        config.STYLE_GUIDE_PATH = orig_personal
        config.MY_STYLE_PATH.unlink(missing_ok=True)
    check("style.py에 부록 C(youtube_guide.md) 부착 및 youtube_issues.md 미주입",
          "부록 C. 유튜브 글 작성 요령" in sg["guide"] and "신규 수익화 팁입니다" in sg["guide"]
          and "12월 홈판 로직 변화 이슈입니다" not in sg["guide"])
    pos_10 = sg["guide"].find("# 10절. 내 스타일")
    pos_yt = sg["guide"].find("# 부록 C. 유튜브 글 작성 요령")
    pos_11 = sg["guide"].find("# 11절. 개인 고정 규칙")
    check("style.py 조립 순서: 기본 가이드 < 10절(내 스타일) < 부록 C(유튜브 가이드) < 11절(개인 규칙)",
          0 < pos_10 < pos_yt < pos_11, str((pos_10, pos_yt, pos_11)))
    config.READ_YOUTUBE = False
    try:
        sg_off = style.load_style_guide()
        f_off = await youtube_guide.fetch_updates(now_ts=now, tab_lister=fake_tab_lister, transcript_fetcher=fake_sub)
    finally:
        config.READ_YOUTUBE = True
    check("READ_YOUTUBE=false면 수집과 부록 C 부착 모두 비활성화",
          "부록 C. 유튜브 글 작성 요령" not in sg_off["guide"] and f_off.get("skipped") is True)

    # 9) check_setup 비네트워크 점검 포함 확인
    setup = await check_setup(check_browser=False)
    yt_check = next((c for c in setup["checks"] if c["item"] == "유튜브 전략 가이드"), None)
    check("check_setup에 유튜브 전략 가이드 점검 포함", yt_check is not None and yt_check["ok"] is True and "yt-dlp" in yt_check["detail"], str(yt_check))

    # 10) 손상된 JSON은 빈 목록으로 덮지 않고 예외로 중단
    youtube_guide.items_path().write_text("{broken json", encoding="utf-8")
    try:
        youtube_guide.load_items()
        check("손상된 JSON 보호(예외 발생)", False)
    except RuntimeError as e:
        check("손상된 JSON 보호(예외 발생)", "손상된 JSON" in str(e))
    youtube_guide.items_path().write_text(json.dumps([], ensure_ascii=False), encoding="utf-8")

    # 11) Map-Reduce 전체 분석 회귀 테스트 (게이트·배치 분할·캐시 재개·실패 재시도·TTL·스키마 상한)
    from naver_blog_writer.tools.youtube.youtube_sync_status import youtube_sync_status
    from naver_blog_writer.youtube import sync_job as youtube_sync_job

    # 11-a) 게이트 비활성(DRAFT_WRITER=claude 또는 EDITORIAL_DISCUSSION=false) → auto는 direct, map_runner 호출 0회
    map_calls: list[str] = []

    async def counting_map(prompt: str) -> str:
        map_calls.append(prompt)
        return json.dumps({"digests": []}, ensure_ascii=False)

    await youtube_guide.add_channel("https://www.youtube.com/@mrchannel/videos", resolve=False)
    mr_entries = [
        {"video_id": f"mr_{i:02d}", "title": f"MR 영상 {i}", "timestamp": now - (i + 1) * day, "published_at": f"2026-11-{28 - i:02d}", "view_count": 100}
        for i in range(12)
    ]

    def mr_tab_lister(url: str, max_e: int):
        if "mrchannel" in url:
            return {"channel_id": "UC_MR_000000000000000001", "name": "MR채널"}, mr_entries
        return {"channel_id": "UC1234567890123456789012", "name": "블퇴기"}, []

    def mr_sub_ok(vid: str):
        return "ok", {"text": f"블로그 수익화 핵심 내용 {vid} " + ("가" * 200), "title": f"한글_{vid}", "published_at": "2026-11-20"}

    orig_writer, orig_disc = config.DRAFT_WRITER, config.EDITORIAL_DISCUSSION
    try:
        config.DRAFT_WRITER, config.EDITORIAL_DISCUSSION = "gemini", False
        gate_off_res = await youtube_guide.fetch_updates(
            now_ts=now, tab_lister=mr_tab_lister, transcript_fetcher=mr_sub_ok, map_runner=counting_map,
        )
        check("EDITORIAL_DISCUSSION=false 시 auto→direct 폴백 및 Map 호출 0회",
              gate_off_res.get("mode") == "direct" and len(gate_off_res["videos"]) == 10 and len(map_calls) == 0,
              str((gate_off_res.get("mode"), len(map_calls))))

        # 11-b) digests.json 스키마 상한 초과 거부 + 7일 TTL 정리 + 손상된 JSON 보호
        bad_summary = json.dumps({"digests": [{
            "video_id": "mr_00", "relevant": True, "category": "guide",
            "summary": "가" * (youtube_sync_job.MAX_SUMMARY_LEN + 5), "guide_points": [], "issue_points": [],
        }]}, ensure_ascii=False)
        try:
            youtube_sync_job.parse_map_batch(bad_summary, {"mr_00"})
            check("digests 스키마 summary 180자 초과 거부", False)
        except ValueError as e:
            check("digests 스키마 summary 180자 초과 거부", "180자" in str(e), str(e))

        bad_point = json.dumps({"digests": [{
            "video_id": "mr_00", "relevant": True, "category": "guide",
            "summary": "정상 요약", "guide_points": ["나" * (youtube_sync_job.MAX_POINT_LEN + 5)], "issue_points": [],
        }]}, ensure_ascii=False)
        try:
            youtube_sync_job.parse_map_batch(bad_point, {"mr_00"})
            check("digests 스키마 point 120자 초과 거부", False)
        except ValueError as e:
            check("digests 스키마 point 120자 초과 거부", "120자" in str(e), str(e))

        youtube_guide.digests_path().write_text(json.dumps({
            "expired_vid": {"video_id": "expired_vid", "relevant": True, "summary": "만료", "digested_ts": now - 8 * day},
            "fresh_vid": {"video_id": "fresh_vid", "relevant": True, "summary": "유효", "digested_ts": now - 1 * day},
        }, ensure_ascii=False), encoding="utf-8")
        pruned = youtube_sync_job.prune_digests(now_ts=now)
        check("digests.json 7일 TTL 만료 항목 자동 정리",
              "expired_vid" not in pruned and "fresh_vid" in pruned, str(list(pruned)))

        youtube_guide.digests_path().write_text("{broken", encoding="utf-8")
        try:
            youtube_sync_job.load_digests()
            check("손상된 digests.json 예외 보호", False)
        except RuntimeError as e:
            check("손상된 digests.json 예외 보호", "손상된 JSON" in str(e))
        youtube_guide.digests_path().unlink(missing_ok=True)

        # 11-c) 바이트 상한 기반 배치 동적 분할 검증
        split_items = [{"video_id": f"b{i}", "transcript": "가" * 500} for i in range(6)]
        # 각 항목 UTF-8 약 1550바이트 → max_bytes=3500이면 2개씩 3배치로 분할
        split_batches = youtube_sync_job.split_map_batches(split_items, max_count=10, max_bytes=3500)
        check("바이트 상한 초과 시 Map 배치 동적 분할",
              len(split_batches) == 3 and all(len(b) == 2 for b in split_batches),
              str([len(b) for b in split_batches]))

        # 11-d) 게이트 활성 시 auto→full_corpus 백그라운드 잡 시작, 중복 호출 시 동일 job_id 반환,
        #       관련/무관 분리, 누락 ID·실패 영상은 ledger 미기록 & 재시도 유지, backfill_done=False 유지
        config.DRAFT_WRITER, config.EDITORIAL_DISCUSSION = "gemini", True
        dl_called: list[str] = []
        map_batch_sizes: list[int] = []

        def mr_sub_mixed(vid: str):
            dl_called.append(vid)
            if vid == "mr_10":
                return "no_transcript", {"error": "자막 없음"}
            if vid == "mr_11":
                return "failed", {"error": "일시 네트워크 오류"}
            return "ok", {"text": f"블로그 키워드 수익화 자막 {vid} " + ("다" * 150), "title": f"원어제목_{vid}", "published_at": "2026-11-20"}

        async def fake_map_runner(prompt: str) -> str:
            await asyncio.sleep(0.03)
            payload = json.loads(prompt.split("\n\n", 1)[1])
            vids = [v["video_id"] for v in payload["videos"]]
            map_batch_sizes.append(len(vids))
            digests = []
            for v in vids:
                if v == "mr_09":
                    continue  # 의도적 누락 → failed_videos로 회계 처리돼야 함
                if v == "mr_01":
                    digests.append({
                        "video_id": v, "relevant": False, "category": "irrelevant",
                        "summary": "일상 브이로그라 블로그 전략과 무관", "guide_points": [], "issue_points": [],
                    })
                else:
                    digests.append({
                        "video_id": v, "relevant": True, "category": "guide",
                        "summary": f"{v} 핵심 수익화 전략 요약",
                        "guide_points": [f"{v} 글쓰기 요령입니다"],
                        "issue_points": [],
                    })
            return json.dumps({"digests": digests}, ensure_ascii=False)

        start_res = await youtube_guide.fetch_updates(
            now_ts=now,
            tab_lister=mr_tab_lister,
            transcript_fetcher=mr_sub_mixed,
            map_runner=fake_map_runner,
            max_batch_bytes=3500,  # 강제 바이트 분할 확인
        )
        check("게이트 활성 + >10편 시 auto→full_corpus 백그라운드 잡 시작",
              start_res["status"] == "running" and start_res["mode"] == "full_corpus" and start_res["job_id"].startswith("ytsync_"),
              str(start_res))

        # 실행 중 TTL이 지나도 _purge()가 실행 중 잡을 제거하지 않고 재호출 시 같은 job_id 유지
        running_job = youtube_sync_job._jobs[start_res["job_id"]]
        running_job.expires = time.monotonic() - 10
        youtube_sync_job._purge()
        dup_res = await youtube_guide.fetch_updates(now_ts=now, tab_lister=mr_tab_lister, transcript_fetcher=mr_sub_mixed, map_runner=fake_map_runner)
        check("실행 중 잡은 TTL 경과해도 _purge()로 제거되지 않고 재호출 시 기존 sync_job_id 반환",
              start_res["job_id"] in youtube_sync_job._jobs and dup_res["job_id"] == start_res["job_id"] and dup_res["status"] == "running")

        done_res = await youtube_sync_status(None, wait_seconds=10)
        while done_res["status"] == "running":
            done_res = await youtube_sync_status(None, wait_seconds=10)
        # 완료 시점 기준 expires가 1시간으로 갱신돼 늦은 저장(get_completed)도 만료되지 않음
        refreshed_expires = youtube_sync_job._jobs[start_res["job_id"]].expires
        check("잡 완료 시 expires가 완료 시점 기준 1시간으로 갱신돼 늦은 get_completed 성공",
              refreshed_expires > time.monotonic() + 3000
              and youtube_sync_job.get_completed(start_res["job_id"])["job_id"] == start_res["job_id"])
        # 완료된 잡의 expires가 실제로 지나면 _purge()로 정리됨
        youtube_sync_job._jobs[start_res["job_id"]].expires = time.monotonic() - 1
        check("완료 후 TTL이 실제로 경과한 잡은 get_completed에서 만료 처리",
              youtube_sync_job.active_running() is None and start_res["job_id"] not in youtube_sync_job._jobs)
        # 이후 재시작/저장 테스트를 위해 done_res 기준 검증 계속
        failed_ids = {f["video_id"] for f in done_res["failed_videos"]}
        check("Map-Reduce 완료: 관련 8·무관 1(processed 포함)·자막없음 1·실패 2(다운로드1+누락1)·바이트 분할",
              done_res["status"] == "ready"
              and done_res["relevant_count"] == 8
              and done_res["irrelevant_count"] == 1
              and "mr_01" in done_res["processed_video_ids"]
              and done_res["no_transcript_ids"] == ["mr_10"]
              and failed_ids == {"mr_09", "mr_11"}
              and len(map_batch_sizes) >= 2,
              str((done_res["relevant_count"], done_res["irrelevant_count"], failed_ids, map_batch_sizes)))

        # 11-e) 서버 재시작 시뮬레이션: 메모리 _jobs 비움 → status='unknown' 확인 → 재실행 시 digests.json 재사용으로 이미 압축된 9편 스킵!
        saved_job_id = start_res["job_id"]
        youtube_sync_job._jobs.clear()
        unk = await youtube_sync_status(saved_job_id, wait_seconds=1)
        check("서버 재시작 뒤 youtube_sync_status는 unknown + digests.json 재개 안내 반환",
              unk["status"] == "unknown" and "digests.json" in unk["next"], str(unk))

        dl_called.clear()
        resumed = await youtube_guide.fetch_updates(
            now_ts=now, tab_lister=mr_tab_lister, transcript_fetcher=mr_sub_mixed, map_runner=fake_map_runner,
        )
        resumed_done = await youtube_sync_status(resumed["job_id"], wait_seconds=10)
        while resumed_done["status"] == "running":
            resumed_done = await youtube_sync_status(resumed["job_id"], wait_seconds=10)
        check("재시작 뒤 digests.json 재사용으로 기압축 9편 다운로드 스킵(미압축 3편만 다운로드)",
              set(dl_called) == {"mr_09", "mr_10", "mr_11"} and resumed_done["status"] == "ready",
              str(dl_called))

        # 11-f) save_youtube_guide_updates(sync_job_id=...) 저장:
        #       processed+no_transcript만 ledger 기록 + digests.json 정리 + failed_videos는 ledger 미기록 & backfill_done=False 유지
        saved_mr = await save_youtube_guide_updates(
            sync_job_id=resumed["job_id"],
            items=[youtube_guide.YoutubeItemInput(
                bucket="guide", topic_key="mr_core_rule", rule="전체 1년 영상 종합 핵심 수익화 규칙입니다",
                video_id="mr_00", channel="MR채널", published_at="2026-11-28",
            )],
        )
        ledger_after = youtube_guide.load_ledger()
        digests_after = youtube_sync_job.load_digests()
        check("sync_job_id 저장 시 processed·no_transcript만 ledger 기록, 실패 2편은 ledger 미기록 & 보고, digests 정리",
              saved_mr["ok"] is True
              and "mr_00" in ledger_after["processed"]
              and "mr_01" in ledger_after["processed"]
              and "mr_10" in ledger_after["no_transcript"]
              and "mr_09" not in ledger_after["failed"] and "mr_11" not in ledger_after["failed"]
              and {f["video_id"] for f in saved_mr.get("retryable_failed_videos", [])} == {"mr_09", "mr_11"}
              and "mr_00" not in digests_after and "mr_01" not in digests_after,
              str((ledger_after["failed"], saved_mr.get("retryable_failed_videos"), list(digests_after))))

        # 다음 조회에서 실패했던 2편(mr_09, mr_11)이 재시도 대상(<=10편 → direct)으로 잡히고, 아직 backfill_done=False 유지
        retry_fetch = await youtube_guide.fetch_updates(
            now_ts=now, tab_lister=mr_tab_lister, transcript_fetcher=mr_sub_ok,
        )
        mr_ch_before = next(c for c in youtube_guide.load_channels() if "mrchannel" in c["url"])
        check("실패 영상 2편은 다음 조회에서 재시도 대상으로 잡히고 backfill_done=False 유지",
              retry_fetch["mode"] == "direct"
              and {v["video_id"] for v in retry_fetch["videos"]} == {"mr_09", "mr_11"}
              and mr_ch_before["backfill_done"] is False,
              str(([v["video_id"] for v in retry_fetch["videos"]], mr_ch_before["backfill_done"])))

        # 남은 2편까지 처리 저장 후 다음 조회에서 비로소 backfill_done=True 전환
        youtube_guide.save_updates(processed_video_ids=["mr_09", "mr_11"])
        await youtube_guide.fetch_updates(now_ts=now, tab_lister=mr_tab_lister, transcript_fetcher=mr_sub_ok)
        mr_ch_after = next(c for c in youtube_guide.load_channels() if "mrchannel" in c["url"])
        check("재시도 2편까지 완료 후 다음 조회에서 backfill_done=True 전환", mr_ch_after["backfill_done"] is True)
    finally:
        config.DRAFT_WRITER, config.EDITORIAL_DISCUSSION = orig_writer, orig_disc
        youtube_sync_job._jobs.clear()
        youtube_guide.remove_channel("@mrchannel")

    # 12) YOUTUBE_GUIDE_DIR 기본 경로(style/) 및 구 경로(~/.naver-blog-writer/youtube_guide.md) 호환 fallback 검증
    import subprocess
    default_dir = subprocess.check_output(
        [sys.executable, "-c", "from naver_blog_writer import config; print(config.YOUTUBE_GUIDE_DIR)"],
        env={k: v for k, v in os.environ.items() if k != "YOUTUBE_GUIDE_DIR"} | {"NBW_NO_DOTENV": "1"},
        text=True,
    ).strip()
    check("YOUTUBE_GUIDE_DIR 미지정 시 기본 저장 경로는 레포 style/",
          Path(default_dir).resolve() == (config.REPO_ROOT / "style").resolve(), default_dir)
    check("테스트 격리 시 YOUTUBE_GUIDE_DIR은 임시 폴더를 가리켜 실제 style/ 보호",
          youtube_guide.guide_path().parent.resolve() == (tmp / "home").resolve(), str(youtube_guide.guide_path()))
    tilde_dir = subprocess.check_output(
        [sys.executable, "-c", "from naver_blog_writer import config; print(config.YOUTUBE_GUIDE_DIR)"],
        env={**os.environ, "NBW_NO_DOTENV": "1", "YOUTUBE_GUIDE_DIR": "~/nbw_yt_tilde_test"},
        text=True,
    ).strip()
    check("YOUTUBE_GUIDE_DIR='~/...' 경로는 REPO_ROOT가 아니라 홈 디렉터리로 정상 확장",
          Path(tilde_dir).resolve() == (Path.home() / "nbw_yt_tilde_test").resolve(), tilde_dir)


asyncio.run(main())
failed = [n for n, ok, _ in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
sys.exit(1 if failed else 0)
