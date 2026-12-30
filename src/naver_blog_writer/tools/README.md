# `tools/` — MCP 도구 (기능별 5개 하위 폴더, 총 40개)

Claude Desktop이 호출하는 MCP 도구들이 기능별로 나뉘어 있는 폴더입니다.  
**규칙: 파일 1개 = 도구 1개, 파일명 = 함수명 = MCP 도구명.** 모든 도구는 `__init__.py`의 `TOOLS` 목록에 등록되며, `config.MCP_TOOL_PROFILE`에 따라 `full`(40개)·`blog`(35개, 유튜브 수집 5종 제외)·`youtube`(6개, 유튜브 5종 + `discussion_status`)로 분기 노출됩니다.

## 하위 폴더 구성

### [`blog/`](./blog/README.md) — 글감 수집 · 블로그 분석 · 썸네일 · 임시저장 (22개)
- 가이드·내 글: `get_style_guide.py`, `recent_posts.py`, `read_my_posts.py`, `my_post_links.py`, `refresh_trends.py`
- 폴더·사진·영상·썸네일: `list_folders.py`, `scan_media.py`, `view_images.py`, `extract_video_frames.py`, `plan_thumbnail.py`, `discover_thumbnail_refs.py`, `import_canva_thumbnail.py`
- 장소·리뷰·키워드 검색·협찬·리서치: `find_place.py`, `place_reviews.py`, `search_keywords.py`, `search_keywords_status.py`, `sponsor_reviews.py`, `fetch_sponsor_banner.py`, `load_research.py`, `save_research.py`
- 임시저장·상태: `write_post.py`, `draft_status.py`

### [`writing/`](./writing/README.md) — Claude ↔ Gemini 토의 · 집필 파이프라인 (7개)
- 사전 마케팅 토의: `discuss_post_plan.py`, `discussion_status.py`
- 자료 확정·집필 조회: `prepare_writing_packet.py`, `read_writing_packet.py`, `gemini_draft_status.py`
- 1차 원고 수정 토의·2차 집필: `discuss_draft_revision.py`, `revise_gemini_draft.py`

### [`instagram/`](./instagram/README.md) — 인스타 게시물 만들기 · `_insta_ready` 로컬 저장 (2개)
- `plan_instagram_post.py`, `render_instagram_post.py`

### [`youtube/`](./youtube/README.md) — 유튜브 블로그 전략 동기화 (5개)
- `manage_youtube_channels.py`, `fetch_youtube_updates.py`, `youtube_sync_status.py`, `discuss_youtube_strategy.py`, `save_youtube_guide_updates.py`

### [`system/`](./system/README.md) — 설치 점검 · 로그인 · 에디터 진단 (4개)
- `check_setup.py`, `login_status.py`, `open_login_window.py`(네이버 기본·단일 `url`·7개 체험단 일괄 `preset="sponsor_sites"`), `inspect_editor.py`

## 새 도구 추가 규칙
1. 역할에 맞는 하위 폴더(`blog/`, `writing/`, `instagram/`, `youtube/`, `system/`)에 `<도구명>.py` 작성 + `ANNOTATIONS = ToolAnnotations(...)` 정의.
2. `tools/__init__.py`의 `TOOLS` 목록에 등록.
3. 호출 순서가 바뀌면 `server.py` `INSTRUCTIONS`, `prompts/write.py`·`prompts/insta.py` 또는 `prompts/sync_youtube.py`, 해당 하위 폴더 `README.md`와 이 `README.md`를 함께 갱신.
