# naverblog-mcp

## 1. 이 프로젝트가 무엇인가요? (목적 · 배경 · 방향성)
- **무엇을 하는 서버인가**: Google Drive for desktop이 동기화한 로컬 사진·영상 폴더에서 Claude Desktop이 글감을 모아 네이버 블로그 초안을 쓰고, Playwright(Chrome)로 **임시저장까지만** 자동화하는 로컬 stdio MCP 서버입니다.
- **블로그 주제와 목표**: "커플 데이트의 모든 것"(맛집, 카페, 데이트, 여행, 쇼핑, 결혼 준비, 취업 준비). **사람이 직접 쓴 후기처럼 읽히는 글**로 방문자를 늘리고 애드포스트·체험단·협찬 수익을 얻는 것이 목표입니다.
- **역할 분리**:
  - **메인 에이전트(Claude)**: 폴더 탐색, 사진 확인, 장소·리뷰·유튜브·리서치 자료 수집, 토의, 최종 사실 대조와 임시저장 접수.
  - **글쓰기 서브에이전트(`Gemini 4 Neon`, `DRAFT_WRITER=gemini`, 글 집필 주체 고정)**: 집필 전 마케팅 토의(Claude ↔ Gemini 4 Neon, 최대 2R) → **1차 원고 집필(Gemini 4 Neon 단독)** → 수정 토의(최대 2R) → **2차 원고 집필(Gemini 4 Neon 단독)**. 토의는 Claude와 함께하지만 토의 결과를 실제 블로그 글로 적는 주체는 항상 `Gemini 4 Neon`으로 고정한다. (Claude는 2차 원고의 치명 항목만 `critical_edits` 사유와 함께 수정).
  - **인스타 게시물(`/insta`, 사용자 요청 시에만)**: 블로그 임시저장 뒤 Google Drive `인스타/<장소(날짜)>/`에 사용자가 미리 고른 사진으로 캐러셀 이미지·캡션을 만들어 같은 폴더 `_insta_ready/`에 저장합니다(인스타 웹 임시저장 없음 → 업로드·로그인 없이 로컬 스테이징까지만). 캡션 작성 주체는 원칙상 `Gemini 4 Neon`이지만 **현재 Gemini 사용량 문제로 Claude가 작성해 테스트**하며, 해시태그는 **정확히 5개(상호·지역·카테고리·니치·브랜드)**, 디자인은 5개 패밀리를 최근 3개 게시물과 겹치지 않게 로테이션합니다(`style/instagram_style.md`).
  - **MCP 서버**: 이미지를 인식하지 않고 파일·메타데이터·브라우저 조작·안전 가드 검증만 수행합니다.
- **판단 우선순위 (`style/default.md` 0절)**: 평소에는 모든 자료를 종합하고, 충돌 시에만 **이번 사용자 요청 > 바꿀 수 없는 규칙 > 11절 개인 규칙 > 네이버 키워드·AI 브리핑 사전 검색(`search_keywords`) > 부록 C(`style/youtube_guide.md`) > 10절 내 글 5개 > 같은 장소 리뷰 > 부록 B 최신 경향 > 기본 가이드** 순을 따릅니다. (발행 금지·하루 한도·경로 제한·협찬 본문 상단 표기 및 제목 `'내돈내산'` 금지는 코드 안전 가드로 유지. 부록 C가 이번 요청·11절과 충돌할 때만 `prepare_writing_packet` 직전에 한 번에 모아 질문.)
- **제목·협찬·주관 평가 원칙**:
  - 제목은 `(이모지) FOOD/CAFE/TRIP/SHOP/DATE.zip |` 형식을 유지하되 **협찬 vs 비협찬 이원화**로 작성합니다: **협찬 글(`is_sponsored=True`, `sponsored_keywords`)**은 서술형 후킹 없이 **실제 네이버 검색 어순 핵심 키워드 조합만**으로 3단 파이프(`| <메인+상호> | <서브·업체 키워드 조합>`)를 구성하고, **일반(비협찬) 글(`organic_hook`)**은 앞쪽에 `search_keywords` 추천 키워드를 다수 배치한 뒤 **`search_keywords` 결과 보고 직후 사용자에게 실제 경험·이득을 되물어** 뒤쪽 후킹을 완성합니다(`~부터 ~까지` 나열·과장 낚시 금지, 검색되는 대표 메뉴 키워드는 허용; `search_keywords` 완료 직후 검색 키워드 목록·검색 결과 표·AI 브리핑 분석 결과 보고 필수).
  - **협찬 글**: CTR 확보를 위해 제목 맨 앞 `[협찬]`은 빼고(사용자 직접 요청 시 예외), **본문 첫 블록(`sponsored`)에 협찬 표기를 필수 배치**하며 제목 `'내돈내산'`은 저장 거부합니다(`Packet.is_sponsored=True` 또는 협찬 접두사 시 `sponsored` 누락을 코드에서 차단; `READ_OTHER_BLOGS=false`로 `sponsor_reviews` 미호출 시 지침으로 보완).
  - 맛·분위기·느낀 점 등 주관 평가와 음식 사진 설명은 `fill` 블록(`[이 부분에 직접 입력하시기 바랍니다]` + 머리말 없는 추천 문구 3줄)으로 분리하고, 본문에 사진·배치 설명이나 작업 과정 줄은 쓰지 않습니다.
  - 사진 배치는 개별(`image`), 나란히(`strip`, 2~3장), 슬라이드(`slide`, 4장 이상)만 쓰며 **콜라주 금지**, 필름·DSLR 사진(`camera_groups`)은 마무리 상자 위 `'○○ 컷'` 구역으로 모읍니다.

---

## 2. 전체 동작 구조 한눈에 보기
```text
[사용자 (Claude Desktop)]
   ├─ 블로그 요청 ──▶ get_style_guide → list_folders → scan_media → view_images → (대표사진 지정 시 plan_thumbnail / discover_thumbnail_refs → Canva MCP → import_canva_thumbnail) → find_place
   │                  → place_reviews → search_keywords(10~15개 · AI 브리핑·블로그 탭 상위 10개) → search_keywords_status
   │                  → (협찬 시 sponsor_reviews · fetch_sponsor_banner) → load_research(사람 글쓰기·AI 브리핑)
   │                  → [Claude↔Gemini 4 Neon 토의 2R] → prepare_writing_packet → [Gemini 4 Neon 1·2차 집필 + 서버 점검]
   │                  → write_post(dry_run → 임시저장 접수) → draft_status(saved 확인)
   ├─ 인스타 게시물 ──▶ /insta → load_research('인스타 디자인 트렌드') → plan_instagram_post(후보 3안 시트) → view_images
   │                  → [사용자 선택·reroll] → render_instagram_post → 인스타/<장소>/_insta_ready (업로드는 사용자가 휴대폰에서)
   └─ 유튜브 동기화 ──▶ /sync-youtube → fetch_youtube_updates (소량 direct / 대량 Map-Reduce)
                      → discuss_youtube_strategy (최대 3R) → save_youtube_guide_updates
                      → style/youtube_guide.md (부록 C) · style/youtube_issues.md 자동 갱신
```
- **80초 타임아웃 대응 & 토큰 절약**: `write_post`, Gemini 집필/토의, 대량 유튜브 수집, 네이버 키워드 검색은 접수 즉시 ID를 반환하고 `*_status(..., wait_seconds=45)` 롱폴링(0~55초, 완료 시 즉시 반환)으로 빈 폴링 턴을 줄입니다. `view_images`는 기본 `max_side=512`(글자 판독 1~2장만 `1024`), `DRAFT_WRITER=gemini` 시 `get_style_guide`는 경량 조율 요약만 Claude에 반환(전체 가이드는 `writing_ref`로 Gemini에 직접 주입), 모든 MCP·ACP·리뷰 호출은 `~/.naver-blog-writer/telemetry/token_ledger.jsonl`에 자동 계측합니다.

---

## 3. 폴더 구조와 역할
```text
naverblog-mcp/
├── CLAUDE.md                                     # 프로젝트 전체 지도·규칙 (단일 원본)
├── README.md                                     # 사용자용 설치·연결·사용 설명서
├── .claude/                                      # Claude Code 작업 환경: 권한·hook 3개·skill 2개 (+ README.md 1개, 하위 폴더는 README 생략)
│   └── skills/peer-review/                       # /peer-review 코드·계획 리뷰: SKILL.md(작업자 절차)·reviewer_guide.md(리뷰어 기준)·scripts/peer_review.py(실행)
├── docs/                                         # 운영 노트·다이어그램 (+ README.md)
│   ├── images/                                   # README 아키텍처·흐름도 PNG (+ README.md)
│   └── smarteditor_notes.md                      # SmartEditor ONE DOM 함정·운영 노트
├── style/                                        # 글쓰기 스타일 가이드·유튜브 전략 (+ README.md)
│   ├── default.md                                # 최소 기본 글쓰기 가이드
│   ├── style_guide.md                            # 11절 개인 고정 규칙 틀 (STYLE_GUIDE_PATH)
│   ├── instagram_style.md                        # /insta 인스타 캐러셀·캡션·해시태그 5개 가이드
│   ├── youtube_guide.md                          # 부록 C 유튜브 글 작성 요령 (자동 갱신, .gitignore 제외)
│   └── youtube_issues.md                         # 유튜브 최근 이슈·알고리즘 (열람 전용, .gitignore 제외)
├── src/naver_blog_writer/                        # 핵심 MCP 서버 코드 (+ 각 폴더 README.md, 아래 4절 참조)
│   ├── server.py · config.py · login_cli.py
│   ├── common/                                   # [공통 기반] 7개 (+ README.md)
│   ├── youtube/                                  # [유튜브 전용] 2개 (+ README.md)
│   ├── core/                                     # [블로그·인스타 핵심 로직] 하위 4개 패키지 (editor 6·analysis 9·writing 11·instagram 4, 각 README.md)
│   ├── tools/                                    # [MCP 도구] blog/·writing/·instagram/·youtube/·system/ 40개 (+ 각 폴더 README.md)
│   └── prompts/                                  # [슬래시 프롬프트] /write·/research·/insta·/sync-youtube (+ README.md)
└── tests/                                        # V-모델 4계층 무결성 테스트 (unit/·integration/·system/·acceptance/·fixtures/·mock_editor/·reports/ + README.md + run_integrity.py)
```

---

## 4. `src/` 코드 분리 및 작성 규칙 (새 코드 작업 시 필수)
0. **폴더 `README.md` 필독 및 동기화**: 프로젝트 내 모든 주요 폴더(`src/naver_blog_writer/`, `common/`, `youtube/`, `core/`, `core/{editor,analysis,writing,instagram}/`, `core/instagram/fonts/`, `tools/`, `tools/{blog,writing,instagram,youtube,system}/`, `prompts/`, `docs/`, `style/`, `tests/`, `tests/{unit,integration,system,acceptance,fixtures,mock_editor,reports}/`)에는 각 폴더의 역할·파일 목록·규칙을 담은 `README.md`를 유지한다. 코드를 수정하거나 새 파일을 추가하기 전에 **반드시 해당 폴더의 `README.md`를 먼저 읽고 세부 규칙을 따르며**, 파일 추가·이동·삭제 시 해당 폴더 및 상위 폴더의 `README.md`도 함께 갱신한다.
1. **어디에 파일을 둘 것인가**:
   - **`common/`**: 여러 기능에서 공통으로 쓰는 기반 유틸 (`agy_acp`, `media`, `folders`, `dates`, `notes`, `telemetry`, `net_guard`).
   - **`youtube/`**: 유튜브 채널 수집·Map-Reduce 압축·가이드 렌더링 전용 로직 (`guide`, `sync_job`; `style/youtube_guide.md` 최대 20개 · `style/youtube_issues.md` 최대 12개).
   - **`core/editor/`**: 네이버 브라우저 세션·발행 이중 차단·SmartEditor ONE 조작·비동기 임시저장·이력·겹침 검사 (`browser`, `editor`, `selectors`, `draft_jobs`, `history`, `archive`).
   - **`core/analysis/`**: 내 블로그·장소·같은 장소/협찬 리뷰·네이버 키워드/AI 브리핑 사전 검색·협찬 캠페인 배너·외부 썸네일 레퍼런스 10개 수집·최근 30일 경향 분석 (`blog_reader`, `post_analysis`, `place`, `place_reviews`, `search_keywords`, `sponsor_reviews`, `sponsor_banner`, `thumbnail_refs`, `trends`).
   - **`core/writing/`**: 스타일 조립·포맷/린트·작성 지침·자료 묶음·Claude↔Gemini 토의·집필·점검·Canva 썸네일 스타일/렌더/다중 경로 터널/검증 다운로드 (`style`, `formatting`, `writing_rules`, `writing_sources`, `writing_packet`, `editorial_council`, `gemini_writer`, `draft_review`, `thumbnail_styles`, `thumbnail_render`, `thumbnail`).
   - **`core/instagram/`**: 인스타 디자인 5종 로테이션·캡션/해시태그 5개 린트·비영구 headless Chromium 캐러셀 렌더·`_insta_ready` 로컬 스테이징·디자인 이력 (`styles`, `caption`, `render`, `staging`, 번들 폰트 `fonts/`).
   - **`tools/<분류>/<도구명>.py`**: Claude가 호출하는 MCP 도구 (`blog/`, `writing/`, `instagram/`, `youtube/`, `system/`). **파일 1개 = 도구 1개, 파일명 = 함수명 = 도구명**, `ANNOTATIONS = ToolAnnotations(...)` 정의 후 `tools/__init__.py`의 `TOOLS`에 등록.
     - 도구 작성 기준: 한국어 docstring(언제 쓰는지·주의점 2~5줄), 입력 검증 실패는 `ValueError` 예외 / 브라우저 작업 실패는 `FAILED ...` 문자열 반환, 이미지 반환은 `mcp.server.fastmcp.Image` 한 번에 최대 10장·긴 변 512px 기본(글자 판독 1~2장만 1024px), 오래 걸리는 도구는 `ctx.report_progress`, 사용자를 기다리는 도구(로그인)는 호출을 붙잡지 않고 창만 연 뒤 상태 도구로 확인.
   - **`prompts/<프롬프트명>.py`**: Claude Desktop `+` 메뉴 슬래시 프롬프트.
2. **의존성 방향 (계층 규칙)**:
   - `prompts/ · tools/ → core/{editor,analysis,writing,instagram}/ · youtube/ → common/ → config`
   - `common/`은 `core/`, `youtube/`, `tools/`, `prompts/`, `mcp`를 **절대 import하지 않는다.**
   - `common/`, `youtube/`, `core/`는 `mcp`를 **절대 import하지 않는다.**
   - `core/editor/`, `core/analysis/`, `core/writing/`, `core/instagram/`의 `__init__.py`는 순환 import 방지를 위해 **빈 파일**(re-export 없음)로 유지한다.
   - `core/` 하위 패키지 간 참조 및 `core/`·`tools/`·`youtube/` 간 교차 참조는 혼동 방지를 위해 절대 import(`from naver_blog_writer.core.<분류> import ...`, `from naver_blog_writer.youtube import ...`)를 사용한다. 위 계층 규칙의 **최소 허용 예외**로 `core/writing/`과 `youtube/` 간 연동은 `style.py → youtube.guide`, `youtube/{guide,sync_job}.py → core.writing.formatting`, `editorial_council.py ↔ youtube/` 지연 import만 허용한다.
3. **지침 동기화**: 판단 우선순위나 도구 호출 순서를 바꾸면 `style/default.md` 0절, `core/writing/writing_rules.py`, `server.py` `INSTRUCTIONS`, `prompts/write.py`(또는 `prompts/sync_youtube.py`)를 함께 수정한다.

---

## 5. 절대 규칙 (하나라도 위반 금지)
- **발행 기능 금지**: 발행 버튼은 `core/editor/browser.py` 가드 스크립트와 `core/editor/editor.py`의 `safe_click()` 두 겹으로 차단한다. 이 가드를 제거·우회하지 않는다.
- **보안·접근 제한**: 네이버 비밀번호 저장 금지(영구 프로필 쿠키만 재사용, `~/.naver-blog-writer/browser-profile`·`.env` 읽기/커밋 금지, `.claude/` 권한 규칙과 hook이 차단하며 `.env` 수정은 사용자가 직접 한다). 파일 접근은 반드시 `common.media.check_allowed()` 통과. 하루 임시저장 한도(`DAILY_DRAFT_LIMIT`, 기본 2)·최근 글 동기화 확인은 도구 인자로 우회 불가.
- **조작·검증·저장 원칙**:
  - 고정 좌표 클릭과 추측성 대체 동작 금지. 클릭은 항상 `editor.safe_click()` 사용.
  - 검증은 저장 직전 텍스트 전문 대조 1회만 수행(스크린샷 검증·자동 재시도 금지; 실패 스크린샷은 디스크 저장, `RETURN_ERROR_SCREENSHOT=true`일 때만 반환).
  - 저장 완료 신호(알림·저장 글 수·응답)를 확인한 뒤에만 성공 보고(미확인 저장도 하루 한도·중복 방지에 셈). 실계정 테스트는 하루 1~2건 임시저장까지만.
  - 사진 수를 서버나 작성자가 임의로 제한·축소하지 않는다(흐림·중복·개인정보 사진만 제외 후 보고).
  - 외부 콘텐츠 읽기는 9가지로 제한: 
    - ① 내 블로그 같은 카테고리 최근 5편, 사용자가 주소를 준 내 블로그 글 최대 5편(`read_my_posts`, 다른 블로그 주소 거부)
    - ② 같은 장소 리뷰 10편
    - ③ 최근 30일 반응 상위 경향 10편(7일 캐시)
    - ④ 협찬 참고 블로그 5편(24시간 캐시)
    - ⑤ 유튜브 공개 채널 `/videos` 탭
    - ⑥ 사용자가 직접 제공한 협찬 캠페인 URL 1건(해당 페이지와 배너 이미지만 읽기 전용 수집, 링크 따라가기·크롤링·외부 버튼 클릭 금지; 비로그인 시 해당 사이트 로그인 창·`preset="sponsor_sites"` 7개 사이트 로그인 창이나, 미사용 초대권·체험권 페이지를 사용자가 직접 확인·사용처리하도록 창만 여는 것(자동 클릭 없음)은 크롤링·외부 버튼 클릭에 해당하지 않음; `READ_OTHER_BLOGS=false`면 ②~④·⑧ 및 외부 웹 리서치(`/research`·`/insta`의 '인스타 디자인 트렌드' 노트 포함, 인스타그램 사이트 자체는 수집하지 않음) 생략, ⑥은 사용자 직접 제공 URL이므로 허용; `READ_YOUTUBE=false`면 ⑤ 생략)
    - ⑦ 사용자가 승인·확정한 Canva MCP `export-design` 공식 HTTPS 썸네일 URL 1건(`import_canva_thumbnail`, `user_approved_final=true` 최종 검토 게이트 통과 필수; Canva 공식 호스트 화이트리스트·SSRF+NAT64 차단·리다이렉트 재검증·Pillow 검증·GPS 제거 후 로컬 캐시 및 해당 글 폴더 내 `썸네일/` 하위 폴더에 자동 저장 통일; 1단계 `plan_thumbnail(user_confirmed=false)`에서는 로컬 Pillow로 실제 대표사진 기반 **반반 6안(기존 선호 3안 + 역동·이모지·다중사진 신규/조합 3안, 폴더 사진 2장+ 시 다중사진 2~3안)** 시각 비교 시트를 생성해 macOS 미리보기로 보여 주며 외부 전송 없음; 2단계 `user_confirmed=true` 승인 직후 복수 1~3개 시안 및 단일 `cloudflared` 터널의 독립 192비트 난수 경로로 내 사진 2~4장 개별 원본 에셋을 120초/경로별 최대 5회 GET/GPS 제거로 서빙, 다중 사진 시 1단계 `split_source_paths`를 `extra_source_paths`로 명시 전달 필수(2단계 자동 재수집 금지), `reference_image_path`는 브리프 참조 전용으로 터널 업로드 금지)
    - ⑧ 네이버 통합검색(AI 브리핑 요약·출처 스니펫·연관검색어)·블로그 탭 상위 10개 SERP 메타데이터 및 보조 자동완성(`ac.search.naver.com/nx/ac`) (`search_keywords`, 키워드 최소 10개~최대 15개, 타인 블로그 본문 추가 열람 금지, 키워드 간 랜덤 휴식 2.5~4.5초 및 5개마다 6.0~9.0초 배치 휴식, 24시간 원자적 캐시, CAPTCHA/HTTP 403·429 감지 시 우회 없이 즉시 중단, `READ_OTHER_BLOGS=false`면 생략).
    - ⑨ 사용자가 1단계 6안 재추천을 요청할 때 네이버 검색 SERP(이미지·블로그 썸네일 카드 전용, 타인 블로그 본문 미열람)에서 주제별 썸네일 레퍼런스 최대 10건을 수집(`discover_thumbnail_refs`, `READ_OTHER_BLOGS=false`면 생략, CAPTCHA/HTTP 403·429 즉시 중단, `common.net_guard` SSRF+NAT64·리다이렉트 재검증·5MiB 스트리밍·Pillow 재인코딩·24시간 캐시; 사용자가 선택한 번호만 구글 드라이브 `'썸네일 예시'` 폴더에 다음 순번으로 저장하고 디자인 구도 참고 전용으로만 활용하며 타인 원본 이미지를 Canva에 업로드하지 않음).
- **stdio 오염 방지 & 코딩 규약**: `print()` 절대 금지(`login_cli.py` 제외, 로그는 `logging` stderr·`server.log`). 파일·이미지·ffmpeg·디스크 I/O는 `asyncio.to_thread`, 브라우저는 `core.editor.browser.browser_session()` 단독 사용(**유일한 예외**: `core/instagram/render.py`의 로컬 HTML 렌더 전용 비영구 headless Chromium — 네이버 프로필·쿠키 미사용, 가상 호스트 `https://nbw-render.invalid/` 외 모든 요청 route 차단, 서비스 워커 차단, 외부 사이트 방문 없음), 이력·DB는 임시 파일 + `os.replace` 원자적 쓰기. 플랫폼 차이(macOS `Meta+ArrowRight` vs `End`) 코드 분기, 한글 경로 비교 전 NFC 정규화, 사용자 메시지는 한국어·식별자/로그 키는 영어.
- **에디터 수정 규칙**: `core/editor/editor.py` 또는 `core/editor/selectors.py`를 수정하기 전 반드시 `docs/smarteditor_notes.md`를 읽고, 셀렉터는 `core/editor/selectors.py`에만 둔다. 변경 시 `tests/mock_editor/`와 `docs/smarteditor_notes.md`도 함께 갱신한다.
- **상호 코드 리뷰**: 6절의 변경 등급에 따라 `/peer-review` skill(`.claude/skills/peer-review/SKILL.md`)로 Plan/Diff 리뷰를 거친다(보통은 Diff, 위험하거나 큼은 Plan과 Diff). **2026-12-21 사용자 요청에 따라 코드 기본값(`PIN_GEMINI_REVIEWER = True`)으로 모든 계획·코드 리뷰를 현재 대화와 완전히 분리된 독립 세션 `gemini-4-neon-high`(`agy acp`, 도구 권한 전면 차단·새 임시 세션)에서 받는다**(핵심은 개발·계획에 참여하지 않은 리뷰어; 사용자가 명시 요청할 때만 Claude로 복귀). 단, 피드백을 무조건 수용하지 않고 Driver가 타당성·단순성을 독립 재검토해 진짜 필요한 수정만 반영한다.
- **무결성 테스트 및 결과 기록 (V-모델 4계층)**: 단위·Mock 테스트만 통과한 상태를 전체 검증이 끝난 것처럼 보고하지 않는다. 보통 이상의 변경은 6절의 등급별 시점에 `/integrity`(`.claude/skills/integrity/SKILL.md`)로 전체 테스트를 실행하고, 검증 결과·Mock 한계·L4 사람 확인 항목을 `tests/reports/`에 기록한다. 실환경 장애 수정 시에는 익명화 픽스처(`tests/fixtures/`) 또는 계약 테스트로 실패를 먼저 재현(Failure-First)한 뒤 수정한다.
- **기술 스택**: Python 3.10+, `uv` (`uv.lock` 유지, 새 패키지는 `uv add`), MCP Python SDK **1.x FastMCP** (`mcp[cli]>=1.25,<2`), Playwright async API, Pillow + pillow-heif, imageio-ffmpeg, yt-dlp, (선택 CLI) `cloudflared` (Canva 썸네일 일회용 업로드 터널, `brew install cloudflared`).

---

## 6. 실행 및 검증 명령어 (V-모델 4계층 무결성 테스트)
### 변경 등급: 리뷰와 테스트를 어디까지 할지
작업을 시작할 때 등급을 정한다. **크기보다 위험도를 먼저 보고**, 애매하면 한 단계 높게 잡는다. 완료 보고에 등급과 이유를 한 줄 적는다.

| 등급 | 대상 | 순서 |
|---|---|---|
| **가벼움** | 오타, 주석, 사람이 읽는 문서 | 수정 → 보고 (리뷰·테스트 생략) |
| **보통** | 함수 하나의 버그 수정, 작은 기능, 에이전트가 따르는 지침(`CLAUDE.md`, skill, `style/`, 도구 설명)의 작은 수정 | 구현 → 관련 테스트 → `/peer-review diff` → 보고 → 커밋 직전 `/integrity` |
| **위험하거나 큼** | 새 기능, 여러 모듈 수정, 아래 위험 영역 | `/peer-review plan` → 구현 → (코드가 많이 늘었으면 `/simplify`) → 관련 테스트 → `/peer-review diff` → (실행해야 알 수 있으면 `/verify`) → `/integrity` → 보고 → 커밋 직전 `/code-review medium` |

- **위험 영역 (한 줄만 고쳐도 해당)**: 발행 차단, 임시저장과 하루 한도, 로그인·비밀 정보, 파일 경로 검사, 외부 주소 접속, 협찬 표기.
- **관련 테스트**: `ruff`, 고친 모듈의 테스트, `mcp_contract_test`.
- **`/integrity`**: 보통 등급은 여러 수정을 모아 커밋 직전에 한 번만 돌린다. 그 전의 보고에는 "전체 테스트는 커밋 전에 실행"이라고 적는다. 통과한 뒤 코드가 바뀌었으면 커밋 전에 다시 돌린다.
- **커밋 전 확인 hook**: 리뷰받지 않은 변경을 커밋하려 하면 `.claude/hooks/check_review.py`가 사용자에게 묻는다. 이 질문을 피하려고 다른 방법으로 커밋하지 않는다.
- **`/code-review medium`**: `--fix`를 쓰지 않는다. 지적이 사실인지 확인한 뒤 고친다. 네이버 실계정으로 `/verify`를 하지 않는다.

### 명령어
```bash
uv sync                                                                     # .venv 생성 (uv.lock 기준)
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --write-report  # 전체 테스트 (ruff + L1~L3) + 리포트 표 갱신
```

- 전체 테스트는 `/integrity` 절차로 돌린다. 하나라도 실패하면 완료 보고와 커밋을 하지 않는다. 계층별 실행 명령은 `tests/README.md`에 있다.
- 서버 직접 실행: `uv run naver-blog-writer` / 터미널 로그인: `uv run naver-blog-login`
- 환경 변수 우선순위: Claude Desktop `env` > 레포 `.env`(gitignore) > 코드 기본값. 테스트는 `NBW_NO_DOTENV=1` + `YOUTUBE_GUIDE_DIR=<tmp>`로 격리한다.
- 세부 문서: 설치·사용법 [`README.md`](./README.md) · 테스트 절차 [`.claude/skills/integrity/SKILL.md`](./.claude/skills/integrity/SKILL.md) · 테스트 계층 설명 [`tests/README.md`](./tests/README.md) · 최신 검증 리포트 [`tests/reports/latest_report.md`](./tests/reports/latest_report.md) · 누적 이력 [`tests/reports/history.md`](./tests/reports/history.md) · 에디터 DOM 함정 [`docs/smarteditor_notes.md`](./docs/smarteditor_notes.md) · 코드 리뷰 [`.claude/skills/peer-review/SKILL.md`](./.claude/skills/peer-review/SKILL.md) · 글 토의 [`core/writing/README.md`](./src/naver_blog_writer/core/writing/README.md)
