# `prompts/` — Claude Desktop 슬래시 프롬프트 (3개)

Claude Desktop 입력창의 `+` 메뉴(MCP 프롬프트)에서 바로 불러 쓰는 작업 지시 템플릿 폴더입니다.  
**규칙: 파일 1개 = 프롬프트 1개, 파일명 = 함수명.** `__init__.py`가 `config.MCP_TOOL_PROFILE`(`full` 3개 · `blog` `/write`·`/research` 2개 · `youtube` `/sync-youtube` 1개)에 따라 자동 등록합니다.

## 파일 목록
- `write.py` (`/write`): 대상 폴더·제목·큰 틀·메모(모두 선택)로 네이버 블로그 초안 작성 요청
- `research.py` (`/research`): 최근 N개월 출처 5개 이상 웹 리서치 노트 생성 요청
- `sync_youtube.py` (`/sync-youtube`): 등록된 유튜브 채널 신규 영상 수집 → Gemini 수익화 토의 → `style/youtube_guide.md`·`style/youtube_issues.md` 갱신 요청

## 동기화 규칙
- 작업 순서나 작성 규칙을 바꾸면 `server.py` `INSTRUCTIONS`, `core/writing/writing_rules.py`, 해당 프롬프트 파일을 함께 수정합니다.
