"""L2 통합 테스트: 6안(선호 4+조합 2·분할 1) 썸네일 기획·리롤·Stage 2 분할 사진 명시 강제·일회용 서버·안전 다운로드·write_post 연동.

로컬 HTTP 서버와 격리된 임시 NBW_HOME/MEDIA_ROOTS를 사용해 외부 네트워크 없이 전체 썸네일 흐름을 검증합니다.
"""

from __future__ import annotations

import asyncio
import http.server
import io
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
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


def _make_png_with_gps() -> bytes:
    im = Image.new("RGB", (1080, 1080), (45, 130, 160))
    exif = im.getexif()
    exif[0x8825] = {
        1: "N",
        2: (37.0, 33.0, 59.0),
        3: "E",
        4: (126.0, 58.0, 41.0),
    }
    buf = io.BytesIO()
    im.save(buf, format="JPEG", exif=exif.tobytes(), quality=90)
    return buf.getvalue()


class _MockCanvaServer:
    """Canva export-design 응답 및 악성 리다이렉트·손상 파일 시나리오를 시뮬레이션하는 로컬 HTTP 서버."""

    def __init__(self, good_bytes: bytes) -> None:
        self.good_bytes = good_bytes

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args) -> None:
                return

            def do_GET(self) -> None:
                if self.path == "/good.jpg":
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(good_bytes)))
                    self.end_headers()
                    self.wfile.write(good_bytes)
                elif self.path == "/redirect-ok":
                    self.send_response(302)
                    self.send_header("Location", "/good.jpg")
                    self.end_headers()
                elif self.path == "/redirect-ssrf":
                    self.send_response(302)
                    self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
                    self.end_headers()
                elif self.path == "/redirect-evil":
                    self.send_response(302)
                    self.send_header("Location", "https://evil.example.com/fake.png")
                    self.end_headers()
                elif self.path == "/redirect-loop":
                    self.send_response(302)
                    self.send_header("Location", "/redirect-loop")
                    self.end_headers()
                elif self.path == "/bad-html":
                    body = b"<html><body>403 Forbidden</body></html>"
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/too-big":
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(20 * 1024 * 1024))
                    self.end_headers()
                else:
                    self.send_response(404)
                    self.end_headers()

        self._httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def close(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()


async def run() -> int:
    with tempfile.TemporaryDirectory(prefix="nbw_thumb_flow_") as tmp:
        root = Path(tmp)
        home = root / "home"
        media_dir = root / "media"
        outside_dir = root / "outside"
        post_folder = media_dir / "성수파스타(26.12.01)"
        solo_folder = media_dir / "단독사진(26.12.02)"
        post_folder.mkdir(parents=True)
        solo_folder.mkdir(parents=True)
        outside_dir.mkdir(parents=True)

        os.environ.update(
            NBW_NO_DOTENV="1",
            NBW_HOME=str(home),
            YOUTUBE_GUIDE_DIR=str(home),
            MEDIA_ROOTS=str(media_dir),
            NAVER_BLOG_ID="testblog",
            DRAFT_WRITER="claude",
            READ_OTHER_BLOGS="false",
            READ_YOUTUBE="false",
        )

        from naver_blog_writer import config
        from naver_blog_writer.common import media
        from naver_blog_writer.core.analysis import blog_reader
        from naver_blog_writer.core.writing import thumbnail, writing_sources
        from naver_blog_writer.tools.blog.get_style_guide import get_style_guide
        from naver_blog_writer.tools.blog.import_canva_thumbnail import import_canva_thumbnail
        from naver_blog_writer.tools.blog.plan_thumbnail import plan_thumbnail
        from naver_blog_writer.tools.blog.write_post import Block, write_post
        from naver_blog_writer.tools.system.check_setup import check_setup

        config.HOME = home
        config.CACHE_DIR = home / "cache"
        config.HISTORY_PATH = home / "draft_history.json"
        config.MY_STYLE_PATH = home / "my_style.md"
        config.MEDIA_ROOTS = [media_dir.resolve()]
        config.DRAFT_WRITER = "claude"
        config.READ_OTHER_BLOGS = False
        config.READ_YOUTUBE = False
        config.HEADLESS = True
        config.ensure_dirs()
        blog_reader.save_cache({"blog_id": "testblog", "synced_ts": time.time(), "posts": []})

        cover_src = post_folder / "IMG_20261201_120000.jpg"
        photo_2 = post_folder / "IMG_20261201_120500.jpg"
        photo_3 = post_folder / "IMG_20261201_121000.jpg"
        photo_4 = post_folder / "IMG_20261201_121500.jpg"
        for idx, p in enumerate((cover_src, photo_2, photo_3, photo_4)):
            Image.new("RGB", (600, 600), (60 + idx * 45, 110, 155)).save(p, format="JPEG")
        solo_img = solo_folder / "ONLY_ONE.jpg"
        Image.new("RGB", (600, 600), (140, 100, 80)).save(solo_img, format="JPEG")

        # 1. plan_thumbnail(user_confirmed=False): 6안(선호 4+조합 2·분할 1)·보조 사진 자동 수집·터널 미기동
        tunnel_called = []
        with patch.object(thumbnail, "start_oneshot_photo_tunnel_sync", side_effect=lambda *a, **kw: tunnel_called.append(1)):
            step1 = await plan_thumbnail(
                source_path=str(cover_src),
                title_lines=["성수동 파스타 맛집", "주말 런치 웨이팅 팁"],
                topic="맛집",
                subtitle="예약 없이 10분 입장",
                badge_text="성수",
                user_confirmed=False,
            )
        cands1 = step1["candidate_styles"]
        ids1 = [c["style_id"] for c in cands1]
        check(
            "1단계 plan_thumbnail(user_confirmed=False): 반반 6안(선호3+역동/조합3·다중사진2~3안)·split_source_paths·터널 미기동",
            step1["status"] == "needs_confirmation"
            and step1["action_required"] == "STOP_AND_ASK_USER_CONFIRMATION"
            and not tunnel_called
            and len(cands1) == 6
            and sum(1 for c in cands1 if c["tier"] == "preferred") == 3
            and sum(1 for c in cands1 if c["tier"] in ("dynamic", "remix")) == 3
            and 2 <= sum(1 for c in cands1 if c["needs_multi_photos"]) <= 3
            and len(step1["split_source_paths"]) == 3
            and bool(step1["preview_sheet_path"])
            and Path(step1["preview_sheet_path"]).is_file()
            and step1["preview_opened"] is False,
            f"ids1={ids1}",
        )

        # 1-1. reroll=True 재추천: 직전 6안 제외 + 여전히 반반(선호 3 + 역동/조합 3) + 다중사진 2~3안
        step1_r2 = await plan_thumbnail(
            source_path=str(cover_src),
            title_lines=["성수동 파스타 맛집", "주말 런치 웨이팅 팁"],
            topic="맛집",
            reroll=True,
            user_confirmed=False,
        )
        cands2 = step1_r2["candidate_styles"]
        ids2 = [c["style_id"] for c in cands2]
        check(
            "1단계 reroll=True('다른 디자인 추천해 줘'): 직전 6안 완전 제외 + 반반(3+3)·다중사진 2~3안 유지",
            len(cands2) == 6
            and not (set(ids1) & set(ids2))
            and sum(1 for c in cands2 if c["tier"] == "preferred") == 3
            and sum(1 for c in cands2 if c["tier"] in ("dynamic", "remix")) == 3
            and 2 <= sum(1 for c in cands2 if c["needs_multi_photos"]) <= 3,
            f"ids2={ids2}",
        )

        # 1-2. 사진이 1장뿐인 폴더 → 분할 0, 단일 6안 안전 폴백
        step1_solo = await plan_thumbnail(
            source_path=str(solo_img),
            title_lines=["단독 사진 후기"],
            topic="카페",
            user_confirmed=False,
        )
        check(
            "단일 사진 폴더 폴백: 분할 없이 단일 6안(선호3+역동/조합3) 및 split_source_paths=[]",
            len(step1_solo["candidate_styles"]) == 6
            and all(not c["needs_multi_photos"] for c in step1_solo["candidate_styles"])
            and step1_solo["split_source_paths"] == [],
        )

        # 1-3. HEADLESS=False일 때 macOS Preview 자동 오픈 및 show_all_styles=True(선호 17종 전체) 확인
        opened_cmds: list[list[str]] = []
        with patch.object(config, "HEADLESS", False), \
                patch.object(thumbnail.sys, "platform", "darwin"), \
                patch.object(thumbnail.subprocess, "Popen", side_effect=lambda cmd, **kw: opened_cmds.append(list(cmd))):
            step1_all = await plan_thumbnail(
                source_path=str(cover_src),
                title_lines=["성수동 파스타 맛집"],
                topic="맛집",
                user_confirmed=False,
                show_all_styles=True,
            )
        check(
            "1단계 실사용(HEADLESS=False) macOS 미리보기(Preview) 자동 오픈 및 선호 17종 전체 시트",
            step1_all["preview_opened"] is True
            and len(step1_all["candidate_styles"]) == 17
            and len(opened_cmds) == 1
            and opened_cmds[0][:3] == ["open", "-a", "Preview"]
            and opened_cmds[0][3] == step1_all["preview_sheet_path"],
            str(opened_cmds),
        )

        # 2. Stage 2 분할 시안 확정 시 extra_source_paths 누락 차단 (자동 재수집 금지 검증)
        missing_extra_blocked = False
        try:
            await plan_thumbnail(
                source_path=str(cover_src),
                title_lines=["성수동 파스타 맛집"],
                topic="맛집",
                style_id="ref_41",
                user_confirmed=True,
            )
        except ValueError:
            missing_extra_blocked = True
        check("2단계 분할 시안(ref_41) 확정 시 extra_source_paths 미명시 ValueError 차단(재수집 금지)", missing_extra_blocked)

        # 2-1. Stage 2 분할 시안 정상 확정(extra_source_paths 명시 + custom_design_note + recent_confirmed 기록)
        fake_split_tunnel = {
            "tunnel_mode": "cloudflared_oneshot",
            "upload_url": "https://demo-split.trycloudflare.com/secret_split.jpg",
            "cloudflared_installed": True,
            "composed_split": True,
            "ttl_sec": 120,
            "max_gets": 5,
            "note": "ok",
        }
        tunnel_args: list[dict] = []

        def _capture_tunnel(sp, **kw):
            tunnel_args.append({"source_path": sp, **kw})
            return fake_split_tunnel

        with patch.object(thumbnail, "start_oneshot_photo_tunnel_sync", side_effect=_capture_tunnel):
            step2_split = await plan_thumbnail(
                source_path=str(cover_src),
                title_lines=["성수동 파스타 맛집", "주말 런치 웨이팅 팁"],
                topic="맛집",
                style_id="41",
                extra_source_paths=step1["split_source_paths"],
                custom_design_note="글자 간격을 넉넉하게",
                user_confirmed=True,
            )
        steps_text = "\n".join(step2_split["canva_steps"])
        hist_after = thumbnail.load_style_history_sync()
        check(
            "2단계 분할 시안 정상 확정: Canva 브리프·custom_design_note·split 배경 터널·recent_confirmed 기록",
            step2_split["status"] == "ready_for_canva"
            and step2_split["style"]["style_id"] == "ref_41"
            and len(step2_split["split_source_paths"]) == 3
            and tunnel_args
            and tunnel_args[0]["layout_mode"] == "split_4"
            and len(tunnel_args[0]["extra_paths"]) == 3
            and "글자 간격을 넉넉하게" in step2_split["canva_prompt"]
            and "4장 사진" in step2_split["canva_prompt"]
            and "아티팩트 생성 금지" in steps_text
            and "커넥터(Connectors)" in steps_text
            and hist_after["recent_confirmed"][0] == "ref_41",
        )

        with patch.object(thumbnail, "start_oneshot_photo_tunnel_sync", side_effect=_capture_tunnel):
            step2_inset = await plan_thumbnail(
                source_path=str(cover_src),
                title_lines=["성수동 파스타 맛집"],
                topic="맛집",
                style_id="remix_inset_italic",
                extra_source_paths=step1["split_source_paths"],
                user_confirmed=True,
            )
        check(
            "2단계 원형 인셋(inset_circle) 확정 시 실제 합성 2장 기준(보조 1장·'2장') 일치",
            len(step2_inset["split_source_paths"]) == 1
            and "2장" in step2_inset["canva_prompt"]
            and len(tunnel_args[-1]["extra_paths"]) == 1,
            f"extra_cnt={len(step2_inset['split_source_paths'])}",
        )

        # 2-3. 복수 스타일(최대 3개) 동시 확정 + 개별 원본 에셋 2~4장 + reference_image_path 터널 미업로드 검증
        ref_sample = media_dir / "ref_sample.jpg"
        Image.new("RGB", (500, 500), (200, 180, 120)).save(ref_sample, format="JPEG")
        fake_multi_tunnel = {
            "tunnel_mode": "cloudflared_oneshot",
            "upload_mode": "individual_assets",
            "upload_url": "https://multi-test.trycloudflare.com/main_tok.jpg",
            "upload_assets": [
                {"role": "main", "filename": cover_src.name, "upload_url": "https://multi-test.trycloudflare.com/main_tok.jpg"},
                {"role": "extra_1", "filename": photo_2.name, "upload_url": "https://multi-test.trycloudflare.com/ex1_tok.jpg"},
                {"role": "extra_2", "filename": photo_3.name, "upload_url": "https://multi-test.trycloudflare.com/ex2_tok.jpg"},
            ],
            "cloudflared_installed": True,
            "composed_split": False,
        }
        multi_calls: list[dict] = []

        def _cap_multi(sp, **kw):
            multi_calls.append({"source_path": sp, **kw})
            return fake_multi_tunnel

        with patch.object(thumbnail, "start_oneshot_photo_tunnel_sync", side_effect=_cap_multi):
            step2_multi = await plan_thumbnail(
                source_path=str(cover_src),
                title_lines=["성수동 파스타 맛집", "주말 런치 팁"],
                topic="맛집",
                style_ids=["dyn_split2_contrast", "dyn_polaroid_tape", "ref_31"],
                extra_source_paths=step1["split_source_paths"],
                reference_image_path=str(ref_sample),
                user_confirmed=True,
            )
        compose_multi_blocked = False
        try:
            await plan_thumbnail(
                source_path=str(cover_src),
                title_lines=["테스트"],
                style_ids=["dyn_split2_contrast", "ref_31"],
                extra_source_paths=step1["split_source_paths"],
                compose_split=True,
                user_confirmed=True,
            )
        except ValueError:
            compose_multi_blocked = True
        check(
            "2단계 복수 스타일(3개)·개별 에셋(upload_assets)·레퍼런스 터널 미포함·compose_split 복수 차단",
            len(step2_multi["canva_briefs"]) == 3
            and len(step2_multi["tunnel"]["upload_assets"]) == 3
            and step2_multi["reference_image_path"] == str(ref_sample.resolve())
            and "ref_sample.jpg" in step2_multi["canva_briefs"][0]["canva_prompt"]
            and all(str(ref_sample.resolve()) not in str(p) for p in (multi_calls[0].get("extra_paths") or []))
            and multi_calls[0].get("upload_individual") is True
            and compose_multi_blocked,
            f"briefs={len(step2_multi['canva_briefs'])}, compose_blocked={compose_multi_blocked}",
        )

        # 3. cloudflared 미설치 시 graceful manual_drag 폴백
        with patch.object(thumbnail, "find_cloudflared", return_value=None):
            step2_fb = await plan_thumbnail(
                source_path=str(cover_src),
                title_lines=["성수동 파스타"],
                topic="맛집",
                style_id="ref_31",
                user_confirmed=True,
            )
        check(
            "cloudflared 미설치 시 에러 없이 manual_drag 폴백 및 brew 설치 안내",
            step2_fb["status"] == "ready_for_canva"
            and step2_fb["tunnel"]["tunnel_mode"] == "manual_drag"
            and step2_fb["tunnel"]["upload_url"] is None
            and "brew install cloudflared" in step2_fb["tunnel"]["note"],
        )

        # 4. OneShotImageServer 실제 HTTP 동작
        jpg_bytes = thumbnail.prepare_tunnel_jpeg_bytes(cover_src)
        exhausted = threading.Event()
        srv = thumbnail.OneShotImageServer(jpg_bytes, max_gets=2, on_exhausted=exhausted.set)
        try:
            got_404 = False
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{srv.port}/wrong.jpg", timeout=5)
            except urllib.error.HTTPError as e:
                got_404 = e.code == 404

            head_req = urllib.request.Request(srv.local_url, method="HEAD")
            with urllib.request.urlopen(head_req, timeout=5) as hresp:
                head_ok = hresp.status == 200 and hresp.headers.get("Content-Type") == "image/jpeg"
            after_head_count = srv.get_count

            with urllib.request.urlopen(srv.local_url, timeout=5) as r1:
                g1 = r1.read()
            with urllib.request.urlopen(srv.local_url, timeout=5) as r2:
                g2 = r2.read()

            got_410 = False
            try:
                urllib.request.urlopen(srv.local_url, timeout=5)
            except urllib.error.HTTPError as e:
                got_410 = e.code == 410

            check(
                "OneShotImageServer: 오경로 404 · HEAD 쿼터 비소모 · GET 2회 200 · 3회 410 차단",
                got_404 and head_ok and after_head_count == 0 and g1 == jpg_bytes and g2 == jpg_bytes and got_410,
                f"404={got_404}, head={head_ok}, head_cnt={after_head_count}, 410={got_410}",
            )
        finally:
            srv.close()

        # 4-0. OneShotImageServer 다중 경로(개별 3장): 각 192비트 난수 경로·경로별 독립 쿼터(1번 소진해도 2·3번 200)
        b1 = thumbnail.prepare_single_jpeg_bytes(cover_src)
        b2 = thumbnail.prepare_single_jpeg_bytes(photo_2)
        b3 = thumbnail.prepare_single_jpeg_bytes(photo_3)
        msrv = thumbnail.OneShotImageServer(route_images=[("main", b1), ("extra_1", b2), ("extra_2", b3)], max_gets=2)
        try:
            lurls = msrv.local_urls()
            paths_only = [urllib.parse.urlparse(u["url"]).path for u in lurls]
            unique_tokens = len(set(paths_only)) == 3 and all(len(p) >= 34 for p in paths_only)
            # 경로 1을 2회 GET해 소진
            got_1a = urllib.request.urlopen(lurls[0]["url"], timeout=5).read()
            got_1b = urllib.request.urlopen(lurls[0]["url"], timeout=5).read()
            p1_410 = False
            try:
                urllib.request.urlopen(lurls[0]["url"], timeout=5)
            except urllib.error.HTTPError as e:
                p1_410 = e.code == 410
            # 경로 2·3은 여전히 200 정상 서빙
            got_2 = urllib.request.urlopen(lurls[1]["url"], timeout=5).read()
            got_3 = urllib.request.urlopen(lurls[2]["url"], timeout=5).read()
            check(
                "OneShotImageServer 다중 경로: 독립 192비트 난수 URL 3개·경로별 독립 쿼터(1번 410 중 2·3번 200)",
                unique_tokens and got_1a == b1 and got_1b == b1 and p1_410 and got_2 == b2 and got_3 == b3,
                f"tokens={unique_tokens}, p1_410={p1_410}",
            )
        finally:
            msrv.close()

        # 4-1. 동일 구성 재호출 시 기존 터널 재사용, 보조 사진/레이아웃이 다르면 새 터널 시작
        spawn_keys: list[str] = []

        class _FakeAliveTunnel:
            def __init__(self, image_bytes, cf_bin, ttl_sec=120, source_key="", route_images=None):
                spawn_keys.append(source_key)
                self.source_key = source_key
                self.ttl_sec = ttl_sec
                self.public_base_url = f"https://reuse-{len(spawn_keys)}.trycloudflare.com"
                self.route_images = route_images
                self.server = type(
                    "_S",
                    (),
                    {
                        "expected_path": "/tok.jpg",
                        "get_count": 2,
                        "reset_quota": lambda self: setattr(self, "get_count", 0),
                    },
                )()
                self._closed = False

            @property
            def upload_url(self) -> str:
                return f"{self.public_base_url}{self.server.expected_path}"

            def is_alive(self) -> bool:
                return not self._closed

            def refresh_ttl(self, ttl_sec: int) -> bool:
                if self._closed:
                    return False
                self.server.reset_quota()
                return True

            def close(self) -> None:
                self._closed = True

        class _FakeHead200:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        created_tunnels: list[_FakeAliveTunnel] = []

        class _TrackedFakeTunnel(_FakeAliveTunnel):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                created_tunnels.append(self)

        thumbnail.close_active_tunnel()
        with patch.object(thumbnail, "find_cloudflared", return_value="/opt/homebrew/bin/cloudflared"), \
                patch.object(thumbnail, "OneShotCloudflaredTunnel", _TrackedFakeTunnel), \
                patch.object(thumbnail.urllib.request, "urlopen", return_value=_FakeHead200()):
            t1 = thumbnail.start_oneshot_photo_tunnel_sync(cover_src, extra_paths=[photo_2, photo_3], layout_mode="split_4")
            t2 = thumbnail.start_oneshot_photo_tunnel_sync(cover_src, extra_paths=[photo_2, photo_3], layout_mode="split_4")
            t2_swap = thumbnail.start_oneshot_photo_tunnel_sync(cover_src, extra_paths=[photo_3, photo_2], layout_mode="split_4")
            t3 = thumbnail.start_oneshot_photo_tunnel_sync(cover_src, extra_paths=[photo_2, photo_4], layout_mode="split_4")
            t4 = thumbnail.start_oneshot_photo_tunnel_sync(cover_src, layout_mode="full")
        thumbnail.close_active_tunnel()
        check(
            "터널 재사용 키 격리: 동일 순서 재사용 · 순서 변경/다른 보조사진/단일모드는 새 터널 시작",
            len(spawn_keys) == 4
            and t1["upload_url"] == t2["upload_url"]
            and t2.get("reused") is True
            and t2_swap.get("reused") is not True
            and t3.get("reused") is not True
            and t4.get("reused") is not True,
            f"spawns={len(spawn_keys)}",
        )

        # 4-2. 좀비 터널(프로세스 살아 있으나 HEAD 도달 불가)은 재사용하지 않고 종료 후 새 터널 생성
        created_tunnels.clear()
        spawn_keys.clear()
        thumbnail.close_active_tunnel()
        with patch.object(thumbnail, "find_cloudflared", return_value="/opt/homebrew/bin/cloudflared"), \
                patch.object(thumbnail, "OneShotCloudflaredTunnel", _TrackedFakeTunnel):
            tz1 = thumbnail.start_oneshot_photo_tunnel_sync(cover_src, layout_mode="full")
            first_t = created_tunnels[0]
            with patch.object(
                thumbnail.urllib.request,
                "urlopen",
                side_effect=urllib.error.URLError("nodename nor servname provided"),
            ):
                tz2 = thumbnail.start_oneshot_photo_tunnel_sync(cover_src, layout_mode="full")
            first_closed_by_guard = first_t._closed
        thumbnail.close_active_tunnel()
        check(
            "좀비 터널 도달 불가 시 맹목 재사용 차단: 기존 터널 종료 후 새 터널 생성",
            tz2.get("reused") is False
            and tz2["upload_url"] != tz1["upload_url"]
            and first_closed_by_guard is True
            and len(created_tunnels) == 2,
            f"reused={tz2.get('reused')}, closed={first_closed_by_guard}, count={len(created_tunnels)}",
        )

        # 4-3. _start_cloudflared에서 HEAD 200 도달 확인이 타임아웃되면 죽은 URL 반환 금지 → manual_drag 폴백 + 프로세스 정리
        class _DeadDnsFakeProc:
            def __init__(self):
                self.stdout = io.StringIO("")
                self.stderr = io.StringIO(
                    "INF | https://dead-nxdomain.trycloudflare.com |\n"
                    "INF Registered tunnel connection connIndex=0\n"
                )
                self.terminated = False
                self._rc: int | None = None

            def poll(self):
                return self._rc

            def terminate(self):
                self.terminated = True
                self._rc = 0

            def wait(self, timeout=None):
                self._rc = 0
                return 0

            def kill(self):
                self.terminated = True
                self._rc = -9

        fake_proc = _DeadDnsFakeProc()
        orig_tunnel_cls = thumbnail.OneShotCloudflaredTunnel
        thumbnail.close_active_tunnel()
        with patch.object(thumbnail, "find_cloudflared", return_value="/opt/homebrew/bin/cloudflared"), \
                patch.object(
                    thumbnail,
                    "OneShotCloudflaredTunnel",
                    side_effect=lambda *a, **kw: orig_tunnel_cls(*a, **{**kw, "start_timeout_sec": 0.25}),
                ), \
                patch.object(thumbnail.subprocess, "Popen", return_value=fake_proc), \
                patch.object(thumbnail, "_wait_cloudflare_doh_ready", return_value=False), \
                patch.object(thumbnail, "TUNNEL_DNS_PROPAGATION_SEC", 0.0), \
                patch.object(
                    thumbnail.urllib.request,
                    "urlopen",
                    side_effect=urllib.error.URLError("nodename nor servname provided"),
                ):
            dead_res = thumbnail.start_oneshot_photo_tunnel_sync(cover_src, layout_mode="full")
            term_before_cleanup = fake_proc.terminated
        thumbnail.close_active_tunnel()
        check(
            "cloudflared HEAD 도달 실패 시 죽은 URL 반환 금지 → manual_drag 폴백 및 프로세스 정리",
            dead_res["tunnel_mode"] == "manual_drag"
            and dead_res["upload_url"] is None
            and "도달 확인 실패" in (dead_res.get("note") or "")
            and term_before_cleanup is True,
            f"mode={dead_res.get('tunnel_mode')}, url={dead_res.get('upload_url')}, term={term_before_cleanup}",
        )

        # 5. import_canva_thumbnail 통합 검증
        mock_canva = _MockCanvaServer(_make_png_with_gps())
        real_validate = thumbnail.validate_canva_export_url_sync

        def _allow_only_local_mock(url: str) -> str:
            if url.startswith(mock_canva.base_url + "/"):
                return url
            return real_validate(url)

        try:
            gref = (await get_style_guide(topic="맛집", refresh=False))["writing_ref"]

            gate_res = await import_canva_thumbnail(f"{mock_canva.base_url}/redirect-ok", guide_ref=gref)
            gate_meta = json.loads(gate_res[0])
            check(
                "import_canva_thumbnail(user_approved_final=False) 최종 검토 미승인 차단",
                len(gate_res) == 1
                and gate_meta["status"] == "needs_user_review"
                and gate_meta["action_required"] == "STOP_AND_WAIT_FOR_CANVA_REVIEW",
            )

            with patch.object(thumbnail, "validate_canva_export_url_sync", side_effect=_allow_only_local_mock):
                res_list = await import_canva_thumbnail(
                    f"{mock_canva.base_url}/redirect-ok",
                    guide_ref=gref,
                    user_approved_final=True,
                )
            meta = json.loads(res_list[0])
            thumb_path = Path(meta["thumbnail_path"])
            saved_copy = Path(meta["saved_copy_path"])
            expected_thumb_dir = (post_folder / "썸네일").resolve()
            check(
                "import_canva_thumbnail(user_approved_final=True) 자동 <글 폴더>/썸네일/ 저장·GPS 제거·guide_ref 연결",
                meta["status"] == "ok"
                and thumb_path.is_file()
                and saved_copy.is_file()
                and saved_copy.parent.resolve() == expected_thumb_dir
                and not media.has_gps(thumb_path)
                and meta["width"] == 1080
                and meta["height"] == 1080
                and len(res_list) == 2
                and len(writing_sources.collection(gref).images) == 1,
                f"path={thumb_path.name}, copy={saved_copy.parent.name}/{saved_copy.name}",
            )

            with patch.object(thumbnail, "validate_canva_export_url_sync", side_effect=_allow_only_local_mock):
                res_nested = await import_canva_thumbnail(
                    f"{mock_canva.base_url}/good.jpg",
                    save_to_folder=str(expected_thumb_dir),
                    user_approved_final=True,
                )
            nested_copy = Path(json.loads(res_nested[0])["saved_copy_path"])
            scanned_again = media.scan_folder(post_folder, recursive=True)
            scanned_names = [Path(it["path"]).name for it in scanned_again]
            check(
                "'썸네일/' 이중 중첩 방지 및 scan_folder 재귀 스캔 시 '썸네일/' 하위 폴더 제외",
                nested_copy.parent.resolve() == expected_thumb_dir
                and len(scanned_again) == 4
                and all("canva_thumbnail_" not in nm for nm in scanned_names),
                f"nested_parent={nested_copy.parent.name}, scanned={len(scanned_again)}",
            )

            attack_paths = ["/redirect-ssrf", "/redirect-evil", "/redirect-loop", "/bad-html", "/too-big"]
            attacks_blocked = True
            with patch.object(thumbnail, "validate_canva_export_url_sync", side_effect=_allow_only_local_mock):
                for ap in attack_paths:
                    try:
                        await import_canva_thumbnail(f"{mock_canva.base_url}{ap}", user_approved_final=True)
                        attacks_blocked = False
                    except ValueError:
                        pass
            check("import_canva_thumbnail: 302 SSRF·외부도메인·루프·비이미지 HTML·10MiB 초과 전면 차단", attacks_blocked)

            outside_save_blocked = False
            with patch.object(thumbnail, "validate_canva_export_url_sync", side_effect=_allow_only_local_mock):
                try:
                    await import_canva_thumbnail(
                        f"{mock_canva.base_url}/good.jpg",
                        save_to_folder=str(outside_dir),
                        user_approved_final=True,
                    )
                except media.MediaAccessError:
                    outside_save_blocked = True
            check("import_canva_thumbnail: MEDIA_ROOTS 외부 save_to_folder 차단", outside_save_blocked)
        finally:
            mock_canva.close()

        # 6. 반환된 thumbnail_path를 write_post(dry_run=True) 첫 번째 image 블록(대표사진)으로 연동
        blocks = [
            Block(type="image", path=str(thumb_path)),
            Block(type="text", text="안녕하세요 :)\n주말에 **성수 파스타** 다녀왔어요 🍝"),
            Block(type="image", path=str(photo_2)),
            Block(type="image", path=str(photo_3)),
            Block(
                type="fill",
                topic="파스타 맛",
                suggestions=[
                    "면 익힘이 딱 좋아서 부담 없었어요",
                    "크림 소스가 꾸덕해서 계속 손이 가더라고요",
                    "양도 넉넉해서 둘이 나눠 먹기 좋았어요",
                ],
            ),
            Block(type="quote", style="quotation_bubble", text="성수 주말 런치 찾으시면 참고해 보세요 🍀"),
        ]
        wp_out = await write_post(
            title="🍝 FOOD.zip | 성수동 파스타 맛집, 주말 런치 웨이팅 줄이는 팁",
            blocks=blocks,
            tags=["성수맛집", "성수파스타", "성수동맛집", "주말런치", "커플데이트", "성수데이트", "파스타맛집", "서울맛집", "데이트코스", "내돈내산"],
            main_keyword="성수동 파스타",
            hook_pattern="인사형",
            dry_run=True,
        )
        wp_meta = json.loads(wp_out[1])
        order_warns = [w for w in wp_meta.get("lint_warnings", []) if "촬영 시각 순서" in w]
        img_blocks = [b for b in wp_meta.get("blocks", []) if b.get("type") == "image"]
        check(
            "write_post(dry_run=True)에 Canva 썸네일 첫 image 블록 연동(경로 허용 · 촬영시각 경고 0건)",
            "dry_run" in wp_out[0]
            and "검증 통과" in wp_out[0]
            and not order_warns
            and len(img_blocks) == 3
            and Path(img_blocks[0]["file"]).resolve() == thumb_path.resolve(),
            f"images={len(img_blocks)}, first={Path(img_blocks[0]['file']).name if img_blocks else None}",
        )

        # 7. check_setup(check_browser=False) cloudflared 진단 항목
        with patch.object(thumbnail, "find_cloudflared", return_value="/opt/homebrew/bin/cloudflared"):
            cs_on = await check_setup(check_browser=False)
            it_on = {c["item"]: c for c in cs_on["checks"]}
        with patch.object(thumbnail, "find_cloudflared", return_value=None):
            cs_off = await check_setup(check_browser=False)
            it_off = {c["item"]: c for c in cs_off["checks"]}
        check(
            "check_setup에 Canva 썸네일 업로드(cloudflared) 선택 진단 항목 포함",
            "Canva 썸네일 업로드(cloudflared)" in it_on
            and it_on["Canva 썸네일 업로드(cloudflared)"]["ok"] is True
            and "/opt/homebrew/bin/cloudflared" in it_on["Canva 썸네일 업로드(cloudflared)"]["detail"]
            and it_off["Canva 썸네일 업로드(cloudflared)"]["ok"] is True
            and "brew install cloudflared" in it_off["Canva 썸네일 업로드(cloudflared)"]["detail"],
        )

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(run()))
