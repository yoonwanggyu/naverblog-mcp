---
paths:
  - "src/naver_blog_writer/tools/**"
  - "src/naver_blog_writer/prompts/**"
  - "src/naver_blog_writer/server.py"
---

# MCP 도구와 프롬프트 규칙

## 파일
- 파일 1개 = 도구 1개, 파일명 = 함수명 = 도구명. `ANNOTATIONS = ToolAnnotations(...)`를 정의하고 `tools/__init__.py`의 `TOOLS`에 등록한다. 어느 프로필(`config.MCP_TOOL_PROFILE`: `full`, `blog`, `youtube`)에 보일지도 확인한다.
- 프롬프트도 파일 1개 = 프롬프트 1개, 파일명 = 함수명이다. `prompts/__init__.py`가 프로필에 따라 등록한다.
- 핵심 로직은 `core/`나 `youtube/`에 두고, 도구에서는 입력 검증, 흐름, 반환 형식만 다룬다.

## 작성 기준
- docstring은 한국어로 언제 쓰는지와 주의점을 2~5줄로 적는다. Claude는 이 설명만 보고 도구를 고른다.
- 입력 검증 실패는 `ValueError`, 브라우저 작업 실패는 `FAILED ...` 문자열로 돌려준다.
- 이미지는 `mcp.server.fastmcp.Image`로 한 번에 최대 10장, 긴 변 512px로 돌려준다. 글자를 읽어야 하는 1~2장만 1024px로 한다.
- 오래 걸리는 도구는 `ctx.report_progress`로 진행을 알린다.
- 사용자를 기다리는 도구(로그인)는 호출을 붙잡지 않는다. 창만 연 뒤 돌려주고 상태 도구로 확인한다.

## 80초 제한과 토큰
- `write_post`, Gemini 토의·집필, 대량 유튜브 수집, 키워드 검색은 접수 즉시 ID를 돌려주고 `*_status(..., wait_seconds=45)`로 확인한다(0~55초, 끝나면 바로 반환).
- `DRAFT_WRITER=gemini`면 `get_style_guide`는 요약만 돌려주고, 전체 가이드는 `writing_ref`로 Gemini에게 직접 넣는다.
- MCP, ACP, 리뷰 호출은 `~/.naver-blog-writer/telemetry/token_ledger.jsonl`에 자동으로 기록된다.

## 호출 순서
```text
블로그   get_style_guide → list_folders → scan_media → view_images
         → (대표사진 지정 시) plan_thumbnail / discover_thumbnail_refs → Canva MCP → import_canva_thumbnail
         → find_place → place_reviews → search_keywords → search_keywords_status
         → (협찬 시) sponsor_reviews · fetch_sponsor_banner → load_research
         → 토의 → prepare_writing_packet → Gemini 1·2차 집필과 서버 점검
         → write_post(dry_run → 임시저장 접수) → draft_status(saved 확인)
인스타   /insta → load_research('인스타 디자인 트렌드') → plan_instagram_post → view_images → 사용자 선택 → render_instagram_post
유튜브   /sync-youtube → fetch_youtube_updates → discuss_youtube_strategy → save_youtube_guide_updates
```

- **순서나 판단 우선순위를 바꾸면** `style/default.md` 0절, `core/writing/writing_rules.py`, `server.py`의 `INSTRUCTIONS`, 해당 프롬프트(`prompts/write.py`, `insta.py`, `sync_youtube.py`)를 함께 고친다.
- 유튜브 도구는 글을 쓰는 도중에 자동으로 부르지 않는다. `/sync-youtube` 예약이나 수동 명령에서만 쓴다.
