# `tests/` — V-모델 4계층 무결성 테스트 스위트

실제 네이버 계정에 임시저장을 쌓지 않고도 **단위 → 통합 → 시스템(계약·실패 DOM 재현) → 인수**까지 4단계로 코드의 무결성을 검증하는 폴더입니다.

> **핵심 규약 (나만의 테스트 프롬프트)**: 모든 에이전트와 개발자는 작업 전후로 반드시 [`TESTING_POLICY.md`](./TESTING_POLICY.md)를 따릅니다.

## 폴더 구조 (V-모델 4계층)
- [`unit/`](./unit/README.md) **(L1 단위, 8종)**: 외부 의존 없이 순수 로직·포맷·린트·겹침·폴더/EXIF·피어리뷰 CLI·썸네일 규칙/SSRF·네이버 키워드·인스타 캡션/디자인 규칙·텔레메트리 검증
- [`integration/`](./integration/README.md) **(L2 통합, 10종)**: 로컬 mock 서버·가짜 에디터·Chrome 세션·stdio MCP·OAuth 쿠키 영구화·Canva 썸네일·네이버 키워드 검색·인스타 캐러셀 렌더 연동 검증
- [`system/`](./system/README.md) **(L3 시스템·무결성, 3종)**: MCP 도구 설명·지침 계약 검증, 실환경 실패 DOM 픽스처 재현, `--live` 읽기 전용 스모크
- [`acceptance/`](./acceptance/README.md) **(L4 인수)**: 사람이 Claude Desktop에서 최종 확인하는 체크리스트 템플릿 및 수동 라이브 테스트
- [`fixtures/`](./fixtures/README.md): 실환경 장애에서 개인정보·토큰을 제거해 만든 익명화 DOM 스냅샷 저장소
- [`mock_editor/`](./mock_editor/README.md): 로컬 Chrome 통합 테스트용 가짜 네이버 SmartEditor ONE 픽스처
- [`reports/`](./reports/README.md): 사람이 한눈에 점검하는 최신 검증 리포트(`latest_report.md`)와 누적 이력표(`history.md`)
- `run_integrity.py`: `ruff` + L1·L2·L3 전체 실행 및 `latest_report.md` 자동 표 갱신 통합 실행기

## 빠른 실행 명령
```bash
# 전체 무결성 테스트 실행 (ruff + L1 + L2 + L3 계약/픽스처) + 리포트 자동 갱신
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --write-report

# 특정 계층만 빠르게 실행
uv run python tests/run_integrity.py --layer unit
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --layer integration
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --layer system

# 실환경 읽기 전용 스모크 포함 (쓰기·발행 없음)
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --layer system --live
```

## 격리 원칙
- 모든 자동 테스트는 `NBW_NO_DOTENV=1` + 임시 `NBW_HOME`/`YOUTUBE_GUIDE_DIR`를 사용해 실제 사용자 로그인 프로필과 `style/` 폴더를 건드리지 않습니다.
