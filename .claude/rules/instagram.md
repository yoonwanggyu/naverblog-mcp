---
paths:
  - "src/naver_blog_writer/core/instagram/**"
  - "src/naver_blog_writer/tools/instagram/**"
  - "src/naver_blog_writer/prompts/insta.py"
  - "style/instagram_style.md"
---

# 인스타 규칙

- **업로드하지 않는다**: 사용자가 요청할 때만 만들고, 결과는 `인스타/<장소(날짜)>/_insta_ready/`에 저장한다. 업로드는 사용자가 휴대폰에서 한다.
- **렌더 브라우저 예외**: `render.py`만 `browser_session()` 대신 로컬 HTML 전용 비영구 headless Chromium을 쓴다. 네이버 프로필과 쿠키를 쓰지 않고, 가상 호스트 `https://nbw-render.invalid/` 외의 모든 요청과 서비스 워커를 막는다. 이 격리를 풀지 않는다.
- **원본 사진**은 읽기만 한다. 20장을 넘으면 임의로 줄이지 않고 사용자에게 묻는다.
- **거부 시 보존**: 입력 오류는 저장 전에 `ValueError`로 거부하고 기존 `_insta_ready`를 그대로 둔다.
- **해시태그**는 정확히 5개(상호, 지역, 카테고리, 니치, 브랜드)다.
- **디자인**은 5개 패밀리를 최근 3개 게시물과 겹치지 않게 돌려 쓴다. 패밀리를 추가하면 `styles.py`, `render.py`(`photo_boxes`, CSS, HTML), `style/instagram_style.md` 2절, `tests/unit/instagram_test.py`를 함께 고친다.
- **캡션**은 원칙상 Gemini 4 Neon이 쓰지만, 지금은 Gemini 사용량 문제로 Claude가 써서 시험한다(`prompts/insta.py`).
- **폰트**(`fonts/`): 재배포할 수 있는 라이선스(OFL 등)의 `.woff2`만 라이선스 파일과 함께 둔다. 명조와 손글씨는 macOS 시스템 폰트를 `local()`로 쓴다.
- 도구를 바꾸면 `server.py` `INSTRUCTIONS` 9)와 `prompts/insta.py`도 고친다.
