---
name: integrity
description: naverblog-mcp의 V-모델 무결성 테스트(ruff, L1~L3)를 실행하고 검증 리포트를 기록한다. CLAUDE.md 6절의 변경 등급이 위험하거나 큼이면 완료 보고 전에, 보통이면 여러 수정을 모아 커밋 직전에 사용한다. 리뷰(/peer-review)를 끝낸 뒤에 한다.
argument-hint: "[unit|integration|system]"
allowed-tools: Bash(BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py *), Bash(uv run python tests/run_integrity.py *)
---

# 무결성 테스트

테스트 실행 절차와 완료 보고 기준의 원본이다. 언제 하는지는 `CLAUDE.md` 6절, 계층 설명은 `tests/README.md`, 테스트별 점검 항목은 계층 폴더의 `README.md`에 있다.

요청한 계층: $ARGUMENTS (비어 있으면 전체)

## 절차

1. **불변식 확인**: 이번 변경과 관련해 깨지면 안 되는 것을 한두 줄로 적는다.
   - **발행 차단**: 발행 버튼 클릭은 항상 두 겹(`publish_guard_js`와 `safe_click`)으로 막는다.
   - **협찬 배너**: `banner_ref`를 쓰면(`HEADLESS=false`) 다시 업로드하지 않고 클립보드 붙여넣기(`clipboard_paste`)로 원본 추적 `img src`를 유지한다. 배너는 `sponsored` 텍스트 표기를 대신하지 않는다.
   - **보안과 개인정보**: 비밀번호, 쿠키 값, 개인정보를 저장하거나 로그에 남기지 않는다. 네이버와 소셜 로그인 쿠키를 임의로 바꾸지 않는다.
   - **운영 안전**: 하루 임시저장 한도, `media.check_allowed()`, `print()` 금지, 폴더 `README.md` 동기화를 유지한다.
2. **실패 재현 확인**: 실사용 버그를 고쳤다면 아래 순서로 했는지 확인한다. 하지 않았으면 지금 만든다.
   1. 실패한 HTML이나 조건에서 개인정보, 쿠키, 토큰, 계정 ID를 지워 `tests/fixtures/`에 저장한다.
   2. `fixture_replay_test.py`나 `mcp_contract_test.py`에 검사를 추가하고, 고치기 전 코드에서 `FAIL`이 나오는지 확인한다.
   3. 코드를 고쳐 `PASS`로 바꾼다.
3. **실행**
   - 전체: `BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --write-report`
   - 한 계층만 요청받았을 때: `BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --layer <계층>`
   - 외부 사이트, DOM, 로그인을 바꿨으면 필요할 때 `--live`를 붙인다. 실제 사이트를 읽기만 한다.
   - 전체 실행은 4~5분 걸리므로 백그라운드로 돌린다. 계층 하나만 돌린 결과를 전체 테스트를 통과한 것처럼 보고하지 않는다.
4. **실패하면** 원인을 고치고 다시 실행한다. 테스트를 느슨하게 바꿔서 통과시키지 않는다. 하나라도 `FAIL`이면 완료 보고와 커밋을 하지 않는다. `[L4 Soft-Gate 알림]`은 사람이 확인할 항목이 남았다는 안내이며 실행을 막지 않는다.
5. **기록** (전체 실행 뒤): `tests/reports/README.md`의 작성법에 따라 `latest_report.md`와 `history.md`를 쓴다.
6. **보고**: PASS/FAIL/SKIP 수, 가짜 환경이라 확인하지 못한 것, 사람이 확인할 L4 항목을 알린다.

## 완료라고 보고하면 안 되는 경우

1. `mcp_contract_test`나 `fixture_replay_test`를 빼고 단위·Mock 테스트만 돌렸다.
2. 가짜 환경의 한계를 숨기고 "실환경에서도 100% 동작한다"고 단정했다.
3. `latest_report.md`와 `history.md`를 갱신하지 않았다.
4. 실환경 장애를 고치면서 재발을 막는 픽스처나 계약 테스트를 추가하지 않았다.

1번과 3번은 변경 등급에 따라 예외가 있다. 가벼움은 적용하지 않는다. 보통은 커밋 직전까지 미룰 수 있고, 그 전의 보고에는 "전체 테스트는 커밋 전에 실행"이라고 적는다.
