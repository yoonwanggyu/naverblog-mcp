# `common/` — 공통 기반 모듈 (7개)

블로그 글쓰기·유튜브 분석·도구 등 **여러 기능에서 공통으로 재사용하는 기반 모듈**을 모아 둔 폴더입니다.

## 파일 목록
- `agy_acp.py`: Gemini(`agy acp`) 공용 JSON-RPC 호출 클라이언트 (글쓰기·토의·유튜브 압축 공통, 도구 권한 차단, 토큰 원장 기록)
- `media.py`: 사진·영상 경로 허용 검사(`check_allowed`), EXIF/촬영시각 해석, 카메라 컷 분류, 리사이즈·GPS 제거
- `folders.py`: Google Drive 사진 폴더 검색, 오타 비교, `"이게 맞습니까?"` 확인 상태 관리(`walk_folders`·`search_folders`의 선택 인자 `skip_underscore=True`면 인스타 `_insta_ready` 같은 `_` 시작 결과 폴더 제외, 기본값은 기존 동작)
- `dates.py`: 폴더명과 사용자 입력에서 날짜 표현 해석
- `notes.py`: 웹 리서치 노트(`사람 글쓰기`, `네이버 AI 브리핑` 등) 저장·불러오기·30일 만료 확인
- `telemetry.py`: MCP 도구·Gemini ACP·코드 리뷰 토큰 사용량 자동 계측 원장(`~/.naver-blog-writer/telemetry/token_ledger.jsonl`) 및 24시간 요약 집계
- `net_guard.py`: 공용 SSRF+NAT64(`64:ff9b::/96`)·IPv4-mapped IP 차단 가드, 리다이렉트 매 홉 재검증·스트리밍 상한 다운로드, 원자적 파일 쓰기(`atomic_write_bytes`)

## 분리 규칙
- **의존성 원칙**: `common/`은 `config`와 표준 라이브러리·`common/` 내부만 import합니다. `core/`, `youtube/`, `tools/`, `prompts/`, `mcp`를 **절대 import하지 않습니다.**
- 새 공용 유틸을 추가할 때 이 폴더에 넣고 이 `README.md`도 함께 갱신합니다.
