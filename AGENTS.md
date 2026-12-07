# Agent Workspace Rules (`naverblog-mcp`)

이 저장소에서 작업하는 모든 코딩 에이전트(Antigravity/Gemini, Claude Code 등)는 루트의 `CLAUDE.md`를 단일 규칙 원본으로 읽고 따릅니다.

- 프로젝트 구조·`src/` 분리 규칙·절대 규칙·테스트 명령: `CLAUDE.md`
- V-모델 무결성 테스트 규약 및 통합 실행기: `tests/TESTING_POLICY.md` · `tests/run_integrity.py`
- 검증 결과 리포트 및 누적 이력(사람 최종 점검용): `tests/reports/latest_report.md` · `tests/reports/history.md`
- 상호 코드 리뷰 규약 및 실행 CLI: `agents/peer_review/code_peer_review.md` · `agents/peer_review/scripts/peer_review.py`
- 블로그 글쓰기 전 마케팅 토의 규약: `agents/writing_discussion/write_method_discussion.md`
