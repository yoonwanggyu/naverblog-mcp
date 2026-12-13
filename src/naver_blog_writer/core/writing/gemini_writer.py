"""모델 호출은 백그라운드에서 한 번만 합니다. 원고 회수와 네이버 저장은 별도입니다."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from ... import config
from ...common import agy_acp, media
from ...common.agy_acp import FAILED_DIR_KEEP, executable, json_object, keep_failed
from . import draft_review, formatting, writing_packet
from .writing_packet import LOCAL_OR_URL, Packet, Short

# 빈 문자열 줄은 문단 사이 빈 줄입니다(가이드의 '생각이 바뀌는 곳에 빈 줄'). 실제 Gemini 원고에서 확인했습니다.
Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
MAX_TEXT_LINES = 60


Visual = Annotated[str, StringConstraints(pattern=r"^V[1-9]\d{0,3}$")]


log = logging.getLogger(__name__)


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    slot: int
    visuals: list[Visual] = Field(default_factory=list, max_length=60)   # 이 글 바로 위에 놓을 사진(V번호)
    layout: Literal["single", "strip", "collage", "slide"] | None = None
    lines: list[Line] = Field(max_length=MAX_TEXT_LINES)   # 사진만 놓는 text 자리는 빈 목록(억지 사진 설명을 막음)


class Skip(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    visual: Visual
    reason: Short


class Copy(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: Short
    parts: list[Part] = Field(min_length=1, max_length=300)
    skipped: list[Skip] = Field(default_factory=list, max_length=100)


def _photo_blocks(packet: Packet, part: Part, kind: str, used: set[int]) -> list[dict]:
    """원고의 사진 배치(visuals, layout)를 검사하고 image/gallery 블록으로 바꿉니다. 경로는 서버가 V번호로 찾아 넣습니다."""
    if not part.visuals:
        if part.layout:
            raise ValueError(f"Gemini 원고의 {part.slot}번 자리에 layout만 있고 사진(visuals)이 없습니다.")
        return []
    if kind not in ("text", "fill", "subtitle"):
        raise ValueError(f"Gemini 원고의 {part.slot}번 자리({kind})에는 사진을 놓을 수 없습니다. text, fill, subtitle 자리에만 놓습니다.")
    idx = [int(v[1:]) - 1 for v in part.visuals]
    for v, i in zip(part.visuals, idx, strict=True):
        if not 0 <= i < len(packet.visuals):
            raise ValueError(f"Gemini 원고의 {part.slot}번 자리에 없는 사진 번호 {v}가 있습니다.")
        if packet.visuals[i][0] != "photo":
            raise ValueError(f"Gemini 원고의 {v}는 영상 장면입니다. 영상은 사진 배치(visuals)에 넣지 않습니다.")
        if i in used:
            raise ValueError(f"Gemini 원고에 같은 사진 {v}가 두 번 놓였습니다.")
        used.add(i)
    paths = [packet.visuals[i][1] for i in idx]
    layout = part.layout or ("single" if len(paths) == 1 else None)
    if layout is None:
        raise ValueError(f"Gemini 원고의 {part.slot}번 자리에 사진이 {len(paths)}장인데 layout이 없습니다.")
    if layout == "single":
        return [{"type": "image", "path": p} for p in paths]
    if len(paths) < 2:
        raise ValueError(f"Gemini 원고의 {part.slot}번 자리: {layout}은 사진 2장 이상입니다({len(paths)}장).")
    if layout == "collage":   # 발행 전에 크기를 조절할 수 없어 쓰지 않습니다(사용자 요청). 2~3장은 나란히, 4장 이상은 슬라이드로 바꿉니다.
        layout = "strip" if len(paths) <= media.STRIP_MAX else "slide"
    if layout == "slide" and len(paths) <= media.STRIP_MAX:   # 2~3장은 나란히(사용자가 발행 때 2~3장 묶음을 모두 나란히로 바꿈)
        layout = "strip"
    # 한 자리에 한도(나란히 3장, 콜라주·슬라이드 10장)보다 많이 놓으면 같은 배치로 고르게 나눕니다(예: 필름 사진 29장 → 슬라이드 10·10·9).
    most = media.STRIP_MAX if layout == "strip" else media.GROUP_MAX
    return [{"type": "gallery", "layout": layout, "paths": chunk} for chunk in media.split_even(paths, most)]


def _clean_lines(kind: str, lines: list[str]) -> list[str]:
    """text는 문단 사이 빈 줄을 하나로 모으고 앞뒤 빈 줄을 지웁니다. 나머지 자리는 빈 줄을 쓰지 않으므로 뺍니다."""
    if kind != "text":
        return [ln for ln in lines if ln]
    out: list[str] = []
    for ln in lines:
        if ln or (out and out[-1]):
            out.append(ln)
    while out and not out[-1]:
        out.pop()
    return out


def assemble(packet: Packet, response: str) -> dict:
    # ACP의 출력은 텍스트입니다. 원고 한 개만 허용하고 나머지 필드/누락/잘린 JSON은 거부합니다.
    data = json_object(response)
    try:
        copy = Copy.model_validate(data)
    except ValidationError as e:
        where = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()[:3])
        raise ValueError(f"Gemini 원고 형식이 규칙과 다릅니다({where}).") from None
    if [p.slot for p in copy.parts] != list(range(1, len(packet.slots) + 1)):
        raise ValueError("Gemini 응답의 문안 자리 개수나 순서가 다릅니다.")
    blocks = []
    used: set[int] = set()
    for slot, part in zip(packet.slots, copy.parts, strict=True):
        photo = _photo_blocks(packet, part, slot.kind, used)
        if slot.kind != "subtitle":   # text·fill은 사진 다음에 글, subtitle은 제목 아래에 사진('필름카메라 컷' 같은 사진 구역)
            blocks += photo
        part.lines = _clean_lines(slot.kind, part.lines)
        if not part.lines and slot.kind == "text" and photo:
            continue   # 사진만 놓는 자리: 글 블록을 만들지 않습니다
        if not part.lines:
            raise ValueError(f"Gemini 원고의 {part.slot}번 자리가 비어 있습니다.")
        if any("\n" in line or "\r" in line for line in part.lines) or LOCAL_OR_URL.search(" ".join(part.lines)):
            raise ValueError("Gemini 문안에는 한 줄씩, 경로·URL 없이 작성해야 합니다.")
        if slot.kind == "fill":
            if not 2 <= len(part.lines) <= 3:
                raise ValueError("직접 입력 자리에는 추천 문구 2~3개가 필요합니다.")
            blocks.append({"type": "fill", "topic": slot.hint, "suggestions": part.lines})
        else:
            if (slot.kind == "subtitle" and len(part.lines) != 1) or (slot.kind == "quote" and not 2 <= len(part.lines) <= 4):
                raise ValueError("Gemini 소제목은 한 줄, 마무리 상자는 2~4줄이어야 합니다.")
            blocks.append({"type": slot.kind, "text": "\n".join(part.lines)})
            if slot.kind == "subtitle":
                blocks += photo
    if LOCAL_OR_URL.search(copy.title) or "\n" in copy.title or "\r" in copy.title:
        raise ValueError("Gemini 제목에 경로·링크 또는 줄바꿈이 있습니다.")
    photos = [i for i, (kind, _p) in enumerate(packet.visuals) if kind == "photo"]
    skipped = {int(s.visual[1:]) - 1: s.reason for s in copy.skipped}
    unplaced = [f"V{i + 1}" for i in photos if i not in used and i not in skipped]
    return {"title": copy.title, "blocks": blocks, "copy": copy.model_dump(),
            "photo_layout": _layout_summary(blocks),
            "skipped_photos": [{"visual": f"V{i + 1}", "reason": r} for i, r in skipped.items() if i not in used],
            "unplaced_photos": unplaced,
            # 사진·배치 설명이나 작업 과정이 새어 나온 줄. Claude가 지운 뒤 dry_run합니다(남으면 임시저장 거부).
            "remove_lines": formatting.meta_lines(blocks)}


def _layout_summary(blocks: list[dict]) -> dict[str, int]:
    """원고가 고른 배치: 배치별 블록 수."""
    out: dict[str, int] = {}
    for b in blocks:
        key = "single" if b["type"] == "image" else b.get("layout") if b["type"] == "gallery" else None
        if key:
            out[key] = out.get(key, 0) + 1
    return out


FALLBACK = ("Gemini에 다시 요청하지 않습니다. 사용자에게 실패 이유를 한 줄로 알린 뒤, 같은 packet_id를 "
            "read_writing_packet(packet_id, page=0..pages-1)로 모두 읽고 Claude가 직접 씁니다. 이후 점검과 임시저장 단계는 같습니다.")
REVISION_FALLBACK = ("2차 집필이 실패했습니다. Gemini에 다시 요청하지 않고 1차 원고를 기준으로 진행합니다. "
                     "경미한 문제는 그대로 두고, 치명 항목(review.critical)만 Claude가 고쳐 critical_edits에 사유와 함께 적은 뒤 저장합니다.")
MAX_ATTEMPTS = 2   # Gemini 집필은 1차 + (수정 토의 뒤) 2차까지

REVISION_OUTPUT = """[2차 집필 지시] 위 자료로 쓴 1차 원고와, 그 원고의 점검 결과를 두고 메인 에이전트(Claude)와 합의한 수정 방향이 아래에 있다.
수정 방향을 반영해 원고 전체를 다시 쓴다. 합의한 수정 대상 밖의 좋은 문장과 사진 배치는 그대로 살린다.
출력 형식, 문안 자리(slots), 사진 V번호 규칙은 1차와 같다. 설명 문장 없이 JSON 객체 하나만 반환한다."""

__all__ = ["FAILED_DIR_KEEP", "FALLBACK", "MAX_ATTEMPTS", "REVISION_FALLBACK", "assemble", "executable", "json_object", "keep_failed",
           "outcome", "start", "start_revision", "state", "status"]


@dataclass
class Generation:
    generation_id: str
    packet_id: str
    task: asyncio.Task
    attempt: int = 1


# packet_id마다 1차·2차 집필을 따로 보관합니다. 2차가 실패해도 1차 원고와 점검 결과가 남습니다.
_attempts: dict[str, dict[int, Generation]] = {}
_latest: Generation | None = None


def _remember(gen: Generation) -> None:
    global _latest
    _attempts.setdefault(gen.packet_id, {})[gen.attempt] = gen
    while len(_attempts) > 4:   # 자료 묶음(최근 4개)과 같은 수만 둡니다
        oldest = next(iter(_attempts))
        if any(not g.task.done() for g in _attempts[oldest].values()):
            break
        del _attempts[oldest]
    _latest = gen


def _spawn(packet: Packet, generation_id: str, attempt: int, text: str) -> asyncio.Task:
    async def run() -> dict:
        response: str | None = None
        try:
            exe = executable()  # agy가 없어도 failed 기록을 남겨 Claude 대체 작성으로 넘어갈 수 있게 합니다.
            response = await agy_acp.run_text(exe, config.AGY_MODEL, text, packet.images, timeout_s=config.AGY_TIMEOUT_S)
            draft = assemble(packet, response)
            # 점검은 원고가 나올 때 한 번만 계산합니다(폴링마다 다시 계산하지 않음). 디스크를 읽으므로 스레드에서 돌립니다.
            review = await asyncio.to_thread(
                draft_review.review_draft, draft["title"], draft["blocks"], packet.place_names, is_sponsored=packet.is_sponsored
            )
            log.info("Gemini %d차 원고 완성(%s): 치명 %d, 경미 %d", attempt, generation_id[:8], len(review["critical"]), len(review["minor"]))
            return {"status": "ready", "attempt": attempt, "draft": draft, "review": review, "model": config.AGY_MODEL,
                    "packet_id": packet.packet_id, "next": _next_after_ready(attempt, review)}
        except asyncio.TimeoutError:
            message = f"Gemini {attempt}차 문안 생성 시간이 초과됐습니다. 임시저장은 시작하지 않았습니다."
        except ValueError as exc:
            message = str(exc) if type(exc) is ValueError else "Gemini 응답 형식을 확인하지 못했습니다."
        except Exception:
            message = "agy 실행 또는 응답 읽기 실패. 터미널의 agy 로그인과 AGY_PATH를 확인하세요."
        out = {"status": "failed", "attempt": attempt, "message": message, "packet_id": packet.packet_id,
               "fallback": FALLBACK if attempt == 1 else REVISION_FALLBACK}
        log.warning("Gemini %d차 문안 실패(%s): %s", attempt, generation_id[:8], message)   # 실패 이유가 남지 않던 문제(2026-11-27)
        if response is not None:
            out["raw_saved"] = str(keep_failed(generation_id, response, message))
        return out

    return asyncio.create_task(run())


def _next_after_ready(attempt: int, review: dict) -> str:
    if attempt == 1 and review["issues"]:
        return ("1차 원고에 점검 문제가 있습니다(review). Claude가 직접 고치지 말고 discuss_draft_revision(packet_id, claude_notes)으로 "
                "Gemini와 수정 토의를 한 뒤 revise_gemini_draft로 2차 집필을 맡기세요.")
    if attempt == 1:
        return "1차 원고에 점검 문제가 없습니다. 사실 대조와 지도·영상·링크 결합 뒤 그대로 dry_run과 임시저장을 진행합니다."
    return ("2차 원고입니다. 경미한 문제(review.minor)는 고치지 않고 그대로 저장합니다. 치명 항목(review.critical)과 사실 오류만 Claude가 고치고, "
            "바꾼 줄은 write_post의 critical_edits에 사유와 함께 적습니다.")


async def start(packet_id: str) -> dict:
    """1차 집필. 같은 묶음의 결과(ready/failed)는 그대로 돌려주고 다시 요청하지 않습니다."""
    if config.DRAFT_WRITER != "gemini":
        raise ValueError("Gemini 글쓰기가 꺼져 있습니다(DRAFT_WRITER=claude).")
    packet = writing_packet.get(packet_id)
    if _latest and not _latest.task.done():
        if _latest.packet_id != packet_id:
            raise ValueError("다른 Gemini 문안을 생성 중입니다. gemini_draft_status로 먼저 확인하세요.")
        return {"generation_id": _latest.generation_id, "attempt": _latest.attempt, "status": "running"}
    first = _attempts.get(packet_id, {}).get(1)
    if first:
        return {"generation_id": first.generation_id, "attempt": 1, "status": first.task.result().get("status")}
    generation_id = uuid4().hex
    _remember(Generation(generation_id, packet_id, _spawn(packet, generation_id, 1, packet.text), 1))
    return {"generation_id": generation_id, "attempt": 1, "status": "running"}


async def start_revision(packet_id: str, revision_plan: str, discussion_summary: dict | None = None) -> dict:
    """2차 집필: 같은 자료 묶음(텍스트+사진 전체) + 1차 원고 + 점검 결과 + 합의한 수정 방향. 묶음당 2차까지만 씁니다."""
    if config.DRAFT_WRITER != "gemini":
        raise ValueError("Gemini 글쓰기가 꺼져 있습니다(DRAFT_WRITER=claude).")
    packet = writing_packet.touch(packet_id)
    tries = _attempts.get(packet_id, {})
    second = tries.get(2)
    if second:
        state_ = "running" if not second.task.done() else second.task.result().get("status")
        return {"generation_id": second.generation_id, "attempt": 2, "status": state_,
                "note": f"Gemini 집필은 묶음당 {MAX_ATTEMPTS}회까지입니다. 이미 시작한 2차 집필을 돌려줍니다."}
    first = tries.get(1)
    if not first or not first.task.done() or first.task.result().get("status") != "ready":
        raise ValueError("1차 원고가 완성(ready)된 뒤에만 2차 집필을 맡길 수 있습니다. gemini_draft_status로 먼저 확인하세요.")
    if _latest and not _latest.task.done():
        raise ValueError("다른 Gemini 작업이 진행 중입니다. gemini_draft_status로 먼저 확인하세요.")
    plan = (revision_plan or "").strip()
    if not plan:
        raise ValueError("2차 집필에는 Claude와 Gemini가 합의한 수정 방향(revision_plan)이 필요합니다.")
    if LOCAL_OR_URL.search(plan):
        raise ValueError("수정 방향에는 파일 경로·URL을 넣지 않습니다.")
    r1 = first.task.result()
    extra = {"first_draft": r1["draft"]["copy"], "first_review": r1["review"], "revision_plan": plan}
    if discussion_summary:
        extra["revision_discussion"] = discussion_summary
    text = packet.text + "\n\n" + REVISION_OUTPUT + "\n\n" + json.dumps(extra, ensure_ascii=False)
    if len(text.encode()) > 512 * 1024:
        raise ValueError("2차 집필 자료가 512KiB를 넘습니다. 수정 방향을 줄여 주세요.")
    generation_id = uuid4().hex
    _remember(Generation(generation_id, packet_id, _spawn(packet, generation_id, 2, text), 2))
    log.info("Gemini 2차 집필 시작(%s, packet %s)", generation_id[:8], packet_id[7:15])
    return {"generation_id": generation_id, "attempt": 2, "status": "running",
            "next": "Gemini가 2차 원고를 쓰는 중입니다. gemini_draft_status(generation_id, wait_seconds=45)로 조회만 합니다."}


def state(packet_id: str) -> dict:
    """packet의 집필 상태: attempt1/attempt2 상태, 비교 기준 원고(2차 ready 우선, 2차 실패면 1차 ready), 1차 점검 결과."""
    tries = _attempts.get(packet_id, {})
    out: dict = {"attempt1": None, "attempt2": None, "base": None, "base_attempt": None, "review1": None}
    for n in (1, 2):
        g = tries.get(n)
        if g:
            out[f"attempt{n}"] = "running" if not g.task.done() else g.task.result().get("status")
    r = {n: tries[n].task.result() for n in (1, 2) if n in tries and tries[n].task.done()}
    if r.get(1, {}).get("status") == "ready":
        out["review1"] = r[1]["review"]
    for n in (2, 1):
        if r.get(n, {}).get("status") == "ready":
            out["base"], out["base_attempt"] = r[n]["draft"], n
            break
    return out


def first_result(packet_id: str) -> dict:
    """수정 토의에 쓸 1차 원고 결과(ready). 없거나 실패면 이유를 알려 줍니다."""
    first = _attempts.get(packet_id, {}).get(1)
    if not first:
        raise ValueError("이 자료 묶음의 Gemini 1차 원고 기록이 없습니다(서버를 다시 시작하면 사라집니다).")
    if not first.task.done():
        raise ValueError("Gemini 1차 원고를 아직 쓰는 중입니다. gemini_draft_status로 ready를 확인하세요.")
    res = first.task.result()
    if res.get("status") != "ready":
        raise ValueError("Gemini 1차 원고가 실패해 수정 토의를 할 수 없습니다. fallback 안내대로 Claude가 대체 작성합니다.")
    return res


def outcome(packet_id: str) -> str | None:
    """1차 집필 상태(running/ready/failed). 기록이 없으면 None(서버 재시작 시 사라짐). Claude 대체 작성은 1차 실패일 때만 열립니다."""
    return state(packet_id)["attempt1"]


def _public(result: dict) -> dict:
    """조회 결과에서 2차 집필용 내부 원고(copy, 사진 V번호 JSON)를 뺍니다."""
    if "draft" not in result:
        return result
    return {**result, "draft": {k: v for k, v in result["draft"].items() if k != "copy"}}


async def status(generation_id: str | None, wait_seconds: int = 45) -> dict:
    job = _latest
    if generation_id is not None:
        job = next((g for t in _attempts.values() for g in t.values() if g.generation_id == generation_id), None)
    if not job:
        raise ValueError("현재 서버에 해당 Gemini 생성 기록이 없습니다.")
    if not 0 <= wait_seconds <= 55:
        raise ValueError("wait_seconds는 0~55초입니다.")
    await asyncio.wait({job.task}, timeout=wait_seconds)
    return {"generation_id": job.generation_id, "attempt": job.attempt,
            **(_public(job.task.result()) if job.task.done() else {"status": "running"})}
