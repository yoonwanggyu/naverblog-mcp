# Agent Workspace Rules (`naverblog-mcp`)

이 저장소에서 작업하는 모든 코딩 에이전트(Gemini/Antigravity, Claude Code 등)는 아래 문서를 기준으로 동작한다.

1. **프로젝트 구조·코딩 규칙·절대 규칙·테스트 명령**: `CLAUDE.md`
2. **코드 작업 시 상호 코드 리뷰(Peer Review) 절차**: `code_peer_review.md`
   - 로직·도구·프롬프트·테스트를 변경할 때는 `scripts/peer_review.py`로 반대편 에이전트를 읽기 전용 리뷰어로 호출한다.
   - Gemini(Antigravity)가 작업(Driver)할 때: `uv run python scripts/peer_review.py --reviewer claude --mode plan|diff --round 1|2 ...`
   - Claude Code가 작업(Driver)할 때: `uv run python scripts/peer_review.py --reviewer gemini --mode plan|diff --round 1|2 ...`
3. **블로그 글쓰기 전 마케팅 토의 규약**: `write_method_discussion.md`
