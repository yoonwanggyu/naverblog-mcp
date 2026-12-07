# `tests/mock_editor/` — 가짜 네이버 SmartEditor ONE 픽스처

`tests/integration/mock_editor_test.py`와 `tests/integration/draft_job_test.py`가 실제 네이버 계정에 접속하지 않고 SmartEditor ONE DOM 조작·발행 차단·배너 링크 부착을 검증할 수 있도록 만든 로컬 HTML 픽스처입니다.

## 파일 목록
- `index.html`: 네이버 블로그 글쓰기 진입점(`#mainFrame` iframe 래퍼) 모의 페이지
- `editor.html`: SmartEditor ONE 툴바, 문단, 사진·나란히·슬라이드·영상·지도·인용구·구분선·배너 링크 입력 팝업·발행/저장 버튼 모의 구현
- `uploaded.svg`: 로컬 업로드 테스트용 더미 SVG 이미지

## 동기화 규칙
- `src/naver_blog_writer/core/editor/selectors.py`나 `editor.py`에서 새 에디터 UI/셀렉터를 추가·변경할 때는 반드시 `editor.html`과 `docs/smarteditor_notes.md`도 함께 갱신합니다.
