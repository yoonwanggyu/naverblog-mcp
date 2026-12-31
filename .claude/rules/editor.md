---
paths:
  - "src/naver_blog_writer/core/editor/**"
  - "src/naver_blog_writer/tools/blog/write_post.py"
  - "tests/mock_editor/**"
  - "docs/smarteditor_notes.md"
---

# 네이버 에디터 규칙

- `editor.py`나 `selectors.py`를 고치기 전에 `docs/smarteditor_notes.md`를 읽는다.
- **발행 차단**: `browser.py`의 가드 스크립트(`publish_guard_js`)와 `editor.py`의 `safe_click()` 두 겹을 제거하거나 우회하지 않는다.
- **셀렉터**는 `selectors.py`에만 둔다.
- **클릭**은 항상 `editor.safe_click()`으로 한다. 고정 좌표 클릭과 추측으로 다른 동작을 시도하는 것은 금지한다.
- **검증**은 저장 직전에 본문 전체를 한 번 대조한다. 스크린샷으로 검증하거나 자동으로 다시 시도하지 않는다. 실패 스크린샷은 디스크에 저장하고 `RETURN_ERROR_SCREENSHOT=true`일 때만 돌려준다.
- **성공 보고**는 저장 완료 신호(알림, 저장 글 수, 응답)를 확인한 뒤에만 한다. 확인하지 못한 저장도 하루 한도와 중복 방지에 센다.
- **함께 고칠 것**: 에디터 화면이나 셀렉터가 바뀌면 `selectors.py`, `tests/mock_editor/editor.html`, `docs/smarteditor_notes.md`를 같이 고친다.
