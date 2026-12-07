"""L3 시스템 실환경 스모크 테스트 (읽기 전용 · --live 명시 실행 전용).

실제 사용자 계정에 글을 쓰거나 발행하지 않고, 격리된 임시 Chrome 프로필로
주요 체험단 6개 사이트의 로그인 페이지 도달성과 발행 차단 셀렉터 오탐(0건)만 확인합니다.

    BROWSER_CHANNEL=chrome uv run python tests/system/live_readonly_smoke.py --live
"""

from __future__ import annotations

import asyncio
import os
import sys
import tempfile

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

    from naver_blog_writer.core.analysis.sponsor_banner import SPONSOR_SITE_LOGIN_URLS
    from naver_blog_writer.core.editor import browser as browser_mod
    from naver_blog_writer.core.editor import selectors as S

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
            await ctx.close()

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
