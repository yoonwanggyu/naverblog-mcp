# `agents/peer_review/scripts/` — 상호 코드 리뷰 CLI

## 파일 목록
- `peer_review.py`: `code_peer_review.md` 규약에 따라 `--reviewer auto|gemini|claude`(코드 기본값 `PIN_GEMINI_REVIEWER=False`로 독립 세션 `claude-opus-5-5` effort `medium`, `CLAUDE_MODEL`·`CLAUDE_EFFORT`로 재정의, 소진 시 `gemini-4-neon-high` 폴백), `--mode plan|diff`, `--round 1|2` 옵션으로 리뷰어 에이전트를 읽기 전용 호출하고 JSON 스키마를 검증하는 CLI 스크립트

## 특징 및 규칙
- `src/naver_blog_writer/` 수정 중에도 독립 실행되도록 해당 패키지를 import하지 않습니다.
- Reviewer 프로세스는 파일 수정·명령 실행 권한을 모두 차단한 읽기 전용 모드로 실행합니다.
- 회귀 테스트는 [`tests/unit/peer_review_test.py`](../../../tests/unit/peer_review_test.py)에서 검증합니다.
