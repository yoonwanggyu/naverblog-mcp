"""L2 통합 테스트: 인스타 폴더 찾기 → 후보 3안 비교 시트 → 캐러셀 렌더 → `_insta_ready` 저장·교체·외부 요청 차단.

격리된 임시 NBW_HOME/MEDIA_ROOTS(`인스타/<장소(날짜)>`)와 GPS EXIF가 든 사진으로, 실제 비영구 headless Chromium 렌더를 검증합니다.
macOS 미리보기 열기는 패치해 창을 띄우지 않습니다.
"""

from __future__ import annotations

import asyncio
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
os.environ["NBW_NO_DOTENV"] = "1"
sys.path.insert(0, str(REPO_ROOT / "src"))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))


def _jpeg_with_gps(color: tuple[int, int, int], size=(1200, 1500)) -> bytes:
    im = Image.new("RGB", size, color)
    exif = im.getexif()
    exif[0x8825] = {1: "N", 2: (37.0, 33.0, 59.0), 3: "E", 4: (126.0, 58.0, 41.0)}
    buf = io.BytesIO()
    im.save(buf, format="JPEG", exif=exif.tobytes(), quality=90)
    return buf.getvalue()


async def run() -> int:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        home = tmp / "home"
        drive = tmp / "drive"
        post = drive / "인스타" / "히카루상암점(26.05.14,26.07.22)"
        post.mkdir(parents=True)
        colors = [(200, 180, 150), (40, 40, 50), (120, 90, 60), (230, 230, 220), (70, 110, 90)]
        for i, c in enumerate(colors):
            (post / f"IMG_{i:03d}.jpg").write_bytes(_jpeg_with_gps(c))

        os.environ.update(NBW_HOME=str(home), MEDIA_ROOTS=str(drive), YOUTUBE_GUIDE_DIR=str(home),
                          DRAFT_WRITER="claude", READ_OTHER_BLOGS="false", READ_YOUTUBE="false")
        from naver_blog_writer import config

        config.HOME = home
        config.CACHE_DIR = home / "cache"
        config.HISTORY_PATH = home / "history.json"
        config.INSTA_HISTORY_PATH = home / "insta_history.json"
        config.MEDIA_ROOTS = [drive.resolve()]
        config.HEADLESS = True
        config.ensure_dirs()

        from naver_blog_writer.core.instagram import render
        from naver_blog_writer.core.writing import thumbnail
        from naver_blog_writer.tools.instagram.plan_instagram_post import plan_instagram_post
        from naver_blog_writer.tools.instagram.render_instagram_post import render_instagram_post

        with patch.object(thumbnail, "open_preview_in_macos_sync", return_value=False):
            # 1. 폴더 검색·확인 게이트
            out = await plan_instagram_post("히카루 상암")
            first = json.loads(out[0])
            if first["status"] == "STOP_AND_ASK_USER_CONFIRMATION":
                check("plan: 애매하면 사용자 확인 게이트", "히카루" in json.dumps(first, ensure_ascii=False))
                out = await plan_instagram_post("히카루 상암", user_confirmed=True)
            plan = json.loads(out[0])
            check("plan: 후보 3안 + 비교 시트 이미지", plan["status"] == "STOP_AND_ASK_USER_STYLE"
                  and len(plan["candidates"]) == 3 and len(out) == 2 and Path(plan["sheet_path"]).is_file(), plan["status"])
            check("plan: 사진 5장 전부 보고(서버가 줄이지 않음)", plan["photo_count"] == 5 and not plan["too_many_photos"])
            first_ids = {c["style_id"] for c in plan["candidates"]}
            rr = json.loads((await plan_instagram_post(plan["folder"], reroll=True))[0])
            rr_ids = {c["style_id"] for c in rr["candidates"]}
            check("plan: reroll은 보여 준 후보를 빼고 남은 패밀리", not rr_ids & first_ids and len(rr_ids) == 2, str(rr_ids))
            res = await plan_instagram_post("없는가게이름zzz")
            check("plan: 못 찾으면 목록과 함께 멈춤", json.loads(res[0])["status"] == "STOP_AND_ASK_USER_CONFIRMATION")

            # 2. 렌더·저장
            slides = [
                {"kind": "cover", "photos": ["IMG_000.jpg"], "title": "두 번이나 또 간\n상암 화로 이자카야", "alt": "화로 위 꼬치"},
                {"kind": "photo", "photos": ["IMG_001.jpg"], "label": "SAIKA 사케 · 9,000원"},
                {"kind": "photo", "photos": ["IMG_002.jpg"]},
                {"kind": "split", "photos": ["IMG_003.jpg", str(post / "IMG_004.jpg")]},
                {"kind": "info", "rows": [["PLACE", "히카루 상암점"], ["HOURS", "11:30~24:00"], ["TIP", "바 자리 추천"]],
                 "cta": "상암 데이트 전에 저장"},
            ]
            caption = ("🍶 FOOD.zip | 히카루 상암점\n\n한 달 만에 두 번 다녀온 DMC역 이자카야예요.\n\n"
                       "▫️상호: 히카루 상암점\n▫️시간: 11:30~24:00\n\n상암 데이트 전에 저장해 두세요 📌")
            tags = {"name": "히카루상암점", "region": "상암맛집", "category": "이자카야", "niche": "상암데이트", "brand": "FOODzip"}
            style_id = plan["candidates"][0]["style_id"]
            r = await render_instagram_post(plan["folder"], style_id, slides, caption, tags, "FOOD.zip | 상암 DMC")
            done = json.loads(r[0])
            ready = post / "_insta_ready"
            names = sorted(p.name for p in ready.iterdir())
            check("render: 파일 구성", names == ["01_cover.jpg", "02.jpg", "03.jpg", "04.jpg", "05.jpg", "alt_text.txt",
                                                "caption.txt", "post.json", "preview_grid.jpg"], str(names))
            sizes = set()
            exif_free = True
            for n in names:
                if n.endswith(".jpg") and n != "preview_grid.jpg":
                    with Image.open(ready / n) as im:
                        sizes.add(im.size)
                        exif_free &= not im.getexif() and "exif" not in im.info
            check("render: 1080×1350(4:5) JPEG", sizes == {(1080, 1350)}, str(sizes))
            check("render: EXIF/GPS 없음", exif_free)
            cap_txt = (ready / "caption.txt").read_text(encoding="utf-8")
            check("render: caption.txt 끝 줄 해시태그 정확히 5개",
                  cap_txt.strip().splitlines()[-1] == "#히카루상암점 #상암맛집 #이자카야 #상암데이트 #FOODzip")
            check("render: 외부 요청 0건·미사용 사진 없음", done["blocked_external_requests"] == 0 and done["unused_photos"] == [],
                  f"{done['blocked_external_requests']} / {done['unused_photos']}")
            check("render: 원본 사진은 그대로", sorted(p.name for p in post.glob("IMG_*.jpg")) == [f"IMG_{i:03d}.jpg" for i in range(5)])
            hist = json.loads(config.INSTA_HISTORY_PATH.read_text(encoding="utf-8"))
            check("render: 디자인 이력 기록(NBW_HOME)", hist[-1]["style_id"] == style_id if isinstance(hist, list)
                  else hist["posts"][-1]["style_id"] == style_id)

            # 3. 다시 렌더 → 이전본 보관, 다른 스타일
            style2 = plan["candidates"][1]["style_id"]
            r2 = json.loads((await render_instagram_post(plan["folder"], style2, slides[:2] + slides[-1:], caption, tags,
                                                          "FOOD.zip | 상암 DMC", aspect="3:4"))[0])
            with Image.open(ready / "01_cover.jpg") as im:
                size2 = im.size
            check("re-render: _insta_ready_이전 보관 + 3:4 교체",
                  (post / "_insta_ready_이전" / "05.jpg").is_file() and not (ready / "05.jpg").exists() and size2 == (1080, 1440))
            check("re-render: 미사용 사진 경고", len(r2["unused_photos"]) == 3, str(r2["unused_photos"]))
            nxt = json.loads((await plan_instagram_post(plan["folder"]))[0])
            check("plan: 최근 쓴 패밀리 2개를 피해 후보 제시",
                  not {style_id, style2} & {c["style_id"] for c in nxt["candidates"][:2]} and nxt["existing_ready"],
                  str([c["style_id"] for c in nxt["candidates"]]))

            # 4. 거부 경로
            async def rejects(coro, contains: str) -> bool:
                try:
                    await coro
                except (ValueError, OSError) as e:
                    return contains in str(e)
                return False

            check("render: 협찬인데 표기 없으면 저장 전 거부",
                  await rejects(render_instagram_post(plan["folder"], style_id, slides, caption, tags, "W", is_sponsored=True), "협찬"))
            check("render: 해시태그 6개 거부",
                  await rejects(render_instagram_post(plan["folder"], style_id, slides, caption, {**tags, "x": "a"}, "W"), "5개"))
            check("render: 폴더 밖 사진 거부",
                  await rejects(render_instagram_post(plan["folder"], style_id, [{**slides[0], "photos": [str(tmp / "x.jpg")]}],
                                                      caption, tags, "W"), ""))
            check("render: 인스타 폴더 밖 거부",
                  await rejects(render_instagram_post(str(drive), style_id, slides, caption, tags, "W"), "인스타"))
            check("render: 거부 시 기존 결과 유지", (ready / "01_cover.jpg").is_file() and not list(post.glob(".insta_tmp_*")))

        # 5. 외부 요청 주입 → 차단, 로컬 자산은 정상
        parsed = render.parse_slides([{"kind": "cover", "photos": [str(post / "IMG_000.jpg")], "title": "차단 테스트"}], Path)
        assets, lum = await asyncio.to_thread(render.prepare_assets_sync, "editorial_scrim", parsed, 1080, 1350)
        orig = render.build_slide_html

        def evil(*a, **k):
            return orig(*a, **k).replace("</body>", '<img src="https://example.com/track.gif"><link rel="stylesheet" '
                                                     'href="http://127.0.0.1:9/x.css"></body>')

        with patch.object(render, "build_slide_html", evil):
            jpgs, blocked = await render.render_slides("editorial_scrim", parsed, assets, lum, aspect="4:5", wordmark="W")
        with Image.open(io.BytesIO(jpgs[0])) as im:
            px = im.convert("RGB").getpixel((540, 300))
        check("격리: 주입된 외부 요청 2건 차단", blocked == 2, str(blocked))
        check("격리: 로컬 사진은 정상 렌더", abs(px[0] - 200) < 40 and abs(px[2] - 150) < 40, str(px))

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run()))
