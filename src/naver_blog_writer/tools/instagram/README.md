# `tools/instagram/` — 인스타 게시물 만들기 MCP 도구 (2개)

블로그 임시저장 뒤 사용자가 인스타 게시물도 원할 때(또는 `/insta`) Google Drive `인스타/<장소(날짜)>/` 사진으로 캐러셀 이미지·캡션을 만들어 `_insta_ready/`에 저장하는 도구 폴더입니다. 인스타그램 업로드·로그인은 하지 않습니다.

## 파일 목록 (파일 1개 = 도구 1개)
- `plan_instagram_post.py`: 1단계. 폴더 찾기(애매하면 `STOP_AND_ASK_USER_CONFIRMATION`) → 사진 목록 → 최근 3개 게시물에 쓴 디자인을 피한 후보 3안을 실제 표지로 렌더한 비교 시트(macOS 미리보기) → `STOP_AND_ASK_USER_STYLE`. `reroll=True`면 남은 패밀리, `packet_id`면 블로그 협찬 여부·상호를 이어받음
- `render_instagram_post.py`: 2단계. 고른 `style_id`·슬라이드·캡션·해시태그 5개를 검증·린트한 뒤 렌더해 `01_cover.jpg, 02.jpg …`, `preview_grid.jpg`, `caption.txt`, `alt_text.txt`(선택), `post.json`을 `_insta_ready/`에 저장(기존본은 `_insta_ready_이전`), 디자인 이력 기록

## 이 폴더만의 규칙
- 핵심 로직은 `naver_blog_writer.core.instagram`에 두고, 여기서는 입력 검증·흐름·반환 형식만 다룹니다(절대 import).
- 입력 오류는 `ValueError`로 저장 전에 거부하고, 거부 시 기존 `_insta_ready`는 그대로 둡니다.
- 캡션 작성 주체는 원칙상 Gemini 4 Neon이지만, 현재 Gemini 사용량 문제로 Claude가 작성해 테스트합니다(`prompts/insta.py`).
- 도구 추가·변경 시 `tools/__init__.py`, 상위 [`tools/README.md`](../README.md), `server.py` `INSTRUCTIONS` 9), `prompts/insta.py`를 함께 갱신합니다.
