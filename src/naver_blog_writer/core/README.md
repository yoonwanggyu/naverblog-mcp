# `core/` — 네이버 블로그 핵심 로직 (3개 하위 패키지, 총 21개)

네이버 블로그 에디터 제어, 공개 블로그·장소 분석, 글쓰기 규칙·포맷·Gemini 토의/집필 등 **블로그 도메인 핵심 로직**을 역할별 3개 하위 폴더로 나눈 패키지입니다.

## 하위 폴더 구성
- [`editor/`](./editor/README.md) **(6개)**: 네이버 브라우저 세션, 발행 이중 차단, SmartEditor ONE 입력, 비동기 임시저장·이력·겹침 검사
- [`analysis/`](./analysis/README.md) **(7개)**: 내 블로그 최근 글, 장소 검색, 같은 장소/협찬 리뷰, 협찬 캠페인 배너, 최근 30일 경향 분석
- [`writing/`](./writing/README.md) **(8개)**: 스타일 가이드 조립, 본문 포맷·린트, 작성 규칙, 패킷 확정, Claude↔Gemini 토의·집필·점검

## 분리 및 참조 규칙
- **작업 전 필독**: 코드를 수정·추가할 때는 반드시 해당 하위 폴더(`editor/`, `analysis/`, `writing/`)의 `README.md`를 먼저 읽고 변경 시 함께 갱신합니다.
- **빈 `__init__.py` 유지**: 세 하위 폴더의 `__init__.py`는 패키지 레벨 순환 import 방지를 위해 빈 파일(re-export 없음)로 유지합니다.
- **의존성 규칙**: `core/`는 `mcp`를 절대 import하지 않습니다. 서로 다른 하위 패키지 참조는 절대 import(`from naver_blog_writer.core.<분류> import ...`)를 사용합니다.
