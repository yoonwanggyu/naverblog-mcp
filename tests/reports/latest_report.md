# 무결성 검증 리포트 (`latest_report.md`)

> **이 리포트는 무엇인가요?**  
> AI 에이전트가 코드를 고친 뒤 "**진짜로 안전하게 동작하는지**"를 초보자도 1분 안에 확인할 수 있게 정리한 최신 점검표입니다.  
> 단위 테스트(L1) → 통합 테스트(L2) → 시스템·계약·실패 재현 테스트(L3) → 사람이 직접 확인할 항목(L4) 순서로 정리합니다.  
> 과거 누적 기록은 [`history.md`](./history.md)를 참고하세요.

---

## 1. 이번 작업 한눈에 보기 (무엇을 왜 고쳤나요?)
- **리뷰어를 Claude 서브에이전트로 바꾸고, 규칙을 `.claude/rules/`로 나눔** *(2026-12-31)*:
  1. **배경**: Gemini 리뷰어는 보내 준 글자만 볼 수 있어, 바뀐 함수를 쓰는 다른 파일이 깨지는 것을 확인하지 못했습니다. 폴더 규칙은 README에 있어 자동으로 읽히지 않았고, `CLAUDE.md`는 25,100바이트까지 커졌습니다.
  2. **해결**: 리뷰어를 저장소를 읽는 `reviewer` 서브에이전트(Claude Opus 5.6 medium)로 바꾸고, hook이 대화 내용 유입을 막고 결과를 기록합니다. 폴더별 규칙은 `.claude/rules/` 8개로 옮겨 `CLAUDE.md`를 8,684바이트로, README 28개를 65,959 → 37,590바이트로 줄였습니다. 블로그 기능의 동작은 바꾸지 않았습니다.
  3. **검증**: 다른 파일이 깨지는 버그 6개 중 Gemini 0개, 서브에이전트 6개를 정확히 찾음(각 1회) · 마지막 리뷰 모두 `APPROVE` · 전체 **PASS 21 / FAIL 0 / SKIP 1** · `mcp_contract_test` 32/32.
- **리뷰 요청의 뒷부분이 잘려 전달되던 문제와 커밋 전 리뷰 지적 8건 수정** *(2026-12-31)*:
  1. **배경**: `agy`가 약 191KB가 넘는 요청을 오류 없이 잘라, 리뷰어가 일부만 보고 승인할 수 있었습니다.
  2. **해결**: 190,000바이트를 넘으면 보내지 않고 멈추고, `--path`로 나눠 리뷰합니다.
  3. **검증**: 전체 변경을 네 부분으로 나눠 다시 리뷰해 모두 `APPROVE` · 전체 **PASS 21 / FAIL 0 / SKIP 1**. 글 작성용 요청이 잘리는지는 아직 확인하지 못했습니다.
- **겹치는 테스트 문서를 정리하고 쓰지 않는 에이전트 문서 삭제** *(2026-12-31)*:
  1. **배경**: 테스트 규칙이 여러 문서에 겹쳐 있었고 숫자도 이미 서로 달랐습니다. `AGENTS.md`와 `agents/`는 실행 때 읽히지 않았습니다.
  2. **해결**: 한 내용은 한 곳에만 두고 `TESTING_POLICY.md`, `AGENTS.md`, `agents/`를 삭제했습니다. 테스트 목록이 어긋나면 실패하는 검사를 추가했습니다. 테스트 내용과 실행 방식은 바꾸지 않았습니다.
  3. **검증**: Plan R1·Diff R1 `APPROVE` · 전체 **PASS 21 / FAIL 0 / SKIP 1** · `mcp_contract_test` 29/29 · 옛 규칙 36개 대조 누락 0건.
- **리뷰받지 않은 코드를 커밋하려 하면 먼저 묻는 hook** *(2026-12-30)*:
  1. **배경**: 리뷰를 빼먹어도 그대로 커밋할 수 있었습니다.
  2. **해결**: 코드 리뷰가 끝나면 파일의 지문을 저장하고, `git commit` 직전에 비교해 다르면 사용자에게 묻습니다. 막지는 않습니다.
  3. **검증**: Plan R1 `REVISE` → R2 `APPROVE` · Diff R1 `APPROVE` · 전체 **PASS 21 / FAIL 0 / SKIP 1** · `mcp_contract_test` 28/28.
- **변경의 위험도에 따라 리뷰와 테스트를 3단계로 나눔** *(2026-12-30)*:
  1. **배경**: 작은 수정에도 전체 테스트와 리뷰를 똑같이 돌리게 되어 있었고, 문서마다 순서가 달랐습니다.
  2. **해결**: `CLAUDE.md` 6절에 가벼움 / 보통 / 위험하거나 큼 등급을 두고, 순서를 "리뷰 먼저, 전체 테스트 나중"으로 통일했습니다. 코드는 바꾸지 않았습니다.
  3. **검증**: Plan R1 `REVISE`(2건 반영) → R2 `APPROVE` · Diff R1 `APPROVE` · 전체 **PASS 21 / FAIL 0 / SKIP 1** · 새 세션 등급 분류 6/6(1회). 실제 작업에서 매번 지키는지는 아직 확인하지 못했습니다.
- **흩어진 코드·계획 리뷰 지침을 `/peer-review` skill 하나로 통합** *(2026-12-30)*:
  1. **배경**: 같은 리뷰 규칙이 두 문서에 겹쳐 있었고, 작업자용 절차와 옛 내용까지 매번 리뷰어에게 전달됐습니다.
  2. **해결**: `.claude/skills/peer-review/`에 `SKILL.md`(작업자용), `reviewer_guide.md`(리뷰어용), `scripts/peer_review.py`(실행)를 모았습니다. `ruff` 대상에 `.claude`를 넣고, 리뷰어에게 지침 본문이 전달되는지 확인하는 테스트를 추가했습니다. 겹치는 보조 리뷰어 `reviewer.md`와 옛 `agents/peer_review/` 폴더는 삭제했습니다. `src/`는 바꾸지 않았습니다.
  3. **검증**: 독립 세션 `gemini-4-neon-high` Plan R1·Diff R1 `APPROVE`(지적 0건) · 전체 **PASS 21 / FAIL 0 / SKIP 1**.
- **Claude Code 작업 환경(`.claude/`) 신규** *(2026-12-23)*:
  1. **배경**: `CLAUDE.md`에 `.env` 읽기 금지를 적어 두었지만, 가짜 `.env`로 시험하니 Claude가 그대로 읽었습니다.
  2. **해결**: 비밀 파일 접근을 막는 hook과 거부 규칙, 수정 직후 `ruff`·`print()`를 알리는 hook, `/integrity`·`/peer-review` skill, 읽기 전용 `reviewer`를 추가했습니다. `src/`는 바꾸지 않았습니다.
  3. **검증**: 같은 요청이 차단됨을 새 세션에서 확인 · hook 표본 26/26 · Plan R2·Diff R1 `APPROVE` · 전체 **PASS 21 / FAIL 0 / SKIP 1**(`mcp_contract_test` 27/27).
- **README 최신화 · 최소 텍스트 다이어그램 4종 재생성 · 리뷰어 독립 세션 `gemini-4-neon-high` 고정** *(2026-12-21)*:
  1. **리뷰어 전환**: Claude 사용량 한계로 `agents/peer_review/scripts/peer_review.py`의 `PIN_GEMINI_REVIEWER = True`로 고정하고 `CLAUDE.md`·`code_peer_review.md`·`agents/peer_review/scripts/README.md`·`tests/unit/peer_review_test.py`·로컬 상태 파일을 동기화했습니다.
  2. **다이어그램 4종 생성/최신화 (Nano Banana · 최소 텍스트 · 공식 로고)**: `claude-gemini-architecture.png`, `blog-request-workflow.png`, `instagram-post-workflow.png`(신규), `agent-orchestration-architecture.png`(결정론적 도구 39개 중 33개)를 글씨를 최소화하고 Instagram·Canva 등 공식 로고를 명확히 반영해 생성·시각 검수했습니다.
  3. **`README.md` & 하위 문서 동기화**: 기존 틀을 유지하며 `/insta` 흐름도 삽입·본문 보완, `discover_thumbnail_refs` 추가로 도구 표 **39개** 정합, 썸네일 반반 6안·단일 터널 2~4장·키워드 보고·제목 이원화 반영, `구간별 구조 선택 근거`를 3열 간결 표로 가독성 개선, `docs/README.md`·`docs/images/README.md` 동기화.
  4. **독립 리뷰 & 검증**: 독립 세션 **`gemini-4-neon-high`** Plan R1 `APPROVE` · Diff R1 `APPROVE` (blocking 0) · 전체 V-모델 **PASS 21 / FAIL 0 / SKIP 1** (`peer_review_test` 15/15, `mcp_contract_test` 23/23 포함).
- **인스타 게시물 만들기(`/insta`) 신규 · 리뷰어를 독립 세션 Claude Opus 5.5 medium으로 전환** *(2026-12-18)*:
  1. **배경**: 네이버 블로그 작성은 그대로 두고(회귀 금지), Google Drive `인스타/<장소(날짜)>/`에 미리 고른 사진으로 AI 티 나지 않고 매번 다른 디자인의 캐러셀 이미지와 블로그 기반 캡션을 만들어 같은 폴더 `_insta_ready/`에 두고 싶다는 요청입니다. 조사 결과 인스타그램은 웹 임시저장이 없어 업로드 없이 로컬 스테이징까지만 합니다. 기존 수동 `_insta_ready`(히카루)는 안쪽 장마다 같은 검은 상자 캡션이 반복되고 정보 카드가 없었습니다.
  2. **해결**:
     - `core/instagram/`(신규 4개 + 번들 Pretendard): 디자인 5종(`editorial_scrim`·`pill_curation`·`paper_gallery`·`film_contact`·`handnote`)을 최근 3개 게시물과 겹치지 않게 로테이션, 해시태그 **정확히 5개**(상호·지역·카테고리·니치·브랜드), 캡션 린트(본문 해시태그·협찬 앞 두 줄 표기·협찬 시 '내돈내산' 거부), 슬라이드 검증(cover/photo/split/info, 최대 20장), **비영구 headless Chromium** 렌더(가상 호스트 외 모든 요청 차단, 2배 렌더→1080px, EXIF 없는 JPEG), `_insta_ready` → `_insta_ready_이전` 1세대 보관 교체.
     - `tools/instagram/`: `plan_instagram_post`(폴더 확인 게이트·후보 3안 실제 표지 비교 시트·reroll), `render_instagram_post`(검증→렌더→저장, 거부 시 기존본 유지). 도구 37→**39개**(blog 프로필 34개), 프롬프트 `/insta` 추가(4개).
     - `common/folders.py`: `skip_underscore` 선택 인자(기본 False라 블로그 폴더 찾기는 그대로). `config.py`: `INSTA_FOLDER_NAME`·`INSTA_HISTORY_PATH`.
     - 지침: `server.py` 9), `/write` 11단계(요청 시에만), `style/instagram_style.md`, CLAUDE.md(렌더 브라우저 예외·'인스타 디자인 트렌드' 웹 리서치·캡션은 현재 Claude 작성 테스트), README 전반.
     - 리뷰어: `peer_review.py` `PIN_GEMINI_REVIEWER=False`, 독립 세션 `claude -p --model claude-opus-5-5 --effort medium`(`CLAUDE_MODEL`·`CLAUDE_EFFORT` 검증), 상태 파일 `claude_quota_exhausted=false`.
  3. **독립 리뷰 & 검증**: 독립 세션 **Claude Opus 5.5 medium** Plan R1 `REVISE`(코어를 `core/instagram/`으로 이동 반영) → Plan R2 `APPROVE` · Diff R1 `APPROVE`(blocking 0, nit 5 중 history/README 2건 반영) · 전체 V-모델 **PASS 21 / FAIL 0 / SKIP 1** (`instagram_test` 54/54, `instagram_render_test` 21/21, 기존 19종 무변경 통과).
- **네이버 키워드·AI 브리핑 결과 사용자 보고 강화 & 협찬/비협찬 제목 전략 이원화 (`sponsored_keywords` vs `organic_hook`)**:
  1. **문제**: 기존 파이프라인은 `search_keywords`(10~15개)로 네이버 통합검색(AI 브리핑)·블로그 탭 상위 10개를 분석하고도 결과를 사용자 대화에 표로 충분히 보고하지 않았고, 제목 규칙이 협찬·비협찬 구분 없이 `실경험 후킹 문장`과 `조사 없는 명사 나열 금지`를 일괄 강제해 협찬 글의 검색 상위노출 키워드 조합(`밤의한잔`·`노말키친`·`시애틀커피` 실제 수정 패턴)과 충돌했습니다. 또한 `formatting.infer_keyword()`가 3단 파이프(`|`) 제목의 두 번째 `|`에서 끊지 못하는 파서 버그가 있었습니다.
  2. **해결**:
     - `core/analysis/search_keywords.py` · `tools/blog/search_keywords.py` · `search_keywords_status.py`: 완료 키워드(`analyzed_keywords`) vs 차단·오류 미검색 키워드(`unsearched_keywords`), 캐시 적중 여부(`from_cache`), 제목 앞배치 추천 키워드(`recommended_title_keywords`, 상한 8개), 사용자 보고용 `report_markdown`(① 검색 키워드 목록, ② 키워드별 네이버 검색 결과 요약 표, ③ AI 브리핑 분석 결과, ④ 추천 키워드)과 공용 `next_report_instruction()`을 추가하고 `sanitize_for_evidence()`에서 `report_markdown`을 제외해 25KiB 바이트 상한을 유지했습니다.
     - `core/writing/editorial_council.py` · `writing_packet.py` · `tools/writing/discuss_post_plan.py` · `prepare_writing_packet.py`: `DiscussionProposal`·`Brief`에 `is_sponsored: bool = False`를 추가하고 `title_mode`(`"sponsored_keywords"` vs `"organic_hook"`)를 토의·집필 패킷에 명시 주입했습니다.
     - `style/default.md` · `writing_rules.py` · `style.py` · `prompts/write.py` · `server.py` · `write_method_discussion.md` · `CLAUDE.md`: **협찬 글**은 서술형 후킹 없이 3단 파이프 순수 네이버 검색 어순 키워드 조합(부록 C 후킹 규칙보다 우선, `youtube_conflicts` 미발생), **일반(비협찬) 글**은 `search_keywords` 보고 직후 추천 키워드 앞배치 초안을 보여 주고 사용자에게 실제 경험·이득을 되물어(`user_updates` 반영) 뒤쪽 후킹을 완성하도록 이원화 동기화했으며 `server.INSTRUCTIONS` 10,000자 토큰 예산(`telemetry_test`)을 유지했습니다.
     - `core/writing/formatting.py` · `draft_review.py` · `write_post.py`: `infer_keyword()`의 반각/전각 파이프(`[|｜]`) 분리 버그를 수정하고, `lint(..., is_sponsored=False)`에서 협찬 트랙 3단 파이프 권장 + `TITLE_HOOK_TAIL`(상호명 `'카페이유'` 비오탐 한정) 서술형 후킹 경미 경고를 추가했습니다.
  3. **독립 리뷰 & 검증**: 독립 세션 **`gemini-4-neon-high`** Plan 1R `REVISE` → Plan 2R `APPROVE` · Diff 1R `REVISE` (`_recommend_title_keywords()` 8개 상한 초과 버그 포착 + `next` 문구 공용 헬퍼화) → Diff 2R `APPROVE`(지적 0건) · 전체 V-모델 **PASS 19 / FAIL 0** (`formatting_test` 99/99, `search_keywords_test` 19/19, `search_keywords_flow_test` 9/9, `gemini_writer_test` 9/9, `mcp_contract_test` 23/23, `telemetry_test` 9/9).
- **썸네일 모듈 리팩토링 · 반반(3+3) 역동/다중사진 6안 · Canva 2~4장 개별 에셋 업로드 · 외부 썸네일 10개 레퍼런스 검색 및 구글 드라이브 `'썸네일 예시'` 자동 저장**:
  1. **문제**: 기존 1단계 6안이 유사한 단일 풀블리드 5개 + 분할 1개에 쏠려 역동성(이모지·스티커·다중 컷)이 부족했고, 2단계에서는 합친 1장만 올려 Canva 안에서 사진별 위치·크롭 수정이 어려웠으며, 2,691줄 단일 `thumbnail.py`가 비대해졌습니다.
  2. **리팩토링 및 해결**:
     - `common/net_guard.py`: `sponsor_banner.py` · `thumbnail.py` · `thumbnail_refs.py` 3곳이 공유하는 공용 SSRF+NAT64(`64:ff9b::/96`)·리다이렉트 매 홉 재검증·스트리밍 5MiB 다운로드·원자 저장 가드 일원화(기존 monkeypatch 호환 유지).
     - `core/writing/thumbnail_styles.py` · `thumbnail_render.py` · `thumbnail.py`: 2,691줄을 카탈로그/추천 · Pillow 렌더 · 기획/터널 파사드로 분리. 신규 역동·이모지·다중사진 스타일 6종(`dyn_*`, 총 35종) 추가, **반반 6안(선호 3 + 역동/조합 3 · 다중사진 2~3안 · 아키타입 분산)**, macOS `Apple Color Emoji.ttc`(고정 스트라이크 + 벡터 폴백)·2분할/폴라로이드/테이프/스탬프/별점/말풍선 꼬리 렌더, 단일 `cloudflared` 터널의 **독립 192비트 난수 경로·경로별 5회 GET 쿼터**로 내 사진 **2~4장 개별 원본 에셋** 동시 업로드 + 복수 1~3개 Canva 브리프(분리 편집 레이어 · `reference_image_path` 터널 미포함 재현) 구현.
     - `core/analysis/thumbnail_refs.py` · `tools/blog/discover_thumbnail_refs.py` *(37번째 도구)*: 6안이 마음에 안 들어 재추천을 요청할 때 네이버 검색 SERP(타인 본문 미열람 · `READ_OTHER_BLOGS=false` 생략 · CAPTCHA 즉시 중단 · 25초 예산 · Pillow 재인코딩)에서 썸네일 참고 예시 **10개**를 수집해 5×2 시트를 macOS 미리보기로 띄우고, 선택 번호를 구글 드라이브 `'썸네일 예시'` 폴더(NFD/NFC 정규화 · `media.check_allowed()` 강제)에 다음 순번(`55_<주제>_<해시>.jpg`)으로 원자 저장 + Claude 비전 분석용 512px 이미지 반환.
  3. **독립 리뷰 & 검증**: 독립 세션 **`gemini-4-neon-high`** Plan R1 `REVISE` → Plan R2 `APPROVE`, Diff R1 `REVISE`(`_tunnel_source_key` 순서 보존 버그 + `find_cloudflared` 권한 확인 보완) → Diff R2(`_collect_clean_images_sync` 조기 취소·`TimeoutError` 회수 + `_tunnel_source_key`/`build_canva_briefs` 정합 보완) 전부 반영 + 전체 V-모델 **PASS 19 / FAIL 0** (`thumbnail_refs_test` 6/6, `thumbnail_flow_test` 21/21, `thumbnail_test` 22/22, `mcp_contract_test` 22/22, `telemetry_test` 9/9).
- **상호 코드 리뷰어 기본값을 코드 수준에서 독립 세션 `gemini-4-neon-high`로 고정 (`PIN_GEMINI_REVIEWER = True`)**:
  1. **배경**: 사용자가 별도로 클로드 리뷰어 전환을 요청하기 전까지 모든 코드 리뷰에서 클로드 사용량을 쓰지 않고, 현재 대화와 분리된 독립 세션 `gemini-4-neon-high`로 고정하도록 요청했습니다.
  2. **해결**:
     - `agents/peer_review/scripts/peer_review.py`: 코드 기본 상수 `PIN_GEMINI_REVIEWER = True`를 추가해 별도 상태 파일이나 환경변수가 없어도 `--reviewer auto`·`--reviewer claude` 호출이 모두 독립 세션 `gemini-4-neon-high`로 라우팅되도록 고정하고, 로컬 상태 파일(`~/.naver-blog-writer/peer_review_mode.json`)도 `claude_quota_exhausted=true`로 동기화했습니다.
     - `CLAUDE.md` · `agents/peer_review/code_peer_review.md` · `agents/peer_review/scripts/README.md`: 사용자가 명시적으로 클로드 전환을 요청하기 전까지 독립 세션 `gemini-4-neon-high`를 유지하는 규칙으로 통일했습니다.
     - `tests/unit/peer_review_test.py`: 코드 기본값(`PIN_GEMINI_REVIEWER=True`)에서 `--show-mode` 및 `--reviewer auto`/`claude`가 모두 `gemini-4-neon-high`로 고정 라우팅되는 검증 항목을 추가했습니다(14→**15항목 통과**).
- **Canva 업로드용 `cloudflared` 일회용 터널 도달성 미검증 성공 반환 & 좀비 터널 맹목 재사용 수정**:
  1. **원인**: 실제 `server.log`(`20:41:35→20:42:12`) 및 라이브 DNS 측정 결과, Cloudflare 무료 퀵 터널(`trycloudflare.com`) 권한 DNS(`kevin.ns.cloudflare.com`)가 `NXDOMAIN(Status=3)`만 응답하는 장애 상황에서 ① `_start_cloudflared()`가 35초 동안 `HEAD 200`을 단 한 번도 못 받고도 마지막 줄 `return base_url`로 **죽은 URL을 성공처럼 반환**해 기존 `manual_drag` 폴백이 작동하지 않았고, ② Canva 실패 후 재시도(`20:42:30`, `20:44:15`) 시 `start_oneshot_photo_tunnel_sync()`가 프로세스 생존(`poll() is None`)만 보고 **실제 도달성 확인 없이 같은 죽은 URL을 `"reused": True`로 2번 더 돌려주어** 3연속 실패로 중단됐습니다.
  2. **해결**:
     - `thumbnail.py`: 공용 `_probe_tunnel_head()`(GET 쿼터 비소모 `HEAD` 200 확인)를 추출해 ① `_start_cloudflared()`에서 초기 DNS 전파 유예(`TUNNEL_DNS_PROPAGATION_SEC`) 후 DoH·`HEAD` 프로브를 수행하고, `deadline` 내 `HEAD 200` 미도달 시 죽은 URL을 반환하지 않고 `RuntimeError`를 발생시켜 즉시 프로세스를 정리하고 `tunnel_mode="manual_drag"`로 폴백하도록 수정했습니다(프로브 중 프로세스 조기 종료도 즉시 감지). ② `start_oneshot_photo_tunnel_sync()` 재사용 분기에서는 `refresh_ttl()`(쿼터 초기화) 직후 `_probe_tunnel_head()`로 실제 도달성을 확인하고, 실패 시 좀비 터널을 즉시 닫고 새 터널을 생성(실패 시 `manual_drag` 폴백)하도록 고쳤습니다.
  3. **독립 리뷰 & 검증**: Failure-First 회귀 테스트 2건(`thumbnail_flow_test` 17/19 FAIL → **19/19 PASS**) + **Claude Opus 5.5 Plan R1 `APPROVE` · Diff R1 `APPROVE`** + 전체 V-모델 **PASS 18 / FAIL 0**.
- **NAT64(`64:ff9b::/96`) 네트워크에서 강남맛집·Canva SSRF 사설 IP 오탐 차단 수정**:
  1. **원인**: IPv6/DNS64(NAT64) 환경의 macOS에서 강남맛집(`xn--939au0g4vj8sq.net`)을 조회하면 공인 IPv4(`222.239.248.179`)와 함께 **RFC 6052 NAT64 합성 IPv6 주소(`64:ff9b::deef:f8b3`)**가 반환되는데, Python `ipaddress`가 `64:ff9b::/96` 대역을 `is_reserved=True`로 분류해 `sponsor_banner._is_forbidden_ip()`(및 동일한 `thumbnail._is_forbidden_ip()`)가 정상 공인 캠페인 페이지를 사설·예약 주소로 오탐 차단했습니다.
  2. **해결**:
     - `sponsor_banner.py` · `thumbnail.py`: `_is_forbidden_ip()`에서 `IPv6Address`의 `ipv4_mapped`(`::ffff:0:0/96`)와 `_NAT64_WELL_KNOWN_PREFIX`(`64:ff9b::/96`)를 하위 32비트 `IPv4Address`로 언래핑한 뒤 `not addr.is_global` 및 사설·루프백·링크로컬·멀티캐스트·예약·미지정 여부를 재판정하도록 수정했습니다. 이로써 공인 IPv4 내장 NAT64는 허용하면서도 사설·루프백·메타데이터·CGNAT(`100.64.0.0/10`) 내장 주소와 로컬 NAT64(`64:ff9b:1::/48`)는 모두 차단합니다. 차단 시 진단용 `host`/`ip` 경고 로그(쿼리 미포함)도 남깁니다.
  3. **독립 리뷰 & 검증**: Failure-First 회귀 테스트 3종(`thumbnail_test` 21→**22/22**, `sponsor_banner_test` 55→**57/57**, `mcp_contract_test` 20→**21/21**) + 실환경 DNS 검증(`xn--939au0g4vj8sq.net` 정상 통과) + **Claude Opus 5.5 Plan R1 `APPROVE` · Diff R1 `REVISE` → R2 `APPROVE`** + 전체 V-모델 **PASS 18 / FAIL 0**.
- **실사용(`밤의한잔`) 발견 3대 구조 버그 수정 (토의 500자 폴백 제거 · SERP 블로그 노출/클립 판세 제목 반영 · `PHOTO_NARRATION` 인테리어 오탐 제거)** *(완료 아카이브 — `2026-12-14` `밤의한잔` v2 풀 파이프라인 실포스팅으로 L4 B 검증 완료)*:
  1. **원인**: `밤의한잔` 실제 글쓰기 전 과정을 돌렸을 때 ① `editorial_council.py`가 서술형 토의 필드(`photo_layout_advice` 등)까지 짧은 식별자용 `Short(max_length=500)`로 묶어 두어 Gemini의 정상 1라운드 토의 응답이 `status="failed"`로 폴백되면서 토의 자체가 무산됐고, ② `search_keywords.py`의 `keyword_scorecard`에 통합검색 상단 블로그 노출(`top_section_has_blog`)·최신 7일 비중(`recent_7d_in_top10`)·클립 전용 여부가 이미 수집돼 있었으나 최상단 요약과 토의 프롬프트에 분리 노출되지 않아 제목 설계 시 고효율 키워드(`일산 크리스마스 술집`·`정발산 술집` 등)가 누락됐으며, ③ `formatting.py`의 `PHOTO_NARRATION`이 문맥 없이 `놓여`/`모양`을 잡아 매장 인테리어 묘사 3줄을 음식 생김새 해설로 경미 오탐했습니다.
  2. **해결**:
     - `editorial_council.py`: 짧은 식별자·키워드(`Short`, 500자)와 서술형 토의·전략 필드(`CouncilText`, **2,000자**)를 구조적으로 분리하고, `COUNCIL_OUTPUT`에 `blog_exposed_keywords`·`leading_keywords`·`ai_briefing_keywords` 기반 제목/키워드 우선 설계와 `clip_only_keywords` 분리 전략을 명시했습니다.
     - `search_keywords.py`: `summarize_results()`에 기존 `scorecard` 기반 결정론적 분류 2종(`blog_exposed_keywords` 최신 7일 비중 내림차순, `clip_only_keywords`)을 추가하고 `rules[0]` 및 `sanitize_for_evidence()` 25KiB 압축 단계에 연결했습니다.
     - `formatting.py`: `is_photo_narration()`으로 고유 음식 외관 표현과 문맥 의존 표현(`놓여`/`모양`/`담겨`/`올라와` 등)을 분리해, 매장 공간·가구·간판 주어(`유리창|통유리|유리문`, `크리스마스 트리`, `매장 홀` 등 — `유리잔`·`페이스트리` 등 음식/음료 용어는 제외)가 함께 쓰인 인테리어 사실 묘사 오탐을 제거했습니다.
  3. **독립 리뷰 & 검증**: Failure-First 회귀 테스트 3종(`formatting_test` 91→**92/92**, `search_keywords_test` 16→**18/18**, `gemini_writer_test` 500자 초과 `FAIL→PASS`) + 독립 세션 **Gemini 4 Neon (High) Plan R1 `APPROVE` · Diff R1 `APPROVE`** (Plan Nit `유리`→`유리창|통유리|유리문` 좁힘 + Diff Nit `홀`/`트리` 경계 한정 반영) + 전체 V-모델 **PASS 18 / FAIL 0**.
- **실사용(`노말키친 혜화`) 발견 5대 버그 구조적 근본 수정 (두더지 잡기 패턴 제거)** *(완료 아카이브 — `2026-12-14` `밤의한잔` 실포스팅으로 L4 B-1 검증 완료)*:
  1. **원인(구조적 취약점 3종 + 외부 실DOM 변화 1종)**:
     - ① **선착순(First-Match) + 암묵적 폴백 설계**: 블로그 탭 파서가 링크를 문서 순서대로 보며 첫 `<a>`와 `closest('li')`로 카드를 잡다 보니 `.sds-comps-profile-source`의 `"1일 전"`/`"12시간 전"` 날짜 링크가 제목을 탈취했고, `date_text`는 블로그명(`"오늘도 뜬 썬"`)의 `"오늘"`을 작성일로 오판했으며, 썸네일 렌더러는 `badge_text=""`로 비워 넘겨도 `style.recommended_topics[0]`(`"국내여행"`)을 임의로 덧그렸습니다.
     - ② **비동기 로딩 시 모듈 경계 탈출 + 태그 편향**: 통합검색 AI 브리핑 탐색이 비동기 로딩 중 `<section>`/`.api_subject_bx` 경계를 넘어 `#place-main-section-root` 전체를 집어삼켜 플레이스 인기 메뉴 순위(`"1 순위 변동 없음 ..."`)를 AI 요약으로 오추출했고, `<li>`/`<p>`가 0개인 Fender 인라인 AI 브리핑(`대학로 데이트 코스`)은 통째로 놓쳤습니다.
     - ③ **규칙 간 충돌 및 광범위 정규식**: 글쓰기 규칙은 메뉴 가격·브레이크타임 텍스트화를 지시하는데 `archive.py`는 이모지 정보 줄만 예외로 둬 `16,000원`·`15:00~17:00`이 타인 문장 표절로 치명 차단됐고, `formatting.py`의 `META_LINE`은 수동적 매장 묘사(`"타일 장식이 나란히 붙어"`)까지 사진 배치 메타 문구로 오탐했습니다.
  2. **해결(구조적 불변식 기반 수정)**:
     - `search_keywords.py`: 블로그 탭 링크를 `blogId/logNo` 키로 먼저 묶고 LCA에서 단일 글 카드를 확장한 뒤 날짜·프로필·이미지·스니펫(`.fds-ugc-ellipsis2`)을 하드 배제하고 `fontSize`·시맨틱 점수화로 제목을 선택 + `extractDate` 단어 경계 분리. 통합검색은 `isMultiModuleRoot`·단일 모듈 경계 정지(비동기 로딩 대기), 플레이스 리뷰 출처 `<li class="KYuWl">` 분리, Fender 인라인 `div.sds-comps-text-type-body` 추출을 구현.
     - `archive.py`: 단어 블랙리스트 대신 **문장 구조 골격 검증**(`_is_objective_fact_line`)으로 순수 메뉴+가격(`<=42자`, 가격 뒤 단순 계사·괄호만 허용) 및 영업/브레이크타임/전화번호(`<=48자`, 일정 토큰 제거 후 잔여 `<=8자`)만 예외 처리해 감상·서술이 섞인 타인 리뷰 복제는 85% 차단 유지.
     - `formatting.py`: `META_LINE`을 수동 물리 상태(`붙어/놓여/배치되어`)와 분리해 능동적 작성자 배치 동사(`담았/두었/놓았/배치했/붙였/모았/넣었`)만 감지.
     - `thumbnail.py`: `_render_style_tile()`에서 `badge_text=""`/`subtitle=""` 빈 문자열 계약을 29종 전 스타일에서 엄격 준수(임의 `'국내여행'` 배지·기본 서브 문구 제거).
  3. **독립 리뷰 & 실검색 검증**: 실패 재현 픽스처 3종(16~18번) `FAIL → PASS` + 실제 네이버 3개 키워드(`혜화역 파스타`·`노말키친 혜화`·`대학로 데이트 코스`) 라이브 검증 통과 + 독립 세션 **Gemini 4 Neon (High) Diff Round 1 `REVISE` → Round 2 `APPROVE`** (1라운드에서 `archive.py` 단어 블랙리스트 표절 우회 허점과 `search_keywords.py` 출처 카드 `'오늘/어제'` 부분 훼손 2건을 포착해 구조적으로 보완).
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
- **실행 일시**: 2027-01-01 02:01 KST | **기준 커밋**: `60b3f80` | **전체 판정**: **PASS (L1~L3 통과)**

| 단계 | 테스트 항목 | 역할 (쉽게 보기) | 결과 | 소요 · 요약 |
|---|---|---|---|---|
| 정적·린트 | `ruff` | 문법·미사용 코드·스타일 린트 | **PASS** | 0.0s · All checks passed! |
| L1·단위 | `formatting_test` | 본문 정리·제목·협찬·배너 위치·AI 티·draft_review | **PASS** | 0.2s · 99/99 통과 |
| L1·단위 | `archive_test` | 겹침 경고·치명 분류·수정 범위 | **PASS** | 0.1s · 22개 항목 통과 |
| L1·단위 | `folders_test` | 폴더 찾기·EXIF 촬영시각 정렬·카메라 컷 | **PASS** | 0.5s · 35개 항목 통과 |
| L1·단위 | `peer_review_test` | 리뷰 요청·reviewer hook·커밋 전 기록·Gemini 의견 | **PASS** | 3.5s · peer_review_test: 12항목 모두 통과 |
| L1·단위 | `thumbnail_test` | 선호 17종+역동 6종+조합 12종·반반 6안·아키타입·이모지·NFD·GPS 제거·SSRF+NAT64 차단 | **PASS** | 0.4s · 22/22 통과 |
| L1·단위 | `search_keywords_test` | 네이버 키워드 10~15개 검증·24h 캐시·25KiB 압축·차단 감지·표절 한정 | **PASS** | 0.1s · 19/19 통과 |
| L1·단위 | `instagram_test` | 인스타 디자인 5종 로테이션·해시태그 정확히 5개·캡션 린트·슬라이드 제한·_insta_ready 교체 저장 | **PASS** | 0.1s · 54/54 통과 |
| L1·단위 | `telemetry_test` | 토큰 원장 JSONL 계측·512px 비전·45초 롱폴링·컨텍스트 격리·프로필 분리 | **PASS** | 0.4s · 9/9 통과 |
| L2·통합 | `youtube_guide_test` | 유튜브 수집·Map-Reduce·style/ 격리 | **PASS** | 0.5s · 47/47 통과 |
| L2·통합 | `gemini_writer_test` | 마케팅/유튜브 토의·1·2차 집필·40개 도구 순서 | **PASS** | 4.7s · 9개 항목 통과 |
| L2·통합 | `thumbnail_flow_test` | 반반 6안·복수 Canva 브리프·단일 터널 다중 개별 에셋·좀비/도달성 가드·write_post 연동 | **PASS** | 2.7s · 21/21 통과 |
| L2·통합 | `thumbnail_refs_test` | 네이버 SERP 썸네일 10개 수집·5×2 시트·NFD '썸네일 예시' 순번 저장·CAPTCHA/SSRF 차단 | **PASS** | 10.2s · 6/6 통과 |
| L2·통합 | `instagram_render_test` | 인스타 후보 3안 시트·캐러셀 렌더·EXIF 제거·_insta_ready_이전 보관·외부 요청 차단 | **PASS** | 14.6s · 21/21 통과 |
| L2·통합 | `place_blog_test` | 장소·내 글·리뷰·구역 표현·협찬·경향 분석 | **PASS** | 11.5s · 54개 항목 통과 |
| L2·통합 | `search_keywords_flow_test` | 네이버 키워드 10개+ 비동기 검색·100% 캐시 빠른 경로·CAPTCHA 중단·guide_ref 만료 내성 | **PASS** | 22.8s · 9/9 통과 |
| L2·통합 | `sponsor_banner_test` | 협찬 배너·SSRF 차단·OAuth 세션 쿠키 영구화 | **PASS** | 56.3s · 57/57 통과 |
| L2·통합 | `mock_editor_test` | 가짜 에디터·발행 이중 차단·협찬/배너 가드 | **PASS** | 98.9s · 텍스트 검증 1회 통과 |
| L2·통합 | `draft_job_test` | stdio MCP 비동기 임시저장·재시작 복구 | **PASS** | 10.8s · 3개 항목 통과 |
| L3·시스템 | `mcp_contract_test` | MCP 도구 설명·지침 계약·보안 불변식·폴더 README 검증 | **PASS** | 2.4s · 32/32 통과 |
| L3·시스템 | `fixture_replay_test` | 실환경 실패 DOM 픽스처(강남맛집 탭 배너 등) 재현 검증 | **PASS** | 28.8s · 18/18 통과 |
| L3·시스템 | `live_readonly_smoke` | 실환경 읽기 전용 사이트 도달성·가드 오탐 점검 | **SKIP** | --live 미지정(선택 실행) |
<!-- AUTO_RESULTS_END -->

---

## 3. 절대 깨지면 안 되는 핵심 안전 규칙 (불변식 점검)
- [x] **발행 버튼 이중 차단**: 자동화 브라우저에서 글 발행이 절대 눌리지 않음 (`mock_editor_test`, `mcp_contract_test`)
- [x] **하단 같은 카테고리 추천 링크 계약·오탐 차단**: 같은 카테고리만 추천(`topic=None`·0건 시 다른 카테고리 대체 금지), `quote → banner → intro_text → link 1개` 순서, 고정 4줄 한정 예외로 이모지·겹침·Gemini 수정 범위 오탐 0건 (`formatting_test`, `archive_test`, `place_blog_test`, `mcp_contract_test`)
- [x] **대표 썸네일 반반 6안(선호 3+역동/조합 3 · 다중사진 2~3안)·복수 Canva 시안(1~3개)·2~4장 개별 에셋 업로드·웹 레퍼런스 10개 검색/'썸네일 예시' 저장·3단계 게이트**: `plan_thumbnail(user_confirmed=False)`는 터널 없이 반반 6안(아키타입 중복 차단, 다중사진 2~3안, 이모지·2분할·폴라로이드 렌더) 비교 시트를 생성하고, 재추천 요청 시 `discover_thumbnail_refs`가 네이버 SERP(본문 미열람·SSRF+NAT64·5MiB·CAPTCHA 중단)에서 10개 5×2 시트를 띄우며 선택 번호를 NFD/NFC 정규화로 `'썸네일 예시'` 폴더에 다음 순번 저장(`reference_image_path` 터널 업로드 원천 차단). 2단계 `user_confirmed=True`는 복수 1~3개 브리프(분리 편집 레이어)와 단일 터널 독립 192비트 난수 경로·경로별 5회 GET로 내 사진 2~4장 개별 에셋 서빙(`thumbnail_test` 22/22, `thumbnail_flow_test` 21/21, `thumbnail_refs_test` 6/6, `mcp_contract_test` 22/22)
- [x] **일회용 `cloudflared` 업로드 보안·도달성 검증·재사용·정리**: GPS/EXIF 제거, 192비트 난수 토큰, 오경로 404, `HEAD` 쿼터 비소모, 최대 5회 GET 후 410·자동 종료, 120초 TTL·초기 DNS 유예+1.1.1.1 DoH 전파 확인·`HEAD 200` 도달 실패 시 죽은 URL 반환 금지(`RuntimeError`→프로세스 정리→`manual_drag` 폴백)·재사용 시 `refresh_ttl()` 후 `_probe_tunnel_head()` 도달성 검증(좀비 터널 종료 후 재생성)·`atexit` 프로세스 정리, 미설치 시 수동 드래그 폴백 (`thumbnail_test` 22/22, `thumbnail_flow_test` 19/19)
- [x] **Canva·협찬 배너 SSRF·도메인 화이트리스트 차단 (NAT64·IPv4-mapped 언래핑 포함)**: `https://` + `*.canva.com` / `*.canva-static.com` / `*.canva.cn` 외 전면 거부, DNS 리바인딩·302 리다이렉트 사설/메타데이터(`169.254.169.254`)/CGNAT(`100.64.0.1`)/로컬 NAT64(`64:ff9b:1::/48`) 및 NAT64·IPv4-mapped 내장 사설 IP 차단 유지, 공인 IPv4 내장 NAT64(`64:ff9b::/96`)·IPv4-mapped 정상 허용, 10MiB 상한, Pillow 검증·GPS 제거·원자적 저장 (`thumbnail_test` 22/22, `sponsor_banner_test` 57/57, `thumbnail_flow_test`, `mcp_contract_test` 21/21)
- [x] **토큰 원장 계측·5대 하네스 토큰 절감·멀티 프로필 서버 분리(`full|blog|youtube`)·리뷰어 동적 라우팅**: 비식별 JSONL 원장(`telemetry.py`), `INSTRUCTIONS` `-43.7%` 경량화, `MCP_TOOL_PROFILE` 3종(`full` 37/3 · `blog` 32/2 `-25.2%` · `youtube` 6/1+548자 지침 `-86.5%` + `server-youtube.log` 분리), `view_images` 기본 `512px`(`-75%`), `DRAFT_WRITER=gemini` 경량 조율 요약(`-90.1%`), 5종 45초 롱폴링, `peer_review.py` 클로드 소진 시 독립 `Gemini 4 Neon (High)` 고정 라우팅 (`telemetry_test` 9/9, `peer_review_test` 15/15, `gemini_writer_test` 8/8)
- [x] **7개 협찬 체험단 범용 추출·Lazy 로드·위치 가드·Option A 경로 안내·SSRF 차단**: 서울오빠·4BLOG·리뷰노트·강남맛집(`86×35`)·디너의여왕·리뷰플레이스·포포몬 전수 실DOM 픽스처 14종, `loading="lazy"` 읽기 전용 스크롤 디코드, 더미 앵커(`#`/`javascript:`)·아이콘/경고(`warning.png`/`VISIT.webp`/`ico_blog.png`)/SVG 오탐 차단, UI 복사 문구 위치 오탐 차단, 추가 링크 이동 0건(Option A), `position_hint` 저장 가드 (`fixture_replay_test` 18/18, `sponsor_banner_test` 57/57, `mcp_contract_test` 21/21)
- [x] **네이버 키워드 사전 검색 Fender/SDS·플레이스·인라인 AI 브리핑·SERP 판세·토의 2,000자·안전·표절 가드**: 최소 10~최대 15개 검증, 타인 본문 미열람(SERP 전용), `key` 그룹화+LCA 카드+`fontSize`/시맨틱 제목 점수화로 날짜 링크(`1일 전`/`12시간 전`) 탈취·`'오늘도 뜬 썬'` 날짜 오탐 차단, 단일 모듈 경계 고정(플레이스 인기 메뉴 순위 오추출 차단)+플레이스 리뷰 출처 분리+Fender 인라인 `div` AI 브리핑 추출, `blog_exposed_keywords`(최신 7일 비중 정렬)·`clip_only_keywords` 판세 분리 및 `CouncilText(2,000자)` 토의 폴백 차단, 25KiB 상한·`archive.copied_lines()` 구조적 사실 줄 예외+감상 복제 85% 차단 (`search_keywords_test` 18/18, `search_keywords_flow_test` 9/9, `gemini_writer_test` 8/8, `archive_test` 22/22, `fixture_replay_test` 18/18)
- [x] **초안 사진 캡션·인테리어 린트 오탐 차단 & 37개 도구 계약 동기화**: `CAPTION_NARRATION` 20자 이하·무숫자·줄 전체 일치 엄격 앵커링 + `is_photo_narration` 공간·인테리어 주어 분리(`유리잔`·`페이스트리` 음식 묘사 유지)로 메뉴 가격·동선·인테리어 사실 오탐 0건, `place_reviews.section_expressions` 6개 구역 구조화, 37개 MCP 도구 등록·지침 동기화 (`formatting_test` 92/92, `place_blog_test`, `gemini_writer_test`, `mcp_contract_test`)
- [x] **네이버 키워드·AI 브리핑 결과 보고 · 협찬/비협찬 제목 이원화(`sponsored_keywords` vs `organic_hook`) · 3단 파이프 파서/린트**: `analyzed_keywords`/`unsearched_keywords` 분리·`from_cache`·`recommended_title_keywords`(8개 상한 엄수)·`report_markdown`(25KiB evidence 제외), `DiscussionProposal`/`Brief` `is_sponsored` 스키마·docstring·계약 동기화, `infer_keyword()` 반각/전각 파이프 분리, 협찬 3단 파이프 순수 키워드 통과(`밤의한잔`·`노말키친`·`시애틀커피`·`'카페이유'` 비오탐) 및 서술형 후킹 경미 경고, `server.INSTRUCTIONS < 10,000자` 유지 (`formatting_test` 99/99, `search_keywords_test` 19/19, `search_keywords_flow_test` 9/9, `gemini_writer_test` 9/9, `mcp_contract_test` 23/23, `telemetry_test` 9/9)
- [x] **인스타 렌더 격리·경로 제한·결과 보존**: 렌더 브라우저는 비영구 컨텍스트(네이버 프로필 미사용)·가상 호스트 외 요청 전면 abort(주입 2건 차단 확인)·서비스 워커 차단, 결과 JPEG EXIF/GPS 없음, `MEDIA_ROOTS`·인스타 폴더 밖·다른 폴더 사진 거부, 원본 사진 무변경, 저장 전 검증 실패 시 기존 `_insta_ready` 유지·이전본 1세대 보관, 해시태그 정확히 5개·협찬 표기 강제 (`instagram_test` 54/54, `instagram_render_test` 21/21, `mcp_contract_test` 23/23)
- [x] **비밀번호·쿠키·경로·구조 무결성**: 비밀번호·쿠키 미저장, `MEDIA_ROOTS` 외부 차단, 전 폴더 `README.md` 존재, `print()` 금지, `common/`·`mcp` 계층 격리 (`sponsor_banner_test`, `thumbnail_test`, `mcp_contract_test`)
- [x] **비밀 파일 접근 차단(Claude Code)**: `.env`·네이버 로그인 프로필 접근은 거부 규칙과 hook 두 겹으로 차단 (`mcp_contract_test` 구조 3-1)

---

## 4. 자동 테스트로 아직 못 잡는 한계 (솔직한 경계)
자동 테스트 19종이 전부 통과했더라도, 아래 5개 영역은 **실제 외부 인프라(`trycloudflare.com` DNS·네이버 검색·7개 협찬 체험단)의 실시간 상태·NAT64 네트워크 환경과 Claude Desktop 실사용 대화량** 때문에 L4에서 최종 확인이 필요합니다.
1. **실제 네이버 이미지/블로그 SERP 썸네일 10개 수집 · Canva 2~4장 개별 에셋 배치 · Cloudflare `trycloudflare.com` end-to-end 확인**: `thumbnail_refs_test`(6/6)와 `thumbnail_flow_test`(21/21)는 로컬 Mock SERP와 로컬 `OneShotImageServer` 다중 경로로 10개 수집·`'썸네일 예시'` 순번 저장·개별 에셋 3장 서빙을 검증했습니다. 실제 네이버 이미지 검색 결과의 품질·CAPTCHA 미발생 여부, 그리고 실제 Canva MCP가 `upload_assets` 2~4장을 그리드/폴라로이드 개별 레이어로 매끄럽게 배치하는지는 L4에서 최종 확인해야 합니다.
2. **실제 NAT64 네트워크 환경의 `fetch_sponsor_banner` · `import_canva_thumbnail` end-to-end 확인**: 단위/통합 테스트는 `_resolve_host_ips` 패치로 NAT64/IPv4-mapped 주소를 검증했고, 로컬 실환경 DNS 검증(`validate_external_url_sync("https://xn--939au0g4vj8sq.net/cp/?id=2370851")`) 통과까지 확인했습니다. 다만 실제 Claude Desktop 재시작 후 NAT64 네트워크에서 강남맛집 페이지 탐색(`install_ssrf_route`)·배너 이미지 다운로드·Canva 내보내기 다운로드까지 전 구간이 막힘없이 끝나는지는 L4에서 최종 확인해야 합니다.
3. **실제 네이버 검색(`search.naver.com`) 실시간 Fender/SDS 개편·트래픽 한계 및 초안 품질**: `fixture_replay_test` Replay 15는 실제 캡처 구조를 익명화한 픽스처로 검증했습니다. 실제 네이버가 A/B 테스트로 새 클래스나 동적 출처 UI를 바꿀 때의 파싱 정확도, 10~15개 연속 검색 시 CAPTCHA 미발생 여부, 그리고 실제 Gemini 4 Neon 초안의 "사진 캡션 탈피"·`fill` 3줄 체감 품질은 실사용 L4에서 확인해야 합니다.
4. **실제 7개 협찬 체험단 로그인 세션 및 SmartEditor ONE 클립보드 붙여넣기**: 7개 사이트의 익명화 실DOM 픽스처 14종은 모두 통과했지만, 실제 포포몬/리뷰노트/4BLOG/리뷰플레이스(`&request=wrv`)/서울오빠/강남맛집 로그인 세션에서 클라이언트 렌더링 완료 타이밍과 네이버 SmartEditor ONE 붙여넣기 후 원본 추적 URL·대표사진 배지 유지 여부는 실사용 L4 확인이 필요합니다.
5. **Claude Desktop 실사용 체감 토큰 절감률 및 `check_setup` 원장 집계**: 로컬 JSONL 토큰 원장은 MCP 도구 입출력·이미지 해상도 추정치와 리뷰어 호출을 계측하지만, Claude Desktop 앱 내부의 프롬프트 캐시 적중률·최종 과금 사용량은 Anthropic 앱 측 지표이므로 실제 블로그 글 1편 작성 뒤 `check_setup` 요약과 Claude 사용량 게이지를 함께 비교 확인해야 합니다.
6. **실제 Claude Desktop 대화에서의 `search_keywords` 보고 가독성 및 비협찬 실경험 되묻기 흐름**: `mcp_contract_test`(23/23)와 `search_keywords_flow_test`(9/9)로 도구 스키마·지침 계약·`report_markdown` 생성을 검증했지만, 실제 Claude Desktop이 협찬 글에서 `is_sponsored=True`를 빠뜨리지 않고 3단 파이프 순수 키워드 제목을 쓰는지, 비협찬 글에서 검색 결과·AI 브리핑 표를 출력하고 실제 경험을 자연스럽게 되물은 뒤 제목에 녹이는지는 L4 실사용에서 최종 확인해야 합니다.
7. **인스타 결과물의 실제 체감 품질과 휴대폰 업로드**: `instagram_render_test`는 단색 합성 사진으로 렌더·저장·격리를 검증했습니다. 실제 Drive 사진에서 디자인이 AI스럽지 않은지, 명조·손글씨 시스템 폰트가 의도대로 나오는지, 휴대폰 Google Drive → 인스타 앱 업로드 시 4:5 크롭·화질이 유지되는지, Claude가 쓴 캡션 톤이 자연스러운지는 L4에서 확인해야 합니다.

8. **`.claude/` hook의 우회 가능성과 작은 표본**: hook은 명령의 글자를 검사하므로 경로를 변수로 조합하거나 별도 스크립트로 여는 경우는 막지 못합니다. 새 세션 시험도 항목마다 1회라 성공률을 뜻하지 않습니다.
9. **규칙을 실제로 더 잘 지키는지**: `.claude/rules/`가 자동으로 전달되는 것은 새 세션 4개로 확인했지만, Claude가 전보다 규칙을 잘 지키는지는 확인하지 못했습니다. 커밋 전 확인 창의 실제 모습도 사람이 봐야 합니다.

---

## 5. 사람이 직접 확인할 통합 체크리스트 (L4 인수 테스트 · 미완료 항목만 표시)
> 완료된 `[x]` 항목(Canva 썸네일 4/4, 하단 추천 링크 2/2, 협찬 배너 기본 3/4, 초안 캡션 탈피·`fill` 3줄 품질, **5대 버그 수정 실포스팅 B-1**, **500자 토의 폴백 해결·SERP 판세 제목 반영 B**)은 [`history.md`](./history.md)에 아카이브하고 제거했습니다. 아래 **미완료 항목만** 다음 블로그 글 작성 시 점검하고 `[x]`로 표시해 주세요.

### A. 7개 협찬 체험단 배너 추출 · NAT64 네트워크 통과 · Canva 터널 폴백 *(진행 중)*
- [ ] **NAT64 네트워크에서 강남맛집 캠페인 배너 자동 추출 확인**: Claude Desktop `⌘Q` 재시작 후 현재 네트워크에서 `https://xn--939au0g4vj8sq.net/cp/?id=2370851` 전달 시 사설 주소 차단 없이 `fetch_sponsor_banner`가 정상 진입해 강남맛집(`86×35`) 배너(`banner_ref`)를 추출하고 임시저장까지 완료되는가?
- [ ] **반반 6안 · 2~4장 개별 에셋 Canva 편집 · 외부 레퍼런스 10개 검색/'썸네일 예시' 저장 실사용 확인**: Claude Desktop `⌘Q` 재시작 후 ① `plan_thumbnail` 1단계 6안이 이모지·2분할/폴라로이드 포함 확연히 다른 반반 구성으로 뜨는지, ② 선택한 번호를 Canva에 띄웠을 때 사진 2~4장과 이모지·텍스트를 Canva에서 개별 수정할 수 있는지, ③ "다시 추천해 줘" 요청 시 `discover_thumbnail_refs` 10개 시트가 뜨고 번호 선택 시 구글 드라이브 `'썸네일 예시'` 폴더에 다음 순번으로 저장된 뒤 그 구도대로 제작되는가?
- [ ] **포포몬 선정 캠페인 배너 자동 추출 및 에디터 붙여넣기 확인**: 포포몬 선정 캠페인 URL(예: `https://popomon.com/next/campaign/355998`) 전달 시 `fetch_sponsor_banner`가 `status="ok"`와 `bottomImgView/...` 배너(`banner_ref`)를 자동 추출하고, `write_post` 임시저장 시 네이버 에디터에 원본 외부 URL 배너가 정상 표시되는가?
- [ ] **소형·Lazy·전용 경로 체험단 실사용 확인(4BLOG·리뷰플레이스)** *(부분 확인 — 리뷰노트 `100×51` lazy WEBP 3회 연속 완료 · 4BLOG/리뷰플레이스 대기)*: 다음 협찬 글 작성 시 4BLOG(하단 lazy) 배너가 `banner_not_found` 없이 추출되고, 리뷰플레이스 일반 공고(`/pr/?id=...`) 전달 시 추가 이동 없이 `&request=wrv` 리뷰등록 URL 안내가 나오며 `wrv` URL 전달 시 상단(`top`) 배너가 정상 추출되는가?

### B. 토큰 원장 계측 · 5대 하네스 토큰 절감 · 2개 서버 프로필 분리 실사용 확인 *(부분 확인)*
- [ ] **`check_setup` 토큰 원장 집계 · `blog`/`youtube` 2개 서버 분리 및 체감 소모 확인** *(부분 확인 — `2026-12-13`·`2026-12-14` `밤의한잔` 1·2차 실포스팅에서 `MCP_TOOL_PROFILE=blog`(31개 도구) 단독 풀 파이프라인·`check_setup` 실시간 원장 집계(`최근 24h 102건 · MCP 78회`, `하루 임시저장 2/10건`)·`get_style_guide` 경량 요약·`view_images` `512px→1024px` 2단계·`45초` 롱폴링 LIVE 통과 / Claude Desktop `naver-blog-youtube`(`youtube` 프로필 6개 도구) 재시작 및 Claude 사용량 게이지 비교 확인 대기)*: `claude_desktop_config.json`에 `naver-blog`(`blog`)와 `naver-blog-youtube`(`youtube`)를 등록해 재시작한 뒤, 블로그 대화(`naver-blog`만 ON)에서 `check_setup`에 `MCP 도구 프로필: blog` 및 `토큰 원장 (최근 24시간)`이 정상 표시되고, `/sync-youtube` 대화·예약(`naver-blog-youtube`만 ON)에서 유튜브 6개 도구만 깔끔하게 노출·동작하는가?

### E. Claude Code 작업 환경(`.claude/`) 확인 *(신규)*
- [ ] **합친 리뷰 skill 확인**: 새 Claude Code 대화에서 `/peer-review plan`을 실행했을 때 새 위치의 스크립트가 권한 오류 없이 실행되는가?
- [ ] **정리한 테스트 skill 확인**: 새 Claude Code 대화에서 `/integrity`를 실행했을 때 없어진 문서를 찾지 않고, 테스트 뒤 리포트와 이력까지 기록하는가?
- [ ] **커밋 전 확인 창**: 코드를 한 줄 고친 뒤 리뷰 없이 Claude에게 커밋을 요청하면 "코드 리뷰를 받지 않은 변경이 있습니다" 확인 창이 뜨는가?
- [ ] **VS Code에서 확인**: 새 Claude Code 대화에서 `/hooks`에 hook 3개가 보이고, `/`를 입력하면 `integrity`와 `peer-review`가 나오는가?

### D. 인스타 게시물 만들기(`/insta`) 실사용 확인 *(신규)*
- [ ] **실제 Drive 폴더 후보 3안**: Claude Desktop `⌘Q` 재시작 후 `인스타/히카루상암점(26.05.14,26.07.22)`로 `/insta` 실행 시 폴더를 찾고, 서로 확연히 다른 후보 3안 비교 시트가 미리보기로 뜨며 "다른 안" 요청 시 남은 디자인이 나오는가?
- [ ] **`_insta_ready` 결과물 품질**: 고른 디자인으로 저장된 `01_cover.jpg`~마지막 정보 카드가 AI스럽지 않고(안쪽 장 30~50%만 글자), 얼굴·휴대폰 화면 반사 사진은 사전에 걸러졌으며, 기존 수동 결과는 `_insta_ready_이전`에 보관되었는가?
- [ ] **캡션·해시태그**: `caption.txt`가 블로그 사실과 맞고 AI 말투 없이 자연스러우며 해시태그가 정확히 5개(상호·지역·카테고리·니치·브랜드)인가? 협찬 글이면 앞 두 줄에 협찬 표기가 있는가?
- [ ] **휴대폰 업로드**: 휴대폰 Google Drive 앱에서 이미지를 저장해 인스타 앱에 올렸을 때 4:5 크롭·화질·순서가 그대로인가?
- [ ] **블로그 흐름 무회귀**: 다음 블로그 글 작성(`/write`)이 인스타 요청 없이 기존과 똑같이 임시저장까지 진행되는가?

### C. 키워드·AI 브리핑 결과 보고 및 협찬/비협찬 제목 이원화 실사용 확인 *(신규)*
- [ ] **협찬 글 작성 시 검색·AI 브리핑 보고 및 순수 키워드 3단 파이프 제목 확인**: Claude Desktop `⌘Q` 재시작 후 협찬 글 작성 요청 시 ① `search_keywords` 완료 직후 검색한 키워드 목록·키워드별 네이버 검색 결과 표·AI 브리핑 분석 결과·추천 키워드가 대화에 출력되는가? ② 별도 경험 되묻기 없이 `is_sponsored=True`로 진행해 `(이모지) <분류>.zip | <메인 키워드+상호> | <서브·업체 키워드 조합>` 형식(서술형 후킹·`[협찬]`·`'내돈내산'` 없음)으로 제목이 생성되는가?
- [ ] **일반(비협찬) 글 작성 시 추천 키워드 앞배치 + 실경험 되묻기 흐름 확인**: 비협찬 글 작성 요청 시 ① `search_keywords` 결과·AI 브리핑 보고와 함께 추천 키워드 앞배치 초안을 보여 주며 실제 경험·이득을 되묻는가? ② 답변한 실제 경험이 `user_updates`를 거쳐 앞쪽 추천 키워드 + 뒤쪽 실경험 후킹 제목으로 자연스럽게 반영되는가?
