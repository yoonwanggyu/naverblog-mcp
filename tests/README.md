# `tests/` — 로컬 회귀 테스트 (10종) · 수동 라이브 테스트 · 가짜 에디터

실제 네이버 계정에 임시저장을 쌓지 않고 전체 기능과 안전 가드를 검증하는 테스트 모음입니다.

## 자동 회귀 테스트 10종 (코드 변경 후 필수 전체 통과)
- `formatting_test.py`: 본문 한 줄 한 호흡 정리, 제목·협찬·배너 위치·AI 티·키워드 스터핑 `lint`, `draft_review`
- `archive_test.py`: 최근 글 겹침 경고, 치명/경미 분류, Claude 수정 범위(`critical_edits`) 검증 (18항목)
- `folders_test.py`: Google Drive 폴더 검색, 오타 비교, EXIF 촬영시각순 정렬, 카메라 컷 분류 (35항목)
- `youtube_guide_test.py`: 유튜브 `/videos` 수집, Map-Reduce 압축, `style/` 경로 격리·렌더링 (47항목)
- `gemini_writer_test.py`: Claude↔Gemini 마케팅/유튜브 토의, 1·2차 집필, 32개 도구 등록·순서 검증
- `peer_review_test.py`: `agents/peer_review/scripts/peer_review.py` 1~2R 동적 핑퐁·Fallback 검증 (10항목)
- `place_blog_test.py`: 네이버 지도 장소 검색, 내 글 분석, 같은 장소/협찬 리뷰, 최근 30일 경향 (46항목, Chrome 필요)
- `sponsor_banner_test.py`: 협찬 배너 DOM 추출, SSRF/리다이렉트 차단, 6개 사이트 로그인 프리셋, 소셜 OAuth 세션 쿠키 영구화·회전·격리, 캐시·패킷 연동 (39항목, Chrome 필요)
- `mock_editor_test.py`: [`mock_editor/`](./mock_editor/README.md) 기반 SmartEditor ONE 입력, 발행 이중 차단, 협찬·배너 가드 (Chrome 필요)
- `draft_job_test.py`: stdio MCP 비동기 임시저장 접수·조회·서버 재시작 미확인 복구·하루 한도 (Chrome 필요)

## 수동 라이브 테스트 (CI/자동 회귀 제외)
- `gemini_image_live_test.py`: `--live` 인자로 직접 실행할 때만 실제 Gemini에 가상 메뉴판 이미지를 보내 OCR → 문안 → `dry_run`을 점검

## 하위 폴더
- [`mock_editor/`](./mock_editor/README.md): 로컬 Chrome 테스트용 가짜 네이버 SmartEditor ONE HTML·이미지 픽스처

## 실행 규칙
- 모든 자동 테스트는 `NBW_NO_DOTENV=1` + 임시 `NBW_HOME`/`YOUTUBE_GUIDE_DIR`로 실제 사용자 프로필과 `style/`을 격리합니다.
- Chrome이 필요한 4개 테스트(`place_blog`, `sponsor_banner`, `mock_editor`, `draft_job`)는 `BROWSER_CHANNEL=chrome`과 함께 실행합니다(상세 명령은 루트 [`CLAUDE.md`](../CLAUDE.md) 6절 참조).
