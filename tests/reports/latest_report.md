# 무결성 검증 리포트 (`latest_report.md`)

> **이 리포트는 무엇인가요?**  
> AI 에이전트가 코드를 고친 뒤 "**진짜로 안전하게 동작하는지**"를 초보자도 1분 안에 확인할 수 있게 정리한 최신 점검표입니다.  
> 단위 테스트(L1) → 통합 테스트(L2) → 시스템·계약·실패 재현 테스트(L3) → 사람이 직접 확인할 항목(L4) 순서로 정리합니다.  
> 과거 누적 기록은 [`history.md`](./history.md)를 참고하세요.

---

## 1. 이번 작업 한눈에 보기 (무엇을 왜 고쳤나요?)
- **실사용 L4 테스트에서 발견된 2가지 실환경 장애와 근본 원인 (면접·포트폴리오용 상세 기록)**:
  1. **장애 A — 디너의여왕(`dinnerqueen.net/taste/1648730`) 등 범용 체험단 배너 수집 3회 연속 실패**:
     - **원인 ① (코드 버그 — Playwright SSRF 라우트 경합 크래시)**: `install_ssrf_route()`가 모든 서브리소스마다 스레드 DNS 조회를 수행하는데, 광고·추적 스크립트가 많은 실제 체험단 페이지(`dinnerqueen.net`)에서 `fetch_campaign_banner()`가 끝난 뒤 `page.unroute()`와 브라우저 종료가 겹치며 진행 중이던 `_guard` 콜백들이 `Route.continue_: Route is already handled!` 및 `TargetClosedError`를 수백 건 발생시켜 `fetch_sponsor_banner` 자체가 `"FAILED 협찬 배너 수집 실패"`로 실패했습니다. *(기존 Mock HTML은 서브리소스가 1~2개뿐이라 경합이 재현되지 않았음)*
     - **원인 ② (사이트 구조 + 범용 추출 누락)**: 디너의여왕 `/taste/1648730`은 공개 모집 공고라 배너가 없고, 실제 배너는 선정 후 **초대권(`마이페이지 > 당첨된 초대권`)** 하단의 `스폰서 소스 코드 복사` 기능으로 제공됩니다. 또한 디너의여왕 초대권과 여러 범용 체험단 사이트가 쓰는 `data-clipboard-text` / `data-clipboard-target` / 숨겨진 `<textarea>`·`<input type="hidden">` 패턴을 기존 추출기가 읽지 못했고, Tier 3이 `1×1` 추적 픽셀을 `naturalWidth`로 오탐할 여지도 있었습니다.
     - **해결**: ① `install_ssrf_route()`에 호스트별 DNS 캐시·`page.is_closed()`·`_safe_continue/_safe_abort` 예외 보호 및 `page.unroute_all(behavior="ignoreErrors")` 적용, ② `Tier 2`에 `data-clipboard-text`/`data-clipboard-target`/`data-copy`/`data-html` 및 숨김 `<textarea>`·`<input type="hidden">` 배너 HTML 범용 추출 추가 + `Tier 3` 실제 표시 크기(`rect.width/height`) 검사, ③ `dinnerqueen_clip_banner.html` 픽스처로 Failure-First 재현(3/5 FAIL → 5/5 PASS) 및 실사이트 `dinnerqueen.net/taste/1648730` 무크래시 스모크 통과.
  2. **장애 B — Canva MCP 썸네일 로컬 사진 업로드(`cloudflared` 일회용 터널) 실패**:
     - **원인 ① (`HTTP 429` 속도 제한 + 정상 터널 자폭)**: 1차 `plan_thumbnail` 기동 후 Claude가 11초 만에 재호출했을 때 `start_oneshot_photo_tunnel_sync()`가 살아 있던 기존 터널을 닫고 곧바로 새 Quick Tunnel을 열다가 Cloudflare의 `HTTP 429: [10000] Tunnelstore request failed` 속도 제한에 걸려 1초 만에 `manual_drag`로 실패했습니다. *(기존 스모크는 1회만 실행해 백투백 429가 미재현)*
     - **원인 ② (macOS `NXDOMAIN` 네거티브 캐시 + `max_gets=2` 과소 제한)**: 1차 호출에서 DNS 전파 전 로컬 macOS DNS로 `HEAD`를 조기 조회해 `NXDOMAIN`이 캐시되며 25초 타임아웃에 걸렸고, Canva 원격 업로더가 2회 초과 요청 시 `410`을 맞을 위험과 조기 종료 시 `stderr` 에러 줄(`429`)이 잘리는 버그도 있었습니다.
     - **해결**: ① 로컬 DNS 조회 전 **Cloudflare `1.1.1.1` DoH(DNS-over-HTTPS)**로 글로벌 A 레코드 전파를 먼저 확인해 macOS `NXDOMAIN` 캐시 원천 차단, ② 동일 사진 재호출 시 살아 있는 기존 터널의 쿼터 초기화·TTL 연장 재사용(`reused=True`)으로 429 원천 차단 + 429 시 4초 백오프 1회 재시도, ③ `TUNNEL_TTL_SEC=120`·`TUNNEL_MAX_GETS=5` 상향 및 `OneShotImageServer` 요청 로깅·조기 종료 시 `stderr` 스레드 `join` 추가.
- **L4 테스트 현황 (3개 기능 통합 추적)**: **A(협찬 배너)**·**B(Canva 썸네일)**는 실사용 실패 원인 수정 완료 후 재검증 대기(`[ ]`), **C(글 하단 같은 카테고리 추천 링크)**는 아직 미테스트(`[ ]`) 상태입니다.
- **상호 코드 리뷰 상태**: **Claude(`claude-opus-5-5`) Diff Round 1 지적(`CLAUDE.md`·`README.md` 120초/5회 GET 및 재사용 수치 동기화·`refresh_ttl` 원자적 `bool` 반환·`unroute_all` 단순화) 반영 후 Round 2 검증 완료**

---

## 2. 자동 검증 결과 (정적 검사 + L1 ~ L3)

<!-- AUTO_RESULTS_START -->
- **실행 일시**: 2026-12-09 01:29 KST | **기준 커밋**: `6a032d2` | **전체 판정**: **PASS (L1~L3 통과)**

| 단계 | 테스트 항목 | 역할 (쉽게 보기) | 결과 | 소요 · 요약 |
|---|---|---|---|---|
| 정적 검사 | `ruff` | 문법·미사용 코드·스타일 린트 | **PASS** | 0.1s · All checks passed! |
| L1 단위 | `formatting_test` | 본문 정리·제목·협찬·배너 위치·AI 티·draft_review | **PASS** | 0.2s · 87/87 통과 |
| L1 단위 | `archive_test` | 겹침 경고·치명 분류·수정 범위 | **PASS** | 0.1s · 20개 항목 통과 |
| L1 단위 | `folders_test` | 폴더 찾기·EXIF 촬영시각 정렬·카메라 컷 | **PASS** | 0.5s · 35개 항목 통과 |
| L1 단위 | `peer_review_test` | 상호 코드 리뷰 CLI 1~2R·Fallback | **PASS** | 2.6s · peer_review_test: 10항목 모두 통과 |
| L1 단위 | `thumbnail_test` | 썸네일 7종 스타일·GPS 제거·Canva 공식 도메인·SSRF 차단 | **PASS** | 0.1s · 14/14 통과 |
| L2 통합 | `youtube_guide_test` | 유튜브 수집·Map-Reduce·style/ 격리 | **PASS** | 0.6s · 47/47 통과 |
| L2 통합 | `gemini_writer_test` | 마케팅/유튜브 토의·1·2차 집필·도구 순서 | **PASS** | 4.7s · 8개 항목 통과 |
| L2 통합 | `thumbnail_flow_test` | 썸네일 2단계 확인·일회용 서버·Canva 다운로드·write_post 연동 | **PASS** | 1.5s · 10/10 통과 |
| L2 통합 | `place_blog_test` | 장소·내 글·리뷰·협찬·경향 분석 | **PASS** | 10.9s · 49개 항목 통과 |
| L2 통합 | `sponsor_banner_test` | 협찬 배너·SSRF 차단·OAuth 세션 쿠키 영구화 | **PASS** | 36.1s · 39/39 통과 |
| L2 통합 | `mock_editor_test` | 가짜 에디터·발행 이중 차단·협찬/배너 가드 | **PASS** | 99.0s · PASS  텍스트 검증 1회 통과  {"checked_sentences": 22, "missing_or_out_of_order": [], "count_mismatch": {}, " |
| L2 통합 | `draft_job_test` | stdio MCP 비동기 임시저장·재시작 복구 | **PASS** | 11.1s · 3개 항목 통과 |
| L3 시스템 | `mcp_contract_test` | MCP 도구 설명·지침 계약·보안 불변식·폴더 README 검증 | **PASS** | 0.5s · 18/18 통과 |
| L3 시스템 | `fixture_replay_test` | 실환경 실패 DOM 픽스처(강남맛집 탭 배너 등) 재현 검증 | **PASS** | 7.1s · 5/5 통과 |
| L3 시스템 | `live_readonly_smoke` | 실환경 읽기 전용 사이트 도달성·가드 오탐 점검 | **PASS** | 23.6s · 8/8 통과 |
<!-- AUTO_RESULTS_END -->

---

## 3. 절대 깨지면 안 되는 핵심 안전 규칙 (불변식 점검)
- [x] **발행 버튼 이중 차단**: 자동화 브라우저에서 글 발행이 절대 눌리지 않음 (`mock_editor_test`, `mcp_contract_test`)
- [x] **하단 같은 카테고리 추천 링크 계약·오탐 차단**: 같은 카테고리만 추천(`topic=None`·0건 시 다른 카테고리 대체 금지), `quote → banner → intro_text → link 1개` 순서, 고정 4줄 한정 예외로 이모지·겹침·Gemini 수정 범위 오탐 0건 (`formatting_test`, `archive_test`, `place_blog_test`, `mcp_contract_test`)
- [x] **대표 썸네일 임의 생성 금지(2단계 확인 게이트)**: `plan_thumbnail(user_confirmed=False)`에서는 터널을 열지 않고 반드시 사용자 확인(`STOP_AND_ASK_USER_CONFIRMATION`)을 먼저 받음 (`thumbnail_test`, `thumbnail_flow_test`, `mcp_contract_test`)
- [x] **일회용 `cloudflared` 업로드 보안·재사용·정리**: GPS/EXIF 제거, 192비트 난수 토큰, 오경로 404, `HEAD` 쿼터 비소모, 최대 5회 GET 후 410·자동 종료, 120초 TTL·1.1.1.1 DoH 전파 확인·동일 사진 재사용(429 방지)·`atexit` 프로세스 정리, 미설치 시 수동 드래그 폴백 (`thumbnail_test`, `thumbnail_flow_test`, `live_readonly_smoke --live` 8/8)
- [x] **Canva 내보내기 SSRF·도메인 화이트리스트 차단**: `https://` + `*.canva.com` / `*.canva-static.com` / `*.canva.cn` 외 전면 거부, DNS 리바인딩·302 리다이렉트 사설/메타데이터 IP(`169.254.169.254`) 차단, 10MiB 상한, Pillow 검증·GPS 제거·원자적 저장 (`thumbnail_test`, `thumbnail_flow_test`, `mcp_contract_test`)
- [x] **협찬 배너 범용 추출·추적 URL 보존·라우트 무크래시**: 비활성 탭·`data-clipboard-text`/`data-clipboard-target`·숨김 `<textarea>`/`<input type="hidden">` 범용 추출, 1×1 픽셀·위젯 오탐 차단, 다량 서브리소스 환경 `unroute_all(ignoreErrors)` 무크래시 (`fixture_replay_test` 5/5, `sponsor_banner_test` 39/39, `live_readonly_smoke --live` 디너의여왕 실페이지 포함 8/8)
- [x] **비밀번호·쿠키·경로·구조 무결성**: 비밀번호·쿠키 미저장, `MEDIA_ROOTS` 외부 차단, 전 폴더 `README.md` 존재, `print()` 금지, `common/`·`mcp` 계층 격리 (`sponsor_banner_test`, `thumbnail_test`, `mcp_contract_test`)

---

## 4. 자동 테스트로 아직 못 잡는 한계 (솔직한 경계)
자동 테스트가 전부 통과했더라도, 아래 3개 영역은 **외부 원격 OAuth 서비스와 실제 네이버 SmartEditor ONE 서버의 특성** 때문에 실제 Claude Desktop L4에서 최종 확인이 필요합니다.
1. **실제 SmartEditor ONE 하단 추천 링크·이모지·굵게 렌더링**: `mock_editor`는 로컬 HTML 모의본입니다. 실제 네이버 에디터가 고정 안내 4줄의 변형 선택자 이모지(`‼️`, `☝️`, `⬇️`, `U+FE0F`)와 2·3줄 `**굵게**`를 정상 입력·유지하는지, 저장 직전 텍스트 전문 대조를 통과하는지, `insert_link`가 OG 링크 카드를 정상 생성하는지는 실사용에서 확인이 필요합니다.
2. **원격 Canva MCP OAuth 및 디자인 품질**: `https://mcp.canva.com/mcp`는 Claude Desktop 커넥터의 사용자 OAuth 세션으로만 호출할 수 있어 자동 테스트에서 직접 호출할 수 없습니다. 실제 Canva 계정에서 `upload-asset-from-url`이 `trycloudflare.com` 이미지를 수신하고 편집·내보내기가 되는지는 실사용에서 확인합니다.
3. **실제 네이버 에디터 협찬 배너 추적 URL 및 대표사진 배지**: 실제 네이버 SmartEditor ONE에 클립보드 붙여넣기한 외부 `img src`(`강남맛집.net/_sp/wgs.php?...`)가 임시저장 뒤에도 원본 주소를 유지하고 대표사진(`대표`) 배지를 뺏지 않는지는 실사용에서 확인합니다.

---

## 5. 사람이 직접 확인할 통합 체크리스트 (L4 인수 테스트 · 3개 기능 일괄 점검)
아래 **3개 기능**(A·B·C)을 Claude Desktop **재시작**(`⌘Q` 후 재실행) 뒤 한 번에 점검하고 완료된 항목을 `[x]`로 표시해 주세요.

### A. 협찬 배너 (강남맛집·디너의여왕 등 모든 체험단 범용 추출 · 외부 추적 URL 유지) — *1차 L4 실패 원인 수정 완료 · 재검증 대기*
- [ ] **범용 체험단 페이지 무크래시·추출 확인**: 디너의여왕(`dinnerqueen.net`, 배너가 있는 선정 초대권 페이지 URL 포함)·강남맛집 등 체험단 URL을 전달했을 때 `Route is already handled` 오류 없이 가이드라인과 배너(`banner_ref`, `data-clipboard-*`·숨김 `<textarea>`·비활성 탭 포함)가 정상 수집되는가? *(모집 공고처럼 배너가 없는 페이지면 가이드라인은 읽고 초대권/마이페이지 URL 안내가 정상 출력되는가?)*
- [ ] `write_post`로 임시저장한 글을 실제 네이버 에디터에서 열었을 때 배너 이미지가 정상 표시되고 대표사진(`대표`) 배지를 뺏지 않았으며(선택: 개발자도구에서 `img src` 원본 추적 주소 유지), 하단 배너가 있는 경우 `마무리 상자 → 하단 배너 → 추천 링크` 순서로 들어갔는가?

### B. Canva MCP + `cloudflared` 대표 썸네일 — *1차 L4 실패 원인(429·NXDOMAIN·2GET) 수정 완료 · 재검증 대기*
- [ ] 새 대화에서 “설치 점검해줘”(`check_setup`) 실행 시 `Canva 썸네일 업로드(cloudflared)`가 `/opt/homebrew/bin/cloudflared`로 표시되는가?
- [ ] 대표 이미지를 지정했을 때 Claude가 임의로 만들지 않고 `plan_thumbnail(user_confirmed=False)`로 문구·추천 스타일을 먼저 되묻는가?
- [ ] 승인 후 `plan_thumbnail(user_confirmed=True)`가 `1.1.1.1` DoH 확인 및 기존 터널 재사용으로 **429·NXDOMAIN 실패 없이** 일회용 `upload_url`을 열고, **Canva MCP `upload-asset-from-url`이 실제 내 로컬 사진을 배경으로 올려** 편집 가능한 썸네일을 만들며(수정 완료 후 `import_canva_thumbnail` → `write_post` 첫 대표사진 반영), 실패 시 `server.log`에 `Canva 터널 GET` 기록이 남는가?

### C. 글 하단 같은 카테고리 추천 글 링크 자동 삽입 — *아직 미테스트 · 검증 대기*
- [ ] 블로그 글 작성 시 별도 요청 없이도 Claude가 `my_post_links(topic=글 주제, guide_ref=writing_ref)`를 호출해 **같은 카테고리의 내 다른 발행글 1개**만 고르는가(같은 카테고리 글이 0건인 새 주제는 링크 생략)?
- [ ] 실제 네이버 에디터 임시저장 결과에서 마무리 상자(및 하단 배너) 아래에 고정 안내 4줄(`‼️☝️잠깐!☝️‼️` · `**저희가 추천하는 다른 {도메인}도 궁금하신가요??**` · `**아래 글도 읽어보고 가세요**` · `⬇️ 🤍 ⬇️ 🤍 ⬇️`)의 이모지·굵게 표시가 유지되고 저장 직전 텍스트 전문 대조를 통과하며, 그 아래 같은 카테고리 OG 링크 카드 1개가 정상 표시되는가?
