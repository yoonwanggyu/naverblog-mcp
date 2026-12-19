# `naver_blog_writer/` — MCP 서버 본체 패키지

네이버 블로그 초안 작성·임시저장(발행 금지) 로컬 stdio MCP 서버의 루트 패키지입니다.

## 최상위 파일
- `__init__.py`: 패키지 초기화 파일
- `config.py`: 환경 변수(Claude Desktop `env` > 레포 `.env` > 기본값) 로드, 경로(`NBW_HOME`, `PROFILE_DIR`, `CACHE_DIR`, `TELEMETRY_DIR`, `MEDIA_ROOTS`, `STYLE_GUIDE_PATH`, `YOUTUBE_GUIDE_DIR`, `INSTA_FOLDER_NAME`, `INSTA_HISTORY_PATH`) 및 동작 설정(`MCP_TOOL_PROFILE` 포함) 단일 원본
- `server.py`: FastMCP 서버(`naver-blog-writer` / `MCP_TOOL_PROFILE=youtube` 시 `naver-blog-youtube`) 생성, `INSTRUCTIONS`/`YOUTUBE_INSTRUCTIONS` 정의, 프로필별 `tools/`·`prompts/` 등록, stderr + `server.log` 로깅 설정
- `login_cli.py`: 터미널에서 단독 실행하는 네이버 로그인 CLI (`uv run naver-blog-login`, 이 파일만 예외적으로 `print()` 허용)

## 하위 폴더 구성
- [`common/`](./common/README.md) **(6개)**: 여러 기능에서 공용으로 쓰는 기반 유틸 (`agy_acp`, `media`, `folders`, `dates`, `notes`, `telemetry`)
- [`youtube/`](./youtube/README.md) **(2개)**: 유튜브 블로그 전략 채널 수집·Map-Reduce 압축·가이드 렌더링 (`guide`, `sync_job`)
- [`core/`](./core/README.md) **(4개 하위 패키지, 총 27개)**:
  - [`core/editor/`](./core/editor/README.md) **(6개)**: 브라우저 세션·발행 이중 차단·SmartEditor ONE 조작·비동기 임시저장·이력·겹침
  - [`core/analysis/`](./core/analysis/README.md) **(8개)**: 내 블로그·장소·리뷰·네이버 키워드/AI 브리핑 사전 검색·협찬 참고·협찬 배너·최근 30일 경향 분석
  - [`core/writing/`](./core/writing/README.md) **(9개)**: 스타일 조립·포맷/린트·작성 지침·자료 묶음·Claude↔Gemini 토의·집필·점검·Canva 썸네일 브리프/터널/가져오기
  - [`core/instagram/`](./core/instagram/README.md) **(4개)**: 인스타 디자인 5종 로테이션·캡션/해시태그 5개 린트·비영구 Chromium 캐러셀 렌더·`_insta_ready` 스테이징
- [`tools/`](./tools/README.md) **(5개 하위 폴더, 총 39개)**: Claude Desktop이 호출하는 MCP 도구 (`blog/` 21 · `writing/` 7 · `instagram/` 2 · `youtube/` 5 · `system/` 4)
- [`prompts/`](./prompts/README.md) **(4개)**: Claude Desktop `+` 메뉴 슬래시 프롬프트 (`/write`, `/research`, `/insta`, `/sync-youtube`)

## 계층 의존성 규칙
- `prompts/ · tools/ → core/{editor,analysis,writing,instagram}/ · youtube/ → common/ → config`
- `common/`은 `core/`, `youtube/`, `tools/`, `prompts/`, `mcp`를 절대 import하지 않습니다.
- `common/`, `youtube/`, `core/`는 `mcp`를 절대 import하지 않습니다.
- `login_cli.py`를 제외한 모든 파일은 stdio 오염 방지를 위해 `print()`를 금지하고 `logging`만 사용합니다.
