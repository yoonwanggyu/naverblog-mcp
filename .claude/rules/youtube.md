---
paths:
  - "src/naver_blog_writer/youtube/**"
  - "src/naver_blog_writer/tools/youtube/**"
  - "src/naver_blog_writer/prompts/sync_youtube.py"
  - "style/youtube_guide.md"
  - "style/youtube_issues.md"
---

# 유튜브 규칙

- 수집, 자막 처리, 가이드 만들기는 `youtube/`에 두고, MCP 도구는 `tools/youtube/`에 둔다.
- `style/youtube_guide.md`(글쓰기에 들어감, 최대 20개)와 `style/youtube_issues.md`(열람용, 최대 12개)는 `/sync-youtube`가 만든다. 손으로 고치지 않는다.
- 기본(`mode="auto"`)에서는 미처리 영상이 11편 이상이고 Gemini 토의가 켜져 있으면 백그라운드 Map-Reduce로, 아니면 바로 처리한다. 토의는 최대 3회차다.
- 테스트할 때는 `YOUTUBE_GUIDE_DIR=<임시폴더>`로 나눠 실제 `style/` 파일을 덮어쓰지 않는다.
