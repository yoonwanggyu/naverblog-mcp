# `agents/peer_review/` — 상호 코드 리뷰 (Claude ↔ Gemini)

로직·도구·프롬프트·테스트 변경 시 작업 에이전트(Driver)가 반대편 에이전트(Reviewer)에게 설계(Plan)와 구현(Diff) 리뷰를 받는 규약과 실행 도구가 있는 폴더입니다.

## 구성
- [`code_peer_review.md`](./code_peer_review.md): 역할 분리(Driver/Reviewer), 1~2라운드 동적 종료 기준, 4대 시니어 체크리스트, JSON 출력 스키마, 실패 Fallback 규약
- [`scripts/`](./scripts/README.md): 반대편 에이전트(`claude` 또는 `agy`)를 읽기 전용으로 호출하는 공용 CLI (`peer_review.py`)
