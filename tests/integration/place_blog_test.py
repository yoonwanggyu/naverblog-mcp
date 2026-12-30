"""장소 데이터 해석, 내 블로그 최근 글 읽기('내 스타일'), 같은 장소 리뷰 분석, 주제별 최신 경향을 로컬 가짜 페이지로 검증합니다.
네이버에 접속하지 않습니다.

    BROWSER_CHANNEL=chrome uv run python tests/integration/place_blog_test.py
"""

import asyncio
import functools
import http.server
import os
import sys
import tempfile
import threading
from pathlib import Path

tmp = Path(tempfile.mkdtemp(prefix="nbw_pb_"))
site = tmp / "site"
site.mkdir()
os.environ["NBW_NO_DOTENV"] = "1"  # 테스트는 레포의 .env를 읽지 않습니다
os.environ.update(NBW_HOME=str(tmp / "home"), YOUTUBE_GUIDE_DIR=str(tmp / "home"), NAVER_BLOG_ID="myblog", HEADLESS=os.environ.get("HEADLESS", "true"),
                  MEDIA_ROOTS=str(tmp))

# 가짜 RSS: 글 7개 -> 최근 5개만 읽어야 함
items = "".join(
    f"<item><title>테스트 글 {i}</title><link>https://blog.naver.com/myblog/22400000000{i}?fromRss=true</link>"
    f"<guid>https://blog.naver.com/myblog/22400000000{i}</guid><category>맛집</category><tag>맛집,데이트{i}</tag>"
    f"<pubDate>Fri, 1{i} Nov 2026 11:30:00 +0900</pubDate></item>"
    for i in range(7, 0, -1)
)
(site / "rss.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><rss><channel>{items}</channel></rss>', encoding="utf-8")
(site / "empty.xml").write_text('<?xml version="1.0"?><rss><channel></channel></rss>', encoding="utf-8")
for i in range(1, 8):
    (site / f"post_22400000000{i}.html").write_text(f"""<!doctype html><html><head><meta charset="utf-8"></head><body>
<div class="se-title-text">테스트 글 {i}</div>
<div class="se-main-container">
 <div class="se-component se-text"><p class="se-text-paragraph se-text-paragraph-align-center">주말에 일산으로 데이트를 다녀왔어요</p><p class="se-text-paragraph se-text-paragraph-align-center">날씨가 맑았거든요 😊</p></div>
 <div class="se-component se-image"><img src="a.png"></div>
 <div class="se-component se-quotation"><p>{i}번 글 주차는 어떻게 하나요?</p></div>
 <div class="se-component se-text"><p>건물 지하 주차장을 이용했어요. 2시간 무료였어요.</p></div>
 <div class="se-component se-image"><img src="b.png"></div>
 <div class="se-component se-placesMap"><p>지도</p></div>
 <div class="se-component se-text"><p class="se-text-paragraph se-text-paragraph-align-left">다음 글에서 또 만나요.</p></div>
</div>
<div class="post_tag"><a>#맛집</a><a>#데이트{i}</a></div></body></html>""", encoding="utf-8")

# 같은 장소의 다른 사람 리뷰(플레이스 '블로그 리뷰' 목록과 글). 카페 글과 중복은 빠지고 최신순이어야 함
import datetime as _dt  # noqa: E402
import json as _json  # noqa: E402

REVIEW_STATE = {
    "FsasReview:blog_a": {"type": "blog", "url": "https://m.blog.naver.com/rv_old/501", "title": "일산 젠스시 오래된 후기", "date": "2025.01.05."},
    "FsasReview:blog_b": {"type": "blog", "url": "https://m.blog.naver.com/rv_new/502", "title": "[일산 맛집] 젠스시｜런치 오마카세", "createdString": "2일 전"},
    "FsasReview:blog_c": {"type": "blog", "url": "https://m.blog.naver.com/rv_mid/503", "title": "일산 젠스시 런치 후기", "date": "2026.09.21."},
    "FsasReview:blog_c2": {"type": "blog", "url": "https://m.blog.naver.com/rv_mid/503", "title": "일산 젠스시 런치 후기", "date": "2026.09.21."},
    "FsasReview:cafe_x": {"type": "cafe", "url": "https://m.cafe.naver.com/x/1", "title": "카페 글", "date": "2026.10.01."},
}
(site / "reviews.html").write_text("<!doctype html><html><head><meta charset='utf-8'></head><body><script>window.__APOLLO_STATE__ = " + _json.dumps(REVIEW_STATE, ensure_ascii=False)
                                    + ";</script></body></html>", encoding="utf-8")


def other_post(title, lines, price):
    paras = "".join(f'<p class="se-text-paragraph se-text-paragraph-align-center">{x}</p>' for x in lines)
    return f"""<!doctype html><html><head><meta charset="utf-8"></head><body><div class="se-title-text">{title}</div>
<div class="se-main-container">
 <div class="se-component se-image"><img class="se-image-resource" src="a.png"></div>
 <div class="se-component se-text">{paras}</div>
 <div class="se-component se-placesMap"><p>지도</p></div>
 <div class="se-component se-quotation se-l-quotation_line"><div class="se-quote">메뉴</div></div>
 <div class="se-component se-text"><p class="se-text-paragraph se-text-paragraph-align-center">{price}</p>
  <p class="se-text-paragraph se-text-paragraph-align-center">주차 : 건물 지하 2시간 무료</p>
  <p class="se-text-paragraph se-text-paragraph-align-center">저의 단골 가게 오늘 소개해 드릴게요!</p></div>
 <div class="se-component se-imageStrip se-imageStrip2 se-l-default"><img class="se-image-resource" src="b.png"><img class="se-image-resource" src="c.png"></div>
 <div class="se-component se-imageGroup se-l-slide"><img class="se-image-resource" src="d.png"><img class="se-image-resource" src="e.png"><img class="se-image-resource" src="f.png"></div>
</div></body></html>"""


for bid, no, title, price in (("rv_old", "501", "일산 젠스시 오래된 후기", "런치 39,000원"),
                              ("rv_new", "502", "[일산 맛집] 젠스시｜런치 오마카세", "런치 오마카세 : 45,000원"),
                              ("rv_mid", "503", "일산 젠스시 런치 후기", "런치는 45,000원")):
    (site / f"other_{bid}_{no}.html").write_text(other_post(title, ["카운터 자리에서 셰프님이 한 점씩 쥐어 주셨어요", "주말 점심에 다녀왔어요",
                                                                  "가지구이가 달달하니 정말 맛있었어요"], price),
                                               encoding="utf-8")
# 주제별 인기글과 최신글 목록 (같은 블로그 두 번, 쇼핑 글은 빠져야 함)
(site / "top.json").write_text(")]}',\n" + _json.dumps({"result": [
    {"domainIdOrBlogId": "rv_new", "logNo": 502}, {"domainIdOrBlogId": "rv_new", "logNo": 999},
    {"domainIdOrBlogId": "shop", "logNo": 777, "isMarketPost": True}]}), encoding="utf-8")
(site / "recent.json").write_text(_json.dumps({"result": {"postList": [{"domainIdOrBlogId": "rv_mid", "logNo": 503}]}}), encoding="utf-8")

handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
handler.log_message = lambda *a: None
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{httpd.server_address[1]}"

from naver_blog_writer import config  # noqa: E402
from naver_blog_writer.core.analysis import blog_reader, place, place_reviews, post_analysis, sponsor_reviews, trends  # noqa: E402
from naver_blog_writer.core.editor import archive
from naver_blog_writer.tools.blog.get_style_guide import get_style_guide  # noqa: E402
from naver_blog_writer.tools.blog.place_reviews import place_reviews as place_reviews_tool  # noqa: E402
from naver_blog_writer.tools.blog.sponsor_reviews import sponsor_reviews as sponsor_reviews_tool  # noqa: E402

blog_reader.RSS_URL = base + "/rss.xml?{blog_id}"
blog_reader.POST_URL = base + "/post_{log_no}.html?b={blog_id}"
blog_reader.TITLE_LIST_URL = base + "/none.json?{blog_id}&{limit}"
post_analysis.POST_URL = base + "/other_{blog_id}_{log_no}.html"
place_reviews.REVIEWS_URL = base + "/reviews.html?{place_id}"
sponsor_reviews.SEARCH_URL = base + "/sponsor_search.json?q={query}"
trends.TOP_URL = base + "/top.json?{seq}"
trends.RECENT_URL = base + "/recent.json?{seq}&{page}"

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


# 1) 장소 데이터 해석 (네이버 지도 검색 결과 형태)
STATE = {
    "PlaceListBusinessesItem:1699893670": {"id": "1699893670", "name": "젠스시", "category": "일식당", "address": "대화동 2307-12",
                                           "roadAddress": "킨텍스로 255 상가234호", "x": "126.7504090", "y": "37.6689196", "phone": "031-923-5415"},
    "PlaceListBusinessesItem:37111858": {"id": "37111858", "name": "젠스시", "category": "초밥,롤", "address": "진영리 1606-9",
                                         "roadAddress": "김해대로357번길 5-1", "x": "128.7290024", "y": "35.3074239"},
    "Panorama:abc": {"id": "abc", "lat": 1},
}
parsed = place.parse_apollo_state(STATE)
check("장소 데이터 해석", len(parsed) == 2 and parsed[0]["road_address"] == "킨텍스로 255 상가234호", str([p["name"] for p in parsed]))
d = place._distance_m(37.668686, 126.750175, 37.6689196, 126.7504090)
check("사진 GPS와 거리 계산", 20 < d < 50, f"{d:.0f}m")


async def main():
    # 2) 최근 글 5개 읽기 + 내 스타일 생성 (브라우저로 각 글을 엶)
    res = await get_style_guide()
    sync = res["recent_posts_sync"]
    tr = res["trend_sync"]
    check("최신 경향 첫 분석(블로그당 1편, 쇼핑 글 제외)", tr.get("refreshed") is True and tr.get("posts") == 2, str(tr))
    check("가이드에 부록 B 최신 경향이 붙음", "# 부록 B. 최신 경향 (자동 갱신" in res["guide"] and "가운데 정렬 2/2" in res["guide"])
    check("부록 B에 사진 배치 경향", "| 사진 배치 | 개별 2/2" in res["guide"], [ln for ln in res["guide"].splitlines() if "사진 배치" in ln][:1])
    tdata = trends.load("맛집")
    check("최신 경향에는 본문과 글 주소를 저장하지 않음", "카운터 자리에서" not in _json.dumps(tdata, ensure_ascii=False)
          and "rv_new" not in _json.dumps(tdata, ensure_ascii=False) and tdata.get("source_kinds") == {"인기": 1, "최신": 1},
          str(tdata.get("source_kinds")))
    check("최근 게시물 5개만 읽기(7개 중)", sync.get("posts_read") == 5 and sync["titles"][0] == "테스트 글 7", str(sync)[:120])
    cache = blog_reader.load_cache()
    p0 = cache["posts"][0]
    check("본문, 소제목, 사진, 태그, 구성 읽기", p0["image_count"] == 2 and p0["subtitles"] == ["7번 글 주차는 어떻게 하나요?"]
          and "데이트7" in p0["tags"] and p0["layout"][:3] == ["text", "image", "subtitle"], str({k: p0[k] for k in ("image_count", "tags", "layout")}))
    check("한 줄 길이와 가운데 정렬 비율 읽기", p0.get("line_count") == 3 and p0.get("center_ratio") == 0.67,
          str({k: p0.get(k) for k in ("line_count", "avg_line_chars", "center_ratio")}))
    guide = res["guide"]
    check("가이드에 10절 내 스타일이 붙음", "10절. 내 스타일" in guide and "테스트 글 7" in guide and "주말에 일산으로" in guide)
    check("my_style.md 파일 갱신", config.MY_STYLE_PATH.is_file() and "자주 쓰는 문장 끝" in config.MY_STYLE_PATH.read_text(encoding="utf-8"))
    check("내 글 사진 배치 분석(10절)", "- 사진 배치: 개별 5/5(100%)" in config.MY_STYLE_PATH.read_text(encoding="utf-8"),
          [ln for ln in config.MY_STYLE_PATH.read_text(encoding="utf-8").splitlines() if "배치" in ln][:1])
    check("겹침 비교 대상 = 블로그 최근 글", sum(1 for p in archive.comparison_posts() if p["source"] == "블로그") == 5)
    w = archive.overlap_warnings("새 글 제목입니다", None, None, ["7번 글 주차는 어떻게 하나요?"], "완전히 새로운 문장입니다.")
    check("블로그 글과 같은 소제목 경고", any("소제목" in x for x in w), str(w)[:80])
    check("읽은 시각 기록(write_post 허용 조건)", (blog_reader.sync_age_minutes() or 99) < 1)

    # 3) 읽기 실패(네트워크 오류) 시 이전에 읽은 5개를 지우지 않고 유지
    good_rss, good_api = blog_reader.RSS_URL, blog_reader.TITLE_LIST_URL
    blog_reader.RSS_URL = "http://127.0.0.1:9/rss.xml?{blog_id}"
    blog_reader.TITLE_LIST_URL = "http://127.0.0.1:9/x?{blog_id}&{limit}"
    res = await get_style_guide()
    sync = res["recent_posts_sync"]
    check("읽기 실패 시 이전 5개 유지", sync.get("refreshed") is False and sync.get("posts_in_cache") == 5
          and len(blog_reader.load_cache()["posts"]) == 5 and "10절. 내 스타일" in res["guide"], str(sync)[:120])
    blog_reader.RSS_URL, blog_reader.TITLE_LIST_URL = good_rss, good_api

    check("최신 경향은 7일 안에는 다시 읽지 않음", res["trend_sync"].get("refreshed") is False and res["trend_sync"].get("posts") == 2,
          str(res["trend_sync"]))

    # 4) 같은 장소의 다른 사람 리뷰 분석
    today = _dt.date(2026, 11, 18)
    check("리뷰 날짜 해석", place_reviews.parse_date("2026.09.21.", today) == _dt.date(2026, 9, 21)
          and place_reviews.parse_date("2일 전", today) == _dt.date(2026, 11, 16) and place_reviews.parse_date("어제", today) == _dt.date(2026, 11, 17))
    r = await place_reviews_tool("1699893670", "젠스시")
    order = [x["url"].split("/")[-2] for x in r["reviews"]]
    check("블로그 리뷰만 최신순(카페 글, 중복 제외)", order == ["rv_new", "rv_mid", "rv_old"], str(order))
    check("사진 배치 분석(개별, 나란히, 슬라이드)", r["photo_layout"].startswith("개별 3/3(17%)") and "나란히 3/3(33%, 블록당 2.0장)" in r["photo_layout"]
          and "슬라이드 3/3(50%, 블록당 3.0장)" in r["photo_layout"] and "콜라주" not in r["photo_layout"]
          and r["reviews"][0]["photo_layout"].startswith("개별 1/1"), r["photo_layout"])
    check("형식 요약(사진, 정렬, 지도 위치, 소제목)", r["format_summary"]["images"] == 6 and r["format_summary"]["center_posts"] == "3/3"
          and r["format_summary"]["place"]["middle"] == 3 and r["format_summary"]["common_subtitles"] == ["메뉴"], str({k: r["format_summary"].get(k) for k in ("images", "center_posts", "place", "common_subtitles")}))
    check("최근 6개월 2곳 이상 같은 가격만 사실 후보", list(r["price_agreed_recent"]) == ["45,000원"], str(r["price_agreed_recent"]))
    info = r["reviews"][0]["info_lines"]
    check("정보 줄만 남기고 감상 문장은 뺌", "주차 : 건물 지하 2시간 무료" in info and not any("소개해 드릴게요" in x for x in info), str(info))
    check("돌려주는 결과에 본문 문장 없음", "카운터 자리에서" not in _json.dumps(r, ensure_ascii=False))
    check("다른 방문자 감상 줄과 장점 집계(추천 문구 재료)", any("가지구이가 달달" in x["line"] for x in r["feeling_samples"])
          and r["impressions"]["장점"].get("맛") == 3, str(r["impressions"]))
    check("구역별 표현 재료(section_expressions) 구조화 포함",
          isinstance(r.get("section_expressions"), dict)
          and any("가지구이가 달달" in x["line"] for x in (r["section_expressions"].get("메뉴·맛") or [])),
          str(r.get("section_expressions")))
    check("최신 경향에는 감상 줄도 저장하지 않음", "가지구이" not in _json.dumps(trends.load("맛집"), ensure_ascii=False))
    w2 = archive.overlap_warnings("새 제목입니다 전혀 다른", None, None, [], "내 본문입니다 완전히 새로운 이야기\n가지구이가 달달하니 정말 맛있었어요")
    check("추천 문구가 다른 리뷰 문장과 거의 같으면 경고", any("다른 사람 리뷰와 거의 같은 문장" in x for x in w2), str(w2)[:80])
    w = archive.overlap_warnings("일산 젠스시 런치 오마카세 다녀온 날", "일산 젠스시", None, ["메뉴"],
                                 "주말에 다녀왔어요. 카운터 자리에서 셰프님이 한 점씩 쥐어 주셨어요. 끝.")
    check("같은 장소 리뷰와 거의 같은 문장 경고", any("다른 사람 리뷰와 거의 같은 문장" in x for x in w), str(w)[:120])
    check("같은 장소 리뷰와 같은 소제목 경고", any("소제목" in x for x in w))
    check("같은 장소 리뷰와는 메인 키워드를 비교하지 않음", not any("메인 키워드" in x for x in w))

    # 5) 24시간이 지난 같은 장소 리뷰 기록은 파일째 지움
    import time as _time
    rec_file = config.HOME / "place_reviews" / "1699893670.json"
    d = _json.loads(rec_file.read_text(encoding="utf-8"))
    d["analyzed_ts"] = _time.time() - 25 * 3600
    rec_file.write_text(_json.dumps(d, ensure_ascii=False), encoding="utf-8")
    check("24시간 지난 리뷰 기록은 파일째 삭제", place_reviews.load_recent_for_overlap() == [] and not rec_file.exists())

    # 6) 다른 블로그 읽기를 끄면(READ_OTHER_BLOGS=false) 읽지 않고, 경향도 가이드에 붙지 않음
    config.READ_OTHER_BLOGS = False
    off = await place_reviews_tool("1699893670", "젠스시")
    res_off = await get_style_guide()
    check("끄면 같은 장소 리뷰를 읽지 않음", off.get("skipped") is True and not rec_file.exists(), str(off)[:60])
    check("끄면 경향을 붙이지 않음", "# 부록 B. 최신 경향 (자동 갱신" not in res_off["guide"] and "READ_OTHER_BLOGS" in res_off["trend_sync"].get("note", ""))
    config.READ_OTHER_BLOGS = True

    # 7) 같은 카테고리 기준 최근 글 선택 (.zip 우선, [협찬]·공백없음·전각｜ 포함, 쇼핑 '리뷰' 오분류 방지, 0편일 때만 전체 대체)
    mixed = [
        {"log_no": "1", "title": "[협찬] 🍣 FOOD.zip | 젠스시, 일산 후기", "category": "일상"},
        {"log_no": "2", "title": "☕ CAFE.zip | 어니언, 성수 후기", "category": "카페 리뷰"},
        {"log_no": "3", "title": "🍣FOOD.zip|성수 라멘, 점심", "category": "맛집 리뷰"},
        {"log_no": "4", "title": "🍜 FOOD.zip ｜ 홍대 우동, 저녁", "category": "기타"},
        {"log_no": "5", "title": "🛫 TRIP.zip | 후쿠오카, 2박 3일", "category": "여행 리뷰"},
        {"log_no": "6", "title": "옛날 맛집 기록", "category": "맛집"},
    ]
    food_sel, food_note = blog_reader.select_for_topic(mixed, "맛집", 5)
    check("같은 카테고리(FOOD.zip) 우선 선택 + 카테고리 보충(다른 .zip 제외)",
          [x["log_no"] for x in food_sel] == ["1", "3", "4", "6"] and "FOOD.zip" in food_note, str(([x["log_no"] for x in food_sel], food_note)))
    shop_sel, shop_note = blog_reader.select_for_topic(mixed, "쇼핑", 5)
    check("쇼핑 카테고리는 '맛집 리뷰'/'카페 리뷰'를 오분류하지 않고 0편 시 전체 대체",
          len(shop_sel) == 5 and "대체" in shop_note, shop_note)
    check("filter_same_topic은 같은 카테고리만 반환하고 0편·미지원 주제는 대체 없이 빈 목록",
          [x["log_no"] for x in blog_reader.filter_same_topic(mixed, "맛집")] == ["1", "3", "4", "6"]
          and blog_reader.filter_same_topic(mixed, "쇼핑") == []
          and blog_reader.filter_same_topic(mixed, "미지원주제") == [])

    # 7-1) my_post_links(topic=...): 같은 카테고리 추천 1건·고정 안내 문구(intro_text)·0건 생략 검증
    from unittest.mock import patch as _patch

    from naver_blog_writer.tools.blog import my_post_links as mpl_mod

    with _patch.object(mpl_mod.blog_reader, "list_recent", return_value=mixed):
        mpl_food = await mpl_mod.my_post_links(topic="맛집")
        mpl_alias = await mpl_mod.my_post_links(topic="국내여행")
        mpl_shop = await mpl_mod.my_post_links(topic="쇼핑")
        mpl_unknown = await mpl_mod.my_post_links(topic="미지원주제")
        mpl_none = await mpl_mod.my_post_links()
    check("my_post_links(topic='맛집'/'국내여행'): 같은 카테고리 후보·최신 추천 1건·고정 문구 반환",
          mpl_food["matched_count"] == 4
          and mpl_food["recommended_post"]["url"] == "https://blog.naver.com/myblog/1"
          and "다른 맛집도 궁금하신가요??" in mpl_food["intro_text"]
          and "‼️☝️잠깐!☝️‼️" in mpl_food["intro_text"]
          and mpl_alias["matched_count"] == 1
          and mpl_alias["recommended_post"]["url"] == "https://blog.naver.com/myblog/5"
          and "다른 여행지도 궁금하신가요??" in mpl_alias["intro_text"], str(mpl_food)[:140])
    check("my_post_links(topic='쇼핑'/미지원/미지정): 다른 카테고리 오추천 없이 None 반환",
          mpl_shop["matched_count"] == 0 and mpl_shop["recommended_post"] is None and mpl_shop["posts"] == [] and "생략" in mpl_shop["note"]
          and mpl_unknown["matched_count"] == 0 and mpl_unknown["recommended_post"] is None
          and mpl_none["matched_count"] == 0 and mpl_none["recommended_post"] is None and "topic" in mpl_none["note"],
          str((mpl_shop, mpl_none))[:140])

    # 7-2) read_my_posts: 주소·글 번호로 내 글만 읽고, 다른 블로그 주소는 거부하며, 최근 글 기록은 그대로 둠
    from naver_blog_writer.tools.blog import read_my_posts as rmp_mod

    async def _fake_read(_page, blog_id, item):
        body = "" if item["log_no"] == "333333" else "솔직 후기 본문"
        return {"url": f"https://blog.naver.com/{blog_id}/{item['log_no']}", "title": "글", "date": "", "subtitles": [],
                "tags": [], "image_count": 1, "char_count": len(body), "body": body, "layout": []}

    cache_before = blog_reader.load_cache()
    with _patch.object(rmp_mod.blog_reader, "read_post", _fake_read):
        rmp = await rmp_mod.read_my_posts(["https://blog.naver.com/myblog/111111", "https://m.blog.naver.com/myblog/111111",
                                           "https://blog.naver.com/PostView.naver?blogId=myblog&logNo=222222", "333333",
                                           "https://blog.naver.com/myblog?Redirect=Log&logNo=444444"])
    check("read_my_posts: 주소 4형식·글 번호 해석, 중복 제거, 빈 본문은 errors, 최근 글 기록 불변",
          [p["url"].rsplit("/", 1)[1] for p in rmp["posts"]] == ["111111", "222222", "444444"] and len(rmp["errors"]) == 1
          and rmp["errors"][0].startswith("333333") and blog_reader.load_cache() == cache_before, str(rmp)[:140])
    refused = []
    for bad in (["https://blog.naver.com/other/111111"], ["https://blog.naver.com.evil.kr/myblog/111111"],
                ["https://blog.naver.com/myblog"], ["https://blog.naver.com/other?Redirect=Log&logNo=111111"], [], [str(n) for n in range(100000, 100006)]):
        try:
            await rmp_mod.read_my_posts(bad)
        except ValueError:
            refused.append(bad)
    check("read_my_posts: 다른 블로그·유사 도메인·글 번호 없음·0편·6편 거부", len(refused) == 6, str(refused)[:140])

    def _no_browser():
        raise RuntimeError("Chrome 실행 실패")

    with _patch.object(rmp_mod, "browser_session", _no_browser):
        rmp_fail = await rmp_mod.read_my_posts(["111111"])
    check("read_my_posts: 브라우저 실패는 FAILED 문자열로 반환", isinstance(rmp_fail, str) and rmp_fail.startswith("FAILED"), str(rmp_fail)[:100])

    async def _slow_read(_page, blog_id, item):
        if item["log_no"] != "111111":
            await asyncio.sleep(5)
        return await _fake_read(_page, blog_id, item)

    with _patch.object(rmp_mod.blog_reader, "read_post", _slow_read), _patch.object(rmp_mod, "_TOTAL_S", 1):
        rmp_slow = await rmp_mod.read_my_posts(["111111", "222222", "444444"])
    check("read_my_posts: 시간이 지나면 읽은 글만 돌려주고 나머지는 errors", rmp_slow["count"] == 1 and len(rmp_slow["errors"]) == 2, str(rmp_slow["errors"]))

    # 8) 협찬 사이트 참고 블로그 분석: 형식·표기 위치 요약, 본문/URL 미반환, 겹침 검사, 24시간 만료, 끄기 동작
    (site / "other_sp_blog_901.html").write_text(
        other_post("[협찬] 🍣 FOOD.zip | 강남맛집 체험단 후기", [
            "이 글은 레뷰(revu.net)를 통해 식사를 제공받아 작성했습니다.",
            "협찬 참고 전용 문장으로 겹침 검사를 확인합니다.",
        ], "런치 25,000원"),
        encoding="utf-8",
    )
    (site / "sponsor_search.json").write_text(")]}',\n" + _json.dumps({
        "result": {"searchList": [
            {"domainIdOrBlogId": "myblog", "logNo": "999", "title": "내 글은 제외"},
            {"domainIdOrBlogId": "sp_blog", "logNo": "901", "title": "<b>[협찬]</b> 🍣 FOOD.zip | 강남맛집 체험단 후기"},
            {"domainIdOrBlogId": "sp_blog", "logNo": "902", "title": "같은 블로그 중복 제외"},
        ]}
    }, ensure_ascii=False), encoding="utf-8")
    sp = await sponsor_reviews_tool("레뷰", topic="맛집")
    check("협찬 참고 블로그 분석(본인·중복 제외, 표기 위치·제목 집계)",
          isinstance(sp, dict) and sp["posts_read"] == 1 and sp["disclosure_position"]["front"] == 1
          and sp["title_sponsor_marked"] == "1/1" and "협찬 참고 전용 문장" not in _json.dumps(sp, ensure_ascii=False), str(sp)[:160])
    w_sp = archive.overlap_warnings("전혀 다른 제목입니다 테스트", None, None, [], "완전히 새로운 본문입니다\n협찬 참고 전용 문장으로 겹침 검사를 확인합니다.")
    check("협찬 참고 블로그 본문과 거의 같은 문장 경고", any("다른 사람 리뷰와 거의 같은 문장" in x for x in w_sp), str(w_sp)[:100])
    sp_files = list(sponsor_reviews.cache_dir().glob("*.json"))
    check("협찬 캐시에는 글 주소를 저장하지 않음", len(sp_files) == 1 and "http" not in sp_files[0].read_text(encoding="utf-8"))
    sp_data = _json.loads(sp_files[0].read_text(encoding="utf-8"))
    sp_data["analyzed_ts"] = _time.time() - 25 * 3600
    sp_files[0].write_text(_json.dumps(sp_data, ensure_ascii=False), encoding="utf-8")
    check("24시간 지난 협찬 캐시는 자동 삭제", place_reviews.load_overlap_from(sponsor_reviews.cache_dir()) == [] and not sp_files[0].exists())
    config.READ_OTHER_BLOGS = False
    sp_off = await sponsor_reviews_tool("레뷰", topic="맛집")
    check("READ_OTHER_BLOGS=false면 협찬 참고 분석 생략", isinstance(sp_off, dict) and sp_off.get("skipped") is True)
    config.READ_OTHER_BLOGS = True

    # 9) 최근 30일 반응 상위 정렬, 적응형 페이지네이션, fallback 헤더, top_endings(4자 이하·2편 이상 공통)·문체 통계
    now_ms = int(_time.time() * 1000)
    day_ms = 86400 * 1000
    (site / "t_top.json").write_text(")]}',\n" + _json.dumps({"result": [
        {"domainIdOrBlogId": "old_viral", "logNo": 101, "sympathyCnt": 999, "commentCnt": 100, "addDate": now_ms - 45 * day_ms},
        {"domainIdOrBlogId": "tie_pop", "logNo": 102, "sympathyCnt": 10, "commentCnt": 5, "addDate": now_ms - 5 * day_ms},
        {"domainIdOrBlogId": "low_pop", "logNo": 103, "sympathyCnt": 2, "commentCnt": 0, "addDate": now_ms - 3 * day_ms},
    ]}), encoding="utf-8")
    (site / "t_rec_1.json").write_text(_json.dumps({"result": {"postList": [
        {"domainIdOrBlogId": "high_rec", "logNo": 104, "sympathyCnt": 12, "commentCnt": 8, "addDate": now_ms - 2 * day_ms},
        {"domainIdOrBlogId": "tie_rec", "logNo": 105, "sympathyCnt": 10, "commentCnt": 5, "addDate": now_ms - 1 * day_ms},
    ]}}), encoding="utf-8")
    (site / "t_rec_2.json").write_text(_json.dumps({"result": {"postList": [
        {"domainIdOrBlogId": "p2_high", "logNo": 106, "sympathyCnt": 50, "commentCnt": 10, "addDate": now_ms - 4 * day_ms},
    ]}}), encoding="utf-8")
    (site / "t_old_top.json").write_text(")]}',\n" + _json.dumps({"result": [
        {"domainIdOrBlogId": "old_only", "logNo": 107, "sympathyCnt": 15, "commentCnt": 3, "addDate": now_ms - 60 * day_ms},
    ]}), encoding="utf-8")
    (site / "t_empty.json").write_text(_json.dumps({"result": {"postList": []}}), encoding="utf-8")

    class _FakeResp:
        def __init__(self, txt):
            self._txt = txt

        async def text(self):
            return self._txt

    class _FakePage:
        def __init__(self, routes):
            self.routes = routes
            self.called = []
            self.request = self

        async def get(self, url, headers=None):
            self.called.append(url)
            for key, fname in self.routes.items():
                if key in url:
                    return _FakeResp((site / fname).read_text(encoding="utf-8"))
            return _FakeResp((site / "t_empty.json").read_text(encoding="utf-8"))

    saved_top, saved_rec = trends.TOP_URL, trends.RECENT_URL
    trends.TOP_URL = "http://fake/top?seq={seq}"
    trends.RECENT_URL = "http://fake/rec?seq={seq}&page={page}"
    fp1 = _FakePage({"top": "t_top.json", "page=1": "t_rec_1.json", "page=2": "t_rec_2.json"})
    ranked_3 = await trends.list_posts(fp1, 29, 3, now_ts=now_ms / 1000)
    check("최근 30일 초과 제외 + 공감+댓글*2 반응 정렬(동점 인기 우선) + page 2 미호출",
          [x["blog_id"] for x in ranked_3] == ["high_rec", "tie_pop", "tie_rec"]
          and not any("page=2" in u for u in fp1.called),
          str(([x["blog_id"] for x in ranked_3], fp1.called)))
    fp2 = _FakePage({"top": "t_top.json", "page=1": "t_rec_1.json", "page=2": "t_rec_2.json"})
    ranked_5 = await trends.list_posts(fp2, 29, 5, now_ts=now_ms / 1000)
    check("30일 후보가 limit보다 적으면 page 2 추가 조회",
          ranked_5[0]["blog_id"] == "p2_high" and any("page=2" in u for u in fp2.called),
          str([x["blog_id"] for x in ranked_5]))
    fp_old = _FakePage({"top": "t_old_top.json"})
    fallback_posts = await trends.list_posts(fp_old, 29, 5, now_ts=now_ms / 1000)
    check("30일 내 후보가 0건이면 전체 후보 fallback(recent_30d=False)",
          len(fallback_posts) == 1 and fallback_posts[0]["recent_30d"] is False, str(fallback_posts))
    trends.TOP_URL, trends.RECENT_URL = saved_top, saved_rec

    t_loaded = trends.load("맛집")
    t_raw = _json.dumps(t_loaded, ensure_ascii=False)
    t_agg = t_loaded["aggregate"]
    check("경향 집계에 자연 어미(4자 이하·2편 공통)·구어체·리듬·반응 포함, 본문·URL 미포함",
          isinstance(t_agg.get("top_endings"), list) and len(t_agg["top_endings"]) >= 1
          and all(2 <= len(e) <= 4 for e in t_agg["top_endings"])
          and t_agg.get("casual_ratio") is not None and t_agg.get("line_len_std") is not None
          and t_agg.get("ai_cliche_free") == "2/2" and "engagement" in t_agg
          and "http" not in t_raw and "카운터 자리에서" not in t_raw,
          str({k: t_agg.get(k) for k in ("top_endings", "casual_ratio", "line_len_std", "ai_cliche_free", "engagement")}))
    rendered_recent = trends.render(t_loaded)
    rendered_fb = trends.render({**t_loaded, "recent_days_applied": False})
    check("부록 B 헤더에 최근 30일 적용/fallback 여부와 사람 문체 지표 표시",
          "최근 30일 반응 상위" in rendered_recent and "자연스러운 어미" in rendered_recent
          and "사람 문체 지표" in rendered_recent and "전체 기간 반응 상위" in rendered_fb and "최근 30일 후보 없음" in rendered_fb)

    # 10) 게시물이 하나도 없는 블로그
    blog_reader.RSS_URL = base + "/empty.xml?{blog_id}"
    res = await get_style_guide()
    check("게시물이 없으면 기본 가이드만", res["recent_posts_sync"].get("posts_read") == 0
          and "아직 읽을 수 있는 게시물이 없습니다" in res["guide"], str(res["recent_posts_sync"])[:100])



asyncio.run(main())
sys.exit(0 if all(results) else 1)
