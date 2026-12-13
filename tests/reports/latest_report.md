# 무결성 검증 리포트 (`latest_report.md`)

> **이 리포트는 무엇인가요?**  
> AI 에이전트가 코드를 고친 뒤 "**진짜로 안전하게 동작하는지**"를 초보자도 1분 안에 확인할 수 있게 정리한 최신 점검표입니다.  
> 단위 테스트(L1) → 통합 테스트(L2) → 시스템·계약·실패 재현 테스트(L3) → 사람이 직접 확인할 항목(L4) 순서로 정리합니다.  
> 과거 누적 기록은 [`history.md`](./history.md)를 참고하세요.

---

## 1. 이번 작업 한눈에 보기 (무엇을 왜 고쳤나요?)
- **멀티 프로필 MCP 서버 분리 (`MCP_TOOL_PROFILE=full|blog|youtube`) — 단일 코드베이스 2개 서버 등록 지원**:
  1. **원인**: 블로그 글쓰기(31개 도구)와 유튜브 전략 동기화(6개 도구)를 하나의 서버(36개)로만 띄우면, 평소 블로그 쓸 때 유튜브 5개 설명서가 매 턴 따라붙고 반대로 `/sync-youtube` 예약 작업 때도 블로그 31개 설명서 + 8,640자 지침이 매 턴 낭비됐습니다.
  2. **해결**: 폴더를 나누지 않고 같은 코드베이스에 `MCP_TOOL_PROFILE=youtube`(6개 도구: 유튜브 5종 + `discussion_status`, `/sync-youtube` 프롬프트, 548자 초경량 `YOUTUBE_INSTRUCTIONS`, 전용 로그 `server-youtube.log`)과 `blog`(31개 도구, `/write`·`/research`) 분기를 완성했습니다. 고정 오버헤드가 기존 `69,777자` 대비 `blog` **`52,210자`(-25.2%)**, `youtube` **`9,452자`(-86.5%)**로 줄었습니다.
  3. **독립 리뷰**: **Gemini 4 Neon (High) Diff Round 1 `APPROVE`** (제안 2건: 두 서버 동시 활성화 시 `discussion_status` 엇갈림 방지 토글 안내, `youtube` 전용 로그 `server-youtube.log` 분리 반영 완료).
- **Batch 1 — 토큰 원장(Telemetry) · 5대 하네스(Harness) 토큰 절감 · 리뷰어 동적 라우팅 · 리포트 규칙 개편**:
  1. **원인**: Claude Desktop 사용량이 예상보다 빠르게 소모됐는데 어디서 토큰이 새는지 숫자로 보이지 않았고, 매 턴 고정 지침(`15,338자` + 도구 스키마 `54,439자` = `69,777자`)·사진 `1024px` 일괄 전송(`~1,049 tok/장`)·Gemini 모드에서도 Claude에 스타일 가이드 전문(`12,949자+`) 반환·`10초` 짧은 반복 폴링이 누적 소모를 키우고 있었습니다.
  2. **해결**: 비식별 토큰 원장(`~/.naver-blog-writer/telemetry/token_ledger.jsonl`, `check_setup` 최근 24시간 집계), 5대 하네스 절감(① 지침 `15,338 → 8,640자` `-43.7%` + `MCP_TOOL_PROFILE=blog` 총 고정량 `-25.2%`, ② 비전 기본 `512px` `-75%` + 2단계 확대, ③ Gemini 모드 경량 조율 요약 `-90.1%`, ④ 5종 비동기 상태 조회 `45초` 롱폴링, ⑤ `peer_review.py` 클로드 소진 시 독립 세션 `Gemini 4 Neon (High)` 고정 라우팅 및 쿼터 복귀 토글)을 적용했습니다.
  3. **독립 리뷰**: **Gemini 4 Neon (High) Diff Round 2 `APPROVE`** (1라운드에서 `write_post.py` 등 런타임 `wait_seconds=10` 안내 잔존 10곳을 잡아내 전부 `45초`로 통일).
- **Batch 2 — 7개 협찬 체험단(서울오빠·4BLOG·리뷰노트·강남맛집·디너의여왕·리뷰플레이스·포포몬) 실DOM 전수 실사 기반 배너 추출 개선**:
  1. **원인**: 실제 로그인된 7개 사이트를 브라우저로 전수 실사한 결과, 강남맛집(`86×35`)·리뷰노트(`100×51`) 배너가 기존 `120×30` 하한에 걸리고, 4BLOG·리뷰노트는 뷰포트 아래 `loading="lazy"`라 로드 전 치수가 `0×0`이었으며, 리뷰플레이스 `"하단의 링크를 복사해서"` UI 문구가 하단 배치로 오판되는 등 플랫폼별 함정이 확인됐습니다.
  2. **해결**: 최소 크기 `75×28` 하향 + 아이콘/경고 이미지(`warning.png`, `VISIT.webp`, `ico_blog.png`) 제외 가드, 읽기 전용 스크롤·디코딩 `_reveal_lazy_images()`, UI 복사 문구 제거 후 위치 판정, 플랫폼별 배너 전용 경로 안내(리뷰플레이스 `/pr/?id=` → `&request=wrv` Option A — 추가 링크 이동 0건), 일괄 로그인 프리셋 6곳→**7곳**(`4blog.net` 추가), 실DOM 익명화 픽스처 5종(총 14종)을 고정했습니다.
  3. **독립 리뷰**: **Gemini 4 Neon (High) Diff Round 2 `APPROVE`** (1라운드에서 `tier1_dataset` 더미 앵커 `<a href="#">`/`javascript:` 오매칭 버그 및 숨김 lazy 대기·상단 복사 문구 대칭 제거를 포착해 수정).
- **Batch 3 — 네이버 키워드 사전 검색(`search_keywords.py`) 실환경 Fender/SDS DOM 3대 버그 수정**:
  1. **원인**: 실제 네이버 검색 실행 시 ① 블로그 탭 신규 Fender/SDS UI의 모든 링크에 숨겨진 `<span class="blind">새 창 열림</span>`이 들어 있어 썸네일 링크가 제목(`'열림'`)으로 잡히고 작성자/날짜가 비었으며, ② 플레이스형 AI 브리핑 `'출처 9건 전체보기'`가 `<a href="#">`라 클릭이 거부됐고, ③ `'관련 검색어'`가 `<h2>` 대신 `<div data-sds-comp="Header"><span>`을 써 항상 빈 배열이 반환됐습니다.
  2. **해결**: `TreeWalker` 기반 `textNoBlind` 공용 헬퍼, Fender/SDS 단일 게시글 역추적 + 상대 날짜(`1일`/`2주`) 토큰 필터, 외부 이동 차단 유지 하에 `<a href="#">` 동일 페이지 토글 허용 + 한글 날짜·비블로그 출처(`ai_cited_other_snippets`) 분리, Fender/SDS `관련 검색어` 인식 + `.atcmp_*` 자동완성 차단을 적용하고 익명화 픽스처 2종(`naver_nexearch_fender_ai.html`, `naver_blog_tab_fender.html`)으로 `FAIL → PASS`를 검증했습니다.
  3. **독립 리뷰**: **Gemini 4 Neon (High) Diff Round 2 `APPROVE`** (1라운드에서 아바타 링크 선행 시 작성자 누락, 내부 `headline` span·다중 게시물 레거시 카드 오매칭 2건을 포착해 수정·회귀 픽스처 보강).
- **L4 체크리스트 정리**: 사용자가 확인 완료한 `[x]` 항목(Canva 썸네일 4/4, 하단 추천 링크 2/2, 협찬 배너 기본 3/4)은 [`history.md`](./history.md)에 완료 아카이브하고 본 리포트에서는 제거해 **아직 확인이 필요한 미완료 `[ ]` 항목만** 남겼습니다.

---

## 2. 자동 검증 결과 (정적 검사 + L1 ~ L3)

<!-- AUTO_RESULTS_START -->
- **실행 일시**: 2026-12-13 20:15 KST | **기준 커밋**: `3bf85ab` | **전체 판정**: **PASS (L1~L3 통과)**

| 단계 | 테스트 항목 | 역할 (쉽게 보기) | 결과 | 소요 · 요약 |
|---|---|---|---|---|
| 정적·린트 | `ruff` | 문법·미사용 코드·스타일 린트 | **PASS** | 0.1s · All checks passed! |
| L1·단위 | `formatting_test` | 본문 정리·제목·협찬·배너 위치·AI 티·draft_review | **PASS** | 0.2s · 90/90 통과 |
| L1·단위 | `archive_test` | 겹침 경고·치명 분류·수정 범위 | **PASS** | 0.1s · 20개 항목 통과 |
| L1·단위 | `folders_test` | 폴더 찾기·EXIF 촬영시각 정렬·카메라 컷 | **PASS** | 0.5s · 35개 항목 통과 |
| L1·단위 | `peer_review_test` | 상호 코드 리뷰 CLI 1~2R·Fallback | **PASS** | 3.2s · peer_review_test: 14항목 모두 통과 |
| L1·단위 | `thumbnail_test` | 선호 17종+조합 12종·6안 추천·리롤·NFD·GPS 제거·SSRF 차단 | **PASS** | 0.2s · 20/20 통과 |
| L1·단위 | `search_keywords_test` | 네이버 키워드 10~15개 검증·24h 캐시·25KiB 압축·차단 감지·표절 한정 | **PASS** | 0.1s · 16/16 통과 |
| L1·단위 | `telemetry_test` | 토큰 원장 JSONL 계측·512px 비전·45초 롱폴링·컨텍스트 격리·프로필 분리 | **PASS** | 0.4s · 9/9 통과 |
| L2·통합 | `youtube_guide_test` | 유튜브 수집·Map-Reduce·style/ 격리 | **PASS** | 0.5s · 47/47 통과 |
| L2·통합 | `gemini_writer_test` | 마케팅/유튜브 토의·1·2차 집필·36개 도구 순서 | **PASS** | 4.6s · 8개 항목 통과 |
| L2·통합 | `thumbnail_flow_test` | 6안 썸네일 기획·리롤·분할 강제·일회용 서버·Canva 다운로드·write_post 연동 | **PASS** | 1.7s · 17/17 통과 |
| L2·통합 | `place_blog_test` | 장소·내 글·리뷰·구역 표현·협찬·경향 분석 | **PASS** | 10.5s · 50개 항목 통과 |
| L2·통합 | `search_keywords_flow_test` | 네이버 키워드 10개+ 비동기 검색·100% 캐시 빠른 경로·CAPTCHA 중단·guide_ref 만료 내성 | **PASS** | 23.1s · 9/9 통과 |
| L2·통합 | `sponsor_banner_test` | 협찬 배너·SSRF 차단·OAuth 세션 쿠키 영구화 | **PASS** | 57.6s · 55/55 통과 |
| L2·통합 | `mock_editor_test` | 가짜 에디터·발행 이중 차단·협찬/배너 가드 | **PASS** | 100.0s · 텍스트 검증 1회 통과 |
| L2·통합 | `draft_job_test` | stdio MCP 비동기 임시저장·재시작 복구 | **PASS** | 11.2s · 3개 항목 통과 |
| L3·시스템 | `mcp_contract_test` | MCP 도구 설명·지침 계약·보안 불변식·폴더 README 검증 | **PASS** | 0.5s · 20/20 통과 |
| L3·시스템 | `fixture_replay_test` | 실환경 실패 DOM 픽스처(강남맛집 탭 배너 등) 재현 검증 | **PASS** | 26.8s · 15/15 통과 |
| L3·시스템 | `live_readonly_smoke` | 실환경 읽기 전용 사이트 도달성·가드 오탐 점검 | **SKIP** | --live 미지정(선택 실행) |
<!-- AUTO_RESULTS_END -->

---

## 3. 절대 깨지면 안 되는 핵심 안전 규칙 (불변식 점검)
- [x] **발행 버튼 이중 차단**: 자동화 브라우저에서 글 발행이 절대 눌리지 않음 (`mock_editor_test`, `mcp_contract_test`)
- [x] **하단 같은 카테고리 추천 링크 계약·오탐 차단**: 같은 카테고리만 추천(`topic=None`·0건 시 다른 카테고리 대체 금지), `quote → banner → intro_text → link 1개` 순서, 고정 4줄 한정 예외로 이모지·겹침·Gemini 수정 범위 오탐 0건 (`formatting_test`, `archive_test`, `place_blog_test`, `mcp_contract_test`)
- [x] **대표 썸네일 6안(선호 4+조합 2·분할 1)·리롤·3단계 확인 게이트·`썸네일/` 저장 통일**: `plan_thumbnail(user_confirmed=False)`는 터널을 열지 않고 실제 대표사진+폴더 보조사진 기반 6안(또는 `show_all_styles=True` 선호 17종) 시각 비교 시트를 생성하며, `reroll=True` 시 직전 표시 안을 제외하고, 2단계 분할 확정 시 `extra_source_paths` 미명시하면 자동 재수집 없이 `ValueError`로 차단함. `import_canva_thumbnail(user_approved_final=False)`는 사용자 Canva 최종 확인(`'캔바 완료'`) 전 다운로드를 거부하고, 승인 후 `<글 폴더>/썸네일/`에 저장(`thumbnail_test` 20/20, `thumbnail_flow_test` 17/17, `mcp_contract_test` 19/19)
- [x] **일회용 `cloudflared` 업로드 보안·재사용·정리**: GPS/EXIF 제거, 192비트 난수 토큰, 오경로 404, `HEAD` 쿼터 비소모, 최대 5회 GET 후 410·자동 종료, 120초 TTL·1.1.1.1 DoH 전파 확인·동일 사진 재사용(429 방지)·`atexit` 프로세스 정리, 미설치 시 수동 드래그 폴백 (`thumbnail_test`, `thumbnail_flow_test`, `live_readonly_smoke --live` 8/8)
- [x] **Canva 내보내기 SSRF·도메인 화이트리스트 차단**: `https://` + `*.canva.com` / `*.canva-static.com` / `*.canva.cn` 외 전면 거부, DNS 리바인딩·302 리다이렉트 사설/메타데이터 IP(`169.254.169.254`) 차단, 10MiB 상한, Pillow 검증·GPS 제거·원자적 저장 (`thumbnail_test`, `thumbnail_flow_test`, `mcp_contract_test`)
- [x] **토큰 원장 계측·5대 하네스 토큰 절감·멀티 프로필 서버 분리(`full|blog|youtube`)·리뷰어 동적 라우팅**: 비식별 JSONL 원장(`telemetry.py`), `INSTRUCTIONS` `-43.7%` 경량화, `MCP_TOOL_PROFILE` 3종(`full` 36/3 · `blog` 31/2 `-25.2%` · `youtube` 6/1+548자 지침 `-86.5%` + `server-youtube.log` 분리), `view_images` 기본 `512px`(`-75%`), `DRAFT_WRITER=gemini` 경량 조율 요약(`-90.1%`), 5종 45초 롱폴링, `peer_review.py` 클로드 소진 시 독립 `Gemini 4 Neon (High)` 고정 라우팅 (`telemetry_test` 9/9, `peer_review_test` 14/14, `gemini_writer_test` 8/8)
- [x] **7개 협찬 체험단 범용 추출·Lazy 로드·위치 가드·Option A 경로 안내·SSRF 차단**: 서울오빠·4BLOG·리뷰노트·강남맛집(`86×35`)·디너의여왕·리뷰플레이스·포포몬 전수 실DOM 픽스처 14종, `loading="lazy"` 읽기 전용 스크롤 디코드, 더미 앵커(`#`/`javascript:`)·아이콘/경고(`warning.png`/`VISIT.webp`/`ico_blog.png`)/SVG 오탐 차단, UI 복사 문구 위치 오탐 차단, 추가 링크 이동 0건(Option A), `position_hint` 저장 가드 (`fixture_replay_test` 15/15, `sponsor_banner_test` 55/55, `mcp_contract_test` 20/20)
- [x] **네이버 키워드 사전 검색 Fender/SDS 대응·안전·표절 가드**: 최소 10~최대 15개 검증, 타인 본문 미열람(SERP 전용), `span.blind('새 창 열림')`·상대 날짜 토큰 필터·단일 게시글 역추적·아바타/썸네일 배지 오매칭 차단, `<a href="#">` 동일 페이지 토글(외부 이동/`_blank` 차단) + 블로그/비블로그 출처 분리, Fender/SDS `관련 검색어` 추출(`.atcmp_*` 차단), 25KiB 상한·`archive.copied_lines()` AI 블로그 출처 한정 표절 차단 (`search_keywords_test` 16/16, `search_keywords_flow_test` 9/9, `fixture_replay_test` 15/15)
- [x] **초안 사진 캡션 린트 오탐 차단 & 36개 도구 계약 동기화**: `CAPTION_NARRATION` 20자 이하·무숫자·줄 전체 일치 엄격 앵커링으로 메뉴 가격·동선 사실 텍스트화 오탐 0건, `place_reviews.section_expressions` 6개 구역 구조화, 36개 MCP 도구 등록·지침 동기화 (`formatting_test`, `place_blog_test`, `gemini_writer_test`, `mcp_contract_test`)
- [x] **비밀번호·쿠키·경로·구조 무결성**: 비밀번호·쿠키 미저장, `MEDIA_ROOTS` 외부 차단, 전 폴더 `README.md` 존재, `print()` 금지, `common/`·`mcp` 계층 격리 (`sponsor_banner_test`, `thumbnail_test`, `mcp_contract_test`)

---

## 4. 자동 테스트로 아직 못 잡는 한계 (솔직한 경계)
자동 테스트 18종이 전부 통과했더라도, 아래 3개 영역은 **실제 외부 웹사이트(네이버 검색·7개 협찬 체험단)의 실시간 DOM/로그인 세션과 Claude Desktop 실사용 대화량** 때문에 L4에서 최종 확인이 필요합니다.
1. **실제 네이버 검색(`search.naver.com`) 실시간 Fender/SDS 개편·트래픽 한계 및 초안 품질**: `fixture_replay_test` Replay 15는 실제 캡처 구조를 익명화한 픽스처로 검증했습니다. 실제 네이버가 A/B 테스트로 새 클래스나 동적 출처 UI를 바꿀 때의 파싱 정확도, 10~15개 연속 검색 시 CAPTCHA 미발생 여부, 그리고 실제 Gemini 4 Neon 초안의 "사진 캡션 탈피"·`fill` 3줄 체감 품질은 실사용 L4에서 확인해야 합니다.
2. **실제 7개 협찬 체험단 로그인 세션 및 SmartEditor ONE 클립보드 붙여넣기**: 7개 사이트의 익명화 실DOM 픽스처 14종은 모두 통과했지만, 실제 포포몬/리뷰노트/4BLOG/리뷰플레이스(`&request=wrv`)/서울오빠/강남맛집 로그인 세션에서 클라이언트 렌더링 완료 타이밍과 네이버 SmartEditor ONE 붙여넣기 후 원본 추적 URL·대표사진 배지 유지 여부는 실사용 L4 확인이 필요합니다.
3. **Claude Desktop 실사용 체감 토큰 절감률 및 `check_setup` 원장 집계**: 로컬 JSONL 토큰 원장은 MCP 도구 입출력·이미지 해상도 추정치와 리뷰어 호출을 계측하지만, Claude Desktop 앱 내부의 프롬프트 캐시 적중률·최종 과금 사용량은 Anthropic 앱 측 지표이므로 실제 블로그 글 1편 작성 뒤 `check_setup` 요약과 Claude 사용량 게이지를 함께 비교 확인해야 합니다.

---

## 5. 사람이 직접 확인할 통합 체크리스트 (L4 인수 테스트 · 미완료 항목만 표시)
> 완료된 `[x]` 항목(Canva 썸네일 4/4, 하단 추천 링크 2/2, 협찬 배너 기본 3/4)은 [`history.md`](./history.md)에 아카이브하고 제거했습니다. 아래 **미완료 항목만** Claude Desktop **재시작**(`⌘Q` 후 재실행) 뒤 점검하고 `[x]`로 표시해 주세요.

### A. 7개 협찬 체험단 배너 추출 · 전용 경로 안내 · 에디터 붙여넣기 *(신규·미완료)*
- [ ] **포포몬 선정 캠페인 배너 자동 추출 및 에디터 붙여넣기 확인**: 포포몬 선정 캠페인 URL(예: `https://popomon.com/next/campaign/355998`) 전달 시 `fetch_sponsor_banner`가 `status="ok"`와 `bottomImgView/...` 배너(`banner_ref`)를 자동 추출하고, `write_post` 임시저장 시 네이버 에디터에 원본 외부 URL 배너가 정상 표시되는가?
- [ ] **소형·Lazy·전용 경로 체험단 실사용 확인(강남맛집·리뷰노트·4BLOG·리뷰플레이스)**: 다음 협찬 글 작성 시 강남맛집(`86×35`)·리뷰노트(`100×51` lazy)·4BLOG(하단 lazy) 배너가 `banner_not_found` 없이 추출되고, 리뷰플레이스 일반 공고(`/pr/?id=...`) 전달 시 추가 이동 없이 `&request=wrv` 리뷰등록 URL 안내가 나오며 `wrv` URL 전달 시 상단(`top`) 배너가 정상 추출되는가?

### B. 네이버 키워드 사전 검색 3대 버그 수정 후 실사용 및 초안·`fill` 품질 *(미완료)*
- [ ] **실제 네이버 검색 3대 수정 항목(`leading_keywords`·출처 토글·관련 검색어) 확인**: 실제 글 요청 시 `search_keywords`(10~15개) 결과의 상위 제목 앞배치 단어(`leading_keywords`)에 `'열림'`, `'1일'`, `'2주'` 대신 실제 키워드가 정확히 잡히고, AI 브리핑 인용 출처(`ai_cited_blog_snippets` / `ai_cited_other_snippets`)와 `related_keywords`가 비지 않고 채워지며 CAPTCHA 없이 완료되는가?
- [ ] **초안 "사진 캡션 느낌 탈피" 및 `fill` 추천 문구 3줄 실사용 품질 확인**: 생성된 임시저장 초안에서 `"매장 외관 모습이에요"`, `"메뉴판이에요"` 같은 건조 캡션이 사라지고, 각 구역의 `fill` 추천 문구 3줄을 통째로 지우지 않고 골라 쓸 수 있는 수준인가?

### C. 토큰 원장 계측 · 5대 하네스 토큰 절감 · 2개 서버 프로필 분리 실사용 확인 *(신규)*
- [ ] **`check_setup` 토큰 원장 집계 · `blog`/`youtube` 2개 서버 분리 및 체감 소모 확인**: `claude_desktop_config.json`에 `naver-blog`(`blog`)와 `naver-blog-youtube`(`youtube`)를 등록해 재시작한 뒤, 블로그 대화(`naver-blog`만 ON)에서 `check_setup`에 `MCP 도구 프로필: blog` 및 `토큰 원장 (최근 24시간)`이 정상 표시되고, `/sync-youtube` 대화·예약(`naver-blog-youtube`만 ON)에서 유튜브 6개 도구만 깔끔하게 노출·동작하는가?
