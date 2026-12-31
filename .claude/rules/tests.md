---
paths:
  - "tests/**"
---

# 테스트 규칙

계층 설명은 `tests/README.md`, 실행과 보고 절차는 `/integrity`, 기록법은 `tests/reports/README.md`에 있다.

- **계층 고르기**: 함수 하나의 계산은 `unit/`, 모듈 연결과 가짜 서버·에디터는 `integration/`, 도구 설명·지침 계약과 실제로 실패했던 화면은 `system/`, 사람이 확인할 것은 `acceptance/`에 둔다.
- **등록**: 테스트 파일을 추가하면 `run_integrity.py`의 `SUITES`와 그 폴더 `README.md` 목록에도 적는다. 어긋나면 `mcp_contract_test`가 실패한다.
- **격리**: `NBW_NO_DOTENV=1`과 임시 `NBW_HOME`, `YOUTUBE_GUIDE_DIR`를 써서 실제 로그인 프로필과 `style/`을 건드리지 않는다.
- **실환경 장애**: 고치기 전에 익명화한 화면(`fixtures/`)이나 계약 테스트로 실패를 먼저 재현한다.
- **픽스처 익명화**: 실제 계정 ID, 쿠키, 토큰, 개인정보, 매장 전화번호·주소, 추적 값은 커밋하지 않는다. 주소는 `{{BASE}}`와 더미 값(`ctf=demo123`)으로 바꾼다. 새 픽스처는 `system/fixture_replay_test.py`에 연결한다.
- 통과시키려고 테스트를 느슨하게 바꾸지 않는다.
