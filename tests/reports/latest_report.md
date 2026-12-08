# 무결성 검증 리포트 (`latest_report.md`)

> **이 리포트는 무엇인가요?**  
> AI 에이전트가 코드를 고친 뒤 "**진짜로 안전하게 동작하는지**"를 초보자도 1분 안에 확인할 수 있게 정리한 최신 점검표입니다.  
> 단위 테스트(L1) → 통합 테스트(L2) → 시스템·계약·실패 재현 테스트(L3) → 사람이 직접 확인할 항목(L4) 순서로 정리합니다.  
> 과거 누적 기록은 [`history.md`](./history.md)를 참고하세요.

---

## 1. 이번 작업 한눈에 보기 (무엇을 왜 고쳤나요?)
- **구현한 기능 및 개선 사항**:
  1. **Canva MCP + `cloudflared` 일회용 터널 기반 대표 썸네일 워크플로(방법 1)** 추가: 사용자가 대표 이미지를 지정하면 임의로 만들지 않고 `plan_thumbnail(user_confirmed=False)`로 주제별 7종 디자인·문구를 먼저 확인받은 뒤, 승인(`user_confirmed=True`) 시 GPS가 제거된 1장용 `cloudflared` 일회용 HTTPS 터널(90초 · 최대 2회 GET · 192비트 난수 토큰 · 미설치 시 수동 드래그 폴백)과 Canva 1080×1080 디자인 브리프를 반환합니다. 사용자가 로그인된 본인 Canva 계정에서 확인·수정한 최종본은 `import_canva_thumbnail`이 Canva 공식 도메인 화이트리스트·SSRF·리다이렉트·Pillow 검증·GPS 제거 후 로컬 캐시에 저장해 `write_post`의 첫 `image` 블록(대표 사진)으로 연결합니다.
  2. **실환경 L3 스모크 중 발견한 타이밍 결함 사전 수정**: `live_readonly_smoke --live`에 실제 `cloudflared` 일회용 터널 스모크를 추가해 실행한 결과, `cloudflared`가 URL을 출력한 직후(4초)에 조기 조회하면 `NXDOMAIN`이 캐시되는 실환경 타이밍 문제를 사전에 포착했습니다. `Registered tunnel connection` 로그 대기 + DNS 전파 대기(4.5초) + 쿼터를 소모하지 않는 `HEAD 200` 자가 확인 후에만 URL을 반환하도록 수정해 실환경 7/7 통과를 확인했습니다.
  3. **억지 지적 금지 · 로컬/프로젝트 환경 한정 평가 원칙 반영**(`code_peer_review.md`, `peer_review.py`, `write_method_discussion.md`, `editorial_council.py`) 및 **`check_setup`·`CLAUDE.md`·`README.md`·아키텍처/요청 흐름도 2개 그림·전 폴더 `README.md` 동기화** 완료(MCP 도구 총 34개).
- **상호 코드 리뷰 상태**: **Claude(`claude-opus-5-5`) Round 1 즉시 `APPROVE` 완료** (`blocking 0건 · simplifications 0건 · nits 1건` — `*.canva.cn` 도메인 안내 문구 일치 반영 완료)

---

## 2. 자동 검증 결과 (정적 검사 + L1 ~ L3)

<!-- AUTO_RESULTS_START -->
- **실행 일시**: 2026-12-08 21:23 KST | **기준 커밋**: `7078f44` | **전체 판정**: **PASS (L1~L3 통과)**

| 단계 | 테스트 항목 | 역할 (쉽게 보기) | 결과 | 소요 · 요약 |
|---|---|---|---|---|
| 정적 검사 | `ruff` | 문법·미사용 코드·스타일 린트 | **PASS** | 0.1s · All checks passed! |
| L1 단위 | `formatting_test` | 본문 정리·제목·협찬·배너 위치·AI 티·draft_review | **PASS** | 0.2s · 83/83 통과 |
| L1 단위 | `archive_test` | 겹침 경고·치명 분류·수정 범위 | **PASS** | 0.1s · 18개 항목 통과 |
| L1 단위 | `folders_test` | 폴더 찾기·EXIF 촬영시각 정렬·카메라 컷 | **PASS** | 0.5s · 35개 항목 통과 |
| L1 단위 | `peer_review_test` | 상호 코드 리뷰 CLI 1~2R·Fallback | **PASS** | 2.3s · peer_review_test: 10항목 모두 통과 |
| L1 단위 | `thumbnail_test` | 썸네일 7종 스타일·GPS 제거·Canva 공식 도메인·SSRF 차단 | **PASS** | 0.1s · 14/14 통과 |
| L2 통합 | `youtube_guide_test` | 유튜브 수집·Map-Reduce·style/ 격리 | **PASS** | 0.6s · 47/47 통과 |
| L2 통합 | `gemini_writer_test` | 마케팅/유튜브 토의·1·2차 집필·도구 순서 | **PASS** | 4.7s · 8개 항목 통과 |
| L2 통합 | `thumbnail_flow_test` | 썸네일 2단계 확인·일회용 서버·Canva 다운로드·write_post 연동 | **PASS** | 1.5s · 9/9 통과 |
| L2 통합 | `place_blog_test` | 장소·내 글·리뷰·협찬·경향 분석 | **PASS** | 7.4s · 46개 항목 통과 |
| L2 통합 | `sponsor_banner_test` | 협찬 배너·SSRF 차단·OAuth 세션 쿠키 영구화 | **PASS** | 35.3s · 39/39 통과 |
| L2 통합 | `mock_editor_test` | 가짜 에디터·발행 이중 차단·협찬/배너 가드 | **PASS** | 98.8s · PASS  텍스트 검증 1회 통과  {"checked_sentences": 22, "missing_or_out_of_order": [], "count_mismatch": {}, " |
| L2 통합 | `draft_job_test` | stdio MCP 비동기 임시저장·재시작 복구 | **PASS** | 10.9s · 3개 항목 통과 |
| L3 시스템 | `mcp_contract_test` | MCP 도구 설명·지침 계약·보안 불변식·폴더 README 검증 | **PASS** | 0.4s · 17/17 통과 |
| L3 시스템 | `fixture_replay_test` | 실환경 실패 DOM 픽스처(강남맛집 탭 배너 등) 재현 검증 | **PASS** | 2.7s · 3/3 통과 |
| L3 시스템 | `live_readonly_smoke` | 실환경 읽기 전용 사이트 도달성·가드 오탐 점검 | **PASS** | 19.5s · 7/7 통과 |
<!-- AUTO_RESULTS_END -->

---

## 3. 절대 깨지면 안 되는 핵심 안전 규칙 (불변식 점검)
- [x] **발행 버튼 이중 차단**: 자동화 브라우저에서 글 발행이 절대 눌리지 않음 (`mock_editor_test`, `mcp_contract_test`)
- [x] **대표 썸네일 임의 생성 금지(2단계 확인 게이트)**: `plan_thumbnail(user_confirmed=False)`에서는 터널을 열지 않고 반드시 사용자 확인(`STOP_AND_ASK_USER_CONFIRMATION`)을 먼저 받음 (`thumbnail_test`, `thumbnail_flow_test`, `mcp_contract_test`)
- [x] **일회용 `cloudflared` 업로드 보안·정리**: GPS/EXIF 제거, 192비트 난수 토큰, 오경로 404, `HEAD` 쿼터 비소모, 최대 2회 GET 후 410·자동 종료, 90초 TTL 및 `atexit` 프로세스 정리, 미설치 시 수동 드래그 폴백 (`thumbnail_test`, `thumbnail_flow_test`, `live_readonly_smoke --live`)
- [x] **Canva 내보내기 SSRF·도메인 화이트리스트 차단**: `https://` + `*.canva.com` / `*.canva-static.com` / `*.canva.cn` 외 전면 거부, DNS 리바인딩·302 리다이렉트 사설/메타데이터 IP(`169.254.169.254`) 차단, 10MiB 상한, Pillow 검증·GPS 제거·원자적 저장 (`thumbnail_test`, `thumbnail_flow_test`, `mcp_contract_test`)
- [x] **협찬 배너 추적 URL 보존 및 비활성 탭 추출**: `banner_ref` 클립보드 붙여넣기 원본 추적 주소 유지 및 위젯 오탐 차단 (`fixture_replay_test`, `sponsor_banner_test`, `mcp_contract_test`)
- [x] **비밀번호·쿠키·경로·구조 무결성**: 비밀번호·쿠키 미저장, `MEDIA_ROOTS` 외부 차단, 전 폴더 `README.md` 존재, `print()` 금지, `common/`·`mcp` 계층 격리 (`sponsor_banner_test`, `thumbnail_test`, `mcp_contract_test`)

---

## 4. 자동 테스트로 아직 못 잡는 한계 (솔직한 경계)
자동 테스트 16/16(실환경 `cloudflared` 일회용 HTTPS 터널 포함)이 전부 통과했더라도, 아래 항목은 **외부 원격 OAuth 서비스와 실제 네이버 서버의 특성** 때문에 실제 Claude Desktop에서 한 번 확인해야 합니다.
1. **원격 Canva MCP OAuth 및 디자인 품질**: `https://mcp.canva.com/mcp`는 Claude Desktop 커넥터의 사용자 OAuth 세션으로만 호출할 수 있어 자동 테스트에서 직접 호출할 수 없습니다. 실제 Canva 계정에서 `upload-asset-from-url`이 `trycloudflare.com` 이미지를 정상 수신하는지, 한글 폰트·레이아웃이 원하는 스타일로 생성·편집되는지는 L4 실사용에서 최종 확인이 필요합니다.
2. **실제 네이버 SmartEditor ONE 서버 동작**: `mock_editor`는 로컬 HTML 모의본입니다. 실제 네이버 에디터에서 Canva 썸네일이 첫 대표사진(`대표`)으로 표시되는지, 협찬 배너 클립보드 붙여넣기 원본 추적 주소(`img src`)가 유지되는지는 L4 실사용에서 확인합니다.

---

## 5. 사람이 직접 확인할 체크리스트 (L4 인수 테스트 · 약 1~2분)
아래 항목을 실제 Claude Desktop을 **재시작(`⌘Q` 후 재실행)**한 뒤 확인하고 체크(`[x]`)해 주세요.

- [ ] **설치 점검(`check_setup`)**: 새 대화에서 “설치 점검해줘”를 실행했을 때 `Canva 썸네일 업로드(cloudflared)` 항목이 `/opt/homebrew/bin/cloudflared`로 표시되는가?
- [ ] **대표 이미지 2단계 확인 게이트**: 대표 사진을 지정해 썸네일 제작을 요청했을 때, Claude가 임의로 만들지 않고 `plan_thumbnail(user_confirmed=False)`로 문구와 추천 스타일을 먼저 되묻는가?
- [ ] **Canva MCP 직접 제작·수정(아티팩트 금지)**: 승인 후 Claude가 Claude 아티팩트가 아닌 **로그인된 Canva 계정**에 로컬 사진을 업로드해 편집 가능한 썸네일을 만들고 링크를 주며(미로그인 시 커넥터 로그인 안내 후 중단), 수정 완료 후 `import_canva_thumbnail`로 미리보기를 보여 주는가?
- [ ] **네이버 임시저장 대표사진 반영**: 최종 `write_post` 임시저장 글을 네이버 블로그 에디터에서 열었을 때, Canva 썸네일이 첫 번째 대표사진(`대표`)으로 정상 표시되는가?
