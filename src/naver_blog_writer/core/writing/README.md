# `core/writing/` — 스타일 · 포맷 · 토의 · Gemini 4 Neon 집필 · 썸네일 (11개)

스타일 가이드 조립, 본문 포맷·린트, 작성 지침, 자료 묶음 확정, Claude↔Gemini 4 Neon 상호 토의와 **Gemini 4 Neon 1·2차 고정 집필**·점검, Canva MCP 썸네일 시각 비교 시트·일회용 터널·최종 검토 게이트·`썸네일/` 폴더 저장을 담당하는 폴더입니다.

## 파일 목록
- `style.py`: `style/default.md` + 부록 B + 10절 + 부록 C(`style/youtube_guide.md`) + 11절 조립 및 `load_coordinator_digest()` 경량 조율 요약 생성
- `formatting.py`: 한 줄 한 호흡 정리, `fill` 렌더링, 협찬(3단 파이프 순수 키워드 조합·`TITLE_HOOK_TAIL`) vs 비협찬(앞배치 키워드+실경험 후킹) 이원화 제목·협찬(`SPONSOR_PREFIX`, `sponsor_self_paid_title`)·말투·AI 티·사진 캡션(`CAPTION_NARRATION`)·키워드 스터핑 `lint`
- `writing_rules.py`: `PRIORITIES`, `COPY_RULES`, `GEMINI_HANDOFF` 공통 작성 지침(협찬/비협찬 제목 이원화·검색 결과 보고·비협찬 실경험 되묻기 포함)
- `writing_sources.py`: `writing_ref`별 사진·영상 미리보기 JPEG 및 근거 자료 수집소
- `writing_packet.py`: `Brief` 검증(`is_sponsored`·`title_mode` 포함), `packet_id` 자료 묶음 고정(12MiB/512KiB·`is_sponsored`), 페이지 읽기
- `editorial_council.py`: Claude ↔ Gemini 토의 상태 머신(`plan`·`revision` 2R, `youtube` 3R, 텍스트 전용, `is_sponsored`·`title_mode` 분기)
- `gemini_writer.py`: **Gemini 4 Neon** 1·2차 백그라운드 단독 집필 및 응답 JSON 블록 조립
- `draft_review.py`: Gemini 4 Neon 원고 치명/경미 자동 분류 및 Claude 수정 범위(`critical_edits`) 검증
- `thumbnail_styles.py`: 선호 17종(`ref_05`~`ref_41`) + 역동/이모지/다중사진 6종(`dyn_*`) + 조합 리믹스 12종(`remix_*`) 카탈로그, 반반(선호 3 + 역동/조합 3 · 다중사진 2~3안 · 아키타입 분산) 6안 추천 엔진, `style_history.json` 로테이션
- `thumbnail_render.py`: 로컬 Pillow 다중 사진 레이아웃(좌우/상하 2분할·3분할·4분할·원형 인셋·폴라로이드 겹침), macOS 컬러 이모지(`Apple Color Emoji.ttc` 고정 스트라이크 + 벡터 폴백), 테이프/스탬프/말풍선/화살표/별점 데코, 6안(3×2) 및 10안(5×2) 외부 레퍼런스 비교 시트 렌더링
- `thumbnail.py`: 썸네일 기획 파사드 · 1~3개 복수 Canva 브리프(분리 편집 레이어 · 레퍼런스 재현) · 단일 `cloudflared` 터널 다중 192비트 난수 경로(내 사진 2~4장 개별 원본 에셋 업로드 · `HEAD 200` 도달성 검증 · 좀비 재사용 차단) · Canva 공식 도메인/SSRF+NAT64 검증 다운로드 및 `<글 폴더>/썸네일/` 원자 저장

## 이 폴더만의 세부 규칙
- `writing_rules.py`의 판단 우선순위나 작성 지침을 바꾸면 `style/default.md`, `server.py` `INSTRUCTIONS`, `prompts/write.py`를 반드시 함께 동기화합니다.
- `tools/`에서 이 폴더를 참조할 때는 `tools/writing/`과 혼동되지 않게 절대 import(`from naver_blog_writer.core.writing import ...`)를 사용합니다.
- `editorial_council.py`의 토의 단계에는 사진 JPEG 바이트를 전달하지 않고(텍스트 전용), `writing_packet.py`에서 경로·URL 유입을 차단합니다.
- 이 폴더의 `__init__.py`는 빈 파일로 유지합니다.

## 글 토의 흐름 (Claude ↔ Gemini)
토의 기준, 최대 횟수, 답변 형식의 원본은 `editorial_council.py`입니다. 여기에는 전체 흐름과 이유만 적습니다.

1. **글 전략 토의**: 자료 수집 → `discuss_post_plan` → `discussion_status` → 합의안(`agreed_plan`)을 `prepare_writing_packet`에 전달 → Gemini 1차 집필
2. **원고 수정 토의**: 1차 원고 점검에서 문제가 나오면 `discuss_draft_revision` → 합의안(`revision_plan`)으로 `revise_gemini_draft` → Gemini 2차 집필

- **문장이 아니라 설계를 정합니다**: 키워드, 제목 방향, 도입, 소제목 흐름, 말투, 차별점을 합의하고 문장은 Gemini가 집필 단계에서 씁니다.
- **1회차에서 끝내는 것이 기본입니다**: Gemini가 합의하지 않았거나 Claude가 제안 일부를 근거를 들어 반박할 때만 2회차로 갑니다.
- **사진을 보내지 않는 이유**: 글의 방향은 글자 자료만으로 정할 수 있고, 사진을 빼면 응답이 빠르고 토큰이 적게 듭니다. 사진은 집필 단계에서 전달합니다.
- **`discussion_summary`는 보고용입니다**: 집필 자료와 본문에 넣지 않습니다.
