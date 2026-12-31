# `tools/writing/` — 토의와 집필

Claude와 Gemini가 토의하고, Gemini가 1·2차 원고를 쓰게 하는 도구입니다. 아래 순서로 씁니다.

## 파일
- `discuss_post_plan.py`: 쓰기 전 전략 토의 시작
- `discussion_status.py`: 토의 결과 확인
- `prepare_writing_packet.py`: 자료를 확정하고 1차 집필 시작
- `read_writing_packet.py`: Claude가 직접 쓸 때 자료 읽기
- `gemini_draft_status.py`: 원고와 자동 점검 결과 확인
- `discuss_draft_revision.py`: 1차 원고 수정 토의
- `revise_gemini_draft.py`: 2차 집필 시작

규칙: `.claude/rules/tools.md`
