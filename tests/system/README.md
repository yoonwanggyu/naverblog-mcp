# `tests/system/` — L3 시스템 · 무결성 테스트 (3종)

단위·Mock 테스트(L1~L2)만 통과했을 때 발생하는 **실사용(Claude Desktop·실제 웹사이트)과의 괴리**를 잡기 위한 3단계 무결성 테스트 폴더입니다.

## 파일 목록
- `mcp_contract_test.py`: **MCP 계약·구조·보안 불변식 검증** — LLM(Claude Desktop)이 도구 설명·`INSTRUCTIONS`·프롬프트만 읽고 오해하지 않도록 핵심 계약을 자동 점검하고, `print()` 금지·계층 분리·발행 가드·전 폴더 `README.md` 존재 여부, `.claude/` hook의 실제 차단 동작을 확인
- `fixture_replay_test.py`: **실환경 실패 DOM 재현 회귀 검증** — 실제 운영 중 실패한 웹사이트 DOM을 익명화한 [`tests/fixtures/`](../fixtures/README.md)로 재현해 같은 장애가 다시는 재발하지 않도록 차단 (Chrome 필요)
- `live_readonly_smoke.py`: **실환경 읽기 전용 스모크 (`--live` 명시 실행 전용)** — 실제 계정 쓰기·발행 없이 격리된 Chrome으로 주요 체험단 7개 사이트 로그인 페이지 도달성과 발행 가드 오탐 0건, 그리고 `cloudflared` 일회용 HTTPS 터널 실수신·404·프로세스 정상 종료를 점검

## 실행 방법
```bash
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --layer system
# 실환경 읽기 전용 스모크까지 포함
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --layer system --live
```
