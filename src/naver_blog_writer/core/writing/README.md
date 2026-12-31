# `core/writing/` — 글쓰기와 썸네일

글쓰기 기준을 모아 Gemini에게 원고를 맡기고 점검하는 폴더입니다. 썸네일 만들기도 여기에 있습니다.

## 글쓰기
- `style.py`: 기본 가이드, 개인 규칙, 내 글 스타일, 경향을 하나로 조립
- `formatting.py`: 문장 정리와 제목·협찬·말투 검사(`lint`)
- `writing_rules.py`: 판단 우선순위와 공통 작성 지침
- `writing_sources.py`: 글의 근거 자료와 사진 미리보기 모으기
- `writing_packet.py`: 자료를 하나로 확정(`packet_id`)
- `editorial_council.py`: Claude와 Gemini의 토의 진행
- `gemini_writer.py`: Gemini의 1·2차 집필
- `draft_review.py`: 원고의 치명·경미 문제 분류와 수정 범위 검사

## 썸네일
- `thumbnail_styles.py`: 디자인 목록과 후보 6안 추천
- `thumbnail_render.py`: 사진 배치, 글자, 비교 시트 그리기
- `thumbnail.py`: Canva에 넘길 설명, 사진 전달용 임시 주소, 완성본 내려받기

규칙: `.claude/rules/writing.md`, 썸네일의 외부 전송은 `.claude/rules/external-content.md`

## 글 토의 흐름 (Claude ↔ Gemini)
토의 기준, 최대 횟수, 답변 형식의 원본은 `editorial_council.py`입니다. 여기에는 전체 흐름과 이유만 적습니다.

1. **글 전략 토의**: 자료 수집 → `discuss_post_plan` → `discussion_status` → 합의안(`agreed_plan`)을 `prepare_writing_packet`에 전달 → Gemini 1차 집필
2. **원고 수정 토의**: 1차 원고 점검에서 문제가 나오면 `discuss_draft_revision` → 합의안(`revision_plan`)으로 `revise_gemini_draft` → Gemini 2차 집필

- **문장이 아니라 설계를 정합니다**: 키워드, 제목 방향, 도입, 소제목 흐름, 말투, 차별점을 합의하고 문장은 Gemini가 집필 단계에서 씁니다.
- **1회차에서 끝내는 것이 기본입니다**: Gemini가 합의하지 않았거나 Claude가 제안 일부를 근거를 들어 반박할 때만 2회차로 갑니다.
- **사진을 보내지 않는 이유**: 글의 방향은 글자 자료만으로 정할 수 있고, 사진을 빼면 응답이 빠르고 토큰이 적게 듭니다. 사진은 집필 단계에서 전달합니다.
- **`discussion_summary`는 보고용입니다**: 집필 자료와 본문에 넣지 않습니다.
