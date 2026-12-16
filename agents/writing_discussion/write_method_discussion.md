# Write Method Discussion Guide (블로그 글쓰기 전 Claude ↔ Gemini 4 Neon 마케팅 토의 규약)

이 문서는 `naverblog-mcp`를 Claude Desktop에 연결해 사용자가 실제로 블로그 초안 작성을 요청했을 때, **본문 집필 전에 Claude와 Gemini 4 Neon이 둘 다 메인 에이전트(20년차 마케팅·블로그 전문가)처럼 토의해 최적의 글쓰기 전략을 결정하고, 최종적으로 합의된 전략대로 항상 `Gemini 4 Neon`이 본문 글만 단독 집필해 임시저장하기 위한 방향성, 목적, 행동 과정 및 구현 기준**을 정의한다.

---

## 1. 목적과 방향성

- **기존 구조의 한계**: 현재는 Claude가 자료를 수집·정리한 뒤 일방적으로 문안 자리(`slots`)를 정해 Gemini에게 본문 작성만 1회 위임하는 단방향 구조다.
- **목표 구조 (20년차 마케팅 전문가 협의 → `Gemini 4 Neon` 단독 집필 고정)**:
  1. 사용자가 블로그 글 작성을 요청하면, 자료 수집을 마친 직후 **Claude와 Gemini 4 Neon이 대등한 마케팅·콘텐츠 전문가로서 토의**한다.
  2. 토의를 통해 **"어떻게 구성하고, 어떤 말투·용어·키워드로 써야 다른 사람 글과 겹치지 않으면서 나만의 블로그 색깔이 살아나는가"**를 최적으로 결정한다.
  3. 최종 본문 작성은 합의된 전략서를 바탕으로 **항상 `Gemini 4 Neon`이 글만 단독 집필**해 반환하고, Claude가 사실 대조·첨부 결합·검증(`dry_run`)·네이버 임시저장을 마무리한다.

---

## 2. 토의의 핵심 초점 (무엇을 합의하는가)

토의는 문장을 미리 쓰는 단계가 아니라 **글의 설계도·차별화 전략을 확정하는 단계**다. 아래 5가지를 핵심 의제로 다룬다.

1. **글 구성(Structure) 최적화**
   - 도입 훅(Hook) 유형 선택(인사형·상황형·질문형·요약형·감성형 중 최근 내 글과 겹치지 않는 방식)
   - 소제목 흐름(짧은 이름표 형식, 질문형 최대 1개), 정보 줄·지도 위치, 단락 호흡
   - `fill`(직접 입력 + 추천 문구 3줄) 구역과 카메라 컷(`○○ 컷`) 구역 배치
   - 사진 배치 전략(개별 / 나란히 2~3장 / 슬라이드 4장 이상, 콜라주 금지)
2. **말투·용어(Tone & Voice) 정체성 유지 및 AI 티 배제**
   - 내 최근 글 5개(`style/default.md` 10절), 개인 고정 규칙(11절), 최근 30일 반응 상위 10편(`부록 B`)의 자연 어미·구어체·리듬 수치, `사람 글쓰기`·`네이버 AI 브리핑` 리서치 노트를 종합해 **나만의 사람 말투와 AI 검색 인용 구조**를 유지한다.
   - AI 상투어·억지 컨셉·문장 끝 키워드 스터핑을 배제하되, **본문(`text`)은 사실·동선·정보 줄**에만 쓰고 **맛·분위기·속마음 등 주관 평가는 `fill` 추천 문구 3줄에만** 반영한다.
   - 동시에 최근 내 글들과 첫 문장·끝 문장·소제목 표현이 기계적으로 반복되지 않도록 변주 포인트를 잡는다.
3. **키워드 및 검색·AI 브리핑 전략(SEO · AEO · Non-overlap)**
   - `search_keywords`(후보 10~15개 키워드)의 AI 브리핑 노출 여부·요약 핵심 정보·인용 블로그 스니펫·블로그 탭 상위 10개 앞배치 어순을 **전략 1순위**로 반영하고, 같은 장소 최신 블로그 리뷰 10편(`place_reviews`) 및 주제별 최근 30일 반응 상위 10편(`부록 B`)과 교차 분석한다.
   - `search_keywords` 완료 직후 검색 키워드 목록·검색 결과 표·AI 브리핑 분석 결과를 사용자에게 보고한다. 제목 전략은 **협찬 글(`is_sponsored=True`, `title_mode="sponsored_keywords"`) = 서술형 후킹 없는 3단 파이프 순수 네이버 검색 어순 키워드 조합**(업체 키워드 + 검증 검색 키워드, `[협찬]`/`'내돈내산'` 제외) vs **비협찬 글(`title_mode="organic_hook"`) = 앞쪽 추천 검색 키워드 다수 배치 + 뒤쪽 사용자에게 되물어 확인한 실경험·이득 후킹**으로 이원화해 `main`/`sub` 키워드·제목 각도·`ai_briefing_strategy`를 도출한다.
4. **차별화 포인트(Differentiation)**
   - 같은 장소 리뷰에서 덜 다룬 정보(`less_covered`)와 이번 방문의 고유 데이터(사용자 메모, 확인된 사실, 리서치, 사진 관찰 요약)를 연결해 **"이 글만의 강점"**을 명확히 정의한다.
5. **절대 규칙 위반 사전 차단**
   - 마케팅 전문가 관점이라도 `style/default.md` 0절 우선순위와 절대 규칙(사실 지어내지 않기, 주관 평가·음식 설명은 `fill`로 분리, `~부터 ~까지` 나열 금지, 타인 문장 금지, 사진·배치 메타 설명 금지, 협찬 표기)을 침범하는 전략은 채택하지 않는다.

---

## 3. 토의 단계의 입력 자료 범위 (사진 이미지 미전달)

- **토의 단계에서는 사진 원본이나 미리보기 JPEG 바이트를 전달하지 않는다.**
  - 토의의 핵심은 **"타인 글 분석 + 내 기존 글 분석을 바탕으로 구성·말투·용어·키워드 차별화 방향을 잡는 것"**이므로, 텍스트 기반 분석 자료만으로 충분하다.
  - 이미지를 제외함으로써 토의 응답 속도를 크게 높이고, 12MiB 요청 한도·토큰 소모·80초 타임아웃 위험을 줄인다.
- **토의에 전달하는 텍스트 자료** (경로·URL 제외, 서버 메모리 스냅샷 기준):
  1. 스타일 가이드 전문 (`default.md` 3-2절 포함 + 11절 개인 고정 규칙 + 10절 같은 카테고리 내 최근 글 5개 스타일 분석 + 부록 B 최근 30일 반응 상위 10편 경향)
  2. 같은 장소 최신 블로그 리뷰 10편 분석 (`place_reviews`: 수치, 제목·소제목 경향, `less_covered`, 구역별 표현 재료 `section_expressions`, `photo_layout`), 네이버 키워드 10~15개 사전 검색 분석 (`search_keywords`: AI 브리핑 노출 키워드·요약·인용 스니펫·블로그 탭 상위 10개 앞배치 어순), 협찬 글일 때 협찬 사이트 참고 블로그 분석(`sponsor_reviews`), `사람 글쓰기`·`네이버 AI 브리핑` 리서치 노트(`load_research`)
  3. 사용자 요청 원문, 지정 제목/큰 틀/메모, 대화 중 정정(`user_updates`)
  4. 확인된 사실(`facts`) 및 리서치·웹 확인 근거(`web_findings`)
  5. 사진·영상의 **텍스트 요약 정보** (전체 장수, `photo_groups`, `camera_groups`, `post_kind` 힌트, Claude가 `view_images`로 확인한 장면 관찰 텍스트 요약)
- **실제 사진 JPEG 전달 시점**: 토의가 끝나 합의안이 확정된 뒤, **최종 Gemini 단독 집필 단계(`prepare_writing_packet`)**에서 기존과 동일하게 전체 JPEG 바이트를 순서대로 전달한다.

---

## 4. 토의 진행 과정 (동적 최대 2라운드 핑퐁)

전체 글쓰기 파이프라인 안에서 토의는 **자료 수집 완료 직후 ~ `prepare_writing_packet` 직전**에 위치하며, **최대 2라운드** 안에서 에이전트가 동적으로 최적 시점에 종료한다.

```text
[1. 자료 수집 - Claude]
  get_style_guide → list_folders → scan_media → view_images / extract_video_frames
  → find_place → place_reviews → (필요 시 load_research / my_post_links)

[2. 글쓰기 방향·마케팅 토의 - Claude ↔ Gemini]  (텍스트 기반, 최대 2라운드 동적 핑퐁)
  Round 1: Claude 초기 전략안 제안 → Gemini 마케팅 전문가 비평·보완·대안 제시
    ├─ (합의 충분 · 주요 쟁점 없음) ──▶ 즉시 최종 합의안(agreed_plan) 확정
    └─ (쟁점·수정안 재조율 필요)   ──▶ Round 2: Claude 수정안/반론 전달 → Gemini 최종 조율 의견
                                        ──▶ 최종 합의안(agreed_plan) 확정 (2라운드 상한)

[3. 최종 본문 집필 - Gemini 단독]
  prepare_writing_packet(Brief + discussion_id + agreed_plan + 전체 JPEG)
  → gemini_draft_status로 완성 본문(JSON) 회수

[4. 조립·검증·임시저장 - Claude]
  사실 대조·지도/영상/링크 결합 → write_post(dry_run=true) → write_post → draft_status
```

### 라운드별 세부 행동
- **Round 1 (초기 제안 → 비평·대안)**
  1. **Claude**: 수집한 내 글 5개, 같은 장소 리뷰 10편, 최신 경향, 사용자 요청·메모, 사진 관찰 요약을 종합해 **초기 글쓰기 전략안**(키워드, 제목 각도, 도입 훅, 소제목 흐름, 말투·용어 포인트, 차별화 포인트, 사진 배치 전략)을 작성해 토의 도구로 접수한다.
  2. **Gemini**: 20년차 마케팅 전문가 관점에서 동일 텍스트 자료와 Claude의 초안을 분석해 다음을 반환한다.
     - 타 리뷰/내 최근 글과의 **겹침 위험** 및 약한 지점 비평
     - 더 나은 **키워드·제목 각도·도입 훅·차별화 포인트** 대안
     - **말투·용어·구성·사진 배치** 보완 의견
     - `consensus_ready` (`true`/`false`): 1라운드 의견 반영만으로 충분한지, 아니면 핵심 쟁점에 대해 2라운드 조율이 필요한지 판단
- **동적 분기 판단 (1라운드 종료 vs 2라운드 진입)**
  - **1라운드 종료**: Gemini가 `consensus_ready: true`로 응답하고 큰 방향 충돌이 없으며, Claude가 Gemini의 보완점을 통합해 명확한 최종 전략안을 만들 수 있는 경우 → 즉시 Round 1에서 토의를 마치고 `agreed_plan`을 확정한다.
  - **Round 2 진입**: 다음과 같은 경우 Claude가 Round 2 핑퐁을 진행한다.
    - Gemini가 `consensus_ready: false`로 핵심 쟁점(예: 제목/키워드 방향 충돌, 모음집 vs 단일 후기 구성 선택, 차별화 각도 대립)을 제기한 경우
    - Claude가 Gemini의 제안 중 일부를 수용하고 일부는 사용자 요청/내 스타일(0절 우선순위) 근거로 반론·절충한 수정안을 재확인받고 싶은 경우
- **Round 2 (수정안/반론 → 최종 조율 및 강제 종료)**
  1. **Claude**: Round 1의 수용 항목, 반론 근거(0절 우선순위 기준), 수정된 전략안을 전달한다.
  2. **Gemini**: 수정안에 대한 최종 조율 의견과 최종 점검 사항을 반환한다.
  3. Round 2 종료 후에는 추가 핑퐁을 하지 않고, Claude가 양측 합의를 정리해 `agreed_plan`을 최종 확정하고 집필 단계로 넘긴다.
- **억지 비평 금지 및 자료 범위 제한**: Claude의 초기 전략안(또는 1차 원고)이 현재 제공된 자료·규칙(`style/default.md`·`CLAUDE.md`)에 비추어 실질적인 결함이 없다면, 억지로 1건 이상을 지적하지 않고 `critique: []`(또는 `fixes: []`)와 `consensus_ready: true`로 1라운드에서 바로 합의 종료한다. 제공되지 않은 외부 가정이나 과도한 규칙 추가로 불필요한 분기·장황함이 생기지 않게 한다.

---

## 5. 토의 결과물 (`agreed_plan` 산출물 스키마)

토의가 끝나면 아래 구조로 합의된 글쓰기 전략을 고정하고, 이를 `prepare_writing_packet`의 `Brief`에 포함해 **최종 본문 집필 시 Gemini가 반드시 따르는 상위 지침**으로 전달한다.

```json
{
  "target_keywords": {
    "main": "메인 키워드 1개",
    "sub": ["보조 키워드1", "보조 키워드2"]
  },
  "title_direction": "트랙별 제목 전략: 협찬(sponsored_keywords)은 `(이모지) <분류>.zip | <메인 키워드+상호> | <업체·검증 키워드 조합>` 순수 키워드 조합(서술형 후킹·[협찬]·'내돈내산' 제외), 비협찬(organic_hook)은 `(이모지) <분류>.zip | <추천 검색 키워드 앞배치+상호> | <사용자 확인 실경험·이득 후킹>`",
  "hook_strategy": {
    "pattern": "인사형 | 상황형 | 질문형 | 요약형 | 감성형",
    "direction": "최근 내 글과 겹치지 않는 도입 2~3줄 전개 방향"
  },
  "tone_and_vocab": {
    "keep_style": ["유지할 내 블로그 특유의 말투·어미·용어·이모지 리듬"],
    "avoid_cliches": ["피해야 할 상투적 표현·광고성 문구·타 리뷰 중복 어구"]
  },
  "differentiation": ["같은 장소 리뷰 10편 대비 이 글만의 차별화 포인트 (less_covered 활용)"],
  "structure_plan": ["소제목 흐름, 단락 리듬, fill 배치, 카메라 컷 구역 배치 계획"],
  "photo_layout_strategy": "photo_groups·post_kind·경향 기반 개별/나란히/슬라이드 배치 기준",
  "ai_briefing_strategy": ["AI 브리핑 노출 타깃 키워드 및 내 사진·메모·확인 사실과 교집합인 필수 포함 포인트"],
  "discussion_summary": "토의에서 조율·결정된 핵심 근거 1~3줄 (대화 보고용, 본문 삽입 금지)"
}
```

> 주의: `discussion_summary`와 전략 근거는 **본문에 절대 쓰지 않으며**(메타 설명 금지 규칙), 사용자에게 최종 보고할 때만 참고한다.

---

## 6. 안전장치 및 예외 처리

1. **80초 타임아웃 대응 (비동기 접수·조회)**:
   - 토의 호출도 기존 `write_post`·`prepare_writing_packet`과 동일하게 **즉시 `discussion_id`를 반환**하고, 별도 조회 도구(`wait_seconds ≤ 10`)로 폴링해 Claude Desktop 타임아웃을 방지한다.
2. **토의 건너뛰기 방지 (서버 레벨 게이트)**:
   - `DRAFT_WRITER=gemini`이고 토의 기능이 켜져 있을 때, `prepare_writing_packet`은 완료된 `discussion_id`(또는 실패 기록)가 없으면 거부한다.
3. **실패 Fallback (무한 재시도 금지)**:
   - Gemini 토의가 `agy` 오류·타임아웃·형식 오류로 `failed`가 되면 같은 자료로 재요청하지 않는다.
   - 실패 이유를 사용자에게 한 줄로 알리고, Claude가 수집 자료 기반의 자체 전략안으로 `prepare_writing_packet`을 진행할 수 있도록 안전하게 Fallback한다(이후 집필 단계의 실패 Fallback은 기존 `gemini_writer.FALLBACK` 정책 유지).
4. **우선순위 및 절대 규칙 보호**:
   - 토의에서 나온 아이디어가 `style/default.md` 0절의 상위 기준(이번 사용자 요청 > 바꿀 수 없는 규칙 > 11절 > 부록 C 유튜브 가이드 > 10절)과 충돌하면 상위 기준을 따른다.

---

## 7. 코드 구현 시 참고 청사진

실제 코드 수정 시 아래 모듈들을 중심으로 설계·구현한다.

| 계층 | 파일 | 구현 내용 |
|---|---|---|
| **ACP 공용화** | `src/naver_blog_writer/core/agy_acp.py` | `run_text(exe, model, text, images=(), timeout_s=...)` 공용 인터페이스 및 `executable`·`json_object`·`keep_failed`(종류별 접두사 분리) 제공 |
| **토의 엔진 (신규)** | `src/naver_blog_writer/core/writing/editorial_council.py` | 마케팅 전문가 페르소나 프롬프트, `MAX_ROUNDS = 2` 동적 상태 머신, 비동기 백그라운드 실행, Gemini 응답 JSON 검증, 실패 기록/Fallback 관리 |
| **규칙 공유** | `src/naver_blog_writer/core/writing/writing_rules.py` | `GEMINI_HANDOFF`에 `discuss_post_plan → discussion_status → prepare_writing_packet` 흐름 반영 (`server.py`·`prompts/write.py` 자동 공유) |
| **패킷 연동** | `src/naver_blog_writer/core/writing/writing_packet.py` | `Brief`에 `discussion_id`·`agreed_plan` 추가, 토의 완료/실패 게이트 검증, `AgreedPlan.for_packet()`으로 `discussion_summary` 제외 후 `Packet.text`에 포함 |
| **설정** | `src/naver_blog_writer/config.py` | `EDITORIAL_DISCUSSION` (기본 `true`), `DISCUSSION_TIMEOUT_S` (기본 `180`초) 추가 |
| **MCP 도구 (신규 2개)** | `tools/discuss_post_plan.py`<br>`tools/discussion_status.py` | Round 1 시작 / Round 2 조율 요청 접수 도구 + 비동기 결과 조회 도구 (`tools/__init__.py` 등록) |
| **기존 도구·지침** | `tools/prepare_writing_packet.py`, `server.py`, `prompts/write.py` | `discussion_id`·`discussion_status` 연동 및 작업 순서 동기화 |
| **회귀 테스트** | `tests/integration/gemini_writer_test.py` | 가짜 `agy`로 ① 1라운드 합의 종료, ② 2라운드 동적 핑퐁, ③ 3라운드 거부, ④ 토의 건너뛰기·참조 불일치 차단, ⑤ 토의 실패 Fallback, ⑥ 이미지 0장·`discussion_summary` 본문 미유입·비공개 캐시 미접근 검증 |

---

## 8. 1차 원고 수정 토의와 Gemini 2차 집필 (2026-12-02 추가)

- **배경**: 더타코부스 글에서 Claude가 Gemini 1차 원고 66줄 중 56줄을 다시 썼다. 점검 경고가 요구한 수정은 10줄 안팎이었고, Claude의 수정 범위를 제한하는 규칙이 없었다.
- **흐름**: Gemini 1차 원고 → 서버 점검(`review`: critical 치명 / minor 경미) → 문제가 있으면 `discuss_draft_revision`으로 Claude ↔ Gemini 수정 토의
  (20년차 마케팅 전문가 관점, 텍스트 전용, 최대 2라운드, `discussion_status`로 조회) → 합의한 `revision_plan`으로 `revise_gemini_draft` → Gemini 2차 원고.
  Gemini 집필은 자료 묶음당 2번까지다.
- **2차 원고 이후**: 경미한 문제(문체, 줄 길이, 이모지, 제목 길이·유사도, 도입 유형 중복 등)는 고치지 않고 그대로 임시저장한다.
  치명 항목(다른 사람 문장, 사실 오류, 촬영 시각 추정, 사진·배치 설명과 작업 과정 줄, 협찬 표기, 저장 거부 규칙, 사용자 요청 위반)만 Claude가 그 줄을 고치고
  `write_post`의 `critical_edits`에 사유를 적는다. 사유 없이 바뀐 줄이 있거나 치명 항목이 남으면 서버가 저장을 거부한다.
- **실패 처리**: 수정 토의가 실패하면 Claude 의견을 `revision_plan`으로 2차 집필을 진행한다. 2차 집필이 실패하면 1차 원고를 기준으로 같은 원칙(치명 항목만 수정)을 따른다.
  Claude 대체 작성(`read_writing_packet`)은 1차 집필이 실패했을 때만 열린다.
