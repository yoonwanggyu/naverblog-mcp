# Code Peer Review Guide (Claude ↔ Gemini 상호 코드 리뷰 규약)

이 문서는 VS Code 등 로컬 개발 환경에서 `naverblog-mcp` 프로젝트의 로직 변경 및 코드 작업을 수행할 때, **Claude와 Gemini 두 에이전트가 상호 리뷰·토의(Peer Review)를 거쳐 완성도 높은 코드를 작성하기 위한 방향성, 목적, 행동 과정 및 구현 기준**을 정의한다.

---

## 1. 목적과 방향성

- **어느 툴로 요청해도 동일한 시니어 협업 품질 보장**: 사용자가 VS Code에서 Claude Code, Gemini(Antigravity) 등 어떤 에이전트 툴로 코드 작업을 요청하더라도, 작업을 맡은 에이전트가 단독으로 코드를 밀어붙이지 않고 **반대편 에이전트의 20년차 시니어 개발자 관점 리뷰**를 거친다.
- **핵심 검증 목표 4가지**:
  1. **범위 초과(Scope Creep) 차단**: 요청하지 않은 광범위한 리팩터링, 과도한 추상화, 불필요한 옵션/파일 증식을 막는다.
  2. **불필요·중복 로직 제거**: 데드 코드, 중복 분기, 기존 `core/` 유틸을 재사용하지 않은 중복 구현을 정리한다.
  3. **잠재적 코드 에러 사전 방지**: 비동기 이벤트 루프 블로킹, 타임아웃, 예외 누락, 경계값(0건·빈 값·대량), macOS NFD/NFC 경로 차이, 원자적 파일 쓰기 누락 등 실사용에서 터질 버그를 사전에 잡는다.
  4. **프로젝트 절대 규칙 준수**: `CLAUDE.md`의 절대 규칙(발행 이중 차단, `print()` 금지, `media.check_allowed()`, 도구 작성 규칙, 10개 회귀 테스트 + `ruff`) 위반 여부를 교차 확인한다.

---

## 2. 참여 에이전트 및 역할 분리

### 로컬 실행 환경 및 리뷰어 고정·전환 규칙
- **기본 리뷰어 — Claude Code CLI (독립 세션 `claude-opus-5-5`, effort `medium`)**: `/opt/homebrew/bin/claude` (환경변수 `CLAUDE_PATH`·`CLAUDE_MODEL`·`CLAUDE_EFFORT`로 재정의 가능, 코드 상수 `PIN_GEMINI_REVIEWER = False`, `DEFAULT_CLAUDE_MODEL`·`DEFAULT_CLAUDE_EFFORT`). 2026-12-18 사용자 요청: 리뷰는 개발·계획에 전혀 참여하지 않은 별도 세션이 맡는 것이 핵심이며, Gemini 사용량 문제로 Claude Opus 5.5 medium을 씁니다.
- **폴백 리뷰어 — Antigravity / Gemini CLI (Clean-Context 독립 세션 `gemini-4-neon-high`)**: `/opt/homebrew/bin/agy` (환경변수 `AGY_PATH`)
- **독립 세션 Gemini 고정 규칙 (필수)**:
  - `peer_review.py`의 코드 기본값 **`PIN_GEMINI_REVIEWER = False`**에 따라 모든 Plan/Diff 리뷰(`--reviewer auto`·`--reviewer claude`)는 **현재 대화와 완전히 분리된 독립 세션 `claude -p --model claude-opus-5-5 --effort medium`**(도구 비활성·세션 비저장)으로 실행한다.
  - 사용자가 명시적으로 Gemini 고정을 다시 요청할 때만 `PIN_GEMINI_REVIEWER = True`(또는 `peer_review.py --set-claude-exhausted true`)로 되돌린다.
  - `--reviewer auto` 호출에서 Claude CLI가 한도/할당량 소진 오류를 반환하면 1회에 한해 독립 세션 `gemini-4-neon-high`로 자동 폴백한다(Gemini도 쓸 수 없으면 무한 재시도하지 않고 사용자에게 보고).
- **토큰 사용량 자동 원장 기록**: `peer_review.py`는 모든 리뷰 호출의 실측 토큰(`modelUsage`, 비용) 또는 추정 토큰을 `~/.naver-blog-writer/telemetry/token_ledger.jsonl`에 자동 누적한다.

### 역할 분리 (파일 충돌 및 무한 루프 방지)
두 에이전트가 동시에 같은 파일을 수정하지 않도록 역할을 명확히 나눈다.

| 역할 | 담당 주체 | 권한 및 책임 |
|---|---|---|
| **Driver (작업 에이전트)** | 사용자의 요청을 직접 받은 에이전트 (Claude Code 또는 Gemini) | 요구사항 분석, 설계안 작성, 실제 코드 수정, 테스트/린트 실행, 리뷰 피드백 반영 및 최종 보고 |
| **Reviewer (리뷰 에이전트)** | Driver의 반대편 에이전트 (`agy` 또는 `claude` 비대화형 호출) | **읽기 전용(파일 수정·명령 실행 권한 거부)**. 시니어 개발자 관점에서 설계안·`git diff`를 검토하고 구조화된 피드백과 판정(`APPROVE` / `REVISE`)만 반환 |

---

## 3. 상호 토의 및 리뷰 행동 과정 (동적 최대 2라운드 핑퐁)

모든 코드 변경 작업은 **설계(Plan) 단계**와 **구현(Diff) 단계**에서 리뷰를 거치며, 각 단계의 핑퐁은 **최대 2라운드** 안에서 동적으로 종료한다.

> **단순 오타·문서 1~2줄 수정 등 로직 변경이 없는 사소한 작업**은 리뷰를 생략할 수 있으며, 로직·도구·프롬프트·테스트 변경에는 아래 절차를 적용한다.

### Phase A: 설계(Plan) 리뷰 (코드 수정 전)
1. **Driver → Reviewer (Round 1 요청)**
   - 전달 내용: 사용자 요청 원문 요약, 수정할 파일 목록, 핵심 로직/데이터 구조 설계, 기존 모듈 재사용 계획, 예상 엣지 케이스 및 검증 계획.
2. **Reviewer → Driver (Round 1 피드백)**
   - 과잉 설계 여부, 더 단순하고 안전한 대안, 누락된 예외·경계값, `CLAUDE.md` 규칙 충돌 여부를 검토해 구조화된 의견과 `verdict` 반환.
3. **동적 종료 또는 Round 2 핑퐁**
   - **1라운드 종료**: `verdict == "APPROVE"`이고 `blocking` 이슈가 0건이면 즉시 합의 완료로 보고 코드 수정에 착수한다.
   - **Round 2 진행**: `verdict == "REVISE"`이거나 설계 트레이드오프에 대한 이견·보완이 필요하면, Driver가 수정 설계안(또는 반론 근거)을 정리해 Round 2를 요청한다. Reviewer의 2라운드 응답을 받은 뒤에는 추가 핑퐁 없이 최적안을 최종 확정한다.

### Phase B: 구현(Diff) 리뷰 (코드 수정 후, 최종 보고 전)
1. **Driver → Reviewer (Round 1 요청)**
   - 전달 내용: 원래 요청 요약, 합의된 설계 요약, `git diff`(변경 내역 전문), 실행한 테스트·`ruff` 결과 요약.
2. **Reviewer → Driver (Round 1 피드백)**
   - 아래 4대 시니어 체크리스트로 실제 변경 코드를 정밀 리뷰하고 `verdict`와 항목별 피드백 반환.
3. **동적 종료 또는 Round 2 핑퐁**
   - **1라운드 종료**: `verdict == "APPROVE"`이고 `blocking` 이슈가 0건이면 리뷰를 종료하고, 전체 테스트 및 `ruff` 통과 확인 후 사용자에게 보고한다.
   - **Round 2 진행**: `blocking` 이슈나 로직 단순화/버그 지적(`REVISE`)이 있으면 Driver가 코드를 수정(또는 타당한 유지 근거 정리)한 뒤 갱신된 `git diff`로 Round 2 재검토를 받는다.
   - **최대 2라운드 종료 규칙**: Round 2에서 완료한다. 만약 2라운드 후에도 미해결 이견(트레이드오프)이 남으면 무한 반복하지 않고, Driver가 판단 근거와 Reviewer의 반대 의견을 함께 사용자에게 투명하게 보고한다.

---

## 4. 20년차 시니어 리뷰 체크리스트

Reviewer는 매 라운드에서 다음 항목을 최우선으로 점검한다.

1. **범위 및 단순성 (Scope & Simplicity)**
   - 요청 범위 밖의 파일·함수까지 건드리지 않았는가?
   - 지금 당장 필요 없는 범용 프레임워크/과도한 추상화/불필요한 설정을 만들지 않았는가?
2. **불필요·중복 로직 (Dead / Redundant Code)**
   - 이미 `src/naver_blog_writer/core/`에 있는 로직을 중복 구현하지 않았는가?
   - 도달 불가능한 분기, 쓰지 않는 변수/파라미터, 불필요한 변환 단계가 남아 있지 않은가?
3. **안정성 및 코드 에러 (Correctness & Edge Cases)**
   - `asyncio` 이벤트 루프를 막는 동기 I/O가 없는가(`asyncio.to_thread` 필요 여부)?
   - 타임아웃, 외부 프로세스 종료/좀비화, 부분 실패, 깨진 JSON, 빈 입력, 대량 입력(예: 사진 100장 이상)에서 안전하게 실패하는가?
   - 한글 파일명 NFC/NFD 정규화, 경로 검증(`media.check_allowed`), 원자적 파일 교체(`os.replace`)가 누락되지 않았는가?
4. **프로젝트 규칙 및 일관성 (`CLAUDE.md` · `tests/TESTING_POLICY.md`)**
   - 발행 버튼 차단 가드, 하루 임시저장 한도, `print()` 금지(stdio 오염 방지), `selectors.py` 분리, `server.py`·`prompts/write.py`·`writing_rules.py` 동기화 규칙을 지켰는가?
   - 새 동작과 회귀 방지 케이스가 V-모델 계층(`tests/unit/`, `integration/`, `system/`, `fixtures/`)에 반영되었는가?
   - **Mock-실환경 괴리 점검**: 새 테스트가 구현 코드의 가정을 그대로 베낀 가짜 Mock만 검증하고 있지 않은가? MCP 도구 설명 변경 시 LLM 오판 가능성(`mcp_contract_test`)과 실환경 미검증 경계가 `tests/reports/latest_report.md` 및 `history.md`에 정직하게 기록되었는가? 또한 리뷰에서 포착된 핵심 결함과 수정 이유가 `history.md`의 "독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유" 절에 남았는가?

### 4-1. 억지 지적 금지 및 평가 환경 경계 원칙 (필수)
- **문제가 없으면 "없음"으로 평가한다**: `blocking`, `simplifications`, `nits`를 채우기 위해 억지로 1건 이상을 만들어 내지 않는다. 실제 결함·범위 초과·규칙 위반이 없으면 세 배열 모두 빈 배열(`[]`)로 두고 즉시 `APPROVE`한다.
- **현재 프로젝트 환경 안에서만 평가한다**: 이 프로젝트는 **단일 사용자 macOS 로컬 stdio MCP 서버 + 전용 Chrome 프로필 + 로컬 테스트 환경**(`tests/`)이다. 존재하지 않는 대규모 분산 서버, 멀티테넌트, 가상의 극단적 트래픽·운영 시나리오를 전제로 불필요한 방어 코드·추상화·설정 추가를 요구하지 않는다.
- **불필요한 코드 증식 금지**: 단순하고 이미 충분히 동작하는 코드에 "혹시 모를 미래"를 이유로 새 레이어나 예외 분기를 덧붙이는 제안은 하지 않는다.

### 4-2. Driver의 피드백 독립 재검토 원칙 (맹목적 수용 금지 · 양방향 동일)
- **상대 에이전트의 피드백을 무조건 반영하지 않는다**: Reviewer(Claude 또는 Gemini)가 `REVISE`나 개선 제안을 반환하더라도, 작업을 맡은 Driver(Gemini 또는 Claude)는 각 항목을 실제 코드·요구사항·단순성 기준으로 **독립적으로 재검토**한다.
- **검증된 필요 수정만 반영**: 실제로 버그·규칙 위반·명확한 개선이 맞다고 판단된 항목만 코드나 설계에 반영한다. 반대로 한쪽 의견만 따라가면 불필요한 코드·과잉 체계가 늘어나는 제안은 수정하지 않고, **Round 2에 간결한 근거를 적어 유지(거절)**한다.
- **양방향 동일 원칙**: Gemini가 Driver이고 Claude가 Reviewer일 때뿐 아니라, Claude가 Driver이고 Gemini가 Reviewer일 때도 똑같이 적용한다(4-1절 "억지 지적 금지"와 같은 맥락). Round 2 후에도 이견이 남으면 무한 반복하지 않고 양측 근거를 사용자에게 투명하게 보고한다.

---

## 5. 토의 결과물 (출력 스키마)

Reviewer는 아래 구조의 JSON(또는 동등한 구조화 형식)을 반환하여 Driver가 기계적으로 판단·반영할 수 있게 한다.

```json
{
  "phase": "plan | diff",
  "round": 1,
  "verdict": "APPROVE | REVISE",
  "summary": "전반적인 평가 한두 줄 요약",
  "blocking": [
    {
      "file": "파일 경로 및 함수/줄",
      "category": "bug | scope | redundant | rule_violation",
      "issue": "구체적인 문제 설명",
      "suggestion": "가장 단순하고 안전한 수정 방향"
    }
  ],
  "simplifications": ["제거하거나 단순화할 수 있는 불필요한 로직 제안"],
  "nits": ["선택적 개선 사항 (차단 사유 아님)"],
  "follow_up_needed": false
}
```

- **동적 종료 판정 기준**: `verdict == "APPROVE"` 이고 `blocking` 배열이 비어 있으면 1라운드에서 즉시 종료. 그렇지 않으면 Round 2 진행(최대 2라운드).

---

## 6. 실패 및 예외 처리 (Fallback)

- 상대 CLI(`/opt/homebrew/bin/claude` 또는 `/opt/homebrew/bin/agy`)가 인증 만료, 네트워크/한도 오류, 타임아웃으로 응답하지 못할 경우 **무한 재시도하지 않는다.**
- 실패 사유를 1줄로 기록하고 Driver가 자체 체크리스트 점검 및 전체 테스트(`ruff` + 10개 회귀 테스트)를 완료한 뒤, 사용자 보고에 **"상호 코드 리뷰 미완료 (사유: …)"**를 명시한다.

---

## 7. 코드 구현 시 참고 청사진

실제 개발 단계에서는 아래 구성으로 구현한다.

- **공용 리뷰 스크립트 (`agents/peer_review/scripts/peer_review.py`)**:
  - 인자: `--reviewer auto|gemini|claude` (코드 기본값 `PIN_GEMINI_REVIEWER=False`로 `auto`/`claude` 모두 독립 세션 Claude Opus 5.5 medium), `--mode plan|diff`, `--round 1|2`, `--context <요청/설계 텍스트>` 또는 `--context-file <경로>`
  - `gemini` 백엔드: `agy acp --stdio --sandbox --disable-telemetry --include-default-customizations=false` (도구 권한 전면 차단, `common/agy_acp.py`와 동일한 안전 정책)
  - `claude` 백엔드: `/opt/homebrew/bin/claude -p --model claude-opus-5-5 --effort medium --output-format json` (읽기 전용 / 도구 비활성)
  - JSON 스키마 검증 및 최대 라운드(2) 강제.
- **에이전트별 자동 진입 규칙 연결**:
  - Claude Code · Antigravity / Gemini 공통: `agents/peer_review/scripts/peer_review.py --reviewer auto` 연동(기본 독립 세션 Claude Opus 5.5 medium, 소진 시 `gemini-4-neon-high` 폴백).
- **회귀 테스트**:
  - 가짜 CLI로 ① 1라운드 `APPROVE` 즉시 종료, ② 1라운드 `REVISE` → 2라운드 `APPROVE` 동적 핑퐁, ③ 2라운드 초과 차단, ④ CLI 실패 Fallback을 검증.
