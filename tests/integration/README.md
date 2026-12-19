# `tests/integration/` — L2 통합 테스트 (10종)

여러 `core/`·`tools/`·`youtube/` 모듈을 **로컬 Mock 서버·가짜 에디터(`tests/mock_editor/`)·실제 Chrome(격리 프로필)·stdio MCP 프로토콜**과 연결해 흐름 전체를 검증하는 2단계 테스트 폴더입니다.

## 파일 목록
- `youtube_guide_test.py`: 유튜브 `/videos` 수집, Map-Reduce 압축, `style/` 경로 격리·렌더링
- `gemini_writer_test.py`: Claude↔Gemini 마케팅/유튜브 토의, 1·2차 집필, 39개 도구 등록·순서 검증
- `thumbnail_flow_test.py`: `plan_thumbnail` 반반 6안·복수 시안 브리프, `OneShotImageServer` 다중 경로 개별 에셋·쿼터·404/410, `import_canva_thumbnail` 리다이렉트 SSRF 차단·원자 저장, `write_post(dry_run)`·`check_setup` 연동
- `thumbnail_refs_test.py`: `discover_thumbnail_refs` 네이버 SERP 10개 수집·5×2 시트·NFD `'썸네일 예시'` 순번 저장·GPS 제거·CAPTCHA/SSRF 차단 (Chrome 필요)
- `instagram_render_test.py`: `plan_instagram_post` 폴더 찾기·후보 3안 비교 시트·reroll·최근 디자인 회피, `render_instagram_post` 실제 비영구 headless Chromium 렌더·1080×1350/1440·EXIF/GPS 제거·`caption.txt` 해시태그 5개·`_insta_ready_이전` 보관·거부 시 기존본 유지, 주입된 외부 요청 차단 (Chrome 필요)
- `place_blog_test.py`: 네이버 지도 장소 검색, 내 글 분석, 같은 장소/협찬 리뷰(`section_expressions` 포함), 최근 30일 경향 (Chrome 필요)
- `search_keywords_flow_test.py`: 네이버 키워드 10개+ 비동기 접수·폴링, 100% 캐시 Chrome 미실행 빠른 경로, 브라우저 점유 `ProfileBusyError`, CAPTCHA 즉시 중단, `guide_ref` 만료 내성 (Chrome 필요)
- `sponsor_banner_test.py`: 협찬 배너 DOM 추출, SSRF/리다이렉트 차단, 6개 사이트 로그인 프리셋, 소셜(OAuth) 세션 쿠키 영구화·회전·격리, 캐시·패킷 연동 (Chrome 필요)
- `mock_editor_test.py`: 가짜 SmartEditor ONE 입력, 발행 이중 차단, 협찬·배너 가드 (Chrome 필요)
- `draft_job_test.py`: stdio MCP 비동기 임시저장 접수·조회·서버 재시작 미확인 복구·하루 한도 (Chrome 필요)

## 실행 방법
```bash
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --layer integration
```
