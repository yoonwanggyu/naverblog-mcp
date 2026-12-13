# `core/writing/` — 스타일 · 포맷 · 토의 · Gemini 4 Neon 집필 · 썸네일 (9개)

스타일 가이드 조립, 본문 포맷·린트, 작성 지침, 자료 묶음 확정, Claude↔Gemini 4 Neon 상호 토의와 **Gemini 4 Neon 1·2차 고정 집필**·점검, Canva MCP 썸네일 시각 비교 시트·일회용 터널·최종 검토 게이트·`썸네일/` 폴더 저장을 담당하는 폴더입니다.

## 파일 목록
- `style.py`: `style/default.md` + 부록 B + 10절 + 부록 C(`style/youtube_guide.md`) + 11절 조립 및 `load_coordinator_digest()` 경량 조율 요약 생성
- `formatting.py`: 한 줄 한 호흡 정리, `fill` 렌더링, 제목·협찬(`SPONSOR_PREFIX`, `sponsor_self_paid_title`)·말투·AI 티·사진 캡션(`CAPTION_NARRATION`)·키워드 스터핑 `lint`
- `writing_rules.py`: `PRIORITIES`, `COPY_RULES`, `GEMINI_HANDOFF` 공통 작성 지침
- `writing_sources.py`: `writing_ref`별 사진·영상 미리보기 JPEG 및 근거 자료 수집소
- `writing_packet.py`: `Brief` 검증, `packet_id` 자료 묶음 고정(12MiB/512KiB·`is_sponsored`), 페이지 읽기
- `editorial_council.py`: Claude ↔ Gemini 토의 상태 머신(`plan`·`revision` 2R, `youtube` 3R, 텍스트 전용)
- `gemini_writer.py`: **Gemini 4 Neon** 1·2차 백그라운드 단독 집필 및 응답 JSON 블록 조립
- `draft_review.py`: Gemini 4 Neon 원고 치명/경미 자동 분류 및 Claude 수정 범위(`critical_edits`) 검증
- `thumbnail.py`: 구글 드라이브 예시 기반 선호 17종(`ref_05`~`ref_41`) + 요소 조합 오리지널 12종(`remix_*`) 카탈로그·6안(선호 4 + 조합 2, 폴더 사진 자동 선별 분할 1안 포함) 추천·`style_history.json` 자동 로테이션 및 `reroll` 재추천·다중 폰트/조합형 시각 비교 시트 렌더링 및 macOS 미리보기 오픈·Canva 1080×1080 브리프·`cloudflared` 일회용 GPS 제거 HTTPS 업로드 터널(확인된 분할 배경 1장 합성 포함, 미설치 시 수동 드래그 폴백)·Canva 공식 도메인 화이트리스트·SSRF·Pillow 검증 및 해당 글 폴더 내 `썸네일/` 하위 폴더 자동 저장 통일

## 이 폴더만의 세부 규칙
- `writing_rules.py`의 판단 우선순위나 작성 지침을 바꾸면 `style/default.md`, `server.py` `INSTRUCTIONS`, `prompts/write.py`를 반드시 함께 동기화합니다.
- `tools/`에서 이 폴더를 참조할 때는 `tools/writing/`과 혼동되지 않게 절대 import(`from naver_blog_writer.core.writing import ...`)를 사용합니다.
- `editorial_council.py`의 토의 단계에는 사진 JPEG 바이트를 전달하지 않고(텍스트 전용), `writing_packet.py`에서 경로·URL 유입을 차단합니다.
- 이 폴더의 `__init__.py`는 빈 파일로 유지합니다.
