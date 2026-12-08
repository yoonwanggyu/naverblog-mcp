"""L3 시스템 실환경 스모크 테스트 (읽기 전용 · --live 명시 실행 전용).

실제 사용자 계정에 글을 쓰거나 발행하지 않고,
1) 격리된 임시 Chrome 프로필로 주요 체험단 6개 사이트 로그인 페이지 도달성과 발행 차단 셀렉터 오탐(0건),
2) 설치된 cloudflared로 실제 일회용 HTTPS 터널(trycloudflare.com)을 열어 합성 JPEG 수신·오경로 404·종료 정리
를 확인합니다.

    BROWSER_CHANNEL=chrome uv run python tests/system/live_readonly_smoke.py --live
"""

from __future__ import annotations

import asyncio
import io
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request

from PIL import Image

os.environ["NBW_NO_DOTENV"] = "1"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))


async def main() -> int:
    if "--live" not in sys.argv:
        print("SKIP  --live 인자가 없어 실환경 읽기 전용 스모크를 건너뜁니다.")
        return 0

    from playwright.async_api import async_playwright

    from naver_blog_writer.core.analysis import sponsor_banner as sb
    from naver_blog_writer.core.analysis.sponsor_banner import SPONSOR_SITE_LOGIN_URLS
    from naver_blog_writer.core.editor import browser as browser_mod
    from naver_blog_writer.core.editor import selectors as S
    from naver_blog_writer.core.writing import thumbnail

    block_sel = ", ".join(S.PUBLISH_BLOCKLIST)
    with tempfile.TemporaryDirectory(prefix="nbw_live_smoke_") as tmp:
        async with async_playwright() as pw:
            ctx = await pw.chromium.launch_persistent_context(
                user_data_dir=tmp,
                channel=os.environ.get("BROWSER_CHANNEL", "chrome"),
                headless=False,
                locale="ko-KR",
                timezone_id="Asia/Seoul",
                viewport={"width": 1200, "height": 800},
                args=["--disable-blink-features=AutomationControlled"],
            )
            await ctx.add_init_script(browser_mod.publish_guard_js())
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            for name, url in SPONSOR_SITE_LOGIN_URLS:
                try:
                    resp = await page.goto(url, wait_until="domcontentloaded", timeout=20000)
                    await page.wait_for_timeout(800)
                    hits = await page.evaluate("(sel) => document.querySelectorAll(sel).length", block_sel)
                    status = resp.status if resp else 0
                    check(
                        f"실환경 스모크 [{name}]: 로그인 페이지 도달(HTTP 200) 및 발행가드 오탐 0건",
                        200 <= status < 400 and hits == 0,
                        f"HTTP {status}, guard_hits={hits}",
                    )
                except Exception as e:
                    check(f"실환경 스모크 [{name}]", False, str(e)[:120])
            # 실제 디너의여왕 공개 캠페인 페이지에 fetch_campaign_banner를 돌려 SSRF route 경합 크래시 0건 확인
            try:
                dq_live = await sb.fetch_campaign_banner(ctx, page, "https://dinnerqueen.net/taste/1648730")
                check(
                    "실환경 스모크 [디너의여왕 캠페인 SSRF route 무크래시]: Route/TargetClosed 예외 없이 정상 응답",
                    isinstance(dq_live, dict) and dq_live.get("status") in ("ok", "banner_not_found", "banner_not_found_maybe_login", "needs_login"),
                    f"status={dq_live.get('status')}, guidelines_len={len(dq_live.get('guidelines_summary') or '')}",
                )
            except Exception as e:
                check("실환경 스모크 [디너의여왕 캠페인 SSRF route 무크래시]", False, str(e)[:140])
            await ctx.close()

    # 실환경 cloudflared 일회용 HTTPS 터널 스모크 (합성 64x64 JPEG, 개인 사진 미사용)
    cf_bin = thumbnail.find_cloudflared()
    if not cf_bin:
        check("실환경 스모크 [cloudflared 터널]", False, "cloudflared 미설치 (brew install cloudflared)")
    else:
        buf = io.BytesIO()
        Image.new("RGB", (64, 64), (20, 140, 160)).save(buf, format="JPEG", quality=85)
        sample_jpg = buf.getvalue()
        tunnel = None
        try:
            tunnel = thumbnail.OneShotCloudflaredTunnel(sample_jpg, cf_bin, ttl_sec=30, max_gets=2)
            # trycloudflare.com 신규 서브도메인 DNS 전파에 수 초 걸릴 수 있어 짧게 재시도
            fetched = b""
            last_err = ""
            for _ in range(10):
                try:
                    req = urllib.request.Request(tunnel.upload_url, headers={"User-Agent": "naver-blog-writer-smoke/1.0"})
                    with urllib.request.urlopen(req, timeout=10) as r:
                        if r.status == 200:
                            fetched = r.read()
                            break
                except Exception as e:
                    last_err = str(e)
                    time.sleep(1.5)
            valid_img = False
            if fetched:
                with Image.open(io.BytesIO(fetched)) as im:
                    valid_img = im.size == (64, 64)
            wrong_404 = False
            try:
                urllib.request.urlopen(f"{tunnel.public_base_url}/wrong_token.jpg", timeout=10)
            except urllib.error.HTTPError as e:
                wrong_404 = e.code == 404
            tunnel.close()
            proc_exited = tunnel._proc is None or tunnel._proc.poll() is not None
            check(
                "실환경 스모크 [cloudflared 일회용 HTTPS 터널]: 공인 HTTPS 수신·오경로 404·프로세스 정상 종료",
                valid_img and wrong_404 and proc_exited,
                f"url={tunnel.public_base_url}, img={valid_img}, 404={wrong_404}, exited={proc_exited}"
                + (f", err={last_err[:80]}" if not valid_img else ""),
            )
        except Exception as e:
            check("실환경 스모크 [cloudflared 일회용 HTTPS 터널]", False, str(e)[:140])
        finally:
            if tunnel is not None:
                tunnel.close()

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
