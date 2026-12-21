# `docs/` — 운영 노트 · 아키텍처 다이어그램

실제 네이버 SmartEditor ONE 운영 중 확인된 DOM 함정과 루트 `README.md`에서 참조하는 시각 자료를 보관하는 폴더입니다.

## 구성
- [`smarteditor_notes.md`](./smarteditor_notes.md): SmartEditor ONE DOM 구조, 팝업·업로드·나란히·슬라이드·동영상·지도·배너 링크 입력 시 실제 확인된 함정과 대응 원칙
- [`images/`](./images/README.md): 루트 `README.md`에 삽입된 아키텍처·블로그 작성 흐름·유튜브 동기화·인스타 게시물·에이전트 오케스트레이션·무결성 테스트 PNG 다이어그램 (6개)

## 유지보수 규칙
- `src/naver_blog_writer/core/editor/editor.py` 또는 `selectors.py`를 수정하기 전 반드시 `smarteditor_notes.md`를 먼저 읽고, 실제 에디터 DOM이 바뀌면 이 문서와 `tests/mock_editor/`를 함께 갱신합니다.
