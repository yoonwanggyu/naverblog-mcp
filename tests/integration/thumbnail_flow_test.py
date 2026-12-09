"""L2 통합 테스트: Canva MCP 썸네일 2단계 확인·일회용 서버·안전 다운로드·write_post·check_setup 연동.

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
        post_folder.mkdir(parents=True)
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
        for idx, p in enumerate((cover_src, photo_2, photo_3)):
            Image.new("RGB", (600, 600), (80 + idx * 40, 120, 160)).save(p, format="JPEG")

        # 1. plan_thumbnail(user_confirmed=False): 임의 생성 금지 & 터널 미실행 확인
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
        check(
            "1단계 plan_thumbnail(user_confirmed=False): 3종 비교 시트 생성·HEADLESS 미오픈·터널 미기동",
            step1["status"] == "needs_confirmation"
            and step1["action_required"] == "STOP_AND_ASK_USER_CONFIRMATION"
            and not tunnel_called
            and step1["recommended_style"]["style_id"] == "food_label_tape"
            and len(step1["candidate_styles"]) == 3
            and bool(step1["preview_sheet_path"])
            and Path(step1["preview_sheet_path"]).is_file()
            and step1["preview_opened"] is False,
        )

        # 1-1. HEADLESS=False일 때 macOS Preview(open -a Preview) 호출 및 show_all_styles=True(7종) 확인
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
            "1단계 실사용(HEADLESS=False) macOS 미리보기(Preview) 자동 오픈 및 7종 전체 비교 시트",
            step1_all["preview_opened"] is True
            and len(step1_all["candidate_styles"]) == 7
            and len(opened_cmds) == 1
            and opened_cmds[0][:3] == ["open", "-a", "Preview"]
            and opened_cmds[0][3] == step1_all["preview_sheet_path"],
            str(opened_cmds),
        )

        # 2. plan_thumbnail(user_confirmed=True): cloudflared 모의 성공 시 브리프·로그인 안내 확인
        fake_tunnel = {
            "tunnel_mode": "cloudflared_oneshot",
            "upload_url": "https://demo-abc.trycloudflare.com/secret_token.jpg",
            "cloudflared_installed": True,
            "ttl_sec": 90,
            "max_gets": 2,
            "note": "ok",
        }
        with patch.object(thumbnail, "start_oneshot_photo_tunnel_sync", return_value=fake_tunnel):
            step2 = await plan_thumbnail(
                source_path=str(cover_src),
                title_lines=["성수동 파스타 맛집", "주말 런치 웨이팅 팁"],
                topic="맛집",
                user_confirmed=True,
            )
        steps_text = "\n".join(step2["canva_steps"])
        check(
            "2단계 plan_thumbnail(user_confirmed=True): Canva MCP 브리프·아티팩트 금지·로그인 안내 반환",
            step2["status"] == "ready_for_canva"
            and step2["tunnel"]["upload_url"] == fake_tunnel["upload_url"]
            and "upload-asset-from-url" in steps_text
            and "아티팩트 생성 금지" in steps_text
            and "커넥터(Connectors)" in steps_text
            and "import_canva_thumbnail" in steps_text,
        )

        # 3. cloudflared 미설치 시 graceful manual_drag 폴백
        with patch.object(thumbnail, "find_cloudflared", return_value=None):
            step2_fb = await plan_thumbnail(
                source_path=str(cover_src),
                title_lines=["성수동 파스타"],
                topic="맛집",
                user_confirmed=True,
            )
        check(
            "cloudflared 미설치 시 에러 없이 manual_drag 폴백 및 brew 설치 안내",
            step2_fb["status"] == "ready_for_canva"
            and step2_fb["tunnel"]["tunnel_mode"] == "manual_drag"
            and step2_fb["tunnel"]["upload_url"] is None
            and "brew install cloudflared" in step2_fb["tunnel"]["note"],
        )

        # 4. OneShotImageServer 실제 HTTP 동작: 잘못된 토큰 404, HEAD 쿼터 비소모, GET 2회 200, 3회 410
        jpg_bytes = thumbnail.prepare_tunnel_jpeg_bytes(cover_src)
        exhausted = threading.Event()
        srv = thumbnail.OneShotImageServer(jpg_bytes, max_gets=2, on_exhausted=exhausted.set)
        try:
            # 잘못된 경로 -> 404
            got_404 = False
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{srv.port}/wrong.jpg", timeout=5)
            except urllib.error.HTTPError as e:
                got_404 = e.code == 404

            # HEAD -> 200 (get_count 증가 안 함)
            head_req = urllib.request.Request(srv.local_url, method="HEAD")
            with urllib.request.urlopen(head_req, timeout=5) as hresp:
                head_ok = hresp.status == 200 and hresp.headers.get("Content-Type") == "image/jpeg"
            after_head_count = srv.get_count

            # GET 1회, 2회 -> 200 동일 바이트
            with urllib.request.urlopen(srv.local_url, timeout=5) as r1:
                g1 = r1.read()
            with urllib.request.urlopen(srv.local_url, timeout=5) as r2:
                g2 = r2.read()

            # GET 3회 -> 410 Gone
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

        # 4-1. 동일 사진 재호출 시 기존 활성 터널 재사용 (Cloudflare 429 속도 제한 원천 차단)
        spawn_count = []

        class _FakeAliveTunnel:
            def __init__(self, image_bytes, cf_bin, ttl_sec=120, source_key=""):
                spawn_count.append(source_key)
                self.source_key = source_key
                self.ttl_sec = ttl_sec
                self.public_base_url = "https://reuse-demo.trycloudflare.com"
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
                self._refreshed = 0

            @property
            def upload_url(self) -> str:
                return f"{self.public_base_url}{self.server.expected_path}"

            def is_alive(self) -> bool:
                return not self._closed

            def refresh_ttl(self, ttl_sec: int) -> bool:
                if self._closed:
                    return False
                self._refreshed += 1
                self.server.reset_quota()
                return True

            def close(self) -> None:
                self._closed = True

        thumbnail.close_active_tunnel()
        with patch.object(thumbnail, "find_cloudflared", return_value="/opt/homebrew/bin/cloudflared"), \
                patch.object(thumbnail, "OneShotCloudflaredTunnel", _FakeAliveTunnel):
            t1 = thumbnail.start_oneshot_photo_tunnel_sync(cover_src)
            t2 = thumbnail.start_oneshot_photo_tunnel_sync(cover_src)
            t3 = thumbnail.start_oneshot_photo_tunnel_sync(photo_2)
        thumbnail.close_active_tunnel()
        check(
            "동일 사진 재호출 시 기존 cloudflared 터널 재사용(429 방지)·다른 사진은 새 터널 시작",
            len(spawn_count) == 2
            and t1["upload_url"] == t2["upload_url"]
            and t2.get("reused") is True
            and t3.get("reused") is not True,
            f"spawns={len(spawn_count)}, t2_reused={t2.get('reused')}",
        )

        # 5. import_canva_thumbnail 통합 검증 (로컬 Mock Canva 서버 + 실제 SSRF/화이트리스트 유지)
        mock_canva = _MockCanvaServer(_make_png_with_gps())
        real_validate = thumbnail.validate_canva_export_url_sync

        def _allow_only_local_mock(url: str) -> str:
            if url.startswith(mock_canva.base_url + "/"):
                return url
            return real_validate(url)

        try:
            gref = (await get_style_guide(topic="맛집", refresh=False))["writing_ref"]

            # 5-0. user_approved_final=False(기본) 호출 시 다운로드 없이 최종 검토 게이트 차단
            gate_res = await import_canva_thumbnail(f"{mock_canva.base_url}/redirect-ok", guide_ref=gref)
            gate_meta = json.loads(gate_res[0])
            check(
                "import_canva_thumbnail(user_approved_final=False) 최종 검토 미승인 차단(STOP_AND_WAIT_FOR_CANVA_REVIEW)",
                len(gate_res) == 1
                and gate_meta["status"] == "needs_user_review"
                and gate_meta["action_required"] == "STOP_AND_WAIT_FOR_CANVA_REVIEW",
            )

            # 5-1. user_approved_final=True + save_to_folder 미지정 → last_plan.json 기반 <글 폴더>/썸네일/ 자동 저장 통일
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

            # 5-2. '썸네일/' 폴더를 직접 넘겨도 썸네일/썸네일 이중 중첩 방지 + scan_folder 재귀 스캔 제외 확인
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
                and len(scanned_again) == 3
                and all("canva_thumbnail_" not in nm for nm in scanned_names),
                f"nested_parent={nested_copy.parent.name}, scanned={scanned_names}",
            )

            # 302 -> SSRF 메타데이터 IP, 302 -> 외부 도메인, 리다이렉트 루프, HTML 응답, 크기 초과 차단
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

            # save_to_folder 외부 경로 차단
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
            f"images={len(img_blocks)}, first={Path(img_blocks[0]['file']).name if img_blocks else None}, order_warns={order_warns}",
        )

        # 7. check_setup(check_browser=False) cloudflared 진단 항목(설치/미설치 모두 ok=True)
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
