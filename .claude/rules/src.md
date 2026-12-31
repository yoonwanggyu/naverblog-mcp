---
paths:
  - "src/**/*.py"
---

# 파이썬 코드 규칙

폴더를 고르는 법과 의존성 방향은 `CLAUDE.md` 3·4절에 있다.

- **import**: `core/` 하위 패키지끼리, 그리고 `core/`·`tools/`·`youtube/` 사이는 이름이 겹치므로 절대 import를 쓴다(`from naver_blog_writer.core.<분류> import ...`, `from naver_blog_writer.youtube import ...`). `editor.py`는 `from naver_blog_writer.core.editor import editor`로 부른다.
- **`core/writing/`과 `youtube/` 사이의 예외**: `style.py → youtube.guide`, `youtube/{guide,sync_job}.py → core.writing.formatting`, `editorial_council.py ↔ youtube/` 지연 import만 허용한다.
- **`__init__.py`**: `core/{editor,analysis,writing,instagram}/`은 순환 import를 막기 위해 빈 파일로 둔다.
- **비동기**: 파일, 이미지, ffmpeg, 디스크 I/O는 `asyncio.to_thread`로 부른다.
- **브라우저**: `core.editor.browser.browser_session()`만 쓴다. 유일한 예외는 `core/instagram/render.py`다(`.claude/rules/instagram.md`).
- **저장**: 이력과 DB는 임시 파일에 쓴 뒤 `os.replace`로 바꾼다.
- **경로**: 한글 경로는 NFC로 정규화한 뒤 비교한다.
- **플랫폼 차이**: macOS `Meta+ArrowRight`와 `End`처럼 다른 것은 코드에서 나눈다.
- **언어**: 사용자에게 보이는 글은 한국어, 식별자와 로그 키는 영어로 쓴다.
- **로그**: `logging`(stderr와 `server.log`)만 쓴다. `print()`는 `login_cli.py`만 쓸 수 있다.
- **README**: 파일을 추가, 이동, 삭제하면 그 폴더 `README.md`의 목록도 고친다.
