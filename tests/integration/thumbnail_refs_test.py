"""L2 통합 테스트: discover_thumbnail_refs 외부 썸네일 레퍼런스 10개 수집 · 5×2 시트 · NFD '썸네일 예시' 저장 · 보안 가드.

로컬 Mock HTTP 서버와 격리된 Chrome 프로필을 사용해 외부 인터넷 접속 없이 다음을 검증합니다:
1) 네이버 SERP 10개 고품질 썸네일 수집(300px 미만 아이콘·중복 필터) + 5×2 비교 시트 생성 + 24h 세션 캐시
2) select_index 선택 시 macOS NFD '썸네일 예시' 폴더 자동 탐색 → 기존 54번 다음 55번 순번 원자 저장(GPS 제거) + 512px MCPImage 반환
3) READ_OTHER_BLOGS=false 생략, CAPTCHA 감지 즉시 중단, 302 메타데이터 IP SSRF 차단, MEDIA_ROOTS 외부 THUMBNAIL_REF_DIR 차단

    BROWSER_CHANNEL=chrome uv run python tests/integration/thumbnail_refs_test.py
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
import unicodedata
from pathlib import Path
from unittest.mock import patch

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))


def _make_jpeg_bytes(w: int, h: int, color: tuple[int, int, int], *, with_gps: bool = False) -> bytes:
    im = Image.new("RGB", (w, h), color)
    buf = io.BytesIO()
    if with_gps:
        exif = Image.Exif()
        exif[34853] = {1: "N", 2: (37.0, 30.0, 0.0), 3: "E", 4: (127.0, 0.0, 0.0)}
        im.save(buf, format="JPEG", quality=90, exif=exif)
    else:
        im.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


class _MockNaverRefsServer:
    def __init__(self) -> None:
        self.images: dict[str, bytes] = {}
        for i in range(1, 12):
            self.images[f"/img_{i:02d}.jpg"] = _make_jpeg_bytes(420, 420, (40 + i * 18, 90 + i * 10, 170), with_gps=(i == 3))
        self.images["/tiny_icon.jpg"] = _make_jpeg_bytes(80, 80, (255, 0, 0))
        self.images["/dup.jpg"] = self.images["/img_01.jpg"]

        outer = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                return

            def do_GET(self):
                if self.path.startswith("/serp-ok"):
                    base = f"http://127.0.0.1:{outer.port}"
                    imgs = "".join(
                        f'<li><img src="{base}/img_{i:02d}.jpg" alt="맛집 썸네일 {i}" width="320" height="320"></li>'
                        for i in range(1, 11)
                    )
                    extra = (
                        f'<li><img src="{base}/tiny_icon.jpg" alt="작은 아이콘" width="80" height="80"></li>'
                        f'<li><img src="{base}/dup.jpg" alt="중복" width="320" height="320"></li>'
                        f'<li><img src="{base}/redir-ssrf" alt="SSRF" width="320" height="320"></li>'
                    )
                    html = f"<html><head><title>네이버 이미지 검색</title></head><body><ul>{imgs}{extra}</ul></body></html>"
                    body = html.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

                if self.path.startswith("/serp-captcha"):
                    html = "<html><head><title>자동입력 방지</title></head><body>보안문자를 입력해 주세요</body></html>"
                    body = html.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(body)
                    return

                if self.path == "/redir-ssrf":
                    self.send_response(302)
                    self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
                    self.end_headers()
                    return

                data = outer.images.get(self.path)
                if data is not None:
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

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


async def main() -> int:
    with tempfile.TemporaryDirectory(prefix="nbw_trefs_") as td:
        root = Path(td)
        home = root / "home"
        media_dir = root / "media"
        outside_dir = root / "outside"
        # macOS Google Drive NFD 폴더명 실환경 재현: '썸네일 예시'
        ref_dir_nfd = media_dir / unicodedata.normalize("NFD", "썸네일 예시")
        ref_dir_nfd.mkdir(parents=True)
        outside_dir.mkdir(parents=True)
        (ref_dir_nfd / unicodedata.normalize("NFD", "54_기존예시.jpg")).write_bytes(_make_jpeg_bytes(400, 400, (100, 100, 100)))

        os.environ["NBW_NO_DOTENV"] = "1"
        os.environ["NBW_HOME"] = str(home)
        os.environ["MEDIA_ROOTS"] = str(media_dir)
        os.environ["HEADLESS"] = "true"

        from naver_blog_writer import config
        from naver_blog_writer.common import media
        from naver_blog_writer.core.analysis import thumbnail_refs as tref
        from naver_blog_writer.tools.blog.discover_thumbnail_refs import discover_thumbnail_refs

        config.HOME = home
        config.CACHE_DIR = home / "cache"
        config.PROFILE_DIR = home / "browser-profile"
        config.MEDIA_ROOTS = [media_dir.resolve()]
        config.THUMBNAIL_REF_DIR = None
        config.HEADLESS = True
        config.READ_OTHER_BLOGS = True
        config.ensure_dirs()

        srv = _MockNaverRefsServer()
        orig_forbidden = tref._is_forbidden_ip

        def _allow_only_loopback(ip_str: str) -> bool:
            if ip_str == "127.0.0.1":
                return False
            return orig_forbidden(ip_str)

        try:
            # 1. READ_OTHER_BLOGS=false -> 외부 검색 생략 + reroll 안내
            with patch.object(config, "READ_OTHER_BLOGS", False):
                res_off = await discover_thumbnail_refs(topic="맛집")
            check(
                "READ_OTHER_BLOGS=false 시 외부 썸네일 검색 생략 및 reroll 폴백 안내",
                isinstance(res_off, dict) and res_off.get("status") == "disabled" and "reroll=True" in res_off.get("message", ""),
                str(res_off),
            )

            # 2. 네이버 SERP 10개 수집(소형 아이콘·중복·SSRF 리다이렉트 제외) + 5×2 시트 생성
            with patch.object(tref, "NAVER_IMAGE_SEARCH_URL", f"{srv.base_url}/serp-ok?q={{query}}"), \
                    patch.object(tref, "NAVER_BLOG_SEARCH_URL", f"{srv.base_url}/serp-ok?q={{query}}"), \
                    patch.object(tref, "_is_forbidden_ip", side_effect=_allow_only_loopback):
                res_ok = await discover_thumbnail_refs(topic="맛집/카페..테스트")
            sheet_ok = bool(res_ok.get("preview_sheet_path")) and Path(res_ok["preview_sheet_path"]).is_file()
            check(
                "네이버 SERP 썸네일 10개 수집(아이콘·중복·302 SSRF 제외) + 5×2 비교 시트 생성",
                isinstance(res_ok, dict)
                and res_ok.get("status") == "ok"
                and res_ok.get("count") == 10
                and sheet_ok,
                f"status={res_ok.get('status')}, count={res_ok.get('count')}",
            )

            # 3. select_index=3 선택 -> NFD '썸네일 예시' 폴더 자동 탐색 → 55번 순번 저장(GPS 제거·경로문자 정제) + 512px MCPImage 반환
            sel_res = await discover_thumbnail_refs(search_id=res_ok["search_id"], select_index=3)
            sel_meta = json.loads(sel_res[0])
            saved_p = Path(sel_meta["saved_reference_path"])
            check(
                "선택 3번: NFD '썸네일 예시' 자동 탐색 → 55번 순번 원자 저장(GPS 제거·경로문자 정제) + 512px 이미지 반환",
                sel_meta["status"] == "saved_reference"
                and sel_meta["ref_number"] == 55
                and saved_p.is_file()
                and saved_p.parent.resolve() == ref_dir_nfd.resolve()
                and unicodedata.normalize("NFC", saved_p.name).startswith("55_맛집카페테스트_")
                and not media.has_gps(saved_p)
                and len(sel_res) == 2
                and len(sel_res[1].data) > 500,
                f"saved={saved_p.name}, ref_no={sel_meta.get('ref_number')}",
            )

            # 4. CAPTCHA 감지 시 우회 없이 즉시 중단
            with patch.object(tref, "NAVER_IMAGE_SEARCH_URL", f"{srv.base_url}/serp-captcha?q={{query}}"), \
                    patch.object(tref, "NAVER_BLOG_SEARCH_URL", f"{srv.base_url}/serp-captcha?q={{query}}"):
                res_cap = await discover_thumbnail_refs(topic="맛집")
            check(
                "CAPTCHA 감지 시 우회 없이 즉시 status='blocked' 중단",
                isinstance(res_cap, dict) and res_cap.get("status") == "blocked",
                str(res_cap),
            )

            # 5. MEDIA_ROOTS 외부 THUMBNAIL_REF_DIR 차단 + 잘못된 search_id 경로 탈출 차단
            outside_blocked = False
            with patch.object(config, "THUMBNAIL_REF_DIR", outside_dir.resolve()):
                try:
                    tref.resolve_thumbnail_ref_dir_sync()
                except Exception:
                    outside_blocked = True
            bad_sid_blocked = False
            try:
                tref.save_reference_to_gdrive_sync("../etc", 1)
            except ValueError:
                bad_sid_blocked = True
            check(
                "MEDIA_ROOTS 외부 THUMBNAIL_REF_DIR 차단 및 search_id 경로 탈출 차단",
                outside_blocked and bad_sid_blocked,
                f"outside={outside_blocked}, bad_sid={bad_sid_blocked}",
            )

            # 6. _collect_clean_images_sync: 느린 호스트 타임아웃 시 예외 전파 없이 확보분 반환 + target_count 달성 시 즉시 취소 종료
            import time as _t

            def _mixed_dl(item, deadline, stop_ev=None):
                u = item["url"]
                if "slow" in u:
                    _t.sleep(4.0)
                    return None
                return {"jpeg_bytes": b"x" + u.encode(), "sha256": u, "width": 400, "height": 400, "title": u}

            cands_mix = [{"url": f"https://ok/{i}.jpg"} for i in range(4)] + [{"url": f"https://slow/{i}.jpg"} for i in range(4)]
            t0 = _t.monotonic()
            with patch.object(tref, "_download_and_clean_one_sync", side_effect=_mixed_dl):
                partial = tref._collect_clean_images_sync(cands_mix, target_count=4, budget_sec=0.5)
            elapsed = _t.monotonic() - t0
            check(
                "_collect_clean_images_sync 조기 종료·잔여 작업 즉시 취소 및 TimeoutError 안전 회수",
                len(partial) == 4 and elapsed < 2.0,
                f"picked={len(partial)}, elapsed={elapsed:.2f}s",
            )
        finally:
            srv.close()

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
