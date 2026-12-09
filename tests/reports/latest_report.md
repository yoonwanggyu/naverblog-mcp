# 무결성 검증 리포트 (`latest_report.md`)

> **이 리포트는 무엇인가요?**  
> AI 에이전트가 코드를 고친 뒤 "**진짜로 안전하게 동작하는지**"를 초보자도 1분 안에 확인할 수 있게 정리한 최신 점검표입니다.  
> 단위 테스트(L1) → 통합 테스트(L2) → 시스템·계약·실패 재현 테스트(L3) → 사람이 직접 확인할 항목(L4) 순서로 정리합니다.  
> 과거 누적 기록은 [`history.md`](./history.md)를 참고하세요.

---

## 1. 이번 작업 한눈에 보기 (무엇을 왜 고쳤나요?)
- **실사용 L4 7/8 통과(A-3 부분 확인) 반영 + 협찬 배너 위치(`position_hint`) 불일치 코드 가드 추가**:
  1. **원인 (실사용 아실리아 청담점 로그 포착)**: `fetch_sponsor_banner`가 디너의여왕 배너(`1648730_footer.jpg`)와 `position_hint="top"`(최상단 필수)을 정확히 추출해 넘겼지만, 이미지 파일명의 `_footer` 이름 착시로 Claude가 배너를 글 맨 끝(`35번 블록`)에 배치했고 기존 `write_post`에는 위치 불일치를 막는 코드 가드가 없었습니다.
  2. **해결**:
     - `write_post.py`: `_resolve_banners()`에 `position_hint`를 포함하고 `_banner_position_errors()`를 추가해, 캠페인 안내가 최상단(`top`)인데 `blocks[0]`이 아닌 곳에 두거나 하단(`bottom`)인데 마무리 상자 뒤(또는 글 끝)가 아닌 곳에 두면 **`dry_run` 경고 + 실제 저장(`dry_run=False`) 시 `ValueError` 즉시 거부**하도록 고정했습니다. *(별도 정리: `write_post.__doc__`의 구식 `link` 설명 1줄도 현재 계약과 동기화)*
     - `sponsor_banner.py`: `placement_guide`에 파일명(`_footer` 등)에 현혹되지 말고 `position_hint`대로 배치하라는 안내를 보강했습니다.
     - `sponsor_banner_test.py`: `_footer.jpg` 파일명의 `top` 배너 하단 오배치 차단(`dry_run` 경고 + `dry_run=False` `ValueError`), `blocks[0]`/연속 상단 허용, `bottom` 상단 오배치 차단, `quote` 없음·`position_hint` 미기재 캐시 호환까지 회귀 테스트(`46/46`) 추가.
- **L4 테스트 현황 (3개 기능 통합 추적 — 7/8 통과 · 1건 부분 확인)**: **B(Canva 3단계 썸네일 3/3)**·**C(하단 같은 카테고리 추천 링크 2/2)**·**A-1/A-2(강남맛집 배너 추출·임시저장·배지·순서)** 실사용 L4 확인 완료 (`2026-12-09 14:35` 아실리아 청담점 로그: `Canva 터널 GET 200 (1/5, 583393 bytes)` · `아실리아_청담점(26.12.08)/썸네일/canva_thumbnail_326d59c3.jpg` 저장 · `임시저장 결과: saved`). **A-3(디너의여왕 초대권)**은 사용처리 후 배너 추출·임시저장까지 확인됐으나, 미사용 초대권 창 오픈(`voucher_unused`)과 이번 위치 가드 적용 후 **최상단 자동 배치** 2가지는 다음 체험단 진행 시 최종 확인 대기(`[ ]`)로 정직하게 남겨 둡니다.
- **상호 코드 리뷰 상태**: **Claude(`claude-opus-5-5`) Plan Round 2 `APPROVE` + Diff Round 1·2 지적(L4 A-3 부분 확인 경계 통일 · `dry_run=True` 경고 테스트 추가 · `46/46` 수치 일치) 전부 반영 완료**

---

## 2. 자동 검증 결과 (정적 검사 + L1 ~ L3)

<!-- AUTO_RESULTS_START -->
- **실행 일시**: 2026-12-09 15:04 KST | **기준 커밋**: `6a5cf20` | **전체 판정**: **PASS (L1~L3 통과)**

| 단계 | 테스트 항목 | 역할 (쉽게 보기) | 결과 | 소요 · 요약 |
|---|---|---|---|---|
| 정적·린트 | `ruff` | 문법·미사용 코드·스타일 린트 | **PASS** | 0.1s · All checks passed! |
| L1·단위 | `formatting_test` | 본문 정리·제목·협찬·배너 위치·AI 티·draft_review | **PASS** | 0.2s · 87/87 통과 |
| L1·단위 | `archive_test` | 겹침 경고·치명 분류·수정 범위 | **PASS** | 0.1s · 20개 항목 통과 |
| L1·단위 | `folders_test` | 폴더 찾기·EXIF 촬영시각 정렬·카메라 컷 | **PASS** | 0.6s · 35개 항목 통과 |
| L1·단위 | `peer_review_test` | 상호 코드 리뷰 CLI 1~2R·Fallback | **PASS** | 2.4s · peer_review_test: 10항목 모두 통과 |
| L1·단위 | `thumbnail_test` | 썸네일 7종 스타일·GPS 제거·Canva 공식 도메인·SSRF 차단 | **PASS** | 0.1s · 17/17 통과 |
| L2·통합 | `youtube_guide_test` | 유튜브 수집·Map-Reduce·style/ 격리 | **PASS** | 0.6s · 47/47 통과 |
| L2·통합 | `gemini_writer_test` | 마케팅/유튜브 토의·1·2차 집필·도구 순서 | **PASS** | 4.6s · 8개 항목 통과 |
| L2·통합 | `thumbnail_flow_test` | 썸네일 2단계 확인·일회용 서버·Canva 다운로드·write_post 연동 | **PASS** | 1.5s · 13/13 통과 |
| L2·통합 | `place_blog_test` | 장소·내 글·리뷰·협찬·경향 분석 | **PASS** | 10.5s · 49개 항목 통과 |
| L2·통합 | `sponsor_banner_test` | 협찬 배너·SSRF 차단·OAuth 세션 쿠키 영구화 | **PASS** | 44.0s · 46/46 통과 |
| L2·통합 | `mock_editor_test` | 가짜 에디터·발행 이중 차단·협찬/배너 가드 | **PASS** | 99.1s · 텍스트 검증 1회 통과 |
| L2·통합 | `draft_job_test` | stdio MCP 비동기 임시저장·재시작 복구 | **PASS** | 11.0s · 3개 항목 통과 |
| L3·시스템 | `mcp_contract_test` | MCP 도구 설명·지침 계약·보안 불변식·폴더 README 검증 | **PASS** | 0.4s · 19/19 통과 |
| L3·시스템 | `fixture_replay_test` | 실환경 실패 DOM 픽스처(강남맛집 탭 배너 등) 재현 검증 | **PASS** | 11.2s · 7/7 통과 |
| L3·시스템 | `live_readonly_smoke` | 실환경 읽기 전용 사이트 도달성·가드 오탐 점검 | **SKIP** | --live 미지정(선택 실행) |
<!-- AUTO_RESULTS_END -->

---

## 3. 절대 깨지면 안 되는 핵심 안전 규칙 (불변식 점검)
- [x] **발행 버튼 이중 차단**: 자동화 브라우저에서 글 발행이 절대 눌리지 않음 (`mock_editor_test`, `mcp_contract_test`)
- [x] **하단 같은 카테고리 추천 링크 계약·오탐 차단**: 같은 카테고리만 추천(`topic=None`·0건 시 다른 카테고리 대체 금지), `quote → banner → intro_text → link 1개` 순서, 고정 4줄 한정 예외로 이모지·겹침·Gemini 수정 범위 오탐 0건 (`formatting_test`, `archive_test`, `place_blog_test`, `mcp_contract_test`)
- [x] **대표 썸네일 3단계 확인 게이트 · 시각 비교 시트 · `썸네일/` 저장 통일**: `plan_thumbnail(user_confirmed=False)`에서는 터널을 열지 않고 실제 사진 기반 3종/7종 시각 비교 시트를 생성해 확인받고, `import_canva_thumbnail(user_approved_final=False)`는 사용자 Canva 최종 확인(`'캔바 완료'`) 전 다운로드를 코드로 거부하며, 승인 후에는 `<글 폴더>/썸네일/` 하위 폴더에 자동 저장하고 `scan_media` 재귀 스캔에서 제외함 (`thumbnail_test` 17/17, `thumbnail_flow_test` 13/13, `mcp_contract_test` 19/19)
- [x] **일회용 `cloudflared` 업로드 보안·재사용·정리**: GPS/EXIF 제거, 192비트 난수 토큰, 오경로 404, `HEAD` 쿼터 비소모, 최대 5회 GET 후 410·자동 종료, 120초 TTL·1.1.1.1 DoH 전파 확인·동일 사진 재사용(429 방지)·`atexit` 프로세스 정리, 미설치 시 수동 드래그 폴백 (`thumbnail_test`, `thumbnail_flow_test`, `live_readonly_smoke --live` 8/8)
- [x] **Canva 내보내기 SSRF·도메인 화이트리스트 차단**: `https://` + `*.canva.com` / `*.canva-static.com` / `*.canva.cn` 외 전면 거부, DNS 리바인딩·302 리다이렉트 사설/메타데이터 IP(`169.254.169.254`) 차단, 10MiB 상한, Pillow 검증·GPS 제거·원자적 저장 (`thumbnail_test`, `thumbnail_flow_test`, `mcp_contract_test`)
- [x] **협찬 배너 범용 추출·위치 가드·미사용 초대권 안전 게이트·라우트 무크래시**: 비활성 탭·`data-clipboard-*`(HTML 스니펫 + 순수 이미지 URL)·숨김 `<textarea>`/`<input type="hidden">` 범용 추출, `position_hint`(`top`/`bottom`) 위치 불일치 시 `write_post` 경고·저장 거부(`_footer` 파일명 착시 차단), 1×1 픽셀·위젯·경고 PNG/SVG·키워드 오탐 차단, 미사용 초대권 자동 클릭 금지, 다량 서브리소스 `unroute_all(ignoreErrors)` 무크래시 (`fixture_replay_test` 7/7, `sponsor_banner_test` 46/46, `mcp_contract_test` 19/19)
- [x] **비밀번호·쿠키·경로·구조 무결성**: 비밀번호·쿠키 미저장, `MEDIA_ROOTS` 외부 차단, 전 폴더 `README.md` 존재, `print()` 금지, `common/`·`mcp` 계층 격리 (`sponsor_banner_test`, `thumbnail_test`, `mcp_contract_test`)

---

## 4. 자동 테스트로 아직 못 잡는 한계 (솔직한 경계)
자동 테스트가 전부 통과했더라도, 아래 3개 영역은 **외부 원격 OAuth 서비스와 실제 네이버 SmartEditor ONE 서버의 특성** 때문에 실제 Claude Desktop L4에서 최종 확인이 필요합니다.
1. **실제 SmartEditor ONE 하단 추천 링크·이모지·굵게 렌더링**: `mock_editor`는 로컬 HTML 모의본입니다. 실제 네이버 에디터가 고정 안내 4줄의 변형 선택자 이모지(`‼️`, `☝️`, `⬇️`, `U+FE0F`)와 2·3줄 `**굵게**`를 정상 입력·유지하는지, 저장 직전 텍스트 전문 대조를 통과하는지, `insert_link`가 OG 링크 카드를 정상 생성하는지는 실사용에서 확인이 필요합니다.
2. **원격 Canva MCP OAuth 및 디자인 품질**: `https://mcp.canva.com/mcp`는 Claude Desktop 커넥터의 사용자 OAuth 세션으로만 호출할 수 있어 자동 테스트에서 직접 호출할 수 없습니다. 실제 Canva 계정에서 `upload-asset-from-url`이 `trycloudflare.com` 이미지를 수신하고 편집·내보내기가 되는지는 실사용에서 확인합니다.
3. **실제 네이버 에디터 협찬 배너 추적 URL·대표사진 배지 및 실사이트 초대권 흐름**: 실제 네이버 SmartEditor ONE에 클립보드 붙여넣기한 외부 `img src`(강남맛집 `_sp/wgs.php?...` 및 디너의여왕 순수 이미지 URL `..._footer.jpg`)가 임시저장 뒤에도 원본 주소를 유지하고 대표사진(`대표`) 배지를 뺏지 않는지, 그리고 실제 디너의여왕 로그인 세션에서 미사용 초대권(`voucher_unused`) 창 오픈 → 사용처리 후 숨김 `<pre>` 순수 이미지 URL 추출이 동작하는지는 Mock·익명화 픽스처만으로 보장할 수 없어 실사용(L4) 확인이 필요합니다.

---

## 5. 사람이 직접 확인할 통합 체크리스트 (L4 인수 테스트 · 3개 기능 일괄 점검)
아래 **3개 기능**(A·B·C)을 Claude Desktop **재시작**(`⌘Q` 후 재실행) 뒤 한 번에 점검하고 완료된 항목을 `[x]`로 표시해 주세요.

### A. 협찬 배너 (강남맛집·디너의여왕 등 모든 체험단 범용 추출 · 미사용 초대권 게이트 · 위치 가드) — *2/3 완료 · A-3 부분 확인*
- [x] **강남맛집 무크래시·배너 추출 및 배너 없는 페이지 안내 확인**: 강남맛집 등 캠페인 URL 전달 시 `Route is already handled` 오류 없이 가이드라인과 배너(`banner_ref`)가 수집되고, 모집 공고처럼 배너가 없는 페이지면 가이드라인과 초대권/마이페이지 위치 안내가 출력되는가?
- [x] **네이버 에디터 임시저장 배너 표시·대표사진 배지·순서 확인**: `write_post`로 임시저장한 글을 실제 네이버 에디터에서 열었을 때 배너 이미지가 정상 표시되고 대표사진(`대표`) 배지를 뺏지 않았으며(선택: 개발자도구에서 `img src` 원본 추적 주소 유지), 하단 배너가 있는 경우 `마무리 상자 → 하단 배너 → 추천 링크` 순서로 들어갔는가?
- [ ] **미사용 초대권(`voucher_unused`) 게이트 및 사용처리 후 최상단 순수 이미지 URL 배너 삽입 확인 *(부분 확인 — 사용 후 추출·저장 통과 / 미사용 창 오픈·가드 적용 후 최상단 자동 배치 재확인 대기)***: 디너의여왕 등 미사용 초대권 URL을 전달했을 때 자동 클릭 없이 `voucher_unused` 안내와 초대권 Chrome 창이 열리고, 사용자가 직접 `초대권 사용처리`를 누른 뒤 같은 URL(`/i/...` 또는 `/i2/...`)로 재호출하면 숨김 `<pre>`의 순수 이미지 URL 배너(`..._footer.jpg` 등)가 자동 추출되어 네이버 에디터 **최상단**에 정상 삽입되는가?

### B. Canva MCP + `cloudflared` 대표 썸네일 (3단계 확인 · 시각 비교 시트 · `썸네일/` 저장 통일) — *L4 통과 완료 (3/3)*
- [x] 새 대화에서 “설치 점검해줘”(`check_setup`) 실행 시 `Canva 썸네일 업로드(cloudflared)`가 `/opt/homebrew/bin/cloudflared`로 표시되는가?
- [x] **1단계 시각 비교 시트 & macOS 미리보기(Preview) 자동 오픈 확인**: 대표 이미지를 지정했을 때 Claude가 임의로 만들지 않고 `plan_thumbnail(user_confirmed=False)`로 내 실제 대표사진에 추천 3종 레이아웃을 입힌 비교 시트를 macOS 미리보기 창으로 자동 띄워 번호·문구 선택을 받는가? *(필요 시 7종 전체 보기 포함)*
- [x] **2·3단계 Canva 최종 검토 대기 & `썸네일/` 하위 폴더 저장 통일 확인**: 승인 후 `plan_thumbnail(user_confirmed=True)`로 Canva에 썸네일을 만든 직후 Claude가 임의로 반영하지 않고 **반드시 Canva 편집 링크를 보여 주며 멈추는가**? 사용자가 수정 후 `"캔바 완료"`라고 답했을 때만 `import_canva_thumbnail(..., user_approved_final=True)`로 가져와 **해당 글 구글드라이브 폴더 안 `썸네일/` 하위 폴더**에 자동 저장되고 `write_post` 첫 대표사진에 반영되는가?

### C. 글 하단 같은 카테고리 추천 글 링크 자동 삽입 — *L4 통과 완료 (2/2)*
- [x] 블로그 글 작성 시 별도 요청 없이도 Claude가 `my_post_links(topic=글 주제, guide_ref=writing_ref)`를 호출해 **같은 카테고리의 내 다른 발행글 1개**만 고르는가(같은 카테고리 글이 0건인 새 주제는 링크 생략)?
- [x] 실제 네이버 에디터 임시저장 결과에서 마무리 상자(및 하단 배너) 아래에 고정 안내 4줄(`‼️☝️잠깐!☝️‼️` · `**저희가 추천하는 다른 {도메인}도 궁금하신가요??**` · `**아래 글도 읽어보고 가세요**` · `⬇️ 🤍 ⬇️ 🤍 ⬇️`)의 이모지·굵게 표시가 유지되고 저장 직전 텍스트 전문 대조를 통과하며, 그 아래 같은 카테고리 OG 링크 카드 1개가 정상 표시되는가?
