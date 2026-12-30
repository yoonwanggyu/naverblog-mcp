"""PostToolUse hook: 방금 고친 파이썬 파일 1개를 ruff와 print() 금지 규칙으로 검사한다.

exit 2면 stderr가 Claude에게 전달된다. 이미 끝난 수정을 되돌리지는 않는다.
셸 명령으로 바꾼 파일은 보지 못하므로 최종 관문은 tests/run_integrity.py다.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

HOOK_REPO = Path(__file__).resolve().parents[2]


def find_print_calls(path: Path) -> list[int]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return []  # 문법 오류는 ruff가 알려 준다.
    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print"
    ]


def run_ruff(path: Path, root: Path) -> str:
    sys.path.insert(0, str(HOOK_REPO / "tests"))
    try:
        from run_integrity import _find_ruff

        ruff = _find_ruff()
        if not ruff:
            return ""
        done = subprocess.run(
            [*ruff, "check", "--output-format", "concise", str(path)],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=20,
        )
    except (ImportError, OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip()[:2000] if done.returncode == 1 else ""


def main() -> int:
    try:
        file_path = (json.load(sys.stdin).get("tool_input") or {}).get("file_path") or ""
    except (ValueError, AttributeError):
        return 0
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or HOOK_REPO).resolve()
    path = Path(file_path).resolve()
    if path.suffix != ".py" or not path.is_file() or not path.is_relative_to(root):
        return 0
    rel = path.relative_to(root)
    if rel.parts[0] not in ("src", "tests", ".claude"):
        return 0

    problems: list[str] = []
    if rel.parts[0] == "src" and path.name != "login_cli.py":
        problems += [f"{rel}:{line} print() 금지 — stdio MCP 통신이 깨집니다. logging을 쓰세요." for line in find_print_calls(path)]
    if ruff_output := run_ruff(path, root):
        problems.append(ruff_output)
    if not problems:
        return 0
    sys.stderr.write("수정 직후 검사에서 문제가 나왔습니다. 이어질 수정으로 해결될 항목이 아니면 지금 고치세요.\n" + "\n".join(problems) + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
