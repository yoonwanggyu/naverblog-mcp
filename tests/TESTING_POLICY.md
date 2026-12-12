# 테스트 및 무결성 검증 규약 (`TESTING_POLICY.md`)

> **이 문서는 `naverblog-mcp`에서 작업하는 모든 코딩 에이전트(Claude Code, Antigravity/Gemini 등)와 개발자가 반드시 따르는 "나만의 테스트 프롬프트" 단일 원본입니다.**

---

## 1. 왜 이 규약이 필요한가? (문제 의식)

AI 코딩 에이전트가 코드를 수정하고 **자신이 만든 단위 테스트나 가짜 환경(Mock) 테스트만 통과시키는 것**만으로는 실제 서비스 품질을 보장할 수 없습니다.

실제로 이 프로젝트에서도 다음 괴리가 발생했습니다.
- **가짜 DOM과 실제 DOM의 괴리**: 로컬 테스트의 가짜 HTML에서는 배너가 첫 화면에 바로 보였지만, 실제 강남맛집 페이지에서는 비활성 `'캠페인가이드'` 탭 안에 숨겨져 있어 실사용에서 배너를 놓쳤습니다.
- **MCP 계약(도구 설명)의 괴리**: 서버 코드 자체는 외부 추적 URL(`_sp/wgs.php?...`)을 유지하는 클립보드 붙여넣기(`clipboard_paste`)를 지원하고 Mock 테스트도 통과했지만, 도구 설명이 불충분해 Claude Desktop이 *"이 도구는 로컬 파일 업로드만 한다"*고 오판했습니다.
- **검증 근거의 휘발성**: 터미널에 `PASS`만 찍히고 끝나면, 사람이 나중에 *"어떤 계층까지 검증됐고 무엇이 Mock 한계로 남아 있는지"*를 추적할 수 없습니다.

따라서 이 프로젝트는 **소프트웨어 생명주기 V-모델 4계층**을 기반으로, "**에이전트 자동 검증(L1~L3) + Mock 한계 투명 공개 + 사람 최종 인수(L4) + 이력 누적**(`history.md`)"까지를 하나의 **무결성 테스트**(Integrity Testing)로 정의합니다.

---

## 2. V-모델 4계층 테스트 체계

```text
  요구사항(Requirements)  ◀──────────────▶  L4. 인수 테스트 (tests/acceptance/ + reports/)
       │                                           ▲  실제 사용자(Claude Desktop) 최종 확인·Sign-off
  분석(Specification)     ◀──────────────▶  L3. 시스템·무결성 테스트 (tests/system/ + fixtures/)
       │                                           ▲  MCP 계약·실사이트 실패 DOM 재현·실환경 읽기 스모크
  설계(Design)            ◀──────────────▶  L2. 통합 테스트 (tests/integration/ + mock_editor/)
       │                                           ▲  모듈 결합·로컬 서버·가짜 에디터·stdio MCP·쿠키
  구현(Code)              ◀──────────────▶  L1. 단위 테스트 (tests/unit/)
                                                   ▲  순수 함수·포맷·린트·보안 규칙·CLI 파서
```

| 계층 | 폴더 | 무엇을 검증하는가 (초보자 기준 설명) | 실행 방식 |
|---|---|---|---|
| **정적 검사** | `ruff` | 문법 오류, 안 쓰는 변수, 코드 규칙 위반을 실행 전에 미리 잡음 | 매 변경 필수 (자동) |
| **L1. 단위 테스트** | [`tests/unit/`](./unit/README.md) | 인터넷·브라우저 없이 개별 함수·규칙(글 정리, 협찬 금지어, 파일 정렬 등)이 맞는지 검사 | 매 변경 필수 (자동) |
| **L2. 통합 테스트** | [`tests/integration/`](./integration/README.md) | 여러 모듈과 가짜 서버·가짜 에디터·Chrome 세션을 붙여 전체 흐름이 이어지는지 검사 | 매 변경 필수 (자동) |
| **L3. 시스템·무결성** | [`tests/system/`](./system/README.md) | **실사용과 테스트의 간극을 막는 핵심 단계**<br>① **계약 테스트(`mcp_contract_test`)**: LLM이 도구 설명만 읽고 오해하지 않도록 스키마·지침·폴더 구조 검증<br>② **실패 DOM 재현(`fixture_replay_test`)**: 실환경에서 실제로 실패했던 HTML 스냅샷(`fixtures/`)을 그대로 재현<br>③ **실환경 읽기 스모크(`live_readonly_smoke --live`)**: 쓰기/발행 없이 실제 사이트 도달성·가드 점검 | ①② 매 변경 필수 (자동)<br>③ DOM/인증 변경 시 `--live` 선택 |
| **L4. 인수 테스트** | [`tests/acceptance/`](./acceptance/README.md) · [`tests/reports/`](./reports/README.md) | 사람이 실제 Claude Desktop·네이버 블로그 화면에서 최종 기대 동작을 1~2분 안에 확인 | 기능 완료·실환경 버그 수정 시 사람 확인 |

---

## 3. 에이전트 필수 실행 프로토콜 (5단계)

모든 코딩 에이전트는 코드를 수정할 때 아래 5단계를 **순서대로** 따릅니다.

### Step 1. 변경 영향도 판별 & 핵심 불변식(Invariants) 선언
작업 시작 전, 이번 수정이 절대 깨뜨리면 안 되는 **핵심 불변식**을 먼저 확인합니다.
- **발행 차단 불변식**: 자동화 브라우저에서 발행 버튼 클릭은 항상 두 겹(`publish_guard_js` + `safe_click`)으로 차단된다.
- **협찬 배너 무결성**: `banner_ref` 사용 시(`HEADLESS=false`) 로컬 재업로드가 아니라 클립보드 붙여넣기(`clipboard_paste`)로 원본 외부 추적 `img src`를 보존하며, `sponsored` 텍스트 표기를 대체하지 않는다.
- **보안·프라이버시 불변식**: 비밀번호·쿠키 값·개인정보는 절대 저장/로깅하지 않으며, 네이버·소셜 제공자 쿠키는 임의로 변조하지 않는다.
- **운영 안전 불변식**: 하루 임시저장 한도, `media.check_allowed()`, `print()` 금지(stdio 보호), 폴더 `README.md` 동기화를 유지한다.

### Step 2. 실환경 버그는 '실패 재현(Failure-First)'부터
실사용(Claude Desktop 등)에서 발생한 오류를 고칠 때는 **바로 코드를 고치지 않습니다.**
1. 실패 원인이 된 실제 HTML 구조나 조건에서 **개인정보·쿠키·토큰·실제 계정 ID를 완전히 제거**한 익명화 픽스처를 `tests/fixtures/`에 먼저 저장합니다.
2. `tests/system/fixture_replay_test.py` 또는 `tests/system/mcp_contract_test.py`에 검증 항목을 추가하고 실행해 **실제로 `FAIL`이 재현되는지 먼저 확인**합니다.
3. 그다음 프로덕션 코드를 수정해 `FAIL → PASS`로 전환합니다.

### Step 3. 통합 무결성 러너 실행 (`tests/run_integrity.py`)
코드 수정이 끝나면 개별 테스트 1~2개만 돌리지 말고 반드시 통합 실행기를 돌립니다.
```bash
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --write-report
```
- 외부 사이트/DOM/인증 변경이 포함됐다면 필요 시 `--live` 읽기 전용 스모크도 실행합니다.
- `ruff`와 L1·L2·L3(계약·픽스처) 중 **하나라도 `FAIL`이면 완료 보고를 금지**합니다(Hard Gate).
- L4 사람 확인 항목은 실행을 막지 않는 Soft Gate로 운영하며, `run_integrity.py`가 직전 `latest_report.md`에 미완료(`[ ]`) 항목이 남아 있으면 `[L4 Soft-Gate 알림]`을 출력해 누락을 방지합니다.

### Step 4. 검증 리포트 및 이력 기록 (사람이 통제할 수 있는 증거 남기기)
테스트 통과 후 반드시 [`tests/reports/`](./reports/README.md) 아래 2개 파일을 갱신합니다.
1. **[`tests/reports/latest_report.md`](./reports/latest_report.md)** (최신 1건 상세 대시보드):
   - 초보자도 1분 안에 이해할 수 있는 쉬운 말로 **① 이번 변경 요약, ② 자동 테스트 결과표(L1~L3), ③ 핵심 불변식 점검표, ④ Mock이라서 아직 확인 못 한 한계(솔직한 경계), ⑤ 사람이 Claude Desktop에서 직접 확인할 L4 체크리스트**를 적습니다.
2. **[`tests/reports/history.md`](./reports/history.md)** (핵심 이력 누적 타임라인):
   - 상단 짧은 3열 요약 목차(일시 한 줄 고정·작업 한 줄·상태)와 본문 최신순 세로 카드(`## YYYY-MM-DD HH:MM — 쉬운 제목`)로 **무엇이 문제였는지 · 어떻게 고쳤는지 · 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유 · 검증 및 테스트 결과**를 초보자도 이해하기 쉬운 말로 적고, 코드 파일명·세부 수치는 `<details>` 접기 영역에 분리합니다.
   - 특히 상호 코드 리뷰(Plan/Diff)에서 실제 버그·누락이 포착된 경우, **① 구현자(Driver)가 무엇을 놓쳤는지, ② 왜 그 결함이 실사용에서 반드시 고쳐야 할 치명적 문제였는지, ③ 어떻게 수정·회귀 검증했는지**를 구체적으로 남겨, 독립 세션/교차 모델 리뷰어 설계의 실증 근거를 누적합니다(1라운드 무결함 `APPROVE` 시에는 억지로 적지 않고 "특이 결함 없음"으로 간결히 기재).

### Step 5. 상호 코드 리뷰 (또는 Fallback 자체 점검)
- `agents/peer_review/code_peer_review.md`에 따라 반대편 에이전트(또는 사용량 제한 시 구현 맥락을 완전히 차단한 동일 계열 Clean-Context 독립 세션)의 Plan/Diff 리뷰를 거칩니다.
- 리뷰에서 포착된 핵심 결함과 수정 이유는 반드시 Step 4의 `tests/reports/history.md`에 함께 기록합니다.
- 상대 에이전트 사용량 소진·장애로 독립 리뷰 자체를 수행하지 못한 경우 무한 재시도하지 않고 자체 체크리스트로 전수 점검한 뒤, 리포트와 보고에 "**상호 코드 리뷰 미완료** (사유: …)"를 투명하게 남깁니다.

---

## 4. 완료 보고 금지 기준 (Red Lines)
아래 중 하나라도 해당하면 에이전트는 "작업 완료"라고 보고할 수 없습니다.
1. 단위/Mock 테스트만 돌리고 `mcp_contract_test` 또는 `fixture_replay_test`를 생략한 경우
2. Mock 환경의 한계를 숨기고 "실환경에서도 100% 동작한다"고 단정한 경우
3. `tests/reports/latest_report.md`와 `tests/reports/history.md`를 갱신하지 않은 경우
4. 실환경 장애를 수정하면서 재발 방지 픽스처/계약 테스트를 추가하지 않은 경우
