"""인스타 폴더 찾기·사진 목록·`_insta_ready` 교체 저장·디자인 이력.

- 인스타 루트: MEDIA_ROOTS 중 이름이 INSTA_FOLDER_NAME('인스타')인 폴더, 또는 MEDIA_ROOTS 바로 아래 '인스타' 폴더.
  모든 경로는 common.media.check_allowed를 통과해야 합니다.
- 저장: 같은 글 폴더 안 임시 폴더에 전부 쓴 뒤 ① 기존 `_insta_ready_이전` 삭제 ② `_insta_ready` → `_insta_ready_이전`
  ③ 임시 → `_insta_ready` 순서로 바꿉니다(디렉터리 2단계 교체라 완전 원자적이지는 않으며, ③ 실패 시 이전본을 되돌립니다).
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import tempfile
import time
import unicodedata
from pathlib import Path
from typing import Any

from naver_blog_writer import config
from naver_blog_writer.common import media

log = logging.getLogger(__name__)

PREV_SUFFIX = "_이전"
MAX_SLIDES = 20          # 인스타 앱 캐러셀 최대 장수
HISTORY_KEEP = 200


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def insta_roots() -> list[Path]:
    name = _nfc(config.INSTA_FOLDER_NAME)
    roots: list[Path] = []
    for r in config.MEDIA_ROOTS:
        if _nfc(r.name) == name and r.is_dir():
            roots.append(r)
            continue
        try:
            for child in r.iterdir():
                if child.is_dir() and _nfc(child.name) == name:
                    roots.append(child)
        except OSError:
            continue
    return roots


def require_roots() -> list[Path]:
    roots = insta_roots()
    if not roots:
        raise ValueError(
            f"MEDIA_ROOTS 안에서 '{config.INSTA_FOLDER_NAME}' 폴더를 찾지 못했습니다. "
            "Claude Desktop 설정의 MEDIA_ROOTS에 Google Drive '인스타' 폴더(또는 그 상위 '내 드라이브')를 추가하세요."
        )
    return roots


def resolve_post_folder(path: str | Path) -> Path:
    """인스타 루트 바로 아래(또는 그 하위)의 글 폴더만 허용합니다."""
    p = media.check_allowed(path)
    if not p.is_dir():
        raise ValueError(f"폴더가 아닙니다: {p}")
    key = tuple(_nfc(x) for x in p.parts)
    for root in require_roots():
        rk = tuple(_nfc(x) for x in root.resolve().parts)
        if key[: len(rk)] == rk and len(key) > len(rk):
            if any(part.startswith("_") for part in key[len(rk):]):
                raise ValueError("'_'로 시작하는 결과 폴더가 아니라 사진이 든 글 폴더를 지정하세요.")
            return p
    raise ValueError(f"인스타 폴더('{config.INSTA_FOLDER_NAME}/<장소>') 안의 글 폴더가 아닙니다: {p}")


def list_photos(folder: Path) -> list[dict[str, Any]]:
    """글 폴더 바로 아래 사진만 촬영 시각순으로 돌려줍니다(하위 결과 폴더·영상 제외)."""
    items = media.scan_folder(folder, recursive=False)
    return [
        {"order": i, "path": it["path"], "name": Path(it["path"]).name, "taken_at": it.get("taken_at")}
        for i, it in enumerate((x for x in items if x["kind"] == "image"), 1)
    ]


def photo_in_folder(folder: Path, raw: str) -> Path:
    """이번 글 폴더 바로 아래 사진만 허용합니다. 'IMG_001.jpg'처럼 파일 이름만 주면 폴더 안에서 찾습니다."""
    raw = str(raw).strip()
    if raw and "/" not in raw and "\\" not in raw and raw not in (".", ".."):
        raw = str(folder / raw)
    p = media.check_allowed(raw)
    if _nfc(str(p.parent)) != _nfc(str(folder)):
        raise ValueError(f"사진은 이번 글 폴더 바로 아래 파일만 쓸 수 있습니다: {raw}")
    if p.suffix.lower() not in media.IMAGE_EXT:
        raise ValueError(f"이미지 파일이 아닙니다: {raw}")
    return p


# ---------------------------------------------------------------- 디자인 이력

def load_history() -> list[dict[str, Any]]:
    try:
        data = json.loads(config.INSTA_HISTORY_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def recent_style_ids() -> list[str]:
    return [str(r.get("style_id")) for r in load_history() if r.get("style_id")]


def append_history(**fields: Any) -> None:
    config.ensure_dirs()
    data = load_history()
    data.append({"ts": time.time(), "time": time.strftime("%Y-%m-%d %H:%M:%S"), **fields})
    tmp = tempfile.NamedTemporaryFile(dir=config.HOME, delete=False, mode="w", encoding="utf-8", suffix=".tmp")
    try:
        with tmp as f:
            json.dump(data[-HISTORY_KEEP:], f, ensure_ascii=False, indent=1)
        os.replace(tmp.name, config.INSTA_HISTORY_PATH)
    finally:
        if os.path.exists(tmp.name):
            os.unlink(tmp.name)


# ---------------------------------------------------------------- _insta_ready 저장

def write_ready(folder: Path, files: dict[str, bytes]) -> Path:
    """files(파일 이름 → 내용)를 `<folder>/_insta_ready/`로 교체 저장하고 최종 경로를 돌려줍니다."""
    ready = folder / config.INSTA_READY_DIRNAME
    prev = folder / (config.INSTA_READY_DIRNAME + PREV_SUFFIX)
    tmp = Path(tempfile.mkdtemp(prefix=".insta_tmp_", dir=folder))
    try:
        for name, data in files.items():
            if "/" in name or name.startswith("."):
                raise ValueError(f"잘못된 파일 이름입니다: {name}")
            (tmp / name).write_bytes(data)
        if ready.exists():
            if prev.exists():
                shutil.rmtree(prev)
            os.replace(ready, prev)
        try:
            os.replace(tmp, ready)
        except OSError:
            if prev.exists() and not ready.exists():
                os.replace(prev, ready)
            raise
    finally:
        if tmp.exists():
            shutil.rmtree(tmp, ignore_errors=True)
    return ready
