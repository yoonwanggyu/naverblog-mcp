"""본문 정리(한 줄 한 호흡)와 말투 점검(lint) 테스트. 브라우저와 네이버 접속이 없습니다.

    uv run python tests/unit/formatting_test.py
"""

import os
import sys
import tempfile

os.environ["NBW_NO_DOTENV"] = "1"
os.environ["YOUTUBE_GUIDE_DIR"] = os.environ.get("NBW_HOME") or tempfile.mkdtemp(prefix="nbw_fmt_yt_")

from naver_blog_writer.core.writing import formatting as f  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def lint(blocks, title="성수 카페 어니언 주말 오전 웨이팅과 빵 메뉴 후기", tags=None):
    return f.lint(title, blocks, tags if tags is not None else ["a"] * 9, None)


def has(ws, key):
    return any(key in w for w in ws)


# 줄 나누기
p = f.to_paragraphs("성수에서 데이트를 했어요. 날씨가 정말 좋더라고요. 첫 코스는 카페였어요.")
check("긴 줄은 문장마다 나눔(합치지 않음)", p == [["성수에서 데이트를 했어요.", "날씨가 정말 좋더라고요.", "첫 코스는 카페였어요."]], str(p))
p = f.to_paragraphs("짧은 문장이에요. 둘째도 짧아요.")
check("32자 이하 줄은 그대로", p == [["짧은 문장이에요. 둘째도 짧아요."]], str(p))
p = f.to_paragraphs("주말에 남편이랑 백화점에 쇼핑하러 갔다가 점심 먹으러 12층 식당가에 있는 솥밥집에 들렀어요")
check("한 문장이 길면 연결 어미 뒤에서 나눔", len(p[0]) == 2 and p[0][0].endswith("갔다가") and all(len(x) <= 32 for x in p[0]), str(p))
p = f.to_paragraphs("첫 줄\n둘째 줄\n\n\n새 묶음")
check("작성자가 나눈 줄과 묶음 유지", p == [["첫 줄", "둘째 줄"], ["새 묶음"]], str(p))
p = f.to_paragraphs("✔ 위치: 경기 고양시 일산서구 킨텍스로 255 상가 234호 현대백화점 킨텍스점 맞은편")
check("정보 줄은 나누지 않음", len(p[0]) == 1, str(p))
p = f.to_paragraphs("2층은 창가 자리가 길게 이어져 있어요. " + f.PLACEHOLDER)
check("직접 입력 문구는 따로 묶음", p == [["2층은 창가 자리가 길게 이어져 있어요."], [f.PLACEHOLDER]], str(p))
r = f.render_fill(["겉은 바삭하고 속은 촉촉했어요", " ", "둘이 나눠 먹기 좋은 양이었어요"])
check("fill: 직접 입력 문구 + 추천 문구 줄(머리말 없음)", r.split("\n") == [f.PLACEHOLDER, "겉은 바삭하고 속은 촉촉했어요",
                                                     "둘이 나눠 먹기 좋은 양이었어요"], r)
long_s = "가지구이: 달큰하게 졸여져서 계속 손이 갔어요 다음에도 꼭 시킬 메뉴예요"
check("추천 문구는 길어도 자동으로 나누지 않음", f.fill_paragraphs(["a", "b", long_s]) == [[f.PLACEHOLDER, "a", "b", long_s]],
      str(f.fill_paragraphs(["a", "b", long_s])))
check("추천 문구가 3개가 아니면 경고", any("3개가 아닌 fill 1곳" in x for x in lint([{"type": "fill", "topic": "맛", "suggestions": ["a", "b"]}]))
      and not any("3개가 아닌" in x for x in lint([{"type": "fill", "topic": "맛", "suggestions": ["a", "b", "c"]}])))
check("굵게 표시는 화면 글자에서 빠짐", f.visible("**팡도르** / 7,500원") == "팡도르 / 7,500원")

# 말투와 구성 점검
img = [{"type": "image", "path": "x"}] * 4
fill = [{"type": "fill", "topic": "맛", "suggestions": ["겉은 바삭했어요", "양이 넉넉했어요"]}]
human = img + fill + [{"type": "text", "text": "안녕하세요 :)\n주말에 성수 다녀왔어요\n\n웨이팅이 있었는데\n생각보다 금방 들어갔어요!\n\n저희는 팡도르랑 라떼 주문했어요\n빵 고르는 재미가 있더라고요 ㅎㅎ"}]
w = lint(human)
check("사람다운 글은 말투 경고 없음", not any(k in " ".join(w) for k in ("마침표", "연달아", "촬영 시각", "40자", "주관 평가")), str(w))
dots = img + fill + [{"type": "text", "text": "\n".join(f"{i}번째 사실을 적은 줄입니다." for i in range(12))}]
check("마침표로 끝나는 줄이 많으면 경고", has(lint(dots), "마침표로 끝납니다"))
check("같은 어미 4번 연속이면 경고", has(lint(dots), "연달아"))
exif = img + fill + [{"type": "text", "text": "오후 2시 17분쯤 첫 접시가 나왔어요"}]
check("촬영 시각(분 단위) 경고", has(lint(exif), "촬영 시각"))
long_ = img + fill + [{"type": "text", "text": "**이 줄은 굵게 표시가 있어 자동으로 나누지 않는데 너무 길어서 사람 글 같지 않아요**"}]
check("40자 넘는 줄 경고", has(lint(long_), "40자가 넘는 줄"))
faq = img + fill + [{"type": "subtitle", "text": "자주 묻는 질문"}, {"type": "subtitle", "text": "주차는 되나요?"},
                    {"type": "subtitle", "text": "웨이팅은 긴가요?"}]
w = lint(faq)
check("자주 묻는 질문 소제목 경고", has(w, "자주 묻는 질문"))
check("질문형 소제목 2개 이상 경고", has(w, "질문형 소제목"))
check("fill 없이 사진 3장 이상이면 경고", has(lint(img + [{"type": "text", "text": "사실만 있어요"}]), "주관 평가 자리가 없습니다"))
check("추천 문구 없는 fill 경고", has(lint(img + [{"type": "fill", "topic": "맛"}]), "추천 문구가 없는 fill"))
subj = img + fill + [{"type": "text", "text": "국물이 정말 맛있었어요"}]
check("주관 표현 경고(추천 문구 줄은 제외)", has(lint(subj), "주관 평가로 보이는 문장") and not has(lint(human), "주관 평가로 보이는"))
check("제목 기호 경고(! ? ~ #)", has(lint(human, title="성수 카페 어니언 진짜 최고!! 주말 웨이팅 후기 정리"), "기호"))
check("제목 대괄호와 ｜는 허용", not has(lint(human, title="[성수 카페] 어니언｜주말 오전 웨이팅과 빵 메뉴 후기 🥐"), "기호"))
check("태그 수 경고(10개 미만)", has(lint(human, tags=[f"t{i}" for i in range(9)]), "태그가 9개"))
check("태그 10~30개는 경고 없음", not has(lint(human, tags=[f"t{i}" for i in range(10)]), "태그가")
      and not has(lint(human, tags=[f"t{i}" for i in range(30)]), "태그가"))
check("태그 31개 이상 경고", has(lint(human, tags=[f"t{i}" for i in range(31)]), "태그가 31개"))
GOOD_TITLE = "🍣 FOOD.zip | 젠스시, 일산 킨텍스 주말 런치 내돈내산 후기 (feat. 캐치테이블 예약 꿀팁)"
closing = [{"type": "quote", "style": "quotation_bubble", "text": "주말 런치 찾는 분이라면 참고해 보세요\n궁금한 점은 댓글로 남겨 주세요 :)"}]
w = lint(human + closing, title=GOOD_TITLE)
check("요청 형식 제목과 마무리 상자는 경고 없음", not any(k in " ".join(w) for k in (".zip", "이모지", "부터", "마무리 상자", "기호")), str(w))
for sample in (
    "☕ CAFE.zip | 카페어니언, 성수역 평일 오전 내돈내산 후기",
    "🛫 TRIP.zip | 후쿠오카, 2박 3일 커플 여행 첫째 날 기록",
    "🛒 SHOP.zip | 다이슨 에어랩, 3개월 직접 써본 솔직 리뷰",
    "💑 DATE.zip | 성수동, 점심부터 전시까지 하루 데이트 코스",
    "🍣 FOOD.zip | 일산 킨텍스 오마카세 젠스시, 주말 런치 예약 팁과 방문 포인트",
):
    sw = lint(human + closing, title=sample)
    check(f"카테고리 제목 통과({sample[:14]})", not any(k in " ".join(sw) for k in (".zip", "이모지", "기호", "흑백 글자", "과장")), str(sw))
check("제목 .zip 형식 없으면 경고", has(lint(human + closing, title="🍣 일산 젠스시 주말 런치 오마카세 후기 정리"), ".zip |"))
check("제목 분류가 5종 밖이면 경고", has(lint(human + closing, title="🍣 DAILY.zip | 젠스시, 주말 런치 내돈내산 후기"), "중 하나를 씁니다"))
check("제목 앞 이모지 없으면 경고", has(lint(human + closing, title="FOOD.zip | 젠스시, 일산 킨텍스 주말 런치 내돈내산 후기"), "이모지를 1개"))
check("제목에 '~부터 ~까지' 음식 나열 경고", has(lint(human + closing, title="🍣 FOOD.zip | 젠스시, 전복부터 구운 가지, 굵은 롤까지"), "부터 ~까지"))
check("제목 과장·낚시 표현 경고", has(lint(human + closing, title="🍣 FOOD.zip | 일산 젠스시, 안 가면 손해인 역대급 런치"), "과장·낚시"))
check("협찬 글 제목의 내돈내산 경고", any("내돈내산" in x for x in f.lint(GOOD_TITLE, human + closing, ["a"] * 12, "이 글은 식사를 제공받아 작성했습니다.")))
check("sponsor_self_paid_title 단일 헬퍼 검증",
      f.sponsor_self_paid_title(GOOD_TITLE, "이 글은 식사를 제공받아 작성했습니다.")
      and f.sponsor_self_paid_title(GOOD_TITLE, is_sponsored=True)
      and f.sponsor_self_paid_title("[협찬] " + GOOD_TITLE)
      and not f.sponsor_self_paid_title("🍣 FOOD.zip | 일산 오마카세 젠스시, 주말 런치 방문 포인트", "이 글은 식사를 제공받아 작성했습니다."))
sp_w = f.lint(
    "🍷 FOOD.zip | 밤리단길 술집 밤의한잔 | 밤리단길데이트 크리스마스데이트 정발산술집",
    human + closing,
    ["a"] * 12,
    "이 글은 식사를 제공받아 작성했습니다.",
)
check("협찬 글 3단 파이프 순수 키워드 제목 무경고 통과(밤의한잔 패턴)", not any(k in " ".join(sp_w) for k in (".zip", "이모지", "[협찬]", "내돈내산", "과장", "3단 파이프", "서술형 후킹")), str(sp_w))
for sp_sample in (
    "🍝 FOOD.zip | 혜화역 파스타 노말키친 혜화 | 혜화역데이트 대학로파스타 혜화커플데이트",
    "☕ CAFE.zip | 시애틀커피하우스 청계천점 | 청계천 커피 테이크아웃 카페 서울 3대 아인슈페너",
    "☕ CAFE.zip | 카페이유 성수점 | 성수카페 성수동데이트 성수디저트",
    "🍷 FOOD.zip ｜ 밤리단길 술집 밤의한잔 ｜ 밤리단길데이트 정발산술집",
):
    sp_sw = f.lint(sp_sample, human + closing, ["a"] * 12, "이 글은 식사를 제공받아 작성했습니다.")
    check(f"협찬 3단 파이프·상호명 비오탐 통과({sp_sample[:16]})", not any(k in " ".join(sp_sw) for k in (".zip", "3단 파이프", "서술형 후킹", "과장")), str(sp_sw))
sp_hook_w = f.lint(
    "🍣 FOOD.zip | 일산 킨텍스 오마카세 젠스시, 주말 런치 예약 팁과 방문 포인트",
    human + closing,
    ["a"] * 12,
    "이 글은 식사를 제공받아 작성했습니다.",
)
check(
    "협찬 글 서술형 후킹·2단 구조 경미 경고 감지",
    any("3단 파이프" in x for x in sp_hook_w) and any("서술형 후킹" in x for x in sp_hook_w),
    str(sp_hook_w),
)
org_hook_w = f.lint(
    "🍣 FOOD.zip | 일산 킨텍스 오마카세 젠스시 일산스시 | 주말 런치 예약 팁과 방문 포인트",
    human + closing,
    ["a"] * 12,
    None,
)
check(
    "비협찬 글 앞배치 추천 키워드 + 실경험 후킹 3단 파이프 무경고 통과",
    not any(k in " ".join(org_hook_w) for k in (".zip", "3단 파이프", "서술형 후킹", "과장")),
    str(org_hook_w),
)
check(
    "infer_keyword: 3단 파이프(반각/전각) 제목에서 첫 구간만 추출",
    f.infer_keyword("🍷 FOOD.zip | 밤리단길 술집 밤의한잔 | 밤리단길데이트 정발산술집", []) == "밤리단길 술집 밤의한잔"
    and f.infer_keyword("☕ CAFE.zip ｜ 시애틀커피하우스 청계천점 ｜ 청계천 커피 테이크아웃", []) == "시애틀커피하우스 청계천점",
    str((f.infer_keyword("🍷 FOOD.zip | 밤리단길 술집 밤의한잔 | 밤리단길데이트 정발산술집", []),)),
)
for pref in ("[협찬]", "[ 협찬 ]", "【협찬】", "(협찬)", "[광고]"):
    pw = f.lint(f"{pref} 🍷 FOOD.zip | 밤리단길 술집 밤의한잔 | 밤리단길데이트 정발산술집", human + closing, ["a"] * 12, "이 글은 식사를 제공받아 작성했습니다.")
    check(f"제목 앞 {pref} 접두사 CTR 경고(사용자 요청 예외 안내 포함)",
          any("클릭률(CTR)" in x and "무시하고 유지" in x for x in pw) and not any(".zip" in x or "이모지" in x for x in pw), str(pw))
check("마무리 상자 없으면 경고", has(lint(human, title=GOOD_TITLE), "마무리 상자"))
quiz = human + [{"type": "subtitle", "text": "초밥 퍼레이드"}, {"type": "text", "text": "여러분은 뭐로 보이세요?\n정답은 가지예요"}] + closing
check("퀴즈와 비유 소제목 경고", has(lint(quiz, title=GOOD_TITLE), "사람이 쓰지 않는 장치"))
narr = human + [{"type": "text", "text": "흰 접시는 그대로 두고\n단면을 보면 계란이 빼곡해요"}] + closing
check("음식 생김새 해설 줄 경고", has(lint(narr, title=GOOD_TITLE), "음식 생김새를 해설"))
narr_drink = human + [{"type": "text", "text": "유리잔에 붉은 과실주가 담겨 있어요\n페이스트리 위에 크림이 올라와 있어요"}] + closing
check("음료 유리잔·페이스트리 묘사는 여전히 음식 생김새 해설 경고", has(lint(narr_drink, title=GOOD_TITLE), "음식 생김새를 해설"))
interior_ok = human + [{"type": "text", "text": "바 테이블 6석이 나란히 놓여 있어요\n창가 쪽 유리창에는 초승달 모양의 로고가 있어요\n매장 바깥쪽 테라스에는 캠핑 의자가 놓여 있고"}] + closing
check("매장 인테리어·공간 묘사(놓여·모양)는 음식 생김새 해설 오탐 없음",
      not has(lint(interior_ok, title=GOOD_TITLE), "음식 생김새를 해설"), str(lint(interior_ok, title=GOOD_TITLE)))
LINK = {"type": "link", "url": "https://blog.naver.com/me/224000000001"}
lead = {"type": "text", "text": f.own_link_intro_text("맛집")}
w = lint(human + closing + [lead, LINK], title=GOOD_TITLE)
check("마무리 상자 뒤 고정 추천 안내 + 내 글 링크 1개는 이모지·변형선택자·링크·주관 경고 없음",
      not any(k in " ".join(w) for k in ("마무리 상자", "링크", "몰린 줄", "흑백 글자", "주관 평가")), str(w))
check("내 글 링크 2개 이상 경고(1개 고정)", has(lint(human + closing + [lead, LINK, LINK], title=GOOD_TITLE), "내 글 링크가 2개"))
check("링크 앞 추천 안내 문구 없으면 경고", has(lint(human + closing + [LINK], title=GOOD_TITLE), "추천 안내 문구"))
# 주제별 고정 안내 문구 치환 및 정확한 4줄 한정 매칭 검증
check("주제별 하단 추천 안내 문구 치환(맛집·카페·여행·데이트·쇼핑·결혼·취업·미지원)",
      "다른 맛집도" in f.own_link_intro_text("맛집")
      and "다른 카페도" in f.own_link_intro_text("카페")
      and "다른 여행지도" in f.own_link_intro_text("해외여행")
      and "다른 데이트 코스도" in f.own_link_intro_text("데이트")
      and "다른 제품 후기도" in f.own_link_intro_text("쇼핑")
      and "다른 결혼 준비 후기도" in f.own_link_intro_text("결혼준비")
      and "다른 취업 준비 후기도" in f.own_link_intro_text("취업준비")
      and "다른 글도" in f.own_link_intro_text("알수없는주제"))
check("is_own_link_intro_line 정확한 4줄만 매칭(일반 본문 오제외 방지)",
      all(f.is_own_link_intro_line(ln) for ln in f.own_link_intro_text("맛집").splitlines())
      and not f.is_own_link_intro_line("‼️☝️잠깐!☝️‼️ 오늘 진짜 맛있었어요")
      and not f.is_own_link_intro_line("저희가 추천하는 다른 미등록도메인도 궁금하신가요??"))
# 하단 배너 + 추천 링크 순서: quote → banner → text → link 정상, quote → text → link → banner 순서 경고
bot_ok = lint(human + closing + [{"type": "banner", "banner_ref": "banner_0123456789abcdef"}, lead, LINK], title=GOOD_TITLE)
check("마무리 상자 → 하단 배너 → 추천 안내 → 링크 순서는 경고 없음",
      not any(k in " ".join(bot_ok) for k in ("마무리 상자 뒤 순서", "협찬 배너", "링크")), str(bot_ok))
bot_bad = lint(human + closing + [lead, LINK, {"type": "banner", "banner_ref": "banner_0123456789abcdef"}], title=GOOD_TITLE)
check("하단 배너가 추천 링크 뒤에 오면 순서 경고", has(bot_bad, "마무리 상자 뒤 순서"), str(bot_bad))
plain = img + fill + [{"type": "text", "text": "\n".join(f"{i}번째 이야기를 적은 줄이에요" for i in range(16))}] + closing
check("긴 글에 이모지가 적으면 경고", has(lint(plain, title=GOOD_TITLE), "이모지가"))
rich = img + fill + [{"type": "text", "text": "\n".join(f"{i}번째 이야기를 적은 줄이에요 😊" for i in range(16))}] + closing
check("이모지를 충분히 쓰면 이모지 경고 없음", not has(lint(rich, title=GOOD_TITLE), "이모지가"))
check("한 줄에 이모지 3개 이상 경고", has(lint(img + fill + [{"type": "text", "text": "너무 좋았어요 😊😋✨"}] + closing, title=GOOD_TITLE), "몰린 줄"))
check("변형 선택자 기호(❤️) 경고", has(lint(img + fill + [{"type": "text", "text": "오늘도 행복 ❤️"}] + closing, title=GOOD_TITLE), "흑백 글자"))
c = f.count_placeholders("제목", human + [{"type": "text", "text": "가격 [[확인필요: 가격]]"}])
check("채울 자리 개수(직접 입력, 추천 문구 줄, 확인필요)", c == {"직접_입력": 1, "추천_문구_줄": 2, "확인필요": 1}, str(c))

# 개인 고정 규칙 파일(11절): 주석은 빼고, 제목만 있으면 붙지 않음
from pathlib import Path  # noqa: E402

from naver_blog_writer.core.writing.style import personal_rules  # noqa: E402

tpl = (Path(__file__).resolve().parents[2] / "style" / "style_guide.md").read_text(encoding="utf-8")
check("빈 틀(style_guide.md)은 11절로 붙지 않음", personal_rules(tpl) == "")
check("규칙을 적으면 주석은 빼고 규칙만 붙음", personal_rules(tpl + "\n- 남자친구는 '오빠'라고 부름\n") == "## 규칙\n\n- 남자친구는 '오빠'라고 부름")

# 사진 배치 미리보기와 가독성 경고: 배치 유형을 강요하지 않고 결과(사진만 길게 이어짐)만 봅니다.
photo_blocks = [{"type": "text", "text": "점심 모음이에요\n다섯 곳이에요"}, {"type": "gallery", "layout": "strip", "paths": ["/x/만복1.jpg", "/x/만복2.jpg"]},
                {"type": "text", "text": "국수가 나왔어요"}, {"type": "image", "path": "/x/a.jpg"}, {"type": "place", "query": "a"},
                {"type": "image", "path": "/x/b.jpg"}, {"type": "gallery", "layout": "slide", "paths": ["/x/c.jpg", "/x/d.jpg", "/x/e.jpg"]},
                {"type": "image", "path": "/x/f.jpg"}]
pv = f.layout_preview(photo_blocks)
check("배치 미리보기(모바일 순서)와 배치 요약", pv["layout_preview"][:3] == ["글 2줄", "[나란히 2장: 만복1 | 만복2]", "글 1줄"]
      and pv["photo_layout"] == "나란히 1블록 2장 · 개별 3블록 3장 · 슬라이드 1블록 3장", str(pv))
pw = [w for w in lint(photo_blocks) if "사진 블록" in w]
check("사진 블록이 글 없이 4개 이어지면 가독성 경고(지도는 이어짐으로 봄)", len(pw) == 1 and "4개" in pw[0], str(pw))
check("사진 블록 3개까지는 경고 없음", not [w for w in lint(photo_blocks[:-1]) if "사진 블록" in w])

# 사진 촬영 시각으로 방문 시기를 추정한 줄, 사진은 있는데 fill이 없는 소제목 구역(2026-11-26 Gemini 시험 글에서 나온 문제)
guess = [{"type": "subtitle", "text": "도락"}, {"type": "image", "path": "/x/도락.jpg"},
         {"type": "text", "text": "도락은 1월 첫 평일 점심에 찾았어요\n보드람치킨은 2월 평일 저녁에 다녀온 곳이에요"},
         {"type": "subtitle", "text": "솔솥"}, {"type": "gallery", "layout": "strip", "paths": ["/x/솔솥1.jpg", "/x/솔솥2.jpg"]},
         {"type": "fill", "topic": "솔솥 맛", "suggestions": ["a", "b"]}]
gw = lint(guess)
check("사진 촬영 날짜로 방문 시기를 추정한 줄 경고", any("방문 시기를 추정한 줄 2개" in x for x in gw), str([x[:40] for x in gw]))
check("사진은 있는데 fill이 없는 소제목 구역 경고(fill 있는 구역은 제외)", any("fill)가 없는 소제목 구역 1곳: ['도락']" in x for x in gw),
      str([x[:60] for x in gw if "구역" in x]))
check("폴더 이름의 날짜(연도 포함)를 쓴 줄은 추정 경고 없음",
      not any("방문 시기" in x for x in lint([{"type": "text", "text": "2025년 3월 6일에 둘이 다녀온 후쿠오카예요"}])))
check("메모처럼 시기 없이 쓴 줄은 경고 없음", not any("방문 시기" in x for x in lint([{"type": "text", "text": "자리가 넓어서 편했어요\n다음엔 저녁에 와 볼게요"}])))
check("사진만 모은 구역('필름카메라 컷')은 fill 없어도 경고 없음",
      not any("구역" in x for x in lint(guess[3:] + [{"type": "subtitle", "text": "필름카메라 컷"},
                                                    {"type": "gallery", "layout": "slide", "paths": ["/x/필름1.jpg", "/x/필름2.jpg"]},
                                                    {"type": "quote", "text": "끝\n댓글 주세요"}])))

# 독자에게 필요 없는 줄(사진·배치 설명, 작업 과정): 2026-11-27 상암 모음 1~3탄에 실제로 들어간 문장
bad_lines = ["라멘 사진 2장을 나란히", "사진 3장을 콜라주로 묶었어요", "솥밥 사진 2장을 나란히 두었어요", "같이 먹은 메뉴 3장을 묶었어요",
             "메뉴 두 가지를 나란히 담았어요", "버거 세트 사진 한 장", "치킨 사진 한 장으로 마무리해요", "지도 미등록 · 망고 컵 사진 한 장",
             "상호를 몰라 지도는 빠졌어요", "폴더 이름 그대로 26년 1월~6월 기록이고", "📍 상암IT타워 구내식당 (지도 없음) 🥗",
             "여러 메뉴를 한 상에 모았어요"]
good_lines = ["사진 찍기 좋은 곳이에요 📸", "창가 자리는 사진이 잘 나와요", "📍 사보이시티 지하1층 해장국집 🍲", "지도 앱으로 찾아가면 금방이에요",
              "두 사람이 나란히 앉는 자리예요", "세 편으로 나눠 올려요", "탐라효종갱 11,000원",
              "이번 1탄은 1번~22번 가게예요", "여러 메뉴를 나눠 먹은 날이에요", "여기 지하도 있어요!!",
              "'NORMAL KITCHEN' 타일 장식이 나란히 붙어 있답니다", "창가 2인 테이블이 나란히 놓여 있어요",
              "좌석이 한 줄로 배치되어 있어요", "양념통이 옆으로 놓여 있더라고요"]   # 발행 때 사용자가 남긴 줄 + 매장 내부 물리 배치 묘사
found = f.meta_lines([{"type": "text", "text": "\n".join(bad_lines + good_lines)}])
check("사진·배치 설명과 작업 과정 줄을 잡음(실제 문장 12개)", found == bad_lines, str([x for x in bad_lines if x not in found]))
check("정상 문장은 잡지 않음", not [x for x in good_lines if x in found], str([x for x in good_lines if x in found]))
check("추천 문구(fill)는 검사하지 않음", f.meta_lines([{"type": "fill", "suggestions": ["사진 2장 찍을 만큼 예뻤어요", "a"]}]) == [])
check("dry_run 경고에 필요 없는 줄 표시", any("독자에게 필요 없는 줄 2개" in x for x in lint([{"type": "text", "text": "라멘 사진 2장을 나란히\n상호를 몰라 지도는 빠졌어요"}])))

# AI 상투어, 키워드 스터핑, infer_keyword, 사람 말투(사실 줄) vs fill(주관 평가) 경계, draft_review minor 분류
GOOD_TAGS = [f"태그{i}" for i in range(12)]
ai_blocks = img + fill + [{"type": "text", "text": "오늘의 주인공은 바로 이 집이에요\n결론적으로 기록을 남겨 볼게요"}] + closing
check("AI 상투어 경고", has(lint(ai_blocks, title=GOOD_TITLE), "AI가 쓴 티가 나는 표현"))
safe_conn = img + fill + [{"type": "text", "text": "게다가 역에서 도보 3분 거리예요\n더불어 이 글은 협찬을 받아 작성했습니다"}] + closing
check("일상 연결어와 법적 협찬 표기는 AI 상투어 무경고", not has(lint(safe_conn, title=GOOD_TITLE), "AI가 쓴 티가 나는 표현"),
      str([x for x in lint(safe_conn, title=GOOD_TITLE) if "AI" in x]))
stuff_blocks = img + fill + [{"type": "text", "text": "퇴근하고 들르기 좋은 을지로3가술집이에요\n분위기가 색다른 을지로3가술집이네요"}] + closing
w_stuff = f.lint(GOOD_TITLE, stuff_blocks, GOOD_TAGS, None, main_keyword="을지로3가술집")
check("문장 끝 키워드 스터핑 경고", has(w_stuff, "문장 끝에 반복 끼워 넣은 줄"), str(w_stuff))
rep_blocks = img + fill + [
    {"type": "text", "text": "📍 더타코부스 을지로점 서울 중구\n📞 더타코부스 을지로점 02-1234-5678\n"
                             "더타코부스 입구에서 대기했어요\n더타코부스 메뉴판을 받았거든요\n더타코부스 2층으로 올라갔어요\n"
                             "더타코부스 바 테이블에 앉았네요\n더타코부스 셀프바가 있었어요\n더타코부스 영수증을 챙겼답니다"}
] + closing
w_rep = f.lint(GOOD_TITLE, rep_blocks, GOOD_TAGS, None, main_keyword="더타코부스 을지로점")
check("본문 키워드 6회 이상 반복 경고(지점명 변형 매칭)", has(w_rep, "6번 반복"), str(w_rep))
info_only_blocks = img + fill + [
    {"type": "text", "text": "\n".join(f"📍 더타코부스 안내 {i}" for i in range(7)) + "\n더타코부스 입구에서 대기했어요"}
] + closing
check("정보 줄(fact_line)은 키워드 반복 횟수에서 제외",
      not has(f.lint(GOOD_TITLE, info_only_blocks, GOOD_TAGS, None, main_keyword="더타코부스"), "반복됩니다"))
check("infer_keyword: 단일 place·제목 추출 및 모음집(2곳 이상) 제외",
      f.infer_keyword(GOOD_TITLE, [{"type": "place", "query": "더타코부스 을지로점"}]) == "더타코부스 을지로점"
      and f.infer_keyword(GOOD_TITLE, [{"type": "place", "query": "A"}, {"type": "place", "query": "B"}]) is None
      and f.infer_keyword("[협찬] 🌮 FOOD.zip | 더타코부스, 을지로 후기", []) == "더타코부스")
human_fact = img + fill + [{"type": "text", "text": "저희는 2층 창가 자리에 앉았거든요 😊\n주문은 테이블 태블릿으로 진행했더라고요\n셀프바에서 앞접시를 챙겼답니다"}] + closing
w_hf = f.lint(GOOD_TITLE, human_fact, GOOD_TAGS, None, main_keyword="더타코부스")
check("사람 말투 사실 줄은 AI·주관 경고 없음",
      not has(w_hf, "AI가 쓴 티") and not has(w_hf, "주관 평가로 보이는 문장"), str(w_hf))
subj_line = img + fill + [{"type": "text", "text": "이 집 타코 진짜 감동이고 맛있었어요"}] + closing
check("감상 줄을 text에 직접 쓰면 여전히 주관 평가 경고(fill 경계 유지)",
      has(f.lint(GOOD_TITLE, subj_line, GOOD_TAGS, None), "주관 평가로 보이는 문장"))

import tempfile  # noqa: E402

from naver_blog_writer import config  # noqa: E402
from naver_blog_writer.core.writing import draft_review  # noqa: E402

_orig_home = config.HOME
config.HOME = Path(tempfile.mkdtemp(prefix="nbw_fmt_"))
try:
    rev = draft_review.review_draft(GOOD_TITLE, ai_blocks)
finally:
    config.HOME = _orig_home
check("draft_review에서 AI 상투어는 critical이 아닌 minor로 분류",
      not any("AI" in c.get("reason", "") for c in rev["critical"])
      and any("AI가 쓴 티가 나는 표현" in m for m in rev["minor"]), str(rev))

# 협찬 배너 배치 및 '내돈내산' 가드 테스트
banner_base = [
    {"type": "text", "text": "을지로 점심 다녀왔어요"},
    {"type": "fill", "topic": "맛", "suggestions": ["담백해요", "깔끔해요", "든든해요"]},
    {"type": "quote", "style": "quotation_bubble", "text": "을지로 점심으로 추천해요\n공감과 댓글 부탁해요"},
]
top_banner_blocks = [{"type": "banner", "banner_ref": "banner_0123456789abcdef", "alt_text": "포블로그 협찬"}, *banner_base]
top_bw = f.lint(GOOD_TITLE, top_banner_blocks, GOOD_TAGS, "본 포스팅은 포블로그를 통해 제공받아 작성했습니다.")
check("상단 배너(blocks[0], sponsored 직후) 위치 경고 없음",
      not any("협찬 배너" in x for x in top_bw) and not any("마무리 상자" in x for x in top_bw), str(top_bw))

bottom_banner_blocks = [*banner_base, {"type": "banner", "banner_ref": "banner_0123456789abcdef", "alt_text": "하단 배너"}]
bot_bw = f.lint(GOOD_TITLE, bottom_banner_blocks, GOOD_TAGS, "본 포스팅은 업체로부터 제공받아 작성했습니다.")
check("하단 배너(마무리 상자 뒤) 위치·마무리 상자 경고 없음",
      not any("협찬 배너" in x for x in bot_bw) and not any("마무리 상자" in x for x in bot_bw), str(bot_bw))

mid_banner_blocks = [banner_base[0], {"type": "banner", "banner_ref": "banner_0123456789abcdef"}, *banner_base[1:]]
mid_bw = f.lint(GOOD_TITLE, mid_banner_blocks, GOOD_TAGS, "본 포스팅은 업체로부터 제공받아 작성했습니다.")
check("본문 중간 배너 위치 경고 발생", any("협찬 배너" in x and "중간" in x for x in mid_bw), str(mid_bw))

self_paid_banner_w = f.lint("🍣 FOOD.zip | 성수동 내돈내산 파스타 맛집 후기", top_banner_blocks, GOOD_TAGS, None)
check("배너 블록이 있을 때 제목 '내돈내산' 경고 발생", any("내돈내산" in x for x in self_paid_banner_w), str(self_paid_banner_w))

lp = f.layout_preview(top_banner_blocks)
check("layout_preview에 협찬 배너 표시", lp["layout_preview"][0].startswith("협찬 배너("), str(lp["layout_preview"][:2]))

# CAPTION_NARRATION 엄격 앵커링 테스트 (건조 캡션 양성 + 사실 텍스트화/동선 음성 오탐 0건)
caption_pos = ["매장 외관 모습이에요", "메뉴판이에요", "주문한 음식이 나왔어요", "기본 세팅이에요!", "실내 전경입니다 😊", "테이블 세팅이에요"]
check("CAPTION_NARRATION 양성 케이스 감지",
      all(f.is_caption_narration(x) for x in caption_pos),
      str([(x, f.is_caption_narration(x)) for x in caption_pos]))
caption_neg = [
    "4번 출구에서 3분이면 매장 입구가 바로 보여요",
    "메뉴판 기준 모듬꼬치 6종은 18,900원이에요",
    "주문 후 10분 만에 음식이 나왔어요",
    "내부 좌석은 2인 테이블과 단체석으로 넉넉해요",
    "종로3가 키테 입구는 1층 간판이 잘 보여 찾기 쉬웠어요",
]
check("CAPTION_NARRATION 음성 케이스 오탐 0건(사실 텍스트화·동선 보호)",
      not any(f.is_caption_narration(x) for x in caption_neg),
      str([(x, f.is_caption_narration(x)) for x in caption_neg]))
cap_blocks = img + fill + [{"type": "text", "text": "매장 외관 모습이에요\n메뉴판이에요"}] + closing
cap_w = f.lint(GOOD_TITLE, cap_blocks, GOOD_TAGS, None)
check("lint에서 사진 중계 캡션형 줄 경미 경고 발생", any("캡션형 줄" in x for x in cap_w), str(cap_w))

failed = [n for n, ok, _ in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
sys.exit(1 if failed else 0)
