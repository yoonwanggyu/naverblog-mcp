# `tools/writing/` — Claude ↔ Gemini 4 Neon 토의 · 집필 파이프라인 MCP 도구 (7개)

`DRAFT_WRITER=gemini` 모드에서 자료 묶음(`packet_id`)을 확정하고, Claude와 **Gemini 4 Neon**이 마케팅·구성 토의 → **Gemini 4 Neon 1차 단독 집필** → 수정 토의 → **Gemini 4 Neon 2차 단독 집필**을 비동기 수행하도록 연결하는 MCP 도구 폴더입니다(토의는 공동 진행, 원고 집필 주체는 항상 Gemini 4 Neon 고정).

## 파일 목록 (파일 1개 = 도구 1개)

### 집필 전 마케팅 · 구성 토의 (2개)
- `discuss_post_plan.py`: `prepare_writing_packet` 직전 Claude의 초기 전략안과 텍스트 근거로 Gemini와 1~2라운드 마케팅·구성 토의 시작/조율(사진 미전달, 협찬 시 `proposal.is_sponsored=True`)
- `discussion_status.py`: 진행 중인 마케팅·수정 토의(`discussion_id`)의 상태와 결과 조회

### 자료 묶음 확정 · 1차 집필 조회 (3개)
- `prepare_writing_packet.py`: `Brief` 검증(협찬 시 `brief.is_sponsored=True`) 후 `packet_id` 자료 묶음을 고정하고, `gemini` 모드이면 백그라운드 1차 집필(`generation_id`)을 즉시 시작
- `read_writing_packet.py`: `claude` 모드(또는 Gemini 실패 폴백)에서 확정된 자료 묶음(`packet_id`)을 페이지 단위로 읽기
- `gemini_draft_status.py`: Gemini 1·2차 집필(`generation_id`) 진행 상태, 완성 원고, 서버 자동 점검 결과(`critical`/`minor`) 조회

### 1차 원고 수정 토의 · 2차 집필 (2개)
- `discuss_draft_revision.py`: 1차 원고의 서버 점검 결과를 두고 Claude ↔ Gemini 수정 토의(최대 2라운드, 텍스트 전용)
- `revise_gemini_draft.py`: 수정 토의 합의안(`revision_plan`)을 바탕으로 Gemini 2차 집필 백그라운드 작업 시작

## 이 폴더만의 규칙
- 80초 타임아웃 방지를 위해 오래 걸리는 토의·집필은 즉시 ID를 반환하고 `*_status(..., wait_seconds=45)`로 조회합니다.
- `tools/writing/` 내부에서 핵심 로직을 import할 때는 자신과 이름이 겹치지 않도록 반드시 절대 import(`from naver_blog_writer.core.writing import ...`)를 사용합니다.
- 도구 추가·변경 시 `tools/__init__.py`와 상위 [`tools/README.md`](../README.md)를 함께 갱신합니다.
