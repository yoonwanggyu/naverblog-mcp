# `tests/acceptance/` — L4 인수 테스트 · 수동 실환경 확인

자동 테스트(L1~L3)가 통과한 뒤 **실제 사용자(사람)가 Claude Desktop과 실제 네이버 블로그 화면에서 최종 동작을 확인(Sign-off)**하는 4단계 폴더입니다.

## 파일 목록
- [`checklist_template.md`](./checklist_template.md): 변경 유형별(협찬 배너·로그인·에디터·글쓰기)로 사람이 1~2분 안에 점검할 인수 체크리스트 템플릿
- `gemini_image_live_test.py`: `--live` 인자로 직접 실행할 때만 실제 Gemini에 가상 메뉴판 이미지를 보내 OCR → 문안 → `dry_run`을 검증하는 수동 라이브 테스트

## 사용 원칙
- 에이전트는 작업 완료 시 [`checklist_template.md`](./checklist_template.md)에서 해당 항목을 골라 [`tests/reports/latest_report.md`](../reports/latest_report.md)에 적습니다.
- 사람이 실제 Claude Desktop에서 확인을 마치면 `latest_report.md`와 `history.md`의 상태를 최종 확인 완료로 기록합니다.
