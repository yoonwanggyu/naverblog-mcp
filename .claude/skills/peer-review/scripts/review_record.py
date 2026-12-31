"""리뷰 요청과 결과를 .git 안에 저장하고, 리뷰받은 파일의 지문(sha256)을 지금 변경과 비교합니다.

peer_review.py prepare가 요청을 만들고, .claude/hooks/review_agent.py가 답변을 검사해 기록하고,
.claude/hooks/check_review.py가 커밋 전에 읽습니다. hook은 시스템 python3로 실행되므로 표준 라이브러리만 쓰고 Python 3.9 문법을 지킵니다.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import time
import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

RECORD_NAME = "peer_review_record.json"
REQUEST_DIR = "peer_review"
REQUEST_ID = re.compile(r"\brq-[0-9a-f]{12}\b")
CATEGORIES = ("bug", "scope", "redundant", "rule_violation")
KST = timezone(timedelta(hours=9))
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
    _write(_record_path(repo), json.dumps({"files": merged}, ensure_ascii=False, indent=2))


def check(repo: Path) -> tuple[list[str], bool]:
    """(리뷰받지 않은 파일 목록, 수정 요구로 끝난 파일이 있는지). 리뷰 대상 변경이 없으면 ([], False)."""
    now = changed_files(repo)
    reviewed = _load(repo)
    unreviewed = [name for name, digest in now.items() if reviewed.get(name, [""])[0] != digest]
    return unreviewed, any(reviewed[name][1] != "APPROVE" for name in now if name not in unreviewed)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _request_path(repo: Path, request_id: str, suffix: str) -> Path:
    return repo / _git(repo, "rev-parse", "--git-path", REQUEST_DIR).strip() / f"{request_id}{suffix}"


def create_request(repo: Path, body: str, **info: Any) -> dict[str, Any]:
    """리뷰어가 읽을 요청 파일(.md)과 hook이 확인할 정보(.json)를 만든다."""
    request_id = f"rq-{uuid.uuid4().hex[:12]}"
    doc = _request_path(repo, request_id, ".md").resolve()
    request = {"id": request_id, "prompt": f"{doc} 를 읽고 리뷰하세요.", "review": None, **info}
    _write(doc, f"# 리뷰 요청 {request_id}\n\n{body}\n")
    save_request(repo, request)
    return request


def save_request(repo: Path, request: dict[str, Any]) -> None:
    _write(_request_path(repo, request["id"], ".json"), json.dumps(request, ensure_ascii=False, indent=2))


def find_request(repo: Path, text: str) -> dict[str, Any] | None:
    """글 안에 적힌 요청 번호로 저장된 요청을 찾는다."""
    found = REQUEST_ID.search(text)
    try:
        return json.loads(_request_path(repo, found.group(), ".json").read_text(encoding="utf-8")) if found else None
    except (OSError, ValueError):
        return None


def add_reviewer(repo: Path, agent_id: str) -> None:
    path = _request_path(repo, "reviewers", ".txt")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(f"{agent_id}\n")


def is_reviewer(repo: Path, to: str) -> bool:
    """메시지를 받을 사람(`번호` 또는 `번호 [ref]`)이 실행한 적 있는 reviewer인지."""
    try:
        return to.split(" ")[0] in _request_path(repo, "reviewers", ".txt").read_text(encoding="utf-8").split()
    except OSError:
        return False


def parse_review(text: str, *, need_checked: bool = False) -> dict[str, Any]:
    """리뷰 답변에서 JSON 객체 하나를 꺼내 형식을 확인한다. blocking이 있으면 판정은 REVISE로 맞춘다."""
    start = text.find("{")
    try:
        data, end = json.JSONDecoder().raw_decode(text, max(start, 0))
    except ValueError:
        raise ValueError("답변에 올바른 JSON 객체가 없습니다.") from None
    if not isinstance(data, dict) or "{" in text[end:]:
        raise ValueError("JSON 객체는 하나만 있어야 합니다.")
    if data.get("verdict") not in ("APPROVE", "REVISE") or not str(data.get("summary") or "").strip():
        raise ValueError("verdict(APPROVE 또는 REVISE)와 summary가 필요합니다.")
    blocking = data.setdefault("blocking", [])
    if not isinstance(blocking, list) or not all(
        isinstance(b, dict) and b.get("category") in CATEGORIES and all(str(b.get(k) or "").strip() for k in ("file", "issue", "suggestion"))
        for b in blocking
    ):
        raise ValueError(f"blocking 항목에는 file, issue, suggestion과 category({'|'.join(CATEGORIES)})가 필요합니다.")
    for key in ("checked", "simplifications", "nits"):
        if not isinstance(data.setdefault(key, []), list):
            raise ValueError(f"{key}는 배열이어야 합니다.")
    if need_checked and not data["checked"]:
        raise ValueError("checked에 직접 열어 확인한 파일과 내용을 적어야 합니다.")
    if data["verdict"] == "REVISE" and not blocking:
        raise ValueError("REVISE면 blocking이 1건 이상 있어야 합니다.")
    if blocking:
        data["verdict"] = "REVISE"
    return data


def append_ledger(name: str, model: str, usage: dict[str, int], *, exact: bool, status: str, req_chars: int = 0, resp_chars: int = 0) -> None:
    """리뷰 사용량을 토큰 원장(common/telemetry.py와 같은 형식)에 남긴다. 실패해도 리뷰는 계속한다."""
    home = Path(os.environ.get("NBW_HOME") or Path.home() / ".naver-blog-writer").expanduser()
    now = time.time()
    entry = {
        "ts": round(now, 3),
        "iso": datetime.fromtimestamp(now, tz=KST).isoformat(timespec="seconds"),
        "category": "peer_review",
        "session_id": name,
        "name": f"peer_review.{name}",
        "model": model,
        "req_chars": req_chars,
        "resp_chars": resp_chars,
        "image_count": 0,
        "image_est_tokens": 0,
        **{k: int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens", "cache_read_tokens", "cache_creation_tokens")},
        "cost_usd": 0.0,
        "tokens_exact": exact,
        "elapsed_ms": 0,
        "meta": {"status": status},
    }
    try:
        target = home / "telemetry" / "token_ledger.jsonl"
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass
