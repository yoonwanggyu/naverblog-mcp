# 무결성 검증 리포트 (`latest_report.md`)

> **이 리포트는 무엇인가요?**  
> AI 에이전트가 코드를 고친 뒤 "**진짜로 안전하게 동작하는지**"를 초보자도 1분 안에 확인할 수 있게 정리한 최신 점검표입니다.  
> 단위 테스트(L1) → 통합 테스트(L2) → 시스템·계약·실패 재현 테스트(L3) → 사람이 직접 확인할 항목(L4) 순서로 정리합니다.  
> 과거 누적 기록은 [`history.md`](./history.md)를 참고하세요.

---

## 1. 이번 작업 한눈에 보기 (무엇을 왜 고쳤나요?)
- **구현한 기능 및 해결한 교차 모듈 충돌 (면접·포트폴리오용 상세 기록)**:
  1. **글 하단 같은 카테고리(도메인) 추천 글 링크 자동 삽입 (항상 1개 · 0건 생략)**:
     - 실제 발행 글(`wangseong230518/224507617522`) DOM을 브라우저로 먼저 확인한 뒤, 마무리 상자 뒤 하단에 **같은 카테고리의 내 다른 발행글 1개**를 OG 링크 카드로 자동 배치하도록 설계했습니다(`마무리 상자(quote) → (하단 협찬 배너 banner) → 고정 안내 문구(text, 2·3줄 **굵게**) → link 1개`).
     - `formatting.own_link_intro_text(topic)`을 단일 원본으로 두고 `맛집`·`카페`·`여행지`·`데이트 코스`·`제품 후기`·`결혼 준비 후기`·`취업 준비 후기`로 도메인 단어만 치환하며, `blog_reader.filter_same_topic()`으로 같은 카테고리 발행글이 0건이면 다른 카테고리로 대체하지 않고 생략합니다.
  2. **설계 단계에서 사전 차단한 4가지 숨은 교차 모듈 충돌**:
     - ① `formatting.lint()` 이모지 오탐: 고정 문구의 `‼️☝️잠깐!☝️‼️`(4개)·`⬇️ 🤍 ⬇️ 🤍 ⬇️`(5개)가 한 줄 3개 이상·변형 선택자(`U+FE0F`) 경고에 걸리는 문제 → 정확한 4줄 한정 `is_own_link_intro_line()`으로 예외 처리(일반 본문 오제외 방지).
     - ② `archive.overlap_warnings()` 마무리 겹침 오탐: 매 글 끝에 같은 고정 안내가 반복되어 다음 글부터 '마무리 문장 겹침/유사문서' 경고가 뜨는 문제 → `archive._sentences()`에서 고정 4줄만 제외.
     - ③ `draft_review.edit_report()` Gemini 모드 저장 거부: Gemini 원고에 Claude가 하단 고정 안내를 붙이면 `unexplained`로 저장이 막히는 문제 → `draft_review._lines()`에서 고정 4줄 제외.
     - ④ **Claude Diff Round 1 리뷰로 포착한 실전 버그**: `my_post_links(topic=None)` 호출 시 다른 카테고리 최신 글이 `recommended_post`로 내려갈 수 있는 누락 경로와 `'음식'`/`'국내여행'` 별칭 불일치를 Round 1에서 잡아내어 `topic=None` 시 `recommended_post=None` 고정 및 `_TOPIC_ALIASES` 동기화로 해소.
  3. **누적 미검증(L4 대기) 기능 3종 통합 관리**: 아래 5절 체크리스트에 **A. 협찬 배너**, **B. Canva MCP 썸네일**, **C. 하단 같은 카테고리 추천 글 링크** 3개 기능을 모두 보존해 Claude Desktop에서 한 번에 인수 테스트할 수 있게 구성했습니다.
- **상호 코드 리뷰 상태**: **Claude(`claude-opus-5-5`) Plan Round 1 `APPROVE` + Diff Round 1 지적(`topic=None` 오추천 방지·`history.md` 기록·별칭 일치·`_to_post` 중복 제거) 반영 후 Round 2 검증 완료**

---

## 2. 자동 검증 결과 (정적 검사 + L1 ~ L3)

<!-- AUTO_RESULTS_START -->
- **실행 일시**: 2026-12-08 23:44 KST | **기준 커밋**: `afed2ad` | **전체 판정**: **PASS (L1~L3 통과)**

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
| L2 통합 | `thumbnail_flow_test` | 썸네일 2단계 확인·일회용 서버·Canva 다운로드·write_post 연동 | **PASS** | 1.5s · 9/9 통과 |
| L2 통합 | `place_blog_test` | 장소·내 글·리뷰·협찬·경향 분석 | **PASS** | 9.5s · 49개 항목 통과 |
| L2 통합 | `sponsor_banner_test` | 협찬 배너·SSRF 차단·OAuth 세션 쿠키 영구화 | **PASS** | 35.5s · 39/39 통과 |
| L2 통합 | `mock_editor_test` | 가짜 에디터·발행 이중 차단·협찬/배너 가드 | **PASS** | 98.7s · PASS  텍스트 검증 1회 통과  {"checked_sentences": 22, "missing_or_out_of_order": [], "count_mismatch": {}, " |
| L2 통합 | `draft_job_test` | stdio MCP 비동기 임시저장·재시작 복구 | **PASS** | 11.0s · 3개 항목 통과 |
| L3 시스템 | `mcp_contract_test` | MCP 도구 설명·지침 계약·보안 불변식·폴더 README 검증 | **PASS** | 0.4s · 18/18 통과 |
| L3 시스템 | `fixture_replay_test` | 실환경 실패 DOM 픽스처(강남맛집 탭 배너 등) 재현 검증 | **PASS** | 2.7s · 3/3 통과 |
| L3 시스템 | `live_readonly_smoke` | 실환경 읽기 전용 사이트 도달성·가드 오탐 점검 | **SKIP** | --live 미지정(선택 실행) |
<!-- AUTO_RESULTS_END -->

---

## 3. 절대 깨지면 안 되는 핵심 안전 규칙 (불변식 점검)
- [x] **발행 버튼 이중 차단**: 자동화 브라우저에서 글 발행이 절대 눌리지 않음 (`mock_editor_test`, `mcp_contract_test`)
- [x] **하단 같은 카테고리 추천 링크 계약·오탐 차단**: 같은 카테고리만 추천(`topic=None`·0건 시 다른 카테고리 대체 금지), `quote → banner → intro_text → link 1개` 순서, 고정 4줄 한정 예외로 이모지·겹침·Gemini 수정 범위 오탐 0건 (`formatting_test`, `archive_test`, `place_blog_test`, `mcp_contract_test`)
- [x] **대표 썸네일 임의 생성 금지(2단계 확인 게이트)**: `plan_thumbnail(user_confirmed=False)`에서는 터널을 열지 않고 반드시 사용자 확인(`STOP_AND_ASK_USER_CONFIRMATION`)을 먼저 받음 (`thumbnail_test`, `thumbnail_flow_test`, `mcp_contract_test`)
- [x] **일회용 `cloudflared` 업로드 보안·정리**: GPS/EXIF 제거, 192비트 난수 토큰, 오경로 404, `HEAD` 쿼터 비소모, 최대 2회 GET 후 410·자동 종료, 90초 TTL 및 `atexit` 프로세스 정리, 미설치 시 수동 드래그 폴백 (`thumbnail_test`, `thumbnail_flow_test`, 직전 `live_readonly_smoke --live` 7/7)
- [x] **Canva 내보내기 SSRF·도메인 화이트리스트 차단**: `https://` + `*.canva.com` / `*.canva-static.com` / `*.canva.cn` 외 전면 거부, DNS 리바인딩·302 리다이렉트 사설/메타데이터 IP(`169.254.169.254`) 차단, 10MiB 상한, Pillow 검증·GPS 제거·원자적 저장 (`thumbnail_test`, `thumbnail_flow_test`, `mcp_contract_test`)
- [x] **협찬 배너 추적 URL 보존 및 비활성 탭 추출**: `banner_ref` 클립보드 붙여넣기 원본 추적 주소 유지 및 위젯 오탐 차단 (`fixture_replay_test`, `sponsor_banner_test`, `mcp_contract_test`)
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

### A. 협찬 배너 (강남맛집 비활성 탭 · 외부 추적 URL 유지)
- [ ] 강남맛집 캠페인 URL을 전달했을 때 다른 브라우저로 우회하지 않고 `fetch_sponsor_banner`를 호출하며, 비활성 `'캠페인가이드'` 탭 안의 `#협찬` 스폰서배너가 `banner_ref`로 정상 수집되는가?
- [ ] `write_post`로 임시저장한 글을 실제 네이버 에디터에서 열었을 때 배너 이미지가 정상 표시되고 대표사진(`대표`) 배지를 뺏지 않았으며(선택: 개발자도구에서 `img src` 원본 추적 주소 유지), 하단 배너가 있는 경우 `마무리 상자 → 하단 배너 → 추천 링크` 순서로 들어갔는가?

### B. Canva MCP + `cloudflared` 대표 썸네일
- [ ] 새 대화에서 “설치 점검해줘”(`check_setup`) 실행 시 `Canva 썸네일 업로드(cloudflared)`가 `/opt/homebrew/bin/cloudflared`로 표시되는가?
- [ ] 대표 이미지를 지정했을 때 Claude가 임의로 만들지 않고 `plan_thumbnail(user_confirmed=False)`로 문구·추천 스타일을 먼저 되묻는가?
- [ ] 승인 후 Claude 아티팩트가 아닌 **로그인된 본인 Canva 계정**에 사진이 올라가 편집 가능한 썸네일이 만들어지고(미로그인 시 커넥터 로그인 안내 후 중단), 수정 완료 후 `import_canva_thumbnail` → `write_post` 첫 대표사진(`대표`)으로 정상 반영되는가?

### C. 글 하단 같은 카테고리 추천 글 링크 자동 삽입
- [ ] 블로그 글 작성 시 별도 요청 없이도 Claude가 `my_post_links(topic=글 주제, guide_ref=writing_ref)`를 호출해 **같은 카테고리의 내 다른 발행글 1개**만 고르는가(같은 카테고리 글이 0건인 새 주제는 링크 생략)?
- [ ] 실제 네이버 에디터 임시저장 결과에서 마무리 상자(및 하단 배너) 아래에 고정 안내 4줄(`‼️☝️잠깐!☝️‼️` · `**저희가 추천하는 다른 {도메인}도 궁금하신가요??**` · `**아래 글도 읽어보고 가세요**` · `⬇️ 🤍 ⬇️ 🤍 ⬇️`)의 이모지·굵게 표시가 유지되고 저장 직전 텍스트 전문 대조를 통과하며, 그 아래 같은 카테고리 OG 링크 카드 1개가 정상 표시되는가?
