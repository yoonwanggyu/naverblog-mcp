# `core/editor/` — 네이버 브라우저 · 에디터 · 임시저장 (6개)

네이버 블로그 Chrome 세션, 발행 이중 차단 가드, SmartEditor ONE DOM 조작, 비동기 임시저장 작업과 겹침 기록을 담당하는 폴더입니다.

## 파일 목록
- `browser.py`: Playwright 영구 Chrome 세션(`browser_session`), 브라우저 점유 확인(`is_busy`), 발행 버튼 페이지 수준 가드(`publish_guard_js`), 네이버·외부 체험단 사이트(단일/다중 탭 일괄) 수동 로그인 창, 소셜(네이버·카카오 등) OAuth 로그인의 세션 전용 쿠키 영구화(`promote_session_cookies`, `SITE_SESSION_COOKIE_TTL_SEC=14일`·네이버/소셜 도메인 제외; 사이트 서버가 자체적으로 세션을 만료시키면 기존 `needs_login` 흐름으로 재로그인)
- `editor.py`: SmartEditor ONE 블록 입력(텍스트·사진·나란히·슬라이드·영상·지도·링크·인용구·협찬 배너), `safe_click()`, 텍스트 검증, 임시저장
- `selectors.py`: SmartEditor ONE CSS 셀렉터 및 버튼 문구 단일 원본
- `draft_jobs.py`: 80초 타임아웃 방지를 위한 비동기 임시저장 접수·진행 상태·재시작 복구
- `history.py`: 하루 임시저장 한도(`DAILY_DRAFT_LIMIT`) 및 중복 저장 기록(원자적 파일 쓰기)
- `archive.py`: 최근 글 기록 보관 및 내 글·타인 리뷰 겹침 경고 검사(AI 브리핑 인용 스니펫은 `copied_lines()` 85% 표절 차단에만 한정)

## 이 폴더만의 세부 규칙
- **`editor.py` 또는 `selectors.py` 수정 전 반드시 `docs/smarteditor_notes.md`를 먼저 읽습니다.**
- 셀렉터는 반드시 `selectors.py`에만 두고, 클릭은 `editor.safe_click()`만 사용하며, 발행 버튼 이중 차단 가드는 절대 제거·우회하지 않습니다.
- 실제 네이버 에디터 DOM이 바뀌면 `selectors.py`·`tests/mock_editor/`·`docs/smarteditor_notes.md`를 함께 갱신합니다.
- 이 폴더의 `__init__.py`는 빈 파일로 유지하고, `editor.py`를 외부에서 부를 때는 `from naver_blog_writer.core.editor import editor`로 통일합니다.
