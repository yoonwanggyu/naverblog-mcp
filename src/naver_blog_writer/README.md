# `naver_blog_writer/` — MCP 서버 본체

네이버 블로그 초안을 쓰고 임시저장까지만 하는 로컬 stdio MCP 서버입니다. 발행 기능은 없습니다.

## 파일
- `server.py`: MCP 서버 생성, Claude에게 주는 전체 지침(`INSTRUCTIONS`), 도구와 프롬프트 등록
- `config.py`: 환경 변수, 경로, 동작 설정의 원본
- `login_cli.py`: 터미널에서 하는 네이버 로그인 (`uv run naver-blog-login`)

## 하위 폴더
- [`common/`](./common/README.md): 여러 기능이 함께 쓰는 유틸
- [`youtube/`](./youtube/README.md): 유튜브 채널 수집과 글쓰기 요령 정리
- [`core/`](./core/README.md): 블로그와 인스타의 핵심 로직
- [`tools/`](./tools/README.md): Claude Desktop이 부르는 MCP 도구
- [`prompts/`](./prompts/README.md): `+` 메뉴의 슬래시 프롬프트

규칙: `.claude/rules/src.md`
