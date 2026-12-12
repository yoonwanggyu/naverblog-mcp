# 무결성 검증 리포트 (`latest_report.md`)

> **이 리포트는 무엇인가요?**  
> AI 에이전트가 코드를 고친 뒤 "**진짜로 안전하게 동작하는지**"를 초보자도 1분 안에 확인할 수 있게 정리한 최신 점검표입니다.  
> 단위 테스트(L1) → 통합 테스트(L2) → 시스템·계약·실패 재현 테스트(L3) → 사람이 직접 확인할 항목(L4) 순서로 정리합니다.  
> 과거 누적 기록은 [`history.md`](./history.md)를 참고하세요.

---

## 1. 이번 작업 한눈에 보기 (무엇을 왜 고쳤나요?)
- **네이버 키워드 10~15개 사전 검색(AI 브리핑·블로그 탭 상위 10개 SERP) 추가 및 초안·`fill` 추천 문구 고도화 (유튜브 `_ctEBxU2CmI` 전략 내재화, A안 + 0절 최우선순위 반영, 썸네일·`place_reviews` 100% 유지)**:
  1. **원인**: 기존 분석(내 글 5 + 경향 10 + 같은 장소 리뷰 10 + 협찬 5)은 문체·포맷·차별화 중심이라 실제 네이버 검색에서 AI 브리핑이 뜨는 키워드·인용 출처·블로그 탭 상위 10개 제목 어순을 사전 검증하지 못했고, 초안 본문에 `"매장 외관 모습이에요"`, `"메뉴판이에요"` 같은 사진 캡션형 문장과 추상적인 `fill` 추천 문구가 반복돼 사용자가 직접 지우고 다시 쓰는 수고가 컸습니다.
  2. **해결**:
     - **네이버 키워드 사전 검색 엔진 & 비동기 MCP 도구 2종 (`core/analysis/search_keywords.py`, `tools/blog/search_keywords.py`, `tools/blog/search_keywords_status.py`)**: 최소 10~최대 15개 후보 키워드의 통합검색(AI 브리핑 요약·`'출처 N건 전체보기'` 비-링크 안전 클릭 확장·출처 스니펫·상단 섹션·연관어), 블로그 탭 상위 10개(제목·스니펫·`<mark>` 강조 키워드·내 블로그 순위), 보조 자동완성(`ac.search.naver.com/nx/ac`)만 SERP로 수집합니다(타인 본문 열람 없음). 키워드 간 2.5~4.5초 랜덤 휴식·5개마다 6.0~9.0초 배치 휴식·24시간 원자적 캐시(`asyncio.to_thread`, 100% 적중 시 Chrome 미실행 즉시 반환)·`browser.is_busy()` 사전 잠금 확인·CAPTCHA/403/429 즉시 중단·25KiB 바이트 상한 재귀 정제 부착·`guide_ref` 만료 내성·전건 실패 시 `status="failed"` 및 기존 evidence 보호를 적용했습니다.
     - **표절 가드 범위 분리 (`core/editor/archive.py`)**: `comparison_posts()` 합류로 인한 150건 오탐·`compared_with` 폭증을 차단하고, AI 브리핑 인용 블로그 스니펫(최대 25개)만 `copied_lines()`의 85% 문장 유사도 차단에만 한정 연결했습니다.
     - **초안 캡션 탈피 및 다중 근거 `fill` 고도화 (`post_analysis.py`, `place_reviews.py`, `formatting.py`, `editorial_council.py`, `writing_packet.py`)**: `place_reviews` 감상 재료를 6개 구역(`section_expressions`)으로 구조화하고, 엄격 앵커링된 `CAPTION_NARRATION`(20자 이하·무숫자·줄 전체 일치만 감지해 사실 텍스트화 오탐 0건) 린트를 신설했으며, `AgreedPlan.ai_briefing_strategy` 추가 및 `fill` 3줄 역할 분화(① AI 인용·키워드 결합 완결형 / ② 내 말투 생생 경험형 / ③ 상황 추천·솔직 팁형, 각 20~48자), 도입 첫 1~2줄 가치 입증, 메뉴판·가격표 등 사진 속 정보의 본문 텍스트화를 반영했습니다.
     - **지침·문서·계약 동기화 (`style/default.md` 0절 최우선순위 포함)**: `style/default.md` 0절에서 `search_keywords`를 전략·키워드·맥락 1순위(사용자 요청·절대 규칙·11절 다음, 부록 C·10절·리뷰·부록 B보다 우선)로 고정하고, `writing_rules.py` · `server.py` · `prompts/write.py` · `CLAUDE.md`(8번째 외부 읽기 항목) · `README.md`(도구 36개) · 전체 폴더 `README.md`를 동기화했습니다.
- **L4 테스트 현황**: 기존 A-3·B-4 미완료 항목 2건에 더해, 이번 신규 기능의 실제 네이버 검색 DOM 파싱 및 초안 캡션 탈피·`fill` 실사용 품질 확인 항목(D-1, D-2)을 추가했습니다.
- **상호 코드 리뷰 상태**: **독립 세션 읽기 전용 Gemini 4 Neon (High) Plan Round 2 `APPROVE` + Diff Round 2 `APPROVE`** (Diff Round 1 지적 4건 + 단순화·세부 3건 전부 반영 완료)

---

## 2. 자동 검증 결과 (정적 검사 + L1 ~ L3)

<!-- AUTO_RESULTS_START -->
- **실행 일시**: 2026-12-13 00:02 KST | **기준 커밋**: `2269347` | **전체 판정**: **PASS (L1~L3 통과)**

| 단계 | 테스트 항목 | 역할 (쉽게 보기) | 결과 | 소요 · 요약 |
|---|---|---|---|---|
| 정적·린트 | `ruff` | 문법·미사용 코드·스타일 린트 | **PASS** | 0.1s · All checks passed! |
| L1·단위 | `formatting_test` | 본문 정리·제목·협찬·배너 위치·AI 티·draft_review | **PASS** | 0.1s · 90/90 통과 |
| L1·단위 | `archive_test` | 겹침 경고·치명 분류·수정 범위 | **PASS** | 0.1s · 20개 항목 통과 |
| L1·단위 | `folders_test` | 폴더 찾기·EXIF 촬영시각 정렬·카메라 컷 | **PASS** | 0.5s · 35개 항목 통과 |
| L1·단위 | `peer_review_test` | 상호 코드 리뷰 CLI 1~2R·Fallback | **PASS** | 2.2s · peer_review_test: 10항목 모두 통과 |
| L1·단위 | `thumbnail_test` | 선호 17종+조합 12종·6안 추천·리롤·NFD·GPS 제거·SSRF 차단 | **PASS** | 0.2s · 20/20 통과 |
| L1·단위 | `search_keywords_test` | 네이버 키워드 10~15개 검증·24h 캐시·25KiB 압축·차단 감지·표절 한정 | **PASS** | 0.1s · 15/15 통과 |
| L2·통합 | `youtube_guide_test` | 유튜브 수집·Map-Reduce·style/ 격리 | **PASS** | 0.5s · 47/47 통과 |
| L2·통합 | `gemini_writer_test` | 마케팅/유튜브 토의·1·2차 집필·36개 도구 순서 | **PASS** | 4.5s · 8개 항목 통과 |
| L2·통합 | `thumbnail_flow_test` | 6안 썸네일 기획·리롤·분할 강제·일회용 서버·Canva 다운로드·write_post 연동 | **PASS** | 1.6s · 17/17 통과 |
| L2·통합 | `place_blog_test` | 장소·내 글·리뷰·구역 표현·협찬·경향 분석 | **PASS** | 9.9s · 50개 항목 통과 |
| L2·통합 | `search_keywords_flow_test` | 네이버 키워드 10개+ 비동기 검색·100% 캐시 빠른 경로·CAPTCHA 중단·guide_ref 만료 내성 | **PASS** | 22.9s · 9/9 통과 |
| L2·통합 | `sponsor_banner_test` | 협찬 배너·SSRF 차단·OAuth 세션 쿠키 영구화 | **PASS** | 43.8s · 46/46 통과 |
| L2·통합 | `mock_editor_test` | 가짜 에디터·발행 이중 차단·협찬/배너 가드 | **PASS** | 99.2s · 텍스트 검증 1회 통과 |
| L2·통합 | `draft_job_test` | stdio MCP 비동기 임시저장·재시작 복구 | **PASS** | 10.8s · 3개 항목 통과 |
| L3·시스템 | `mcp_contract_test` | MCP 도구 설명·지침 계약·보안 불변식·폴더 README 검증 | **PASS** | 0.4s · 20/20 통과 |
| L3·시스템 | `fixture_replay_test` | 실환경 실패 DOM 픽스처(강남맛집 탭 배너 등) 재현 검증 | **PASS** | 12.6s · 8/8 통과 |
| L3·시스템 | `live_readonly_smoke` | 실환경 읽기 전용 사이트 도달성·가드 오탐 점검 | **SKIP** | --live 미지정(선택 실행) |
<!-- AUTO_RESULTS_END -->

---

## 3. 절대 깨지면 안 되는 핵심 안전 규칙 (불변식 점검)
- [x] **발행 버튼 이중 차단**: 자동화 브라우저에서 글 발행이 절대 눌리지 않음 (`mock_editor_test`, `mcp_contract_test`)
- [x] **하단 같은 카테고리 추천 링크 계약·오탐 차단**: 같은 카테고리만 추천(`topic=None`·0건 시 다른 카테고리 대체 금지), `quote → banner → intro_text → link 1개` 순서, 고정 4줄 한정 예외로 이모지·겹침·Gemini 수정 범위 오탐 0건 (`formatting_test`, `archive_test`, `place_blog_test`, `mcp_contract_test`)
- [x] **대표 썸네일 6안(선호 4+조합 2·분할 1)·리롤·3단계 확인 게이트·`썸네일/` 저장 통일**: `plan_thumbnail(user_confirmed=False)`는 터널을 열지 않고 실제 대표사진+폴더 보조사진 기반 6안(또는 `show_all_styles=True` 선호 17종) 시각 비교 시트를 생성하며, `reroll=True` 시 직전 표시 안을 제외하고, 2단계 분할 확정 시 `extra_source_paths` 미명시하면 자동 재수집 없이 `ValueError`로 차단함. `import_canva_thumbnail(user_approved_final=False)`는 사용자 Canva 최종 확인(`'캔바 완료'`) 전 다운로드를 거부하고, 승인 후 `<글 폴더>/썸네일/`에 저장(`thumbnail_test` 20/20, `thumbnail_flow_test` 17/17, `mcp_contract_test` 19/19)
- [x] **일회용 `cloudflared` 업로드 보안·재사용·정리**: GPS/EXIF 제거, 192비트 난수 토큰, 오경로 404, `HEAD` 쿼터 비소모, 최대 5회 GET 후 410·자동 종료, 120초 TTL·1.1.1.1 DoH 전파 확인·동일 사진 재사용(429 방지)·`atexit` 프로세스 정리, 미설치 시 수동 드래그 폴백 (`thumbnail_test`, `thumbnail_flow_test`, `live_readonly_smoke --live` 8/8)
- [x] **Canva 내보내기 SSRF·도메인 화이트리스트 차단**: `https://` + `*.canva.com` / `*.canva-static.com` / `*.canva.cn` 외 전면 거부, DNS 리바인딩·302 리다이렉트 사설/메타데이터 IP(`169.254.169.254`) 차단, 10MiB 상한, Pillow 검증·GPS 제거·원자적 저장 (`thumbnail_test`, `thumbnail_flow_test`, `mcp_contract_test`)
- [x] **협찬 배너 범용 추출·위치 가드·미사용 초대권 안전 게이트·라우트 무크래시**: 비활성 탭·`data-clipboard-*`(HTML 스니펫 + 순수 이미지 URL)·숨김 `<textarea>`/`<input type="hidden">` 범용 추출, `position_hint`(`top`/`bottom`) 위치 불일치 시 `write_post` 경고·저장 거부(`_footer` 파일명 착시 차단), 1×1 픽셀·위젯·경고 PNG/SVG·키워드 오탐 차단, 미사용 초대권 자동 클릭 금지, 다량 서브리소스 `unroute_all(ignoreErrors)` 무크래시 (`fixture_replay_test` 7/7, `sponsor_banner_test` 46/46, `mcp_contract_test` 19/19)
- [x] **네이버 키워드 사전 검색 안전·성능·표절 가드**: 최소 10~최대 15개 키워드 검증, 타인 본문 미열람(SERP 전용), 키워드 간 휴식·배치 쿨다운, 24시간 원자적 캐시(100% 적중 시 Chrome 미실행), `browser.is_busy()` 사전 잠금 충돌 차단, CAPTCHA/403/429 즉시 중단, 재귀 URL·로컬 경로 제거 및 25KiB 바이트 상한 보장, `archive.copied_lines()` AI 인용 스니펫 한정 표절 차단 (`search_keywords_test`, `search_keywords_flow_test`, `fixture_replay_test`, `mcp_contract_test`)
- [x] **초안 사진 캡션 린트 오탐 차단 & 36개 도구 계약 동기화**: `CAPTION_NARRATION` 20자 이하·무숫자·줄 전체 일치 엄격 앵커링으로 메뉴 가격·동선 사실 텍스트화 오탐 0건, `place_reviews.section_expressions` 6개 구역 구조화, 36개 MCP 도구 등록·지침 동기화 (`formatting_test`, `place_blog_test`, `gemini_writer_test`, `mcp_contract_test`)
- [x] **비밀번호·쿠키·경로·구조 무결성**: 비밀번호·쿠키 미저장, `MEDIA_ROOTS` 외부 차단, 전 폴더 `README.md` 존재, `print()` 금지, `common/`·`mcp` 계층 격리 (`sponsor_banner_test`, `thumbnail_test`, `mcp_contract_test`)

---

## 4. 자동 테스트로 아직 못 잡는 한계 (솔직한 경계)
자동 테스트가 전부 통과했더라도, 아래 4개 영역은 **외부 원격 OAuth 서비스와 실제 네이버 검색/SmartEditor ONE 서버의 실시간 DOM 특성** 때문에 실제 Claude Desktop L4에서 최종 확인이 필요합니다.
1. **실제 네이버 통합검색 AI 브리핑 · `'출처 N건 전체보기'` · 블로그 탭 실시간 DOM 및 트래픽 한계**: `search_keywords_flow_test`와 `fixture_replay_test`는 익명화 합성 HTML 픽스처(`naver_nexearch_ai_briefing.html`, `naver_blog_tab_top10.html`)로 검증했습니다. 실제 네이버 검색(`search.naver.com`)의 실시간 난독화 DOM 개편 시 AI 브리핑 요약 불릿·출처 패널 버튼 클릭·블로그 탭 10개 카드 파싱 정확도와 10~15개 연속 검색 시 네이버 트래픽 제한(CAPTCHA) 미발생 여부, 그리고 실제 Gemini 4 Neon이 생성한 초안의 "사진 캡션 느낌 탈피" 및 `fill` 추천 문구 3줄 체감 품질은 실사용 L4에서 확인이 필요합니다.
2. **실제 SmartEditor ONE 하단 추천 링크·이모지·굵게 렌더링**: `mock_editor`는 로컬 HTML 모의본입니다. 실제 네이버 에디터가 고정 안내 4줄의 변형 선택자 이모지(`‼️`, `☝️`, `⬇️`, `U+FE0F`)와 2·3줄 `**굵게**`를 정상 입력·유지하는지, 저장 직전 텍스트 전문 대조를 통과하는지, `insert_link`가 OG 링크 카드를 정상 생성하는지는 실사용에서 확인이 필요합니다.
3. **원격 Canva MCP OAuth · 실제 `cloudflared` 분할 합성 업로드 · Canva 재크롭 여부 및 macOS 폰트 렌더링**: `https://mcp.canva.com/mcp`는 Claude Desktop 커넥터의 사용자 OAuth 세션으로만 호출할 수 있어 자동 테스트에서 직접 호출할 수 없습니다. 특히 ① 실제 `cloudflared` 터널을 통한 분할 합성 배경(`1600×1600` JPEG) 업로드 성공 여부, ② Canva가 업로드된 분할 배경을 다시 자르거나 콜라주하지 않고 텍스트·배지만 깔끔하게 얹는지, ③ 실제 macOS 폰트 인덱스(`AppleSDGothicNeo`·`AppleMyungjo`·손글씨 폴백)별 미리보기 가독성은 실제 Claude Desktop L4에서 확인이 필요합니다.
4. **실제 네이버 에디터 협찬 배너 추적 URL·대표사진 배지 및 실사이트 초대권 흐름**: 실제 네이버 SmartEditor ONE에 클립보드 붙여넣기한 외부 `img src`(강남맛집 `_sp/wgs.php?...` 및 디너의여왕 순수 이미지 URL `..._footer.jpg`)가 임시저장 뒤에도 원본 주소를 유지하고 대표사진(`대표`) 배지를 뺏지 않는지, 그리고 실제 디너의여왕 로그인 세션에서 미사용 초대권(`voucher_unused`) 창 오픈 → 사용처리 후 숨김 `<pre>` 순수 이미지 URL 추출이 동작하는지는 Mock·익명화 픽스처만으로 보장할 수 없어 실사용(L4) 확인이 필요합니다.

---

## 5. 사람이 직접 확인할 통합 체크리스트 (L4 인수 테스트 · 4개 기능 일괄 점검)
아래 **4개 기능**(A·B·C·D)을 Claude Desktop **재시작**(`⌘Q` 후 재실행) 뒤 한 번에 점검하고 완료된 항목을 `[x]`로 표시해 주세요.

### A. 협찬 배너 (강남맛집·디너의여왕 등 모든 체험단 범용 추출 · 미사용 초대권 게이트 · 위치 가드) — *2/3 완료 · A-3 부분 확인*
- [x] **강남맛집 무크래시·배너 추출 및 배너 없는 페이지 안내 확인**: 강남맛집 등 캠페인 URL 전달 시 `Route is already handled` 오류 없이 가이드라인과 배너(`banner_ref`)가 수집되고, 모집 공고처럼 배너가 없는 페이지면 가이드라인과 초대권/마이페이지 위치 안내가 출력되는가?
- [x] **네이버 에디터 임시저장 배너 표시·대표사진 배지·순서 확인**: `write_post`로 임시저장한 글을 실제 네이버 에디터에서 열었을 때 배너 이미지가 정상 표시되고 대표사진(`대표`) 배지를 뺏지 않았으며(선택: 개발자도구에서 `img src` 원본 추적 주소 유지), 하단 배너가 있는 경우 `마무리 상자 → 하단 배너 → 추천 링크` 순서로 들어갔는가?
- [ ] **미사용 초대권(`voucher_unused`) 게이트 및 사용처리 후 최상단 순수 이미지 URL 배너 삽입 확인 *(부분 확인 — 사용 후 추출·저장 통과 / 미사용 창 오픈·가드 적용 후 최상단 자동 배치 재확인 대기)***: 디너의여왕 등 미사용 초대권 URL을 전달했을 때 자동 클릭 없이 `voucher_unused` 안내와 초대권 Chrome 창이 열리고, 사용자가 직접 `초대권 사용처리`를 누른 뒤 같은 URL(`/i/...` 또는 `/i2/...`)로 재호출하면 숨김 `<pre>`의 순수 이미지 URL 배너(`..._footer.jpg` 등)가 자동 추출되어 네이버 에디터 **최상단**에 정상 삽입되는가?

### B. Canva MCP + `cloudflared` 대표 썸네일 (6안 비교 시트 · 리롤 · 분할 시안 · `썸네일/` 저장 통일) — *기본 3/3 완료 · 6안/리롤/분할 1건 신규 확인 대기*
- [x] 새 대화에서 “설치 점검해줘”(`check_setup`) 실행 시 `Canva 썸네일 업로드(cloudflared)`가 `/opt/homebrew/bin/cloudflared`로 표시되는가?
- [x] **1단계 시각 비교 시트 & macOS 미리보기(Preview) 자동 오픈 확인**: 대표 이미지를 지정했을 때 Claude가 임의로 만들지 않고 `plan_thumbnail(user_confirmed=False)`로 내 실제 대표사진 비교 시트를 macOS 미리보기 창으로 자동 띄워 번호·문구 선택을 받는가?
- [x] **2·3단계 Canva 최종 검토 대기 & `썸네일/` 하위 폴더 저장 통일 확인**: 승인 후 `plan_thumbnail(user_confirmed=True)`로 Canva에 썸네일을 만든 직후 Claude가 임의로 반영하지 않고 **반드시 Canva 편집 링크를 보여 주며 멈추는가**? 사용자가 수정 후 `"캔바 완료"`라고 답했을 때만 `import_canva_thumbnail(..., user_approved_final=True)`로 가져와 **해당 글 구글드라이브 폴더 안 `썸네일/` 하위 폴더**에 자동 저장되고 `write_post` 첫 대표사진에 반영되는가?
- [ ] **6안(선호 4 + 조합 2 · 분할 1) 시트·리롤(`reroll=True`)·분할 시안 Canva 업로드 실사용 확인**: 실제 글 폴더로 1단계 호출 시 **6안(선호 4안 + 조합 2안, 폴더 사진 자동 선별 분할 1안 포함)** 시트가 macOS 미리보기에서 깨짐 없이 열리고, `"다른 디자인으로 추천해 줘"` 시 이전 안을 제외한 새 6안 시트가 생성되며, 분할 시안을 확정(`extra_source_paths` 전달)했을 때 Canva에 분할 배경이 재크롭 없이 정상 반영되는가?

### C. 글 하단 같은 카테고리 추천 글 링크 자동 삽입 — *L4 통과 완료 (2/2)*
- [x] 블로그 글 작성 시 별도 요청 없이도 Claude가 `my_post_links(topic=글 주제, guide_ref=writing_ref)`를 호출해 **같은 카테고리의 내 다른 발행글 1개**만 고르는가(같은 카테고리 글이 0건인 새 주제는 링크 생략)?
- [x] 실제 네이버 에디터 임시저장 결과에서 마무리 상자(및 하단 배너) 아래에 고정 안내 4줄(`‼️☝️잠깐!☝️‼️` · `**저희가 추천하는 다른 {도메인}도 궁금하신가요??**` · `**아래 글도 읽어보고 가세요**` · `⬇️ 🤍 ⬇️ 🤍 ⬇️`)의 이모지·굵게 표시가 유지되고 저장 직전 텍스트 전문 대조를 통과하며, 그 아래 같은 카테고리 OG 링크 카드 1개가 정상 표시되는가?

### D. 네이버 키워드 10~15개 사전 검색(AI 브리핑·블로그 탭 상위 10개) 및 초안·`fill` 고도화 — *신규 2건 확인 대기*
- [ ] **실제 네이버 검색 10개+ 키워드 파싱·휴식·CAPTCHA 미발생 확인**: 실제 글 요청(예: `종로3가 키테`) 시 `place_reviews` 뒤 `search_keywords`(10~15개) → `search_keywords_status`가 휴식을 두고 정상 완료되며, AI 브리핑 요약 불릿(출처 오분류 없이)·`'출처 N건 전체보기'` 블로그 스니펫·블로그 탭 상위 10개 제목/강조 키워드/내 블로그 순위가 실제 네이버 화면과 일치하게 추출되는가?
- [ ] **초안 "사진 캡션 느낌 탈피" 및 `fill` 추천 문구 3줄 실사용 품질 확인**: 생성된 임시저장 초안에서 `"매장 외관 모습이에요"`, `"메뉴판이에요"` 같은 건조 캡션이 사라지고 도입 첫 1~2줄 가치 입증·사진 속 메뉴/가격 텍스트화·네이버 검색 핵심 키워드가 자연스럽게 반영됐으며, 각 구역의 `fill` 추천 문구 3줄(AI 인용 완결형 / 내 말투 경험형 / 상황·팁형)을 통째로 지우지 않고 골라 쓸 수 있는 수준인가?
