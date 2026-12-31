# `tools/` — MCP 도구

Claude Desktop이 부르는 도구입니다. 파일 1개가 도구 1개이고, 파일 이름이 도구 이름입니다. `__init__.py`의 `TOOLS`에 등록하면 `config.MCP_TOOL_PROFILE`에 따라 보입니다.

## 하위 폴더
- [`blog/`](./blog/README.md): 글감 수집, 블로그 분석, 썸네일, 임시저장
- [`writing/`](./writing/README.md): Claude와 Gemini의 토의와 집필
- [`instagram/`](./instagram/README.md): 인스타 게시물 만들기
- [`youtube/`](./youtube/README.md): 유튜브 요령 갱신
- [`system/`](./system/README.md): 설치 점검, 로그인, 에디터 진단

규칙: `.claude/rules/tools.md`
