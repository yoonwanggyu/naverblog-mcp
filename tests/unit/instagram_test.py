"""L1 단위 테스트: 인스타 디자인 로테이션·해시태그 5개·캡션 린트·슬라이드 검증·레이아웃·스크림·폴더 제한·_insta_ready 교체 저장.

브라우저 없이 순수 로직만 검증합니다(렌더는 tests/integration/instagram_render_test.py).
"""

from __future__ import annotations

import os
import sys
import tempfile
import unicodedata
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
os.environ["NBW_NO_DOTENV"] = "1"
sys.path.insert(0, str(REPO_ROOT / "src"))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))


def raises(fn, *args, contains: str = "", **kwargs) -> bool:
    try:
        fn(*args, **kwargs)
    except ValueError as e:
        return contains in str(e)
    return False


TAGS = {"name": "히카루상암점", "region": "#상암맛집", "category": "이자카야", "niche": "상암데이트", "brand": "FOODzip"}
CAPTION = (
    "🍶 FOOD.zip | 히카루 상암점\n\n한 달 만에 두 번 다녀온 DMC역 이자카야예요.\n\n"
    "▫️상호: 히카루 상암점\n▫️시간: 11:30~24:00\n\n상암 데이트 전에 저장해 두세요 📌"
)


def run() -> int:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        home = tmp / "home"
        drive = tmp / "drive"
        insta = drive / unicodedata.normalize("NFD", "인스타")
        post = insta / "히카루상암점(26.05.14,26.07.22)"
        post.mkdir(parents=True)
        (drive / "네이버블로그" / "다른곳(26.12.01)").mkdir(parents=True)
        for i in range(3):
            Image.new("RGB", (800, 1000), (40 * i, 90, 120)).save(post / f"IMG_00{i}.jpg")
        Image.new("RGB", (100, 100)).save(drive / "네이버블로그" / "다른곳(26.12.01)" / "a.jpg")
        (post / "_insta_ready").mkdir()
        Image.new("RGB", (100, 100)).save(post / "_insta_ready" / "01_cover.jpg")
        outside = tmp / "outside"
        outside.mkdir()
        Image.new("RGB", (100, 100)).save(outside / "x.jpg")

        os.environ.update(NBW_HOME=str(home), MEDIA_ROOTS=str(drive), YOUTUBE_GUIDE_DIR=str(home))
        from naver_blog_writer import config
        from naver_blog_writer.common import folders
        from naver_blog_writer.core.instagram import caption as cap
        from naver_blog_writer.core.instagram import render, staging, styles

        config.HOME = home
        config.CACHE_DIR = home / "cache"
        config.INSTA_HISTORY_PATH = home / "insta_history.json"
        config.MEDIA_ROOTS = [drive.resolve()]
        config.ensure_dirs()

        # 1. 디자인 로테이션
        first = [s.style_id for s in styles.pick_candidates([], 3)]
        recent = ["editorial_scrim", "pill_curation", "paper_gallery"]
        rot = [s.style_id for s in styles.pick_candidates(recent, 3)]
        check("로테이션: 이력 없으면 앞 3종", first == list(styles.STYLE_IDS[:3]), str(first))
        check("로테이션: 최근 3개 패밀리를 먼저 피하고 가장 오래전에 쓴 순으로 채움",
              rot[:2] == ["film_contact", "handnote"] and rot[2] == "editorial_scrim", str(rot))
        rer = [s.style_id for s in styles.pick_candidates([], 3, exclude=set(first))]
        check("로테이션: reroll은 이미 보여 준 후보 제외", not set(rer) & set(first) and len(rer) == 2, str(rer))
        allx = [s.style_id for s in styles.pick_candidates([], 3, exclude=set(styles.STYLE_IDS))]
        check("로테이션: 모두 보여 줬으면 처음부터 다시", len(allx) == 3)
        check("알 수 없는 style_id 거부", raises(styles.get_style, "neon", contains="style_id"))

        # 2. 해시태그 정확히 5개(역할별)
        tags = cap.normalize_hashtags(TAGS)
        check("해시태그: 역할 순서·# 보정", tags == ["#히카루상암점", "#상암맛집", "#이자카야", "#상암데이트", "#FOODzip"], str(tags))
        check("해시태그: 4개면 거부", raises(cap.normalize_hashtags, {k: v for k, v in TAGS.items() if k != "brand"}, contains="brand"))
        check("해시태그: 6번째 키 거부(5개 상한)", raises(cap.normalize_hashtags, {**TAGS, "extra": "맛집"}, contains="5개"))
        check("해시태그: 띄어쓰기·기호 거부", raises(cap.normalize_hashtags, {**TAGS, "niche": "상암 데이트"}, contains="형식"))
        check("해시태그: 중복 거부", raises(cap.normalize_hashtags, {**TAGS, "niche": "상암맛집"}, contains="중복"))
        check("해시태그: NFD 입력도 NFC로 정규화",
              cap.normalize_hashtags({**TAGS, "name": unicodedata.normalize("NFD", "히카루상암점")})[0] == "#히카루상암점")

        # 3. 캡션 린트
        ok = cap.lint_caption(CAPTION, is_sponsored=False, place_names=("히카루 상암점",))
        check("캡션: 정상 캡션은 경고 없음", ok["warnings"] == [], str(ok["warnings"]))
        check("캡션: 본문 해시태그 거부(5개 상한 보호)",
              raises(cap.lint_caption, CAPTION + "\n#맛집", is_sponsored=False, contains="hashtags"))
        check("캡션: 색상 코드·& 엔티티 등은 해시태그로 오탐하지 않음",
              cap.lint_caption(CAPTION.replace("저장해", "&#39;저장해"), is_sponsored=False)["text"] != "")
        check("캡션: 협찬인데 앞 두 줄 표기 없으면 거부",
              raises(cap.lint_caption, CAPTION, is_sponsored=True, contains="협찬 표기"))
        sp = "업체로부터 식사를 제공받아 작성했어요\n" + CAPTION
        check("캡션: 협찬 표기 있으면 통과", cap.lint_caption(sp, is_sponsored=True)["text"].startswith("업체로부터"))
        check("캡션: 협찬 + 내돈내산 거부", raises(cap.lint_caption, sp + "\n내돈내산", is_sponsored=True, contains="내돈내산"))
        w = cap.lint_caption("FOOD.zip | 다른가게\n숨은 맛집에서 특별한 경험!!!!", is_sponsored=False, place_names=("히카루 상암점",))["warnings"]
        check("캡션: 과장·AI 상투어·느낌표·상호·정보 줄 경고",
              any("숨은 맛집" in x for x in w) and any("특별한 경험" in x for x in w) and any("느낌표" in x for x in w)
              and any("상호명" in x for x in w) and any("정보 줄" in x for x in w), str(w))
        check("캡션 파일: 2200자 초과 거부", raises(cap.compose_caption_file, "가" * 2200, tags, contains="2200"))
        body = cap.compose_caption_file(CAPTION, tags)
        check("캡션 파일: 끝 줄에 해시태그 5개", body.strip().splitlines()[-1].count("#") == 5)

        # 4. 슬라이드 검증
        ph = lambda p: Path(p)  # noqa: E731
        good = [
            {"kind": "cover", "photos": ["a.jpg"], "title": "두 번이나 또 간\n상암 화로 이자카야"},
            {"kind": "photo", "photos": ["b.jpg"], "text": ["화로 앞 바 자리"], "label": "SAIKA 사케"},
            {"kind": "split", "photos": ["c.jpg", "d.jpg"]},
            {"kind": "info", "rows": [["PLACE", "히카루 상암점"], ["HOURS", "11:30~24:00"]], "cta": "저장해 두기"},
        ]
        parsed = render.parse_slides(good, ph)
        check("슬라이드: 정상 4종 파싱", [s.kind for s in parsed] == ["cover", "photo", "split", "info"]
              and parsed[0].title == ["두 번이나 또 간", "상암 화로 이자카야"])
        check("슬라이드: 첫 장 cover 필수", raises(render.parse_slides, good[1:], ph, contains="첫 장"))
        check("슬라이드: 표지 3줄 거부", raises(render.parse_slides, [{**good[0], "title": "a\nb\nc"}], ph, contains="표지 제목"))
        check("슬라이드: 표지 줄당 16자 초과 거부", raises(render.parse_slides, [{**good[0], "title": "가" * 17}], ph, contains="16자"))
        check("슬라이드: 본문 23자 거부", raises(render.parse_slides, [good[0], {**good[1], "text": "가" * 23}], ph, contains="22자"))
        check("슬라이드: split 사진 1장 거부", raises(render.parse_slides, [good[0], {"kind": "split", "photos": ["c.jpg"]}], ph, contains="2장"))
        check("슬라이드: info에 사진 거부", raises(render.parse_slides, [good[0], {**good[3], "photos": ["a.jpg"]}], ph, contains="사진을 넣지"))
        check("슬라이드: info rows 1줄 거부", raises(render.parse_slides, [good[0], {**good[3], "rows": [["PLACE", "x"]]}], ph, contains="2줄"))
        check("슬라이드: 21장 거부", raises(render.parse_slides, [good[0]] + [good[1]] * 20, ph, contains="20장"))
        check("슬라이드: 본문 장 title 거부", raises(render.parse_slides, [good[0], {**good[1], "title": "x"}], ph, contains="표지에서만"))
        check("슬라이드: 두 번째 cover 거부", raises(render.parse_slides, [good[0], good[0]], ph, contains="첫 장 하나"))
        check("슬라이드: focus_y 범위 보정", render.parse_slides([{**good[0], "focus_y": 3}], ph)[0].focus_y == 1.0)

        # 5. 레이아웃·스크림
        inside = True
        for sid in styles.STYLE_IDS:
            for kind in ("cover", "photo", "split"):
                for W, H in render.ASPECTS.values():
                    for x, y, w, h in render.photo_boxes(sid, kind, W, H):
                        inside &= x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= W and y + h <= H
        check("레이아웃: 모든 패밀리·종류·비율의 사진 상자가 캔버스 안", inside)
        check("레이아웃: split은 상자 2개, info는 0개",
              all(len(render.photo_boxes(s, "split", 1080, 1350)) == 2 and not render.photo_boxes(s, "info", 1080, 1350)
                  for s in styles.STYLE_IDS))
        check("스크림: 밝을수록 진하게(0.30~0.62)",
              render.scrim_alpha(0.0) == 0.30 and render.scrim_alpha(1.0) == 0.62 and render.scrim_alpha(0.5) > render.scrim_alpha(0.2))
        html_doc = render.build_slide_html("editorial_scrim", parsed[0], 0, 4, 0.5, W=1080, H=1350,
                                           wordmark="FOOD.zip | <b>상암</b>", handle="")
        check("HTML: 사용자 문구 이스케이프", "<b>상암</b>" not in html_doc and "&lt;b&gt;" in html_doc)
        ext = [u for u in __import__("re").findall(r'(?:src|url)\(?"?(https?://[^")\s]+)', html_doc)
               if not u.startswith(render.RENDER_HOST)]
        check("HTML: 가상 호스트 외 외부 URL 없음", not ext, str(ext))

        # 6. 인스타 루트·폴더 제한
        roots = staging.insta_roots()
        check("루트: MEDIA_ROOTS 아래 NFD '인스타' 폴더 인식", len(roots) == 1 and roots[0].name == insta.name, str(roots))
        check("폴더: 인스타 글 폴더 허용", staging.resolve_post_folder(post) == post.resolve())
        check("폴더: 인스타 밖(네이버블로그) 거부",
              raises(staging.resolve_post_folder, drive / "네이버블로그" / "다른곳(26.12.01)", contains="인스타 폴더"))
        check("폴더: _insta_ready 결과 폴더 거부", raises(staging.resolve_post_folder, post / "_insta_ready", contains="'_'"))
        try:
            staging.resolve_post_folder(outside)
            blocked = False
        except PermissionError:
            blocked = True
        check("폴더: MEDIA_ROOTS 밖 거부(check_allowed)", blocked)
        photos = staging.list_photos(post.resolve())
        check("사진: 바로 아래 사진만(_insta_ready 제외)", [p["name"] for p in photos] == ["IMG_000.jpg", "IMG_001.jpg", "IMG_002.jpg"])
        check("사진: 같은 Drive의 다른 폴더 사진 거부",
              raises(staging.photo_in_folder, post.resolve(), str(drive / "네이버블로그" / "다른곳(26.12.01)" / "a.jpg")))
        try:
            staging.photo_in_folder(post.resolve(), str(outside / "x.jpg"))
            out_blocked = False
        except PermissionError:
            out_blocked = True
        check("사진: MEDIA_ROOTS 밖 사진 거부", out_blocked)
        check("사진: 폴더 안 사진 허용",
              staging.photo_in_folder(post.resolve(), str(post / "IMG_001.jpg")).name == "IMG_001.jpg")
        res = folders.search_folders(roots, "히카루 상암", None, True)
        check("폴더 검색: skip_underscore로 _insta_ready 후보 제외",
              res["best"] and res["best"]["path"].endswith(post.name)
              and not any("_insta_ready" in c["path"] for c in res["candidates"]), str(res.get("candidates")))
        legacy = folders.walk_folders(roots)
        check("폴더 검색: 기본값(skip_underscore=False)은 기존 동작 유지", any(f["path"].endswith("_insta_ready") for f in legacy))
        try:
            config.MEDIA_ROOTS = [(drive / "네이버블로그").resolve()]
            check("루트: 인스타 폴더 없으면 설정 안내", raises(staging.require_roots, contains="MEDIA_ROOTS"))
        finally:
            config.MEDIA_ROOTS = [drive.resolve()]

        # 7. _insta_ready 교체 저장·이력
        ready = staging.write_ready(post.resolve(), {"01_cover.jpg": b"new", "caption.txt": "캡션".encode()})
        prev = post / "_insta_ready_이전"
        check("저장: 기존 결과는 _insta_ready_이전으로 보관, 새 결과로 교체",
              (ready / "01_cover.jpg").read_bytes() == b"new" and (prev / "01_cover.jpg").is_file()
              and not list(post.glob(".insta_tmp_*")))
        staging.write_ready(post.resolve(), {"01_cover.jpg": b"v3"})
        check("저장: 이전본은 1세대만 유지", (prev / "01_cover.jpg").read_bytes() == b"new"
              and (ready / "01_cover.jpg").read_bytes() == b"v3" and not (ready / "caption.txt").exists())
        check("저장: 잘못된 파일 이름 거부 + 임시 폴더 정리",
              raises(staging.write_ready, post.resolve(), {"../x": b"1"}, contains="파일 이름")
              and not list(post.glob(".insta_tmp_*")) and (ready / "01_cover.jpg").read_bytes() == b"v3")
        staging.append_history(folder=post.name, style_id="film_contact", slides=4)
        staging.append_history(folder=post.name, style_id="handnote", slides=5)
        check("이력: Drive 밖 NBW_HOME에 원자적 기록·최근 스타일 순서",
              staging.recent_style_ids() == ["film_contact", "handnote"] and config.INSTA_HISTORY_PATH.parent == home)
        config.INSTA_HISTORY_PATH.write_text("{broken", encoding="utf-8")
        check("이력: 깨진 JSON이면 빈 이력으로 진행", staging.recent_style_ids() == [])

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(run())
