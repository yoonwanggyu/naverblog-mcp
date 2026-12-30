# `tests/unit/` — L1 단위 테스트 (8종)

외부 네트워크·브라우저·실제 계정 없이 수 초 안에 **개별 모듈의 순수 로직과 불변식**을 검증하는 1단계 테스트 폴더입니다.

## 파일 목록
- `formatting_test.py`: 본문 한 줄 한 호흡 정리, 제목·협찬·배너 위치·AI 티·사진 캡션(`CAPTION_NARRATION`)·키워드 스터핑 `lint`, `draft_review`
- `archive_test.py`: 최근 글 겹침 경고, 치명/경미 분류, Claude 수정 범위(`critical_edits`) 검증
- `folders_test.py`: Google Drive 폴더 검색, 오타 비교, EXIF 촬영시각순 정렬, 카메라 컷 분류
- `peer_review_test.py`: `.claude/skills/peer-review/scripts/peer_review.py` 1~2라운드 동적 핑퐁·기본 독립 세션 `gemini-4-neon-high` 고정·리뷰어 가이드 전달·Claude 전환(`--model`·`--effort`)·토큰 원장 기록 검증
- `thumbnail_test.py`: 썸네일 7종 스타일 매핑, 경로·문구 검증, GPS/EXIF 제거, Canva 공식 도메인 화이트리스트·SSRF 차단
- `search_keywords_test.py`: 네이버 키워드 10~15개 검증, 24시간 원자적 캐시, 25KiB 바이트 상한 압축, CAPTCHA/403/429 차단 감지, `archive.copied_lines` AI 인용 스니펫 한정 표절 차단
- `instagram_test.py`: 인스타 디자인 5종 로테이션·reroll, 해시태그 정확히 5개(역할·형식·중복·NFC), 캡션 린트(본문 해시태그·협찬 앞 두 줄·내돈내산·과장 경고), 슬라이드 제한, 사진 상자 경계, 스크림, HTML 이스케이프·외부 URL 없음, NFD `인스타` 루트·폴더/사진 경로 제한, `skip_underscore`, `_insta_ready_이전` 교체 저장·이력
- `telemetry_test.py`: 토큰 사용량 원장(`token_ledger.jsonl`) 자동 계측·512px 비전 추정·45초 롱폴링·`MCP_TOOL_PROFILE`·`get_style_guide` 컨텍스트 격리 검증

## 실행 방법
```bash
uv run python tests/run_integrity.py --layer unit
```
