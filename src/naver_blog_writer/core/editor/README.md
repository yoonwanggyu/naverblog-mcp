# `core/editor/` — 네이버 에디터 조작과 임시저장

Chrome으로 네이버 에디터에 글을 넣고 임시저장하는 폴더입니다. 발행 버튼은 두 겹으로 막혀 있습니다.

## 파일
- `browser.py`: Chrome 세션, 로그인 창, 페이지 수준의 발행 차단
- `editor.py`: 글, 사진, 지도, 링크 입력과 `safe_click()`, 본문 대조, 임시저장
- `selectors.py`: 에디터 화면의 CSS 셀렉터와 버튼 문구
- `draft_jobs.py`: 임시저장을 백그라운드로 접수하고 상태를 알림
- `history.py`: 하루 임시저장 한도와 중복 저장 기록
- `archive.py`: 최근 글 보관과 겹침 검사

규칙: `.claude/rules/editor.md`
