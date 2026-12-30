---
name: peer-review
description: 이 대화를 모르는 독립 세션(peer_review.py)에 설계 또는 코드 변경 리뷰를 요청한다. CLAUDE.md 6절의 변경 등급이 보통 이상이면 코드를 고친 뒤 보고 전(diff)에, 위험하거나 큼이면 고치기 전(plan)에도 사용한다. 오타, 주석, 사람이 읽는 문서 수정에는 쓰지 않는다.
argument-hint: "[plan|diff]"
allowed-tools: Bash(uv run python .claude/skills/peer-review/scripts/peer_review.py *)
---

# 독립 세션 코드 리뷰

코드를 쓴 에이전트(Driver)가 이 대화를 모르는 새 세션(Reviewer)에게 리뷰를 받는 절차다. 이 파일이 절차의 원본이다. 리뷰어의 점검 기준은 `reviewer_guide.md`에 있고, 스크립트가 `CLAUDE.md`와 함께 리뷰어에게 전달한다.

요청한 단계: $ARGUMENTS (비어 있으면 아직 코드를 고치기 전이면 plan, 고친 뒤면 diff)

## 언제 하는가

`CLAUDE.md` 6절의 변경 등급을 따른다. 전체 테스트(`/integrity`)보다 먼저 한다.

| 등급 | plan | diff |
|---|---|---|
| 가벼움 | 안 함 | 안 함 |
| 보통 | 안 함 | 함 |
| 위험하거나 큼 | 함 | 함 |

## 리뷰어

- 기본은 독립 세션 `gemini-4-neon-high`다(`PIN_GEMINI_REVIEWER = True`). 도구 권한이 모두 막혀 있어 전달받은 글만 보고 판단한다.
- Claude 리뷰어로는 사용자가 명시적으로 요청할 때만 바꾼다. Gemini가 실패해도 자동으로 바꾸지 않는다.
- 코드 수정은 Driver만 한다. 리뷰어는 의견과 판정(`APPROVE` / `REVISE`)만 낸다.

## 절차

1. **입력 준비**: 스크래치패드에 두 파일을 만든다. 비밀 값과 개인정보는 넣지 않는다.
   - 요청 파일: 사용자 요청 요약
   - 설명 파일
     - plan: 수정할 파일, 설계, 재사용할 기존 코드, 하지 않는 것, 예상 예외, 검증 계획
     - diff: 변경 등급, 합의한 설계, 관련 테스트와 `ruff`의 실제 결과, 실환경에서 확인하지 못한 것
2. **새 파일 확인** (diff): `git status --short`에 `??`가 있으면 자동 diff에 포함되는지 확인하고, 빠졌으면 설명 파일에 내용을 붙인다.
3. **실행** (저장소 루트에서)
   ```bash
   uv run python .claude/skills/peer-review/scripts/peer_review.py --reviewer auto --mode <plan|diff> --round 1 \
     --request-file <요청 파일> --context-file <설명 파일> --save <결과 JSON>
   ```
4. **판단**: 지적을 그대로 따르지 않는다. 실제 코드와 요구사항에서 사실인지 확인한 뒤 항목마다 수용 또는 거절과 근거를 정한다. 불필요한 코드를 늘리는 제안은 근거를 적고 거절한다.
5. **종료 또는 2라운드**
   - `APPROVE`이고 `blocking`이 없으면 끝낸다.
   - `REVISE`이거나 `blocking`이 있으면 수정 내용과 반론을 적고 `--round 2 --prev-review <1라운드 JSON>`으로 한 번 더 받는다.
   - 3라운드는 하지 않는다. 이견이 남으면 양쪽 근거를 사용자에게 보고한다.
6. **실패하면** 재시도를 반복하지 않는다. `reviewer_guide.md`로 자체 점검을 하고, 등급에 맞는 테스트를 통과시킨 뒤 "상호 코드 리뷰 미완료 (사유: …)"라고 보고한다.
7. **커밋 전 확인**: diff 리뷰를 마치면 스크립트가 리뷰한 파일의 지문을 저장한다. 그 뒤 코드를 고치면 커밋할 때 hook이 사용자에게 묻는다. 결과의 `review_recorded`가 `false`면 일부만 전달됐거나 기록하지 못한 것이다.
   - **변경이 크면 나눈다**: 요청이 190KB를 넘으면 스크립트가 보내지 않고 멈춘다. `--path <폴더나 파일>`(여러 번 쓸 수 있음)로 나눠 리뷰받는다. 나눠 받은 기록은 합쳐진다.
8. **기록**: 실제 결함을 잡았으면 `tests/reports/history.md`에 무엇을 놓쳤고 어떻게 고쳤는지 남긴다.
