"""최근 글 기록(최근 5개 보관)과 겹침 경고를 검증합니다. 브라우저와 네이버 접속이 필요 없습니다.

    uv run python tests/unit/archive_test.py
"""

import os
import sys
import tempfile

_arch_tmp = tempfile.mkdtemp(prefix="nbw_archive_")
os.environ["NBW_NO_DOTENV"] = "1"  # 테스트는 레포의 .env를 읽지 않습니다
os.environ["NBW_HOME"] = _arch_tmp
os.environ["YOUTUBE_GUIDE_DIR"] = _arch_tmp

from naver_blog_writer.core.editor import archive

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


BODY = ("주말 데이트 장소로 성수를 골랐어요. 카페부터 저녁까지 6시간 코스로 다녀왔거든요.\n"
        "성수 카페어니언은 토요일 12시 기준 20분 정도 기다렸어요. 오픈 직후에 가면 바로 들어갈 수 있더라고요.\n"
        "빵 종류가 많아서 고르는 데만 한참 걸렸어요. 팡도르는 두 명이 나눠 먹기 좋은 크기였어요.\n"
        "조용히 대화하고 싶은 커플에게 성수 데이트 코스로 추천해요.")
for i in range(7):
    archive.save({"title": f"테스트 글 {i}번 제목입니다", "main_keyword": f"키워드{i}", "hook_pattern": "인사형",
                  "subtitles": [f"소제목 {i}"], "tags": ["a"], "body": f"{i}번째 글의 본문입니다. 서로 다른 내용이에요."})
archive.save({"title": "성수 데이트 코스 카페어니언 하루 동선", "main_keyword": "성수 데이트 코스",
              "hook_pattern": "상황형", "subtitles": ["성수 카페어니언 웨이팅은 얼마나 되나요?"],
              "tags": ["성수"], "body": BODY})
rec = archive.recent()
check("최근 5개만 보관", len(rec) == 5, f"{len(rec)}개")
check("최신순 정렬", rec[0]["title"].startswith("성수 데이트"), rec[0]["title"])

w = archive.overlap_warnings("성수 데이트 코스 카페어니언 하루 동선 정리", "성수 데이트 코스", "상황형",
                             ["성수 카페어니언 웨이팅은 얼마나 되나요?"], BODY)
joined = " / ".join(w)
check("같은 도입 유형 경고", "도입 유형" in joined)
check("같은 메인 키워드 경고", "메인 키워드" in joined)
check("비슷한 제목 경고", "제목이" in joined)
check("같은 소제목 경고", "소제목이" in joined)
check("비슷한 도입 경고", "도입 첫 문장" in joined)
check("비슷한 마무리 경고", "마무리 문장" in joined)
check("반복 문장 경고", "거의 같은 문장" in joined)

w2 = archive.overlap_warnings("구로 웨딩홀 투어 다섯 곳 비교하고 계약한 후기", "구로 웨딩홀 투어", "반전형",
                              ["식대와 보증 인원은 어떻게 다른가요?"],
                              "결혼 날짜를 정하고 나서 웨딩홀부터 알아봤어요. 다섯 곳을 직접 둘러보고 비교했거든요.\n"
                              "저희는 식대보다 홀 분위기를 더 중요하게 봤어요. 결국 천장이 높은 홀로 계약했어요.")
check("다른 글은 경고 없음", w2 == [], str(w2))

# 같은 가게의 정보 줄(📍 주소, 📞 전화)은 다른 리뷰와 같아도 경고하지 않고, 일반 문장과 추천 문구는 계속 경고합니다.
REVIEW = ("📍 서울 마포구 성암로15길 47 1층 히카루\n📞 전화 0507-1365-6712\n"
          "퇴근하고 들렀는데 하이볼이 진하고 시원해서 좋았어요")
archive.place_reviews.load_recent_for_overlap = lambda: [{"title": "상암 히카루 후기", "subtitles": [], "body": REVIEW}]
archive.config.READ_OTHER_BLOGS = True
info_only = archive.overlap_warnings("상암동 평일 저녁 기록", None, None, [],
                                     "📍 서울 마포구 성암로15길 47 1층 히카루\n📞 전화 0507-1365-6712\n"
                                     "두 번째에는 처음과 다른 메뉴도 주문했어요")
check("정보 줄은 같은 장소 리뷰와 같아도 경고 없음", not any("거의 같은 문장" in x for x in info_only), str(info_only))
copied = archive.overlap_warnings("상암동 평일 저녁 기록", None, None, [],
                                  "📍 서울 마포구 성암로15길 47 1층 히카루\n"
                                  "(추천 문구) 퇴근하고 들렀는데 하이볼이 진하고 시원해서 좋았어요")
check("추천 문구는 정보 줄과 달리 계속 경고", any("거의 같은 문장이 1개" in x for x in copied), str(copied))

# 상호명만 있는 줄·영업시간 둘째 줄은 같은 가게면 같을 수밖에 없어 겹침에서 빼고, 일반 문장은 계속 잡습니다(2026-12-02 더타코부스 오탐).
REVIEW2 = "🌮 <더타코부스 X 잭 다니엘 을지로점>\n* 주소 : 서울 중구 충무로7길 22 1층\n/ 금~토 11:30~02:00 (라스트오더 01:30)\n타코와 위스키 페어링이 정말 완벽했던 곳이에요"
archive.place_reviews.load_recent_for_overlap = lambda: [{"title": "더타코부스 후기", "subtitles": [], "body": REVIEW2}]
names = ("더타코부스 X 잭 다니엘 을지로점",)
mine = ("**더타코부스 X 잭 다니엘 을지로점**이에요 🥃\n⏰ 일~목 11:30~23:00 (라스트오더 22:30)\n금~토 11:30~02:00 (라스트오더 01:30)\n"
        "오늘은 을지로 골목 저녁 이야기예요")
check("상호명만 있는 줄·영업시간 이어짐 줄은 겹침에서 뺌", archive.copied_lines(mine, names) == [], str(archive.copied_lines(mine, names)))
check("정보 줄 다음이라도 일반 문장은 계속 겹침 검사", archive.copied_lines("⏰ 매일 11:00~22:00\n타코와 위스키 페어링이 정말 완벽했던 곳이에요", names)
      == ["타코와 위스키 페어링이 정말 완벽했던 곳이에요"])
from naver_blog_writer.core.writing import draft_review  # noqa: E402

crit = draft_review.critical_issues("[협찬] 🌮 FOOD.zip | 더타코부스, 내돈내산 후기", [
    {"type": "text", "text": "라멘 사진 2장을 나란히\n도락은 1월 첫 평일 점심에 찾았어요\n타코와 위스키 페어링이 정말 완벽했던 곳이에요\n오늘의 이야기예요"}], names)
check("치명 항목 분류(메타 문구, 촬영 시각 추정, 타인 문장, 협찬 표기)", sorted({c["reason"] for c in crit}) == ["메타 문구", "촬영 시각 추정", "타인 문장", "협찬 표기"]
      and not any("오늘의 이야기" in c["line"] for c in crit), str(crit))
crit_no_prefix = draft_review.critical_issues("🌮 FOOD.zip | 을지로 타코 더타코부스, 내돈내산 후기", [], names, sponsored="식사를 제공받아 작성했습니다.")
crit_flag = draft_review.critical_issues("🌮 FOOD.zip | 을지로 타코 더타코부스, 내돈내산 후기", [], names, is_sponsored=True)
crit_ok = draft_review.critical_issues("🌮 FOOD.zip | 을지로 타코 더타코부스, 저녁 방문 포인트", [], names, is_sponsored=True)
check("[협찬] 없는 협찬 제목의 '내돈내산'도 치명 분류(sponsored·is_sponsored)",
      [c["reason"] for c in crit_no_prefix] == ["협찬 표기"]
      and [c["reason"] for c in crit_flag] == ["협찬 표기"]
      and crit_ok == [], str((crit_no_prefix, crit_flag, crit_ok)))
check("경미 경고에서 치명 항목과 같은 경고는 뺌", draft_review.classify(["같은 장소의 다른 사람 리뷰와 거의 같은 문장이 1개", "제목 길이 70자. 권장 30~55자."])
      == ["제목 길이 70자. 권장 30~55자."])
rep = draft_review.edit_report("제목", [{"type": "text", "text": "가\n나\n📍 주소 1"}, {"type": "fill", "suggestions": ["다"]}],
                               "제목", [{"type": "text", "text": "가\n나나\n📍 주소 2"}, {"type": "fill", "suggestions": ["다"]}],
                               [])
check("수정 범위: 바뀐 줄만 사유 확인(정보 줄 제외)", rep["changed"] == 1 and rep["unexplained"] == ["나나"] and rep["removed"] == 1, str(rep))

# 하단 추천 글 고정 안내 문구 4줄은 연속 글에서 겹침 오탐·Gemini 수정 범위 거부를 일으키지 않아야 함
from naver_blog_writer.core.writing import formatting  # noqa: E402

intro = formatting.own_link_intro_text("맛집")
archive.save({
    "title": "성수 파스타 후기",
    "main_keyword": "성수 파스타",
    "hook_pattern": "질문형",
    "subtitles": ["메뉴"],
    "body": "주말 점심에 성수 파스타집을 찾았어요.\n크림 파스타가 정말 진했어요.\n" + intro,
})
w_intro = archive.overlap_warnings(
    "홍대 우동집 주말 저녁 방문기",
    "홍대 우동집",
    "상황형",
    ["가격"],
    "비 오는 저녁에 홍대 우동집에 들렀어요.\n국물이 뜨끈해서 몸이 녹았어요.\n" + intro,
)
check("하단 고정 추천 안내 문구는 연속 글 마무리 겹침 오탐 없음", w_intro == [], str(w_intro))
rep_intro = draft_review.edit_report(
    "제목",
    [{"type": "text", "text": "본문 줄이에요"}, {"type": "quote", "text": "끝인사예요"}],
    "제목",
    [
        {"type": "text", "text": "본문 줄이에요"},
        {"type": "quote", "text": "끝인사예요"},
        {"type": "text", "text": intro},
        {"type": "link", "url": "https://blog.naver.com/me/224000000001"},
    ],
    [],
)
check("Gemini 원고에 하단 고정 추천 안내 + link 결합 시 unexplained 0건",
      rep_intro["changed"] == 0 and rep_intro["unexplained"] == [], str(rep_intro))

# 순수 객관 사실 줄(메뉴명+가격, 브레이크타임·영업시간)은 타인 문장 표절 오탐 제외, 주관 감상/서술 복제는 계속 차단(2026-12-14 노말키친 오탐)
REVIEW_FACTS = (
    "봉골레&가리비 오일파스타 16,000원\n"
    "치킨 크림 리조또 18,000원\n"
    "애플 고르곤졸라 피자 19,000원\n"
    "비스크 오일 파스타 20,000원\n"
    "브레이크타임은 15:00~17:00이라\n"
    "치킨 크림 리조또 18,000원인데 꾸덕하고 고소해서 진짜 맛있었어요\n"
    "브레이크타임 15:00~17:00 피해서 갔는데 파스타가 인생 맛집이었어요\n"
    "크림 리조또 18,000원인데 양이 푸짐하고 느끼하지 않아요\n"
    "평일 11:30~15:00 런치 구성이 알차고 양이 푸짐해요"
)
archive.place_reviews.load_recent_for_overlap = lambda: [{"title": "노말키친 후기", "subtitles": [], "body": REVIEW_FACTS}]
fact_only_body = (
    "봉골레&가리비 오일파스타 16,000원\n"
    "치킨 크림 리조또 18,000원\n"
    "- 애플 고르곤졸라 피자 19,000원\n"
    "비스크 오일 파스타 20,000원\n"
    "브레이크타임은 **15:00~17:00**이라\n"
    "매일 11:30~21:00 (라스트오더 20:30)"
)
check("순수 메뉴+가격·브레이크타임 사실 줄은 타인 문장 오탐 없음",
      archive.copied_lines(fact_only_body, ("노말키친 혜화",)) == [],
      str(archive.copied_lines(fact_only_body, ("노말키친 혜화",))))
copied_with_price = archive.copied_lines(
    "치킨 크림 리조또 18,000원인데 꾸덕하고 고소해서 진짜 맛있었어요\n"
    "브레이크타임 15:00~17:00 피해서 갔는데 파스타가 인생 맛집이었어요\n"
    "크림 리조또 18,000원인데 양이 푸짐하고 느끼하지 않아요\n"
    "평일 11:30~15:00 런치 구성이 알차고 양이 푸짐해요",
    ("노말키친 혜화",),
)
check("가격·시간이 포함돼도 감상·서술 절이 붙은 타인 리뷰 복제는 계속 85% 차단",
      len(copied_with_price) == 4,
      str(copied_with_price))
sys.exit(0 if all(results) else 1)
