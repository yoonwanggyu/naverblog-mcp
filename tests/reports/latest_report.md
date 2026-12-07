# 무결성 검증 리포트 (`latest_report.md`)

> **이 리포트는 무엇인가요?**  
> AI 에이전트가 코드를 고친 뒤 "**진짜로 안전하게 동작하는지**"를 초보자도 1분 안에 확인할 수 있게 정리한 최신 점검표입니다.  
> 단위 테스트(L1) → 통합 테스트(L2) → 시스템·계약·실패 재현 테스트(L3) → 사람이 직접 확인할 항목(L4) 순서로 정리합니다.  
> 과거 누적 기록은 [`history.md`](./history.md)를 참고하세요.

---

## 1. 이번 작업 한눈에 보기 (무엇을 왜 고쳤나요?)
- **발생했던 문제**: 단위·가짜 Mock 테스트 10종은 전부 통과했는데, 실제 Claude Desktop에서 강남맛집 협찬 배너를 넣을 때 ① 비활성 `'캠페인가이드'` 탭 안의 스폰서배너를 찾지 못했고, ② `write_post`의 `banner_ref` 설명이 부족해 Claude가 "로컬 파일 업로드만 지원(추적 주소가 깨짐)"으로 오해했습니다.
- **해결한 방법**:
  1. `tests/`를 **V-모델 4계층**(`unit/`·`integration/`·`system/`·`acceptance/`·`fixtures/`·`reports/`)으로 개편하고, 실패 재현 픽스처(`gangnam_tab_banner.html`)와 MCP 계약 테스트(`mcp_contract_test.py`)로 **문제를 먼저 실패로 재현**했습니다.
  2. `sponsor_banner.py`에 모달·위젯을 제외한 **비활성 탭 패널 폴백 추출**을 추가하고, `write_post.py`·`fetch_sponsor_banner.py`·`server.py`·`prompts/write.py`에 **`banner_ref`는 클립보드 붙여넣기로 원본 외부 추적 주소(`img src`)를 그대로 유지한다**는 계약을 명확히 기재했습니다.
- **상호 코드 리뷰 상태**: 상호 코드 리뷰 미완료 (사유: 사용자 안내 — Claude 사용량 소진; 규약 6절 Fallback에 따라 Driver 자체 4대 시니어 체크리스트 전수 점검 완료)

---

## 2. 자동 검증 결과 (정적 검사 + L1 ~ L3)

<!-- AUTO_RESULTS_START -->
- **실행 일시**: 2026-12-07 23:37 KST | **기준 커밋**: `5624025` | **전체 판정**: **PASS (L1~L3 통과)**

| 단계 | 테스트 항목 | 역할 (쉽게 보기) | 결과 | 소요 · 요약 |
|---|---|---|---|---|
| 정적 검사 | `ruff` | 문법·미사용 코드·스타일 린트 | **PASS** | 0.1s · All checks passed! |
| L1 단위 | `formatting_test` | 본문 정리·제목·협찬·배너 위치·AI 티·draft_review | **PASS** | 0.2s · 83/83 통과 |
| L1 단위 | `archive_test` | 겹침 경고·치명 분류·수정 범위 | **PASS** | 0.1s · 18개 항목 통과 |
| L1 단위 | `folders_test` | 폴더 찾기·EXIF 촬영시각 정렬·카메라 컷 | **PASS** | 0.5s · 35개 항목 통과 |
| L1 단위 | `peer_review_test` | 상호 코드 리뷰 CLI 1~2R·Fallback | **PASS** | 2.4s · peer_review_test: 10항목 모두 통과 |
| L2 통합 | `youtube_guide_test` | 유튜브 수집·Map-Reduce·style/ 격리 | **PASS** | 0.6s · 47/47 통과 |
| L2 통합 | `gemini_writer_test` | 마케팅/유튜브 토의·1·2차 집필·도구 순서 | **PASS** | 4.8s · 8개 항목 통과 |
| L2 통합 | `place_blog_test` | 장소·내 글·리뷰·협찬·경향 분석 | **PASS** | 7.5s · 46개 항목 통과 |
| L2 통합 | `sponsor_banner_test` | 협찬 배너·SSRF 차단·OAuth 세션 쿠키 영구화 | **PASS** | 35.6s · 39/39 통과 |
| L2 통합 | `mock_editor_test` | 가짜 에디터·발행 이중 차단·협찬/배너 가드 | **PASS** | 99.1s · PASS  텍스트 검증 1회 통과  {"checked_sentences": 22, "missing_or_out_of_order": [], "count_mismatch": {}, " |
| L2 통합 | `draft_job_test` | stdio MCP 비동기 임시저장·재시작 복구 | **PASS** | 11.1s · 3개 항목 통과 |
| L3 시스템 | `mcp_contract_test` | MCP 도구 설명·지침 계약·보안 불변식·폴더 README 검증 | **PASS** | 0.4s · 13/13 통과 |
| L3 시스템 | `fixture_replay_test` | 실환경 실패 DOM 픽스처(강남맛집 탭 배너 등) 재현 검증 | **PASS** | 2.7s · 3/3 통과 |
| L3 시스템 | `live_readonly_smoke` | 실환경 읽기 전용 사이트 도달성·가드 오탐 점검 | **PASS** | 7.6s · 6/6 통과 |
<!-- AUTO_RESULTS_END -->

---

## 3. 절대 깨지면 안 되는 핵심 안전 규칙 (불변식 점검)
- [x] **발행 버튼 이중 차단**: 자동화 브라우저에서 글 발행이 절대 눌리지 않음 (`mock_editor_test`, `mcp_contract_test`)
- [x] **협찬 배너 추적 URL 보존**: `banner_ref` + `HEADLESS=false` 시 로컬 파일 업로드가 아닌 `clipboard_paste`로 원본 `_sp/wgs.php?...` 주소 유지 (`fixture_replay_test`, `mcp_contract_test`)
- [x] **비활성 탭 추출 vs 위젯 오탐 차단**: `'캠페인가이드'` 탭의 배너만 추출하고 숨겨진 `#widget` 모달은 계속 무시 (`fixture_replay_test`, `sponsor_banner_test`)
- [x] **비밀번호·쿠키 보안**: 비밀번호·쿠키 값 미저장/미로깅, 네이버·소셜 인증 제공자 도메인 쿠키 격리 (`sponsor_banner_test`, `mcp_contract_test`)
- [x] **프로젝트 구조 무결성**: 전체 저장소 모든 폴더에 `README.md` 존재, `print()` 금지, `common/`·`mcp` 계층 격리 (`mcp_contract_test`)

---

## 4. 자동 테스트로 아직 못 잡는 한계 (솔직한 경계)
자동 테스트가 전부 통과했더라도, 아래 항목은 **가짜 환경(Mock)의 한계** 때문에 실제 사용에서 한 번 확인해야 합니다.
1. **실제 네이버 SmartEditor ONE 서버 동작**: `mock_editor`는 로컬 HTML 모의본입니다. 실제 네이버 에디터가 클립보드 붙여넣기한 외부 `img src`(`강남맛집.net/_sp/wgs.php?...`)를 임시저장 뒤에도 원본 주소 그대로 유지하는지는 L4 실사용에서 최종 확인이 필요합니다.
2. **실제 체험단 사이트 로그인 후 DOM 변화**: `live_readonly_smoke --live`는 비로그인 공개 로그인 페이지까지만 점검합니다. 실제 로그인 뒤 사이트가 탭 HTML 구조를 바꾸면 새 픽스처로 추가해야 합니다.

---

## 5. 사람이 직접 확인할 체크리스트 (L4 인수 테스트 · 약 1~2분)
아래 항목을 실제 Claude Desktop에서 확인하신 뒤 체크(`[x]`)해 주세요.

- [ ] **Claude Desktop 재시작** 후 강남맛집 캠페인 URL을 전달했을 때, 다른 브라우저로 우회하지 않고 `fetch_sponsor_banner`를 바로 호출하는가?
- [ ] 로그인된 강남맛집 캠페인 페이지의 `'캠페인가이드'` 탭 안에 있는 `#협찬` 스폰서배너가 `banner_ref`로 정상 수집되는가?
- [ ] `write_post`로 임시저장한 글을 실제 네이버 블로그 에디터에서 열었을 때, 배너 이미지가 정상 표시되고 대표사진(`대표`) 배지를 뺏지 않았는가?
- [ ] (선택) 브라우저 개발자도구에서 배너 `<img>`의 `src`가 강남맛집 원본 추적 주소를 유지하고 있는가?
