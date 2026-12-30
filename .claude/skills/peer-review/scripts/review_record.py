"""코드 리뷰를 받은 파일의 지문(sha256)을 기록하고, 지금 변경과 비교합니다.

peer_review.py가 diff 리뷰 뒤에 저장하고 .claude/hooks/check_review.py가 커밋 전에 읽습니다.
hook은 시스템 python3로 실행되므로 표준 라이브러리만 쓰고 Python 3.9 문법을 지킵니다.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from collections.abc import Sequence
from pathlib import Path

RECORD_NAME = "peer_review_record.json"
# 사람이 읽는 문서는 리뷰 대상이 아니다. 이력(tests/reports)은 리뷰 뒤에 쓰므로 넣으면 매번 묻게 된다.
_HUMAN_DOC_DIRS = ("docs/", "tests/reports/")


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8", timeout=15)
    return done.stdout if done.returncode == 0 else ""


def _record_path(repo: Path) -> Path:
    """.git 안에 두어 커밋되지 않게 한다."""
    return repo / _git(repo, "rev-parse", "--git-path", RECORD_NAME).strip()


def _needs_review(name: str) -> bool:
    return bool(name) and not name.startswith(_HUMAN_DOC_DIRS) and name.rsplit("/", 1)[-1] != "README.md"


def changed_files(repo: Path, paths: Sequence[str] = ()) -> dict[str, str]:
    """마지막 커밋 뒤에 바뀐 리뷰 대상 파일과 현재 내용의 지문. paths를 주면 그 아래만 본다."""
    names = _git(repo, "diff", "--name-only", "--no-renames", "-z", "HEAD", "--", *paths).split("\0")
    names += _git(repo, "ls-files", "--others", "--exclude-standard", "-z", "--", *paths).split("\0")
    files: dict[str, str] = {}
    for name in sorted(set(filter(_needs_review, names))):
        path = repo / name
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "deleted"
    return files


def partly_staged(repo: Path) -> list[str]:
    """스테이징한 뒤 작업 폴더에서 다시 바뀐 파일. 그냥 커밋하면 리뷰받은 내용과 다른 내용이 들어간다."""
    staged, unstaged = (
        set(_git(repo, "diff", *opt, "--name-only", "--no-renames", "-z").split("\0")) for opt in (("--cached",), ())
    )
    return sorted(filter(_needs_review, staged & unstaged))


def _load(repo: Path) -> dict[str, list[str]]:
    try:
        files = json.loads(_record_path(repo).read_text(encoding="utf-8"))["files"]
        return {name: entry for name, entry in files.items() if isinstance(entry, list) and len(entry) == 2}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def save(repo: Path, files: dict[str, str], verdict: str) -> None:
    """파일마다 [지문, 판정]을 남긴다. 나눠서 리뷰받아도 앞의 기록이 남도록 합치고, 이미 커밋된 파일은 뺀다."""
    now = changed_files(repo)
    merged = {name: entry for name, entry in _load(repo).items() if name in now}
    merged.update({name: [digest, verdict] for name, digest in files.items()})
    path = _record_path(repo)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps({"files": merged}, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def check(repo: Path) -> tuple[list[str], bool]:
    """(리뷰받지 않은 파일 목록, 수정 요구로 끝난 파일이 있는지). 리뷰 대상 변경이 없으면 ([], False)."""
    now = changed_files(repo)
    reviewed = _load(repo)
    unreviewed = [name for name, digest in now.items() if reviewed.get(name, [""])[0] != digest]
    return unreviewed, any(reviewed[name][1] != "APPROVE" for name in now if name not in unreviewed)
