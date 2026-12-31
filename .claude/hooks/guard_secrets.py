"""PreToolUse hook: `.env`와 네이버 로그인 프로필 접근을 도구 실행 전에 막는다.

exit 2 = 차단(stderr가 Claude에게 이유로 전달됨), exit 0 = 이의 없음.
명령 문자열을 정규식으로 보는 실수 방지 장치다. 변수로 경로를 조합하거나
파일을 여는 별도 스크립트를 실행하는 우회까지는 막지 못한다.
"""

from __future__ import annotations

import json
import re
import sys

# .env, .env.local, .env* 는 막고 .env.example, .envrc, \.env(검색용 정규식) 은 통과시킨다.
_EDGE = r"""\s'"`=<>()/:,;|&"""
SECRET = re.compile(
    rf"(?:^|[{_EDGE}])\.env(?!\.example)(?:[.*?][\w.*?-]*)?(?=$|[{_EDGE}])"
    r"|\.naver-blog-writer/browser-profile"
)
CHECKED_FIELDS = ("command", "file_path", "notebook_path", "path", "glob")


def main() -> int:
    try:
        tool_input = json.load(sys.stdin).get("tool_input") or {}
    except (ValueError, AttributeError):
        return 0
    if not any(SECRET.search(str(tool_input.get(field) or "")) for field in CHECKED_FIELDS):
        return 0
    sys.stderr.write(
        "차단: .env와 네이버 로그인 프로필(browser-profile)은 읽거나 고치지 않습니다(CLAUDE.md 5절). "
        "다른 방법으로 우회하지 말고, 값이 필요하면 사용자에게 직접 확인하거나 수정해 달라고 요청하세요. "
        "설정 이름과 기본값은 src/naver_blog_writer/config.py에서 볼 수 있습니다.\n"
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
