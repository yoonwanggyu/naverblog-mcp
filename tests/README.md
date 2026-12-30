# `tests/` — V-모델 4계층 무결성 테스트 스위트

실제 네이버 계정에 임시저장을 쌓지 않고도 **단위 → 통합 → 시스템(계약·실패 DOM 재현) → 인수**까지 4단계로 코드의 무결성을 검증하는 폴더입니다.

이 파일은 **4계층이 무엇이고 왜 필요한지**를 설명합니다. 언제 돌리는지는 [`CLAUDE.md`](../CLAUDE.md) 6절, 실행 절차와 완료 보고 기준은 [`/integrity`](../.claude/skills/integrity/SKILL.md), 기록하는 법은 [`reports/README.md`](./reports/README.md)에 있습니다.

## 왜 4계층인가
가짜 환경의 테스트를 모두 통과하고도 실제 사용에서 실패한 일이 있었습니다.
- **가짜 화면과 실제 화면이 달랐습니다.** 테스트용 HTML에서는 배너가 바로 보였지만, 실제 강남맛집 페이지에서는 비활성 `'캠페인가이드'` 탭 안에 숨어 있었습니다.
- **도구 설명이 부족했습니다.** 코드는 원본 추적 URL을 유지하는 붙여넣기(`clipboard_paste`)를 지원했지만, Claude Desktop은 설명만 보고 "로컬 파일 업로드만 된다"고 판단했습니다.
- **근거가 남지 않았습니다.** 터미널에 `PASS`만 찍히면 어디까지 확인했고 무엇이 가짜 환경의 한계로 남았는지 나중에 알 수 없습니다.

그래서 에이전트의 자동 검증(L1~L3), 가짜 환경의 한계 공개, 사람의 최종 확인(L4), 이력 기록을 모두 합쳐 **무결성 테스트**라고 부릅니다.

```text
요구사항(Requirements)  ◀────▶  L4 인수 테스트    사람이 실제 화면에서 최종 확인
분석(Specification)     ◀────▶  L3 시스템 테스트  도구 설명·지침 계약, 실제로 실패했던 화면 재현
설계(Design)            ◀────▶  L2 통합 테스트    모듈 결합, 가짜 서버·가짜 에디터, stdio MCP
구현(Code)              ◀────▶  L1 단위 테스트    함수 하나의 규칙과 계산 (+ 정적 검사 ruff)
```

## 폴더 구조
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
