# `tools/system/` — 설치 점검 · 로그인 · 에디터 진단 MCP 도구 (4개)

MCP 서버 환경 설정 점검, 네이버 및 외부 협찬 체험단 사이트 수동 로그인 창 열기, 로그인 상태 확인, SmartEditor ONE DOM 셀렉터 진단을 담당하는 시스템 도구 폴더입니다.

## 파일 목록 (파일 1개 = 도구 1개)
- `check_setup.py`: 환경 변수, 사진 폴더 접근 권한, 브라우저 채널, 스타일·유튜브 설정, Gemini 실행 경로를 한 번에 점검
- `login_status.py`: 영구 Chrome 프로필(`PROFILE_DIR`)의 네이버 로그인 쿠키 및 실제 글쓰기 페이지 접근 가능 여부 확인
- `open_login_window.py`: 화면 Chrome 로그인 창을 백그라운드로 열기(인자 없음=네이버 로그인, `url`=협찬 사이트 1곳, `preset="sponsor_sites"`=주요 6개 체험단 사이트 일괄 탭; 비밀번호 미저장·소셜 OAuth 세션 쿠키 영구화)
- `inspect_editor.py`: 실제 SmartEditor ONE DOM과 `core/editor/selectors.py` 셀렉터 매칭 여부 진단

## 이 폴더만의 규칙
- 사용자를 기다리는 로그인 도구(`open_login_window`)는 MCP 호출을 붙잡지 않고 창만 백그라운드로 연 뒤 즉시 반환합니다.
- 네이버 비밀번호나 외부 사이트 자격 증명은 절대 저장·로깅하지 않습니다.
- 도구 추가·변경 시 `tools/__init__.py`와 상위 [`tools/README.md`](../README.md)를 함께 갱신합니다.
