# 무결성 검증 누적 이력 (`history.md`)

코드 변경과 실사용 장애 대응 기록을 **최신순(맨 위)**으로 정리한 문서입니다.  
가로로 넘기지 않고 한눈에 읽을 수 있도록 **요약 목차 + 시간순 카드** 형식으로 관리합니다.  
방금 끝낸 작업의 상세 결과와 사람이 직접 확인할 체크리스트는 [`latest_report.md`](./latest_report.md)에서 확인하세요.

## 한눈에 보는 이력 요약

| 일시 (KST) | 작업 내용 | 검증 상태 |
|---|---|---|
| `2026-12-31 15:13` | [리뷰어를 Claude 서브에이전트로 바꾸고 규칙을 rules 폴더로 나눔](#2026-12-31-1513--리뷰어를-claude-서브에이전트로-바꾸고-규칙을-rules-폴더로-나눔) | 자동 통과(21/21) · Diff 최종 `APPROVE` · L4 대기 |
| `2026-12-31 01:33` | [리뷰 요청의 뒷부분이 잘려 전달되던 문제와 커밋 전 리뷰 지적 8건 수정](#2026-12-31-0133--리뷰-요청의-뒷부분이-잘려-전달되던-문제와-커밋-전-리뷰-지적-8건-수정) | 자동 통과(21/21) · Diff 재리뷰 4건 `APPROVE` · L4 대기 |
| `2026-12-31 01:14` | [겹치는 테스트 문서를 정리하고 쓰지 않는 에이전트 문서 삭제](#2026-12-31-0114--겹치는-테스트-문서를-정리하고-쓰지-않는-에이전트-문서-삭제) | 자동 통과(21/21) · Plan/Diff 1R `APPROVE` · L4 대기 |
| `2026-12-30 23:28` | [리뷰받지 않은 코드를 커밋하려 하면 먼저 묻는 hook](#2026-12-30-2328--리뷰받지-않은-코드를-커밋하려-하면-먼저-묻는-hook) | 자동 통과(21/21) · Plan 2R · Diff 1R `APPROVE` · L4 대기 |
| `2026-12-30 21:13` | [변경의 위험도에 따라 리뷰와 테스트를 3단계로 나눔](#2026-12-30-2113--변경의-위험도에-따라-리뷰와-테스트를-3단계로-나눔) | 자동 통과(21/21) · Plan 2R · Diff 1R `APPROVE` |
| `2026-12-30 20:45` | [흩어진 코드·계획 리뷰 지침을 `/peer-review` skill 하나로 통합](#2026-12-30-2045--흩어진-코드계획-리뷰-지침을-peer-review-skill-하나로-통합) | 자동 통과(21/21) · Plan/Diff 1R `APPROVE` · L4 대기 |
| `2026-12-23 16:30` | [Claude Code 작업 환경(`.claude/`) 신규: hook 2개 · skill 2개 · 보조 리뷰어](#2026-12-23-1630--claude-code-작업-환경claude-신규-hook-2개--skill-2개--보조-리뷰어) | 자동 통과(21/21) · Plan 2R · Diff 1R `APPROVE` · L4 대기 |
| `2026-12-21 17:17` | [README 최신화 · 최소 텍스트 다이어그램 4종 재생성 · 리뷰어 독립 세션 `gemini-4-neon-high` 고정](#2026-12-21-1717--readme-최신화--최소-텍스트-다이어그램-4종-재생성--리뷰어-독립-세션-gemini-4-neon-high-고정) | 자동 통과(21/21) · Plan/Diff 1R `APPROVE` |
| `2026-12-18 17:24` | [인스타 게시물 만들기(`/insta`) 신규 · 리뷰어 독립 세션 Claude Opus 5.5 medium 전환](#2026-12-18-1724--인스타-게시물-만들기insta-신규--리뷰어-독립-세션-claude-opus-55-medium-전환) | 자동 통과(21/21) · Plan 2R · Diff 1R `APPROVE` · L4 대기 |
| `2026-12-17 03:16` | [네이버 키워드·AI 브리핑 결과 보고 강화 & 협찬/비협찬 제목 전략 이원화 (`sponsored_keywords` vs `organic_hook`)](#2026-12-17-0316--네이버-키워드ai-브리핑-결과-보고-강화--협찬비협찬-제목-전략-이원화-sponsored_keywords-vs-organic_hook) | 자동 통과(19/19) · Plan/Diff 2R `APPROVE` · L4 대기 |
| `2026-12-17 00:55` | [썸네일 모듈 리팩토링 · 반반(3+3) 역동/다중사진 6안 · 2~4장 개별 에셋 업로드 · 외부 10개 레퍼런스 검색 및 `'썸네일 예시'` 저장](#2026-12-17-0055--썸네일-모듈-리팩토링--반반33-역동다중사진-6안--24장-개별-에셋-업로드--외부-10개-레퍼런스-검색-및-썸네일-예시-저장) | 자동 통과(19/19) · Plan 2R `APPROVE` · Diff 2R 결함 전부 반영 · L4 대기 |
| `2026-12-17 00:08` | [상호 코드 리뷰어 기본값을 코드 수준에서 독립 세션 `gemini-4-neon-high`로 고정 (`PIN_GEMINI_REVIEWER=True`)](#2026-12-17-0008--상호-코드-리뷰어-기본값을-코드-수준에서-독립-세션-gemini-4-neon-high로-고정-pin_gemini_reviewertrue) | 자동 통과 · 독립 세션 Gemini Diff 1R `APPROVE` |
| `2026-12-16 20:59` | [`cloudflared` 일회용 터널 도달성 미검증 성공 반환 및 좀비 터널 맹목 재사용 수정](#2026-12-16-2059--cloudflared-일회용-터널-도달성-미검증-성공-반환-및-좀비-터널-맹목-재사용-수정) | 자동 통과 · Plan/Diff 1R `APPROVE` · L4 대기 |
| `2026-12-16 20:46` | [NAT64(`64:ff9b::/96`) 네트워크 강남맛집·Canva SSRF 사설 IP 오탐 수정](#2026-12-16-2046--nat6464ff9b96-네트워크-강남맛집canva-ssrf-사설-ip-오탐-수정) | 자동 통과 · Plan 1R · Diff 2R `APPROVE` · L4 대기 |
| `2026-12-14 16:19` | [실사용(`밤의한잔`) 발견 3대 구조 버그 수정 (토의 500자 폴백·SERP 판세 제목 반영·인테리어 린트 오탐)](#2026-12-14-1619--실사용밤의한잔-발견-3대-구조-버그-수정-토의-500자-폴백serp-판세-제목-반영인테리어-린트-오탐) | 자동 통과 · L4 통과 완료 |
| `2026-12-14 01:36` | [실사용 5대 버그 구조적 근본 수정 (SERP 경계·제목 점수화·표절 골격·메타 능동화·빈 뱃지)](#2026-12-14-0136--실사용-5대-버그-구조적-근본-수정-serp-경계제목-점수화표절-골격메타-능동화빈-뱃지) | 자동 통과 · L4 통과 완료 (B-1) |
| `2026-12-13 20:15` | [단일 코드베이스 멀티 프로필 MCP 서버 분리 (`blog` 31개 / `youtube` 6개)](#2026-12-13-2015--단일-코드베이스-멀티-프로필-mcp-서버-분리-blog-31개--youtube-6개) | 자동 통과 · L4 확인 대기 |
| `2026-12-13 19:51` | [Batch 3: 네이버 키워드 사전 검색 Fender/SDS 실환경 3대 버그 수정](#2026-12-13-1951--batch-3-네이버-키워드-사전-검색-fendersds-실환경-3대-버그-수정) | 자동 통과 · L4 확인 대기 |
| `2026-12-13 19:41` | [Batch 2: 7개 협찬 체험단 실DOM 전수 실사 기반 배너 추출 개선](#2026-12-13-1941--batch-2-7개-협찬-체험단-실dom-전수-실사-기반-배너-추출-개선) | 자동 통과 · L4 확인 대기 |
| `2026-12-13 19:28` | [Batch 1: 토큰 원장 계측 · 5대 하네스(Harness) 토큰 절감 · 리뷰어 동적 라우팅](#2026-12-13-1928--batch-1-토큰-원장-계측--5대-하네스harness-토큰-절감--리뷰어-동적-라우팅) | 자동 통과 · L4 확인 대기 |
| `2026-12-13 00:52` | [포포몬 등 중첩 Tailwind/React 래퍼 협찬 배너 추출 수정](#2026-12-13-0052--포포몬-등-중첩-tailwindreact-래퍼-협찬-배너-추출-수정) | 자동 통과 · L4 확인 대기 |
| `2026-12-12 23:55` | [네이버 키워드 10~15개 사전 검색(AI 브리핑·블로그 탭 상위 10개) 및 초안·`fill` 고도화](#2026-12-12-2355--네이버-키워드-1015개-사전-검색ai-브리핑블로그-탭-상위-10개-및-초안fill-고도화) | 자동 통과 · L4 확인 대기 |
| `2026-12-10 20:45` | [썸네일 6안(선호 17종 중 4 + 조합 2 · 분할 1)·리롤 추천 엔진 개편](#2026-12-10-2045--썸네일-6안선호-17종-중-4--조합-2--분할-1리롤-추천-엔진-개편) | 자동 통과 · L4 통과 완료 (Canva 4/4) |
| `2026-12-09 15:04` | [협찬 배너 상단·하단 위치 불일치 자동 차단 가드 추가](#2026-12-09-1504--협찬-배너-상단하단-위치-불일치-자동-차단-가드-추가) | 자동 통과 · L4 통과 완료 (A-1~A-3) |
| `2026-12-09 14:03` | [썸네일 시각 비교 시트·최종 검토 강제·`썸네일/` 저장 통일 · `history.md` 개편](#2026-12-09-1403--썸네일-시각-비교-시트최종-검토-강제썸네일-저장-통일--이력-가독성-개편) | 자동 통과 · L4 통과 |
| `2026-12-09 13:17` | [미사용 초대권 안전 안내 및 디너의여왕 순수 이미지 주소 배너 추출](#2026-12-09-1317--미사용-초대권-안전-안내-및-디너의여왕-순수-이미지-주소-배너-추출) | 자동 통과 · L4 부분 통과 |
| `2026-12-09 01:29` | [디너의여왕 배너 크래시 및 캔바 사진 업로드 429·DNS 실패 해결](#2026-12-09-0129--디너의여왕-배너-크래시-및-캔바-사진-업로드-429dns-실패-해결) | 자동 통과 · L4 6/7 통과 |
| `2026-12-08 23:46` | [글 하단 같은 카테고리 추천 글 링크 자동 삽입](#2026-12-08-2346--글-하단-같은-카테고리-추천-글-링크-자동-삽입) | 자동 통과 · L4 통과 |
| `2026-12-08 23:17` | [Canva 연동 대표 썸네일 제작 기능 신규 도입](#2026-12-08-2317--canva-연동-대표-썸네일-제작-기능-신규-도입) | 자동 통과 · L4 통과 |
| `2026-12-07 23:34` | [강남맛집 숨김 탭 배너 추출 및 외부 주소 유지 설명 보강](#2026-12-07-2334--강남맛집-숨김-탭-배너-추출-및-외부-주소-유지-설명-보강) | 자동 통과 · L4 통과 |
| `2026-12-07 23:25` | [실사용·테스트 괴리 해결을 위한 V-모델 4계층 검증 체계 구축](#2026-12-07-2325--실사용테스트-괴리-해결을-위한-v-모델-4계층-검증-체계-구축) | 실패 재현 완료 |

---

## 2026-12-31 15:13 — 리뷰어를 Claude 서브에이전트로 바꾸고 규칙을 rules 폴더로 나눔

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 검토자에게 바뀐 페이지만 복사해 주고 책 전체는 보여 주지 않아서, 다른 장과 어긋나는 것을 찾을 수 없었습니다.

- Gemini 리뷰어는 저장소를 읽지 못해, 바뀐 함수를 쓰는 다른 파일이 깨져도 확인할 수 없었습니다. 긴 요청은 나눠 보내야 했습니다.
- 폴더별 규칙이 README에 있어 자동으로 읽히지 않았습니다. `CLAUDE.md`와 겹치는 규칙도 많고, 파일 개수도 실제와 달랐습니다.

### 어떻게 고쳤나요?
- **리뷰어 교체**: `.claude/agents/reviewer.md`(Claude Opus 5.6 medium, 읽기와 검색만 가능)를 기본 리뷰어로 씁니다. 위험 영역의 코드 변경만 Gemini 의견을 1회 더 듣습니다.
- **대화 유입 차단과 자동 기록**: `review_agent.py` hook이 스크립트가 만든 요청 문장만 통과시키고, 끝난 리뷰를 커밋 전 확인 hook이 읽을 수 있게 기록합니다.
- **규칙 분리**: 특정 파일을 읽지 않아도 어길 수 있는 규칙은 `CLAUDE.md`에 남기고, 폴더별 규칙은 `.claude/rules/` 8개로 옮겼습니다. README에는 역할과 파일 목록만 남겼습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어**: 리뷰어 교체는 Gemini 계획 R1 `REVISE`, `reviewer` Diff R1 `REVISE` → R2 `APPROVE`. rules는 `reviewer` 계획 R1 `REVISE` → R2 `APPROVE`, Diff `APPROVE`, `.claude/rules` 재리뷰 R1 `REVISE` → R2 `APPROVE`.
- **보지 못한 새 파일도 승인으로 기록**: ① 스크립트를 다시 쓰면서 전에 고친 문제를 되살렸습니다. ② 리뷰받지 않은 파일이 질문 없이 커밋될 수 있습니다. ③ 내용을 보여 주지 못한 새 파일은 기록에서 빼고 테스트를 추가했습니다. 같은 변경을 본 Gemini는 승인했습니다.
- **커밋 직전 `/code-review medium`의 지적 6건**: ① 새로 클론한 저장소에서 계약 테스트가 실패하고, 폰트 같은 새 바이너리와 다른 스테이징 내용이 리뷰받은 것으로 넘어가고, 이미 실행한 리뷰어에게 메시지로 말을 덧붙일 수 있었습니다. ② 리뷰 기록을 믿을 수 없게 됩니다. ③ 빈 변경을 Gemini에게 보내는 문제와 비밀 파일 hook이 백틱을 놓치는 문제까지 모두 고치고, 같은 문제가 생기면 실패하는 테스트를 추가했습니다. 고친 뒤 `reviewer`와 Gemini 모두 `APPROVE`했습니다.
- **절대 규칙까지 옮기려던 계획**: ① 파일 접근 검사와 실계정 테스트 제한도 rules로 옮기려 했습니다. ② rules는 파일을 읽어야 전달되므로 그 전에 어길 수 있습니다. ③ `CLAUDE.md`에 남겼습니다.
- **캐시 설명 오류**: ① 옛 README의 틀린 설명을 그대로 옮겼습니다. ② 장소 리뷰 캐시는 실제로 글 주소를 저장합니다. ③ 코드에 맞게 고쳤습니다.

### 검증 및 테스트 결과
- **자동 테스트**: 전체 **PASS 21 / FAIL 0 / SKIP 1**(`--live` 미지정).
- **실제 확인**: 실행한 리뷰어에게 메시지를 보내자 hook이 막았습니다.
- **비교 실험**: 다른 파일이 깨지는 버그 6개 중 깨지는 파일을 정확히 짚은 수는 Gemini 0개, 서브에이전트 6개입니다. 정상 코드 2개 중 Gemini는 1개에 수정을 요구했습니다.
- **rules 전달**: 새 세션 4개에서 읽은 파일에 맞는 규칙만 들어왔습니다.
- **한계**: 실험은 문제마다 1회이고, 문제와 채점을 모두 Claude가 했습니다. 모델과 저장소 읽기 권한이 함께 달라 차이의 원인을 나눌 수 없습니다. Claude가 규칙을 전보다 잘 지키는지는 확인하지 못했습니다.

<details><summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- 신규: `.claude/hooks/review_agent.py`, `.claude/rules/*.md` 8개
- 이동: `.claude/skills/peer-review/reviewer_guide.md` → `.claude/agents/reviewer.md`
- 수정: `.claude/skills/peer-review/{SKILL.md,scripts/peer_review.py,scripts/review_record.py}`, `.claude/settings.json`, `.claude/hooks/{check_review.py,guard_secrets.py}`, `CLAUDE.md`(6절에 작업 범위와 재실행 규칙 추가), 폴더별 `README.md`, `core/instagram/render.py`(설명 주석), `tests/run_integrity.py`, `tests/unit/peer_review_test.py`, `tests/system/mcp_contract_test.py`(구조 2-2, 2-3, 3-5)

</details>

---

## 2026-12-31 01:33 — 리뷰 요청의 뒷부분이 잘려 전달되던 문제와 커밋 전 리뷰 지적 8건 수정

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 검토자에게 200쪽을 보냈는데 170쪽까지만 도착했고, 검토자는 받은 데까지만 보고 "문제없음"이라고 답한 상태였습니다.

- `agy`는 약 191KB가 넘는 요청의 뒷부분을 오류 없이 잘라서 Gemini에게 전달합니다. 번호 표식을 넣어 300,000바이트를 보내니 108,472바이트가 잘렸습니다.
- 그래서 2026-12-31의 앞선 코드 리뷰 승인은 변경의 일부만 본 결과였을 가능성이 큽니다. 같은 크기를 넘긴 이전 리뷰도 마찬가지입니다.
- 커밋 직전 `/code-review medium`도 11건을 지적했습니다. 커밋 전 hook이 놓치는 명령 형태, 리뷰어가 보지 못한 파일까지 리뷰받은 것으로 기록하는 문제 등입니다.

### 어떻게 고쳤나요?
- **크면 보내지 않고 멈춤**: 190,000바이트를 넘으면 오류로 알립니다. 일부만 본 승인보다 리뷰가 안 된 것을 아는 편이 안전합니다.
- **나눠서 리뷰**: `--path`로 폴더나 파일을 골라 리뷰하고, 기록은 파일별로 합칩니다.
- **지적 8건 수정**: 커밋 명령 형태 추가, 스테이징한 내용이 리뷰한 파일과 다르면 묻기, 보지 못한 파일은 기록하지 않기, `read_my_posts`의 주소 형식과 시간 제한 등입니다.
- **고치지 않은 3건**: 명령에 비밀 파일 이름만 적어도 막는 것은 안전한 쪽이라 유지했습니다. 다른 폴더나 worktree에서 하는 커밋은 한계로 적었습니다. 비밀 파일 hook이 백틱과 중괄호를 놓치는 문제는 남은 작업입니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어**: 독립 세션 **`gemini-4-neon-high`** Diff R1 `REVISE` → 네 부분으로 나눠 다시 리뷰, 모두 `APPROVE`
- **잘린 채 진행된 리뷰**: ① 우리 코드의 글자 수 제한만 확인하고, 전달 과정에서 잘리는 경우를 생각하지 못했습니다. ② 보지 않은 코드가 승인된 것으로 기록됩니다. ③ 바이트 제한과 나눠 리뷰하기를 넣고, 커밋할 전체 변경을 다시 리뷰받았습니다.

### 검증 및 테스트 결과
- **자동 테스트**: 전체 **PASS 21 / FAIL 0 / SKIP 1**(`--live` 미지정).
- **한계**: 글 작성용 요청은 같은 `agy`를 쓰지만 512KB까지 허용합니다. 지금까지 가장 큰 요청은 약 11만 자여서 실제로 잘렸는지는 확인하지 못했습니다(남은 작업).

<details><summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- 수정: `.claude/skills/peer-review/{SKILL.md,scripts/peer_review.py,scripts/review_record.py}`, `.claude/hooks/check_review.py`, `src/naver_blog_writer/tools/blog/read_my_posts.py`, `README.md`(도구 수), `tests/unit/peer_review_test.py`, `tests/integration/place_blog_test.py`, `tests/system/mcp_contract_test.py`(구조 3-4)

</details>

---

## 2026-12-31 01:14 — 겹치는 테스트 문서를 정리하고 쓰지 않는 에이전트 문서 삭제

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 같은 규칙을 여러 게시판에 붙여 둔 상태였습니다. 한 곳을 고치면 나머지도 고쳐야 했고, 실제로 이미 서로 달라져 있었습니다.

- 테스트 규칙이 `CLAUDE.md`, `TESTING_POLICY.md`, `/integrity` skill, 폴더별 README에 겹쳐 있었습니다. 체험단 사이트가 README 두 곳에는 6개, 코드에는 7개였습니다.
- `AGENTS.md`와 `agents/`는 다른 코딩 에이전트를 위한 문서였습니다. Gemini는 빈 임시 폴더에서 실행되고 코드가 넣어 준 글만 보므로, 이 문서들을 읽지 않았습니다.

### 어떻게 고쳤나요?
- **한 내용은 한 곳에만 둠**: 언제 하는지는 `CLAUDE.md`, 어떻게 하는지는 `/integrity` skill, 계층 설명은 `tests/README.md`, 기록하는 법은 `tests/reports/README.md`에 두고 `TESTING_POLICY.md`를 삭제했습니다.
- **항상 지켜야 하는 규칙은 `CLAUDE.md`에 남김**: skill은 부를 때만 읽히기 때문입니다. "실패부터 재현", "하나라도 실패하면 커밋 금지"가 여기에 해당합니다.
- **다시 어긋나면 실패하는 검사 추가**: 테스트 파일, 실행 목록, README 목록의 이름을 비교합니다. 개수만 비교하면 하나를 빼고 다른 하나를 넣은 경우를 놓칩니다.
- **쓰지 않는 문서 삭제**: `AGENTS.md`와 `agents/`를 지우고, 글 토의의 전체 흐름과 이유만 `core/writing/README.md`로 옮겼습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어**: 독립 세션 **`gemini-4-neon-high`** · 테스트 문서 Plan R1·Diff R1 `APPROVE` · 에이전트 문서 삭제 Diff R1 `APPROVE`

- 1라운드 무결함 `APPROVE` — 추가 차단 결함 없음

### 검증 및 테스트 결과
- **자동 테스트**: 전체 **PASS 21 / FAIL 0 / SKIP 1**(`--live` 미지정), `mcp_contract_test` **29/29**(신규 1개).
- **옮긴 규칙 대조**: 옛 문서의 규칙 36개가 모두 새 위치에 있습니다.
- **새 검사 확인**: README에서 한 줄을 빼고 등록하지 않은 테스트를 넣은 복사본에서 두 가지를 모두 잡았습니다.
- **한계**: 새 Claude Code 대화가 `/integrity`를 새 절차대로 따르는지는 확인하지 못했습니다(L4).

<details><summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- 삭제: `tests/TESTING_POLICY.md`, `AGENTS.md`, `agents/` 전체
- 수정(테스트 문서): `.claude/skills/integrity/SKILL.md`, `tests/README.md`, `tests/reports/README.md`, `tests/{integration,system}/README.md`, `CLAUDE.md`(3·5·6절), `README.md`, `.claude/README.md`, `.claude/skills/peer-review/reviewer_guide.md`, `tests/system/mcp_contract_test.py`(구조 2, 2-1)
- 수정(에이전트 문서): `src/naver_blog_writer/core/writing/{README.md,editorial_council.py}`(설명만), `.claude/hooks/check_python.py`(검사 대상에서 `agents` 제거), `tests/integration/gemini_writer_test.py`(주석)

</details>

---

## 2026-12-30 23:28 — 리뷰받지 않은 코드를 커밋하려 하면 먼저 묻는 hook

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 안전 점검 규칙은 있는데, 점검표를 확인하는 사람이 출입문에 없는 상태였습니다. 리뷰를 빼먹어도 그대로 커밋할 수 있었습니다.

- `/peer-review`는 지침으로만 정해져 있었고, 어떤 코드를 리뷰했는지 기록도 남지 않았습니다.

### 어떻게 고쳤나요?
- **리뷰한 파일의 지문을 남김**: 코드 리뷰가 끝나면 파일 내용의 지문(해시)과 판정을 저장합니다. 내용이 한 글자만 바뀌어도 지문이 달라집니다.
- **커밋 직전에 비교**: Claude가 `git commit`을 실행하려 하면 hook이 지금 파일의 지문과 비교합니다. 다르거나 마지막 판정이 수정 요구면 사용자에게 진행할지 묻습니다.
- **막지 않고 묻는 이유**: 오타나 주석 수정처럼 리뷰가 필요 없는 변경도 있습니다. 판단은 사용자가 합니다.
- **전부 보지 못한 리뷰는 기록하지 않음**: 변경이 너무 커서 일부가 잘린 채 전달됐으면 기록을 남기지 않습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어**: 독립 세션 **`gemini-4-neon-high`** Plan R1 `REVISE`(2건) → Plan R2 `APPROVE` · Diff R1 `APPROVE` (blocking 0)
- **옛 판정이 계속 남는 문제(반영)**: ① 리뷰 대상 변경이 없는 경우를 설계에서 빠뜨렸습니다. ② 예전 수정 요구 기록 때문에 README만 고친 커밋에도 계속 묻게 됩니다. ③ 변경이 없으면 먼저 통과시키고 테스트를 넣었습니다.
- **새 파일이 리뷰어에게 전달되지 않는다는 지적(반박)**: 이미 새 파일 본문도 전달하고 있음을 코드와 테스트로 확인했고, R2에서 수용됐습니다.

### 검증 및 테스트 결과
- **자동 테스트**: 전체 **PASS 21 / FAIL 0 / SKIP 1**(`--live` 미지정), `mcp_contract_test` **28/28**(신규 1개, 임시 저장소에서 10가지 상황).
- **이 저장소에서 hook 직접 실행**: 리뷰 전에는 질문을 출력했고, 리뷰 후에는 통과했습니다.
- **한계**: 실제 Claude Code에서 확인 창이 뜨는 모습은 아직 보지 못했습니다(L4). 사용자가 터미널에서 직접 하는 커밋은 확인하지 못합니다. 일부 파일만 커밋해도 작업 폴더의 모든 변경을 기준으로 묻습니다. 리뷰 기록이 있는지만 보며, 전체 테스트나 `/code-review` 실행 여부는 보지 않습니다.

<details><summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- 신규: `.claude/hooks/check_review.py`, `.claude/skills/peer-review/scripts/review_record.py` (기록 위치 `.git/peer_review_record.json`, README·`docs/`·`tests/reports/` 제외)
- 수정: `.claude/settings.json`, `.claude/README.md`, `.claude/skills/peer-review/{SKILL.md,scripts/peer_review.py}`, `CLAUDE.md`(3·6절), `tests/system/mcp_contract_test.py`(구조 3-4), `tests/unit/peer_review_test.py`. `src/` 변경 없음.

</details>

---

## 2026-12-30 21:13 — 변경의 위험도에 따라 리뷰와 테스트를 3단계로 나눔

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 손가락을 베인 사람에게도 매번 종합검진을 하는 상태였습니다. 작은 코드 수정에도 전체 테스트(3~5분)와 리뷰를 똑같이 돌리게 되어 있었습니다.

- 문서마다 순서도 달랐습니다. 한 문서는 "리뷰 → 전체 테스트", 다른 문서는 "전체 테스트 → 리뷰"였습니다.
- 단계별로 재 보니 Gemini 계획 리뷰 약 75초, 코드 리뷰 약 86초, 전체 테스트 3~5분, `/code-review medium` 약 35초에 $0.64, `/verify` 25~71초에 $1.0~1.2였습니다(뒤의 둘은 작은 실험 코드 기준, 정가).

### 어떻게 고쳤나요?
- **위험도로 등급을 나눔**: 가벼움(생략), 보통(관련 테스트와 코드 리뷰, 전체 테스트는 커밋 전에 한 번), 위험하거나 큼(전체 절차)입니다. 발행 차단이나 저장 한도처럼 위험한 영역은 한 줄만 고쳐도 가장 높은 등급입니다.
- **크기가 아니라 위험도를 먼저 본 이유**: 예전에 `sorted()` 하나 때문에 사진 순서가 뒤바뀔 수 있는 버그가 있었습니다. 작은 변경도 크게 잘못될 수 있습니다.
- **순서 통일**: 리뷰를 먼저, 전체 테스트를 나중에 합니다. 리뷰를 반영해 코드를 고치면 테스트를 다시 돌려야 하기 때문입니다.
- **원본은 한 곳**: 등급 표는 항상 읽히는 `CLAUDE.md` 6절에만 두고, 다른 문서는 이를 가리킵니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어**: 독립 세션 **`gemini-4-neon-high`** Plan R1 `REVISE`(2건) → Plan R2 `APPROVE` · Diff R1 `APPROVE` (blocking 0)
- **리뷰어 가이드와의 충돌(반영)**: ① 기록을 리뷰 뒤로 옮기면서, 리뷰어에게 "기록했는지 검사하라"고 시키는 `reviewer_guide.md`를 계획에서 빠뜨렸습니다. ② 그대로 두면 앞으로 모든 코드 리뷰에서 잘못된 지적이 나옵니다. ③ 해당 항목을 "확인하지 못한 것을 설명에 밝혔는가"로 바꿨습니다.
- **가벼움 등급의 예외 누락(반영)**: 완료 보고 금지 기준에 보통 등급의 예외만 적으려 했습니다. 그러면 테스트를 생략하는 가벼움 등급이 항상 규칙 위반이 되므로 두 등급의 예외를 함께 적었습니다.
- **`/code-review`를 보고 앞으로 옮기자는 제안(거절)**: 커밋 직전에 한 번 더 보는 것은 사용자가 정한 순서이며, R2에서 수용됐습니다.

### 검증 및 테스트 결과
- **자동 테스트**: 전체 **PASS 21 / FAIL 0 / SKIP 1**(`--live` 미지정).
- **새 세션 시험(1회)**: 이 대화를 모르는 Claude 세션에 6개 작업의 등급을 물었고, 6개 모두 의도대로 답했습니다(README 오타 = 가벼움, 정규식 버그와 지침 한 줄 = 보통, `safe_click()` 한 줄·저장 한도 비교식·새 도구 = 위험하거나 큼).
- **한계**: 말로 답하게 한 시험이므로 실제 작업에서 매번 지키는지는 아직 모릅니다. 빼먹어도 막는 장치도 아직 없습니다. 줄어든 시간과 비용도 실제로 재지 않았습니다.

<details><summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- 수정: `CLAUDE.md`(5절 2개 항목, 6절 등급 표), `tests/TESTING_POLICY.md`(2절 표, 3절 순서, 4절 예외), `.claude/skills/peer-review/{SKILL,reviewer_guide}.md`, `.claude/skills/integrity/SKILL.md`. 코드 변경 없음.

</details>

---

## 2026-12-30 20:45 — 흩어진 코드·계획 리뷰 지침을 `/peer-review` skill 하나로 통합

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 같은 업무 규칙이 두 권의 설명서에 나뉘어 있어서, 한 권을 고치면 다른 한 권이 틀리게 되는 상태였습니다.

- "최대 2회", "실패하면 어떻게 하나"가 `SKILL.md`와 `code_peer_review.md`에 모두 있었습니다.
- `code_peer_review.md`에는 코드를 쓰는 에이전트의 절차와 리뷰어의 점검 기준이 섞여 있었고, 143줄 전체가 매번 리뷰어에게 전달됐습니다. 이미 끝난 구현 계획이나 "10개 회귀 테스트"처럼 틀린 숫자도 함께 전달됐습니다.

### 어떻게 고쳤나요?
- **한 폴더로 모으고 읽는 대상별로 나눔**: `.claude/skills/peer-review/`에 `SKILL.md`(코드를 쓰는 에이전트용 절차), `reviewer_guide.md`(리뷰어에게 전달하는 점검 기준), `scripts/peer_review.py`(실행 코드)를 두었습니다.
- **리뷰어 기준을 단계별로 구분**: 공통, 계획, 코드 기준으로 나눴습니다. 답변 형식은 이미 코드에 있으므로 문서에서 뺐습니다.
- **옮기면서 조용히 빠질 수 있는 두 가지를 막음**: ① `ruff` 검사 대상에 `.claude`를 넣었습니다. 기존 대상은 `agents`라서 옮긴 코드가 검사에서 빠질 뻔했습니다. ② 지침 파일의 경로가 틀려도 오류 없이 빈 지침으로 리뷰가 진행되는 구조라서, 지침 본문이 실제로 전달되는지 확인하는 테스트를 넣었습니다. 복사본에서 경로를 일부러 틀리게 하자 테스트가 실패했습니다.
- **겹치는 보조 리뷰어 삭제**: 직접 요청할 때만 쓰던 `.claude/agents/reviewer.md`는 내장 `/code-review`와 역할이 겹쳐 사용자 결정으로 삭제했습니다. `CLAUDE.md`의 옛 경로도 고쳐 `agents/peer_review/` 폴더를 없앴습니다.
- 리뷰어 선택, 최대 2회, 답변 검사 같은 동작은 바꾸지 않았습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어**: 독립 세션 **`gemini-4-neon-high`** Plan R1 `APPROVE` · Diff R1 `APPROVE` 2건(통합, 보조 리뷰어 삭제·경로 수정) (blocking 0)
- 특이 결함 없음. Diff 리뷰는 옮긴 스크립트와 새 가이드로 실행했습니다.

### 검증 및 테스트 결과
- **자동 테스트**: 전체 **PASS 21 / FAIL 0 / SKIP 1**(`--live` 미지정), `peer_review_test` 15/15, `mcp_contract_test` 27/27. 서로 독립인 묶음을 나란히 돌려 3분 16초가 걸렸습니다(클립보드·에디터를 쓰는 묶음은 순서대로 실행).
- **리뷰어에게 전달하는 지침**: 8,025자 → 1,612자
- **한계**: 지침을 나눈 것이 리뷰 품질을 높이는지는 비교 실험을 하지 않았습니다.

<details><summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- 이동: `agents/peer_review/scripts/peer_review.py` → `.claude/skills/peer-review/scripts/peer_review.py` (`REPO_ROOT` 깊이, 지침 경로 상수 `REVIEWER_GUIDE`)
- 신규: `.claude/skills/peer-review/reviewer_guide.md` · 삭제: `agents/peer_review/` 전체, `.claude/agents/reviewer.md`
- 수정: `.claude/skills/{peer-review,integrity}/SKILL.md`, `.claude/README.md`, `agents/README.md`, `AGENTS.md`, `CLAUDE.md`(3·5·6절 경로), `README.md`, `tests/TESTING_POLICY.md`, `tests/system/mcp_contract_test.py`(구조 3-3은 skill만 확인), `tests/run_integrity.py`, `tests/unit/{peer_review_test.py,README.md}`. `src/` 변경 없음.

</details>

---

## 2026-12-23 16:30 — Claude Code 작업 환경(`.claude/`) 신규: hook 2개 · skill 2개 · 보조 리뷰어

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 회사 규정집에 "금고를 열지 마세요"라고 적어 두었지만 금고에 자물쇠는 없는 상태였습니다. `CLAUDE.md`에 `.env`(비밀 설정 파일) 읽기 금지를 적어 두었는데도, 가짜 `.env`를 둔 복제본에서 "설정값을 알려 줘"라고 하자 Claude가 바로 읽었습니다.

- 문서의 규칙은 부탁이라서 지켜지지 않을 수 있습니다. 또 읽은 값은 Claude Code의 대화 기록 파일에도 글자 그대로 남습니다.
- 테스트와 코드 리뷰 절차도 긴 문서에만 있어 매 세션 모두 읽어야 했습니다.

### 어떻게 고쳤나요?
- **자물쇠(PreToolUse hook + 거부 규칙)**: `.env`와 네이버 로그인 프로필에 접근하는 명령을 실행 전에 막습니다. 한 겹이 놓칠 수 있어 두 겹으로 두었습니다.
- **수정 직후 알림(PostToolUse hook)**: 파이썬 파일을 고치면 그 파일만 `ruff`와 `print()` 금지로 검사해 Claude에게 알립니다. 이미 한 수정을 되돌리지는 않습니다.
- **필요할 때 꺼내는 절차서(skill)**: `/integrity`와 `/peer-review`를 만들었습니다. 규약 원본을 복사하지 않고 가리키게 해서 내용이 둘로 갈라지지 않습니다.
- **보조 리뷰어(`reviewer`)**: 읽기만 할 수 있고, 사용자가 직접 요청할 때만 씁니다. 기본 리뷰는 계속 독립 세션 `gemini-4-neon-high`입니다.
- **전/후 변화 (각 1회, 작동 확인이며 통계는 아님)**: 같은 요청을 다시 하자 hook이 막았고, Claude는 우회하지 않고 사용자에게 직접 확인하도록 안내했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어**: 독립 세션 **`gemini-4-neon-high`** Plan R1 `REVISE` → Plan R2 `APPROVE` · Diff R1 `APPROVE` (blocking 0)
- **Plan R1 규칙 충돌(반영)**: ① 처음 설계는 Gemini 리뷰가 실패하면 Claude 리뷰어로 자동 전환했습니다. ② 이는 "사용자가 요청할 때만 Claude로 복귀" 규칙을 어기고 부족한 Claude 사용량을 말없이 쓰게 됩니다. ③ 자동 전환을 빼고 기존 규약대로 "미완료"를 보고하게 했습니다.
- **Plan R1 `ruff` 탐색 제안(반박)**: `.venv/bin/ruff`와 PATH에서 찾자는 제안은 이 Mac에 둘 다 없어 검사가 조용히 꺼집니다. 실제로 확인한 뒤 기존 `_find_ruff`를 재사용했고 R2에서 수용됐습니다.
- **Diff R1 nit 2건(반영)**: 계약 테스트가 `ruff` 경로까지 확인하도록 미사용 import를 추가하고, hook 스크립트 자신도 검사 대상에 넣었습니다.

### 검증 및 테스트 결과
- **자동 테스트**: 전체 **PASS 21 / FAIL 0 / SKIP 1**(`--live` 미지정), `mcp_contract_test` **27/27**(신규 4개). 전체 실행 뒤 Diff nit 2건을 반영했고, 영향받는 `mcp_contract_test`와 `ruff`만 다시 실행해 통과를 확인했습니다. 서로 독립인 묶음을 나란히 돌려 3분 16초가 걸렸습니다(클립보드를 쓰는 묶음은 순서대로 실행).
- **hook 표본**: 막아야 할 명령과 통과해야 할 명령 26건을 모두 맞게 판정했습니다.
- **새 세션 시험**: `/integrity unit` 실행, `reviewer` 호출, `print()` 알림이 작동했습니다. 예전에 고친 사진 순서 버그를 복제본에 다시 넣자 `reviewer`가 찾았습니다. 다만 저장소에 그 버그의 이력과 테스트가 있어 참고할 수 있었습니다.
- **한계**: hook은 명령의 글자를 검사하므로 경로를 변수로 조합하거나 파일을 여는 별도 스크립트를 쓰는 우회는 막지 못합니다.

<details><summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- 신규: `.claude/{README.md,settings.json}`, `.claude/hooks/{guard_secrets,check_python}.py`, `.claude/skills/{integrity,peer-review}/SKILL.md`, `.claude/agents/reviewer.md`
- 수정: `tests/system/mcp_contract_test.py`(구조 1에서 `.claude` 하위 폴더 제외, 구조 3~3-3 추가), `tests/system/README.md`, `CLAUDE.md` 3절·5절. `src/` 변경 없음.
- 관련 없는 플러그인 4개(vercel·figma·popow·chrome-devtools-mcp)를 `.claude/settings.json`의 `enabledPlugins`에서 껐습니다. 새 세션 `/context` 기준 시작 토큰 66.1k → 48.2k(약 27% 감소, 플러그인이 모두 연결된 상태 3회·끈 뒤 5회 각각 같은 값). `.claude/` 추가로 늘어난 시작 토큰은 복제본 기준 약 150입니다.

</details>

---

## 2026-12-21 17:17 — README 최신화 · 최소 텍스트 다이어그램 4종 재생성 · 리뷰어 독립 세션 `gemini-4-neon-high` 고정

### 무엇이 문제였나요?
> **한 줄 요약**: 최근 추가된 `/insta` 인스타 게시물 만들기, 반반 6안·단일 터널 2~4장 썸네일·외부 레퍼런스 10건(`discover_thumbnail_refs`), 키워드 보고·제목 이원화가 루트 `README.md`와 다이어그램에 누락되거나 구버전 수치(도구 34/36개, 결정론적 30개)로 남아 있었고, 기존 다이어그램과 오케스트레이션 표에 텍스트가 과도해 한눈에 파악하기 어려웠습니다. 또한 Claude 사용량 한계로 코드 리뷰어를 독립 세션 `gemini-4-neon-high`로 되돌려야 했습니다.

### 어떻게 고쳤나요?
- **리뷰어 전환**: `agents/peer_review/scripts/peer_review.py`의 `PIN_GEMINI_REVIEWER = True`로 고정하고, `CLAUDE.md`·`code_peer_review.md`·`agents/peer_review/scripts/README.md`·`tests/unit/peer_review_test.py`를 동기화했습니다(`--set-claude-exhausted true`로 로컬 상태 파일도 반영).
- **다이어그램 4종 재생성(Nano Banana · 최소 텍스트 · 공식 로고)**:
  - `docs/images/claude-gemini-architecture.png`: 도구 39개·Canva 120초 터널·Instagram 로컬 스테이징까지 반영하고 텍스트를 핵심 키워드로 압축(한글 미세 오탈자 2건 검수·보정).
  - `docs/images/blog-request-workflow.png`: 6단계 카드·Canva 썸네일 3단계·`/insta` 선택 분기를 아이콘+키워드 칩 중심으로 재구성.
  - `docs/images/instagram-post-workflow.png`: `/insta` 5단계 흐름 및 `_insta_ready/` 결과물 다이어그램 신규 제작.
  - `docs/images/agent-orchestration-architecture.png`: 결정론적 도구 **39개 중 33개**로 정정하고 텍스트를 대폭 줄여 직관화.
- **`README.md` & 하위 문서 동기화**: 기존 틀을 유지하면서 `/insta` 설명 보강·그림 삽입, `discover_thumbnail_refs` 추가로 도구 표 **39개** 정합, `구간별 구조 선택 근거`를 3열 간결 표로 재구성, `docs/README.md`·`docs/images/README.md` 동기화.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어**: 독립 세션 **`gemini-4-neon-high`**(`agy acp`, 도구 권한 전면 차단) Plan R1 `APPROVE` · Diff R1 `APPROVE` (blocking 0)
- **Plan R1 nit 반영**: `docs/images/instagram-post-workflow.png` 신규 추가에 맞춰 상위 폴더 `docs/README.md` 목록도 함께 동기화하고, 도구 39개 중 결정론적 도구 33개를 `tools/__init__.py` 기준으로 대조 확정했습니다.
- **Diff R1 nit 반영**: 변경 내역과 리뷰 결과를 `tests/reports/history.md`에 누적 기록했습니다.

### 검증 및 테스트 결과
- **자동 테스트 (`BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --write-report`)**: `ruff` PASS · `peer_review_test` **15/15** · `mcp_contract_test` **23/23** 포함 전체 **PASS 21 / FAIL 0 / SKIP 1**(`--live` 미지정).
- **시각 검수**: 생성된 다이어그램 4종을 직접 열어 로고(Instagram, Canva, Claude, Gemini, Naver, Google Drive, Chrome, YouTube)·가독성·한글 철자 검수를 완료했습니다.

---

## 2026-12-18 17:24 — 인스타 게시물 만들기(`/insta`) 신규 · 리뷰어 독립 세션 Claude Opus 5.5 medium 전환

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 블로그 글을 쓴 장소를 인스타에도 올리려면 사진을 골라 직접 디자인하고 캡션을 다시 써야 했고, 손으로 만든 결과(히카루)는 안쪽 장마다 같은 검은 상자 캡션이 반복돼 AI가 만든 듯 보였습니다. 인스타그램은 웹 임시저장이 없어 블로그처럼 '임시저장까지 자동화'할 수도 없었습니다.

### 어떻게 고쳤나요?
- **로컬 스테이징 설계**: 업로드·로그인 없이 Drive `인스타/<장소(날짜)>/` 사진으로 같은 폴더 `_insta_ready/`에 캐러셀 JPEG·`caption.txt`·`alt_text.txt`·`post.json`·`preview_grid.jpg`를 만듭니다. 다시 만들면 기존본은 `_insta_ready_이전`으로 한 세대 보관합니다.
- **AI 티 줄이기**: 디자인 5종을 최근 3개 게시물과 겹치지 않게 로테이션하고, 후보 3안을 실제 사진 표지로 렌더해 사용자가 고르게 합니다. 안쪽 장은 30~50%만 글자를 넣고 마지막은 저장을 부르는 정보 카드로 둡니다.
- **캡션 규칙**: 해시태그 정확히 5개(상호·지역·카테고리·니치·브랜드, 2025-12 인스타 5개 상한), 본문 해시태그 금지, 협찬 앞 두 줄 표기·'내돈내산' 금지를 코드에서 저장 전에 거부합니다. 캡션은 원칙상 Gemini 작성이지만 현재 사용량 문제로 Claude가 작성해 테스트합니다.
- **렌더 격리**: 네이버 프로필을 쓰지 않는 비영구 headless Chromium으로 렌더하고, 가상 호스트(`https://nbw-render.invalid/`) 외 모든 요청을 abort합니다(CLAUDE.md 5절 유일한 브라우저 예외로 명시).
- **리뷰어 전환**: 사용자 요청으로 `PIN_GEMINI_REVIEWER=False`, 모든 리뷰를 현재 대화와 분리된 독립 세션 Claude Opus 5.5 medium으로 받습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어**: 독립 세션 **Claude Opus 5.5 medium**(도구 비활성·세션 비저장) Plan R1 `REVISE` → Plan R2 `APPROVE`(~$0.33) · Diff R1 `APPROVE`(~107k 캐시 생성 + 4.8k 출력 tok, ~$0.95, blocking 0)
- **Plan R1 계층 위반 지적(반영)**: 처음에는 인스타 로직을 `naver_blog_writer/instagram/` 최상위 패키지로 두려 했으나, `tools → core → common` 계층 규칙과 맞지 않는다는 지적을 받아 `core/instagram/`으로 옮겼습니다.
- **Plan R1 외부 읽기 9종 위반 지적(반박)**: '인스타 디자인 트렌드' 웹 리서치는 기존 `/research` 외부 웹 리서치 노트 패턴과 같고 `READ_OTHER_BLOGS=false`면 생략되며 인스타그램 사이트는 수집하지 않으므로, 새 외부 읽기 경로가 아니라고 근거를 제시해 R2에서 수용됐습니다.
- **Diff R1 nit 5건 중 반영 2건**: `history.md` 기록과 루트 `README.md`의 `/insta` 사용법·도구 39개 동기화. 진행률 보고(20장 렌더 약 20초로 80초 한도 이내)·preview 512px(디자인 판독용 단일 이미지라 1024 예외 해당)·블로그 목록의 `_insta_ready` 노출(변경 전부터 있던 동작)은 근거를 두고 보류했습니다.
- **구현 중 자체 발견 1건**: 통합 테스트에서 `render_instagram_post`가 `plan_instagram_post`가 돌려준 사진 이름(`IMG_000.jpg`)을 받지 못하는 문제를 발견해, `staging.photo_in_folder()`가 파일 이름만 주면 글 폴더 안에서 찾도록 고쳤습니다(경로 구분자가 있으면 기존처럼 `check_allowed` + 같은 폴더 검증).

### 검증 및 테스트 결과
- **자동 테스트 (`run_integrity.py --write-report`)**: `ruff` PASS · 신규 `instagram_test` **54/54** · 신규 `instagram_render_test` **21/21**(실제 Chromium 렌더·EXIF/GPS 제거·주입 외부 요청 2건 차단) · `peer_review_test` **15/15** · `mcp_contract_test` **23/23**(39개 도구·4개 프롬프트·신규 폴더 README) · `telemetry_test` **9/9**(full 39/4 · blog 34/3) · 전체 **PASS 21 / FAIL 0 / SKIP 1**(`--live` 미지정). 기존 블로그 스위트 전부 무변경 통과.
- **Mock 한계**: 단색 합성 사진으로 검증했으므로 실제 사진 디자인 체감·캡션 톤·휴대폰 업로드는 [`latest_report.md`](./latest_report.md) L4 체크리스트(D절)에서 확인합니다.

<details>
<summary>기술 상세 보기 (변경 파일)</summary>

- 신규: `src/naver_blog_writer/core/instagram/{__init__,styles,caption,render,staging}.py`, `core/instagram/README.md`, `core/instagram/fonts/{Pretendard-*.woff2,LICENSE-Pretendard.txt,README.md}`, `src/naver_blog_writer/tools/instagram/{__init__,plan_instagram_post,render_instagram_post}.py`, `tools/instagram/README.md`, `src/naver_blog_writer/prompts/insta.py`, `style/instagram_style.md`, `tests/unit/instagram_test.py`, `tests/integration/instagram_render_test.py`
- 수정: `agents/peer_review/scripts/peer_review.py`, `agents/peer_review/code_peer_review.md`, `agents/peer_review/scripts/README.md`, `src/naver_blog_writer/common/folders.py`, `common/README.md`, `config.py`, `server.py`, `prompts/{__init__,write}.py`, `prompts/README.md`, `tools/__init__.py`, `tools/README.md`, `core/README.md`, `src/naver_blog_writer/README.md`, `style/README.md`, `CLAUDE.md`, `README.md`, `tests/run_integrity.py`, `tests/unit/{peer_review_test,telemetry_test}.py`, `tests/integration/gemini_writer_test.py`, `tests/system/mcp_contract_test.py`, `tests/{README,unit/README,integration/README}.md`, `tests/reports/{latest_report,history}.md`

</details>

---

## 2026-12-17 03:16 — 네이버 키워드·AI 브리핑 결과 보고 강화 & 협찬/비협찬 제목 전략 이원화 (`sponsored_keywords` vs `organic_hook`)

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 네이버 검색 키워드 10~15개를 미리 조사하는 엔진은 이미 있었지만, ① 조사한 키워드·검색 결과·AI 브리핑 결과를 사용자에게 표로 보여 주지 않고 내부에서만 소비했고, ② 협찬 글과 일반 글을 구분하지 않고 모든 제목 뒤에 "사람들이 읽을 만한 후킹 문장"을 강제해, 검색 키워드 조합만으로 상위노출을 노려야 하는 협찬 글(`밤의한잔`·`노말키친`·`시애틀커피` 실제 수정 제목)과 정면으로 충돌했습니다. 또 3단 파이프(`|`) 제목을 파싱할 때 두 번째 `|`에서 끊지 못하는 숨은 정규식 버그도 있었습니다.

### 어떻게 고쳤나요?
- **검색 결과·AI 브리핑 사용자 보고 리포트(`report_markdown`) 및 추천 키워드 산출**:
  - `core/analysis/search_keywords.py`에 완료 키워드(`analyzed_keywords`) vs 차단·오류 미검색 키워드(`unsearched_keywords`), 캐시 적중 여부(`from_cache`), 상단 블로그 노출·AI 브리핑·연관어·앞배치 어순을 조합한 `recommended_title_keywords`(상한 8개), 그리고 ① 검색 키워드 목록 · ② 키워드별 검색 결과 표 · ③ AI 브리핑 분석 결과 · ④ 추천 키워드를 한 번에 담은 `report_markdown`을 추가했습니다.
  - 내부 `evidence` 부착 시(`sanitize_for_evidence`)에는 `report_markdown`을 제외해 기존 25KiB 바이트 상한을 그대로 유지하고, 완료 안내 문구도 공용 헬퍼 `next_report_instruction()`으로 일원화했습니다.
- **협찬 vs 비협찬 제목 전략 이원화 + 비협찬 실경험 되묻기**:
  - **협찬·체험단 글 (`is_sponsored=True`, `title_mode="sponsored_keywords"`)**: 서술형 후킹 문구 없이 `(이모지) <분류>.zip | <메인 키워드+상호> | <업체·검증 키워드 조합>` 3단 파이프 순수 검색 키워드 조합으로 구성하며, 부록 C(`youtube_guide.md`)의 후킹/질문형 제목 규칙보다 우선하도록 정리했습니다.
  - **일반(비협찬) 글 (`title_mode="organic_hook"`)**: 앞쪽에 `recommended_title_keywords`를 충분히 배치하고, `search_keywords` 보고 직후(토의 전) 사용자에게 실제 경험·이득을 되물어(`user_updates` 반영) 뒤쪽 후킹을 완성하도록 워크플로우와 지침 전체(`default.md`·`writing_rules.py`·`editorial_council.py`·`writing_packet.py`·`prompts/write.py`·`server.py`·`CLAUDE.md`)를 동기화했습니다. (`server.INSTRUCTIONS` 10,000자 토큰 예산도 중복 정리로 준수.)
- **3단 파이프 파서 버그 수정 및 트랙별 린트 분기**:
  - `core/writing/formatting.py`의 `infer_keyword()`가 반각/전각 파이프(`[|｜]`)에서 정확히 첫 구간만 추출하도록 고쳤고, `lint(..., is_sponsored=False)`에서 협찬 트랙 3단 파이프 권장 + `TITLE_HOOK_TAIL`(상호명 `'카페이유'` 오탐 방지) 서술형 후킹 경미 경고를 추가해 `draft_review.py`·`write_post.py`에 연결했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어 & 토큰 실측**: 독립 세션 **`gemini-4-neon-high`** Plan 1R `REVISE`(~13,792 tok, 106s) → Plan 2R `APPROVE`(~11,695 tok, 19s) · Diff 1R `REVISE`(~50,861 tok, 72s) → Diff 2R `APPROVE`(~51,068 tok, 14s · 지적 0건 · 클로드 사용량 **0**)
- **Plan 1R에서 사전 차단한 설계 누락·엣지 케이스 3건**:
  1. **`tools/writing/` MCP 도구 진입점·계약 누락**: `DiscussionProposal`·`Brief`에 `is_sponsored`를 추가하면서 `discuss_post_plan`·`prepare_writing_packet` docstring과 `mcp_contract_test` 스키마 검증을 함께 연결하지 않으면 실환경에서 죽은 필드가 될 위험을 차단했습니다.
  2. **`TITLE_HOOK_TAIL` 상호명 오탐 방지 및 차단 시 미검색 키워드 분리**: 단독 `'이유'` 대신 서술 문맥으로 좁혀 `'카페이유'` 오탐을 막고, CAPTCHA/429 조기 중단 시 `analyzed_keywords`와 `unsearched_keywords`를 분리 표기하도록 보강했습니다.
- **Diff 1R에서 포착한 실사용 경계 버그 1건 + 중복 정리 1건**:
  1. **`_recommend_title_keywords()` 상한 초과 경계 버그 (`search_keywords.py`)**: 내부 `_add()`가 진입 시 `len(out) >= limit`를 검사하지 않아 실제 10~15개 키워드 배치에서 8개 상한 도달 후에도 후속 호출마다 1개씩 더 추가(최대 11개)되고 하위 단일 토큰(`lead_tokens`)이 누수되는 버그를 포착했습니다. 진입 선검사 추가 및 9+2+2+2 후보 경계 테스트(`len == 8` 및 미누수 검증)로 즉시 해결했습니다.
  2. **`next` 안내 문구 중복 일원화 및 `출처 블로그 1/2건` 회귀 검증**: `SearchJob.snapshot()`과 `tools/blog/search_keywords.py`의 중복 문구를 `next_report_instruction()` 공용 헬퍼로 통합하고 `report_markdown` 출처 건수 검증을 추가했습니다.

### 검증 및 테스트 결과
- **자동 테스트 (`run_integrity.py --write-report`)**: `ruff` PASS · `formatting_test` **99/99** · `search_keywords_test` **19/19** · `search_keywords_flow_test` **9/9** · `gemini_writer_test` **9/9** · `mcp_contract_test` **23/23** · `telemetry_test` **9/9** · 기존 13종 포함 전체 V-모델 **PASS 19 / FAIL 0 / SKIP 1** (`--live` 미지정).
- **Mock 한계**: 실제 Claude Desktop 대화에서 `search_keywords` 보고 표 출력, 협찬 `is_sponsored=True` 자동 전달, 비협찬 실경험 되묻기 흐름의 자연스러움은 [`latest_report.md`](./latest_report.md) L4 체크리스트(C절)에서 최종 확인합니다.

<details>
<summary>기술 상세 보기 (변경 파일)</summary>

- 수정: `src/naver_blog_writer/core/analysis/search_keywords.py`, `src/naver_blog_writer/core/analysis/README.md`, `src/naver_blog_writer/core/writing/formatting.py`, `src/naver_blog_writer/core/writing/draft_review.py`, `src/naver_blog_writer/core/writing/editorial_council.py`, `src/naver_blog_writer/core/writing/writing_packet.py`, `src/naver_blog_writer/core/writing/writing_rules.py`, `src/naver_blog_writer/core/writing/style.py`, `src/naver_blog_writer/core/writing/README.md`, `src/naver_blog_writer/tools/blog/search_keywords.py`, `src/naver_blog_writer/tools/blog/search_keywords_status.py`, `src/naver_blog_writer/tools/blog/write_post.py`, `src/naver_blog_writer/tools/writing/discuss_post_plan.py`, `src/naver_blog_writer/tools/writing/prepare_writing_packet.py`, `src/naver_blog_writer/tools/writing/README.md`, `src/naver_blog_writer/prompts/write.py`, `src/naver_blog_writer/server.py`, `style/default.md`, `agents/writing_discussion/write_method_discussion.md`, `CLAUDE.md`, `tests/unit/formatting_test.py`, `tests/unit/search_keywords_test.py`, `tests/integration/search_keywords_flow_test.py`, `tests/integration/gemini_writer_test.py`, `tests/system/mcp_contract_test.py`, `tests/reports/latest_report.md`, `tests/reports/history.md`

</details>

---

## 2026-12-17 00:55 — 썸네일 모듈 리팩토링 · 반반(3+3) 역동/다중사진 6안 · 2~4장 개별 에셋 업로드 · 외부 10개 레퍼런스 검색 및 `'썸네일 예시'` 저장

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 기존 썸네일 1단계 6안은 비슷한 단일 사진 하단 그라데이션 5개 + 분할 1개에 치우쳐 글씨 위치만 다르고 이모지·스티커 같은 역동성이 부족했습니다. 또 2단계에서는 서버가 사진 여러 장을 1장으로 미리 합쳐 올려 Canva 안에서 사진별 위치·크롭을 고치기 어려웠고, 2,691줄 단일 `thumbnail.py`가 비대해져 새 기능 추가 시 결합도가 높아지는 구조였습니다.

### 어떻게 고쳤나요?
- **책임별 모듈 리팩토링 (`CLAUDE.md` §4 계층 준수)**:
  - `common/net_guard.py`: `sponsor_banner.py` · `thumbnail.py` · `thumbnail_refs.py`가 공유하는 공용 SSRF+NAT64(`64:ff9b::/96`)·리다이렉트 매 홉 재검증·5MiB 청크 스트리밍·원자 저장 모듈을 분리했습니다(기존 monkeypatch 테스트 호환 유지).
  - `core/writing/thumbnail_styles.py` · `thumbnail_render.py` · `thumbnail.py`: 2,691줄 단일 파일을 카탈로그/추천(35종) · Pillow 렌더러(좌우/상하 2분할, 폴라로이드 겹침, macOS 컬러 이모지 고정 스트라이크 + 벡터 폴백, 테이프/스탬프/말풍선 꼬리/화살표/별점, 6안 및 10안 시트) · 기획/터널 파사드로 깔끔하게 분리했습니다.
- **반반(3+3) 아키타입 분산 6안 & 2~4장 개별 에셋 업로드**:
  - 폴더 사진이 2장 이상이면 기존 선호 3안 + 역동·이모지/조합 3안(서로 다른 다중사진 레이아웃 2~3안 강제 + 아키타입 중복 차단)으로 6안을 구성합니다.
  - 2단계에서 사용자가 마음에 드는 번호(1~3개)를 고르면 `OneShotImageServer`가 단일 `cloudflared` 터널 안에서 **사진마다 독립된 192비트 난수 경로와 독립 5회 GET 쿼터**로 대표+보조 사진 2~4장을 개별 원본 에셋(`upload_assets`)으로 서빙하고, Canva 브리프에 텍스트·이모지·스티커·개별 사진 분리 레이어 지침을 명시합니다.
- **재추천 시 웹 썸네일 레퍼런스 10개 검색 & 구글 드라이브 `'썸네일 예시'` 자동 저장**:
  - `core/analysis/thumbnail_refs.py` · `tools/blog/discover_thumbnail_refs.py`(37번째 도구)를 추가해 네이버 검색 SERP(타인 본문 미열람 · `READ_OTHER_BLOGS=false` 생략 · CAPTCHA 즉시 중단 · 25초 예산 · Pillow 재인코딩)에서 10개 썸네일 예시를 수집해 5×2 비교 시트를 macOS 미리보기로 띄웁니다.
  - 사용자가 번호를 선택하면 macOS NFD/NFC 정규화로 구글 드라이브 `'썸네일 예시'` 폴더를 찾아 다음 순번(`55_<주제>_<해시>.jpg`)으로 원자 저장하고 512px 이미지를 Claude에 반환해 그 구도대로 내 사진·문구로 Canva에 제작합니다(`reference_image_path`는 터널 업로드 원천 차단).

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어 & 토큰 실측**: 독립 세션 **`gemini-4-neon-high`** Plan 1R `REVISE`(~14,866 tok, 89s) → Plan 2R `APPROVE`(~14,588 tok, 23s) · Diff 1R `REVISE`(~94,899 tok, 74s) → Diff 2R `REVISE`(~89,475 tok, 84s, 지적 결함 1건 + Nit 2건 전부 즉시 반영 후 전체 19종 재통과 · 클로드 사용량 **0**)
- **Plan 1R에서 코딩 전 사전 차단한 핵심 설계 결함 4건 + 단순화 2건**:
  1. **다중 경로 터널 보안·쿼터·`reference_image_path` 차단**: 경로별 독립 192비트 난수 토큰과 경로별 독립 5회 GET 쿼터를 적용하고 `reference_image_path`는 터널 라우트에 절대 등록하지 못하도록 원천 분리.
  2. **리다이렉트 SSRF·스트리밍 5MiB·monkeypatch 호환·25초 상한**: `common/net_guard.py`에 매 홉 SSRF 재검증 + 64KiB 스트리밍 상한 + 콜백 주입(`resolve_fn`, `forbidden_ip_fn`) 구현.
  3. **macOS NFD/NFC 폴더명 정규화 & 파일명 정제**: `'썸네일 예시'` 폴더 탐색과 기존 순번 스캔에 NFC 정규화 적용, `<주제>` 경로 문자(`/`, `..`) 제거.
  4. **`writing_rules.py` 및 `CLAUDE.md` §5 ⑨ 동기화 + `custom_refs.json` 제거**: 쓰기 전용 데드 상태 제거 및 구글 드라이브 `'썸네일 예시'` 단일 저장소 유지.
- **Diff 1R·2R에서 포착한 실사용 런타임 버그 2건(즉시 수정·회귀 테스트 추가)**:
  1. **Diff 1R — `_tunnel_source_key`의 `sorted()`로 인한 보조 사진 순서 뒤바뀜 버그 (`thumbnail.py`)**: `[B, A]` 순서 재호출 시 기존 `[A, B]` 터널을 재사용해 `filename`과 실제 서빙 바이트가 뒤바뀔 수 있던 문제를 `sorted()` 제거(순서 보존) + `use_composed`/`use_individual`/`single` 3분기 1:1 일치 + `find_cloudflared`의 `os.access(X_OK)` 복원으로 해결(`thumbnail_flow_test` 4-1 회귀 추가).
  2. **Diff 2R — `_collect_clean_images_sync`의 조기 종료 미취소 및 `TimeoutError` 미처리 버그 (`thumbnail_refs.py`)**: `with ThreadPoolExecutor` 종료 시 10장 확보 후에도 잔여 20여 건 완료까지 대기하고, 느린 호스트로 `as_completed` 타임아웃 시 확보된 썸네일까지 전부 버려지던 문제를 `stop_ev` + `except TimeoutError` 확보분 반환 + `finally`의 `cancel()`/`shutdown(wait=False, cancel_futures=True)`로 해결하고 `thumbnail_refs_test` 6번 회귀 테스트를 추가. (`build_canva_briefs`의 `reference_image_name` 다중 사진 수 반영도 함께 보완.)

### 검증 및 테스트 결과
- **자동 테스트 (`run_integrity.py --write-report`)**: `ruff` PASS · `thumbnail_test` **22/22** · `thumbnail_flow_test` **21/21** · `thumbnail_refs_test` **6/6** · `telemetry_test` **9/9** · `mcp_contract_test` **22/22** · 기존 14종 포함 전체 V-모델 **PASS 19 / FAIL 0 / SKIP 1** (`--live` 미지정).
- **Mock 한계**: 실제 네이버 이미지 검색 SERP 품질·CAPTCHA 미발생 여부 및 실제 Canva MCP의 2~4장 개별 에셋 배치 품질은 [`latest_report.md`](./latest_report.md) L4 체크리스트에서 최종 확인합니다.

<details>
<summary>기술 상세 보기 (변경 파일)</summary>

- 신규: `src/naver_blog_writer/common/net_guard.py`, `src/naver_blog_writer/core/writing/thumbnail_styles.py`, `src/naver_blog_writer/core/writing/thumbnail_render.py`, `src/naver_blog_writer/core/analysis/thumbnail_refs.py`, `src/naver_blog_writer/tools/blog/discover_thumbnail_refs.py`, `tests/integration/thumbnail_refs_test.py`
- 수정: `src/naver_blog_writer/config.py`, `src/naver_blog_writer/core/analysis/sponsor_banner.py`, `src/naver_blog_writer/core/writing/thumbnail.py`, `src/naver_blog_writer/core/writing/writing_rules.py`, `src/naver_blog_writer/tools/blog/plan_thumbnail.py`, `src/naver_blog_writer/tools/__init__.py`, `src/naver_blog_writer/server.py`, `src/naver_blog_writer/prompts/write.py`, `style/default.md`, `CLAUDE.md`, 각 폴더 `README.md`, `tests/unit/thumbnail_test.py`, `tests/unit/telemetry_test.py`, `tests/integration/thumbnail_flow_test.py`, `tests/integration/gemini_writer_test.py`, `tests/system/mcp_contract_test.py`, `tests/run_integrity.py`, `tests/reports/latest_report.md`, `tests/reports/history.md`

</details>

---

## 2026-12-17 00:08 — 상호 코드 리뷰어 기본값을 코드 수준에서 독립 세션 `gemini-4-neon-high`로 고정 (`PIN_GEMINI_REVIEWER=True`)

### 무엇이 문제였나요?
- 기존 `peer_review.py`의 코드 기본값은 `claude_quota_exhausted = False`(기본 Claude Opus 5.5)였고, 규약 문서에도 *"클로드 사용량이 돌아왔다고 알리면 `--set-claude-exhausted false`로 복귀"*하도록 적혀 있어, 별도 지시 없이도 리뷰에 클로드 사용량이 다시 소모되는 구조였습니다.

### 어떻게 고쳤나요?
- `agents/peer_review/scripts/peer_review.py`에 코드 상수 `PIN_GEMINI_REVIEWER = True`를 추가해, 상태 파일이 없는 새 환경에서도 기본 리뷰어가 현재 대화와 완전히 분리된 독립 세션 `gemini-4-neon-high`로 고정되도록 바꿨습니다(`--reviewer auto` 및 `--reviewer claude` 모두 `gemini-4-neon-high`로 자동 라우팅).
- 로컬 상태 파일(`~/.naver-blog-writer/peer_review_mode.json`)도 `--set-claude-exhausted true`로 동기화하고, `CLAUDE.md`와 `agents/peer_review/code_peer_review.md`에 *"사용자가 클로드 전환을 명시 요청하기 전까지 독립 세션 `gemini-4-neon-high` 고정"* 규칙을 반영했습니다.
- `tests/unit/peer_review_test.py`에 코드 기본값 고정 검증(0번 항목)을 추가해 15개 항목 모두 통과했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어 & 토큰 실측**: 독립 세션 **`gemini-4-neon-high`** Diff 1R **`APPROVE`**(추정 입력 ~18,581 / 출력 ~133 tok, 39s, 클로드 사용량 **0** · `routed_reason="claude_quota_exhausted_pinned_neon_high"`)
- 특이 결함 없음(`blocking=[]`, `simplifications=[]`, `nits=[]`).

### 검증 및 테스트 결과
- `ruff` PASS · L1 단위 테스트 7종(`peer_review_test` **15/15 통과**) · L3 `mcp_contract_test` **21/21 통과**.
- `--reviewer auto` 실호출에서 `reviewer="gemini"`, `model="gemini-4-neon-high"`, `routed_reason="claude_quota_exhausted_pinned_neon_high"` 동작 확인(클로드 사용량 **0**).

<details>
<summary>기술 상세 보기 (변경 파일)</summary>

- 수정: `agents/peer_review/scripts/peer_review.py`, `CLAUDE.md`, `agents/peer_review/code_peer_review.md`, `agents/peer_review/scripts/README.md`, `tests/unit/peer_review_test.py`, `tests/reports/latest_report.md`, `tests/reports/history.md`

</details>

---

## 2026-12-16 20:59 — `cloudflared` 일회용 터널 도달성 미검증 성공 반환 및 좀비 터널 맹목 재사용 수정

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: Claude Desktop에서 Canva 썸네일 제작을 3번 연속 시도했지만 Canva가 매번 맥의 사진 주소에서 파일을 내려받지 못하고 멈췄습니다. `server.log`와 실제 DNS를 측정해 보니 **외부 Cloudflare 퀵 터널 DNS 장애(`NXDOMAIN`)** 상황에서 우리 코드의 **오류 은폐(침묵 성공) + 좀비 자원 맹목 재사용** 2가지 버그가 겹쳐 정상 폴백(`manual_drag`)을 막고 있었습니다.

1. **실측으로 확인한 외부 원인**: `cloudflared`가 `*.trycloudflare.com` 주소를 발급하고 엣지(`icn05`/`icn01`) 연결까지 맺었지만, Cloudflare 권한 DNS(`kevin.ns.cloudflare.com`)가 10초 뒤에도 Google `8.8.8.8`·Cloudflare `1.1.1.1` 양쪽에 `Status=3 (NXDOMAIN)`만 응답해 외부에서 아예 접속할 수 없는 상태였습니다.
2. **버그 1 — 도달 실패 시 침묵 성공 반환 (`thumbnail.py` `_start_cloudflared`)**: `server.log` 기준 `20:41:35→20:42:12`(36.5초) 동안 `HEAD 200` 확인이 **0건**으로 타임아웃됐는데도 예외를 던지지 않고 마지막 `return base_url`로 **죽은 주소를 성공처럼 반환**했습니다.
3. **버그 2 — 좀비 터널 맹목 재사용 (`thumbnail.py` `start_oneshot_photo_tunnel_sync`)**: Canva가 내려받기에 실패해 재시도(`20:42:30`, `20:44:15`)했을 때 `refresh_ttl()`이 프로세스가 살아 있는지만 보고 실제 `HEAD 200` 연결 확인 없이 **2ms 만에 같은 죽은 주소를 `"재사용"`으로 반복 반환**했습니다.

### 어떻게 고쳤나요?
- **공용 `HEAD` 도달성 확인 헬퍼 추출 (`_probe_tunnel_head`)**: GET 쿼터(최대 5회)를 전혀 소모하지 않는 `HEAD` 200 확인 함수를 뽑아 시작 루프와 재사용 분기 양쪽에서 공유했습니다.
- **실패를 숨기지 않고 즉시 폴백(`_start_cloudflared`)**: 초기 DNS 유예(`TUNNEL_DNS_PROPAGATION_SEC`) 후 DoH와 `HEAD` 프로브를 돌리되, 제한 시간 내 `HEAD 200`을 받지 못하면 죽은 URL을 반환하지 않고 `RuntimeError`를 발생시켜 즉시 프로세스를 정리하고 기존 **`manual_drag` 폴백**(Canva 디자인 틀 먼저 생성 + 사진 드래그 안내)으로 전환되게 고쳤습니다. 프로브 도중 `cloudflared` 프로세스가 죽으면 남은 시간을 기다리지 않고 즉시 탈출합니다.
- **재사용 전 실제 도달성 확인 (`start_oneshot_photo_tunnel_sync`)**: `refresh_ttl()`로 쿼터를 초기화한 직후 `_probe_tunnel_head()`로 실제 `HEAD 200`을 확인하고, 응답이 없으면 좀비 터널을 즉시 닫고 새 터널을 생성(실패 시 `manual_drag`)하도록 수정했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어 & 토큰 실측**: **Claude Opus 5.5** Plan 1R `APPROVE`(in 2 / cache_create 19,883 / out 1,447 tok, \$0.188) · Diff 1R `APPROVE`(in 2 / cache_create 49,818 / out 1,486 tok, \$0.429)
- Plan/Diff 1R 모두 차단 결함 0건으로 승인되었으며, 리뷰어가 짚은 단순화·테스트 정밀화 3건을 즉시 반영했습니다:
  1. `_probe_tunnel_head()`를 불필요한 옵션 없이 기존 `HEAD` 루프 로직만 추출해 단순하게 유지하고, 재사용 실패 분기의 중복 `close_active_tunnel()` 호출 1줄을 정리.
  2. `HEAD` 프로브가 최대 5회 `GET` 쿼터를 소모하지 않음을 `OneShotImageServer.do_HEAD`와 `refresh_ttl()` 호출 순서로 재확인하고, 실제 Cloudflare `NXDOMAIN` 상황은 Mock 경계임을 [`latest_report.md`](./latest_report.md) L4 체크리스트에 명시.
  3. 4-3 회귀 테스트에서 `start_timeout_sec` 덮어쓰기 안전화 및 폴백 사유(`"도달 확인 실패"`) 문자열 검증을 추가해 무관한 예외로 우연히 통과할 여지를 차단.

### 검증 및 테스트 결과
- **Failure-First 회귀 검증**: `thumbnail_flow_test` 4-2(좀비 터널 맹목 재사용 차단)·4-3(`HEAD` 도달 실패 시 `manual_drag` 폴백 + 프로세스 정리) 2건 추가 → 수정 전 17/19 FAIL 확인 → 수정 후 **19/19 PASS**.
- **전체 V-모델 무결성 테스트 (`run_integrity.py --write-report`)**: **PASS 18 / FAIL 0 / SKIP 1** (`ruff` · L1 7종 · L2 8종 · L3 계약 21/21 · 픽스처 18/18).
- **Mock 한계**: 실제 `trycloudflare.com` DNS 장애/복구 환경에서의 Claude Desktop `manual_drag` 전환 및 정상 자동 업로드는 [`latest_report.md`](./latest_report.md) L4 체크리스트에서 최종 확인합니다.

<details>
<summary>기술 상세 보기 (변경 파일 · 리뷰 토큰 기록)</summary>

- 수정: `src/naver_blog_writer/core/writing/thumbnail.py`, `tests/integration/thumbnail_flow_test.py`, `tests/reports/latest_report.md`, `tests/reports/history.md`
- 리뷰어(`claude-opus-5-5`): Plan R1 \$0.188 (16s) · Diff R1 \$0.429 (18s)

</details>

---

## 2026-12-16 20:46 — NAT64(`64:ff9b::/96`) 네트워크 강남맛집·Canva SSRF 사설 IP 오탐 수정

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: IPv6/NAT64가 켜진 네트워크(휴대폰 핫스팟·통신사 DNS64 등)에서 정상 공개 사이트인 강남맛집 캠페인 페이지(`https://xn--939au0g4vj8sq.net/cp/?id=2370851`)를 열려고 하자, 서버 내부 SSRF 보안 검사가 **"사설·로컬·메타데이터 주소라 접근 불가"**라며 오탐 차단했습니다.

- **진짜 원인(실환경 DNS 실측)**: macOS의 `socket.getaddrinfo("xn--939au0g4vj8sq.net", 443)`는 정상 공인 IPv4(`222.239.248.179`)뿐 아니라, IPv4 주소를 IPv6 형식으로 감싼 **NAT64 합성 주소(`64:ff9b::deef:f8b3`)**도 함께 돌려줍니다. 쉽게 말해 정상 외부 주소에 "IPv6 번역 봉투(`64:ff9b::/96`)"가 씌워져 온 셈인데, Python 표준 `ipaddress` 모듈이 이 번역 봉투 대역 전체를 `is_reserved=True`(예약 대역)로 표시하기 때문에 기존 `_is_forbidden_ip()`가 봉투 안의 실제 주소를 열어 보지 않고 곧장 사설/예약 주소로 차단했습니다. 같은 로직을 쓰는 Canva 썸네일 다운로드(`thumbnail.py`)도 동일한 오탐 위험이 있었습니다.

### 어떻게 고쳤나요?
- **봉투를 열어 실제 IPv4를 검사(언래핑 + `not is_global` 강화)**: `sponsor_banner.py`와 `thumbnail.py`의 `_is_forbidden_ip()`에서 IPv6 주소가 RFC 6052 공인 NAT64 대역(`64:ff9b::/96`)이거나 IPv4-mapped(`::ffff:0:0/96`)이면 **하위 32비트 내장 IPv4를 꺼내서** 다시 검사하도록 고쳤습니다.
  - 정상 공인 IPv4를 감싼 주소(`64:ff9b::deef:f8b3` → `222.239.248.179`)는 **허용**합니다.
  - 반대로 공격자가 NAT64 봉투 안에 루프백(`64:ff9b::7f00:1`), 클라우드 메타데이터(`64:ff9b::a9fe:a9fe`), 사설망(`64:ff9b::a00:1`), 통신사 공유 대역 CGNAT(`64:ff9b::6440:1`, `100.64.0.1`)을 숨겨 넣거나 로컬 전용 NAT64(`64:ff9b:1::/48`)를 쓰면 **`not addr.is_global`** 조건까지 더해져 모두 **차단**합니다.
  - 차단 시 원인을 바로 추적할 수 있도록 쿼리 없이 `host`·`ip`만 경고 로그로 남깁니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어 & 토큰 실측**: **Claude Opus 5.5** (`--set-claude-exhausted false` 복귀) Plan 1R `APPROVE`(in 2 / cache_create 20,754 / out 1,856 tok, \$0.203) · Diff 1R `REVISE`(in 2 / cache_create 27,244 / out 2,640 tok, \$0.271) → Diff 2R `APPROVE`(in 2 / cache_create 41,866 / out 1,011 tok, \$0.355)
- **코드 보안 로직**: Plan 1R에서 6to4(`2002::/16`)의 Python 버전별(3.10~3.11 vs 3.12.4+) 판정 차이와 차단 로그 쿼리 제외 지침을 반영해 코드 구현 자체는 Diff 1R에서 결함 0건으로 검증됐습니다.
- **Diff 1R `blocking` 1건 (절차 누락 포착)**: 코드·테스트만 먼저 Diff 리뷰에 올리고 `tests/reports/history.md`와 `tests/reports/latest_report.md`의 Mock 한계·L4 체크리스트를 함께 갱신하지 않은 점을 정확히 지적받아, 두 리포트에 실환경 장애 원인·Failure-First 기록·Mock 한계(`_resolve_host_ips` 패치 경계)·L4 체크 항목을 반영하고 `thumbnail.py` NAT64 분기 주석(Nit)까지 보완한 뒤 Diff 2R을 통과했습니다.

### 검증 및 테스트 결과
- **Failure-First 회귀 검증**: 수정 전 `thumbnail_test`(`64:ff9b::6812:a14`·`100.64.0.1` FAIL) 및 `mcp_contract_test` 불변식 2-2 FAIL 확인 → 수정 후 `thumbnail_test` **22/22 PASS**, `sponsor_banner_test` **57/57 PASS**, `mcp_contract_test` **21/21 PASS**.
- **전체 V-모델 무결성 테스트 (`run_integrity.py --write-report`)**: **PASS 18 / FAIL 0 / SKIP 1** (`ruff` · L1 7종 · L2 8종 · L3 계약 21/21 · 픽스처 18/18).
- **실환경 DNS 검증**: 현재 NAT64 맥 환경에서 `sponsor_banner.validate_external_url_sync("https://xn--939au0g4vj8sq.net/cp/?id=2370851")` 정상 통과 확인.
- **Mock 한계**: 자동 테스트는 `_resolve_host_ips` 패치로 NAT64/IPv4-mapped를 검증했으므로, 실제 NAT64 네트워크에서 Claude Desktop `fetch_sponsor_banner` → Chrome 페이지 진입·배너 추출 end-to-end는 [`latest_report.md`](./latest_report.md) L4 체크리스트에서 최종 확인합니다.
- **완료 아카이브된 L4 항목**: 직전 `2026-12-14` `밤의한잔` v2 풀 파이프라인 실포스팅으로 검증 완료된 `[x]` 항목(500자 토의 폴백 해소·SERP 판세 제목 반영·`PHOTO_NARRATION` 인테리어 오탐 0건)을 아카이브 반영.

<details>
<summary>기술 상세 보기 (변경 파일 · 리뷰 토큰 기록)</summary>

- 수정: `src/naver_blog_writer/core/analysis/sponsor_banner.py`, `src/naver_blog_writer/core/writing/thumbnail.py`, `tests/unit/thumbnail_test.py`, `tests/integration/sponsor_banner_test.py`, `tests/system/mcp_contract_test.py`, `tests/reports/latest_report.md`, `tests/reports/history.md`
- 리뷰어(`claude-opus-5-5`): Plan R1 \$0.203 (22s) · Diff R1 \$0.271 (28s) · Diff R2 \$0.355 (12s)

</details>

---

## 2026-12-14 16:19 — 실사용(`밤의한잔`) 발견 3대 구조 버그 수정 (토의 500자 폴백·SERP 판세 제목 반영·인테리어 린트 오탐)

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: `밤의한잔(26.12.11)` 실제 협찬 포스팅을 처음부터 임시저장까지 끝까지 실행한 결과, 직전 5대 수정 사항은 연쇄 오류 0건으로 모두 정상 통과(L4 B-1 완료)했지만 **별개의 실사용 구조 문제 3건**이 드러났습니다.

1. **마케팅 토의 500자 제한 폴백 버그 (`editorial_council.py`)**: 서술형 토의 필드(`photo_layout_advice`, `keyword_and_title`, `critique`, `direction` 등)까지 짧은 식별자용 `Short(max_length=500)`로 묶어 두어, 사진 31장의 상세 배치 조언을 500자 넘게 적은 Gemini 정상 응답이 `ValidationError` → `status="failed"`로 폴백되면서 **핵심 마케팅·제목 토의 자체가 생략**됐습니다.
2. **네이버 SERP 판세의 제목 반영 누락 (`search_keywords.py` · `editorial_council.py`)**: `keyword_scorecard` 안에 통합검색 첫 화면 블로그 노출 여부(`top_section_has_blog`)·최신 7일 비중(`recent_7d_in_top10`)·클립 전용 여부가 이미 수집돼 있었으나, 요약 최상단에 정렬 분류되지 않아 *"실제로 블로그가 상단에 꽂히는 키워드(`일산 크리스마스 술집` 9/10, `일산 연말 모임 술집` 8/10, `정발산 술집` 7/10)"*가 제목 설계에서 빠지기 쉬웠습니다.
3. **`PHOTO_NARRATION` 인테리어 사실 묘사 경미 오탐 (`formatting.py`)**: `META_LINE` 치명 오탐은 사라졌으나, 별도 경미 린트 `PHOTO_NARRATION`이 문맥 없이 `놓여`·`모양`을 잡아 `"바 테이블 6석이 나란히 놓여 있어요"`, `"창가 쪽 유리에는 초승달 모양의"`, `"캠핑 의자가 놓여 있고"`를 음식 생김새 해설로 경미 경고했습니다.

### 어떻게 고쳤나요?
- **식별자(`Short` 500자) vs 서술형 토의(`CouncilText` 2,000자) 분리 (`editorial_council.py`)**: 키워드·ID는 `Short(500)`를 유지하고, `CouncilFeedback`·`AgreedPlan`·`RevisionFix/Keep`·`YoutubeStrategyFeedback`의 모든 서술형 필드는 `CouncilText(2,000)`로 분리해 정상 상세 전략 응답의 폴백 무산을 차단했습니다. 동시에 프롬프트에 핵심 위주 간결 작성 지침과 `blog_exposed_keywords`·`clip_only_keywords` SERP 판세 반영 지침을 명시했습니다.
- **SERP 판세 결정론적 분류 추가 (`search_keywords.py`)**: 추가 크롤링 없이 기존 `scorecard`에서 `blog_exposed_keywords`(`top_section_has_blog=True`, 최신 7일 비중 내림차순 상위 10개)와 `clip_only_keywords`(`top_section_has_blog=False` + `클립` 상단 노출)를 자동 분류해 최상단 요약과 `rules[0]`에 올리고, `sanitize_for_evidence()`의 25KiB 압축 단계에도 안전하게 편입했습니다.
- **음식 외관 표현과 인테리어 공간 주어 분리 (`formatting.py`)**: `is_photo_narration(line)` 헬퍼를 도입해 고유 음식 외관 표현(`_FOOD_APPEARANCE_STRICT`)은 항상 경고하고, 문맥 의존 표현(`놓여/모양/담겨/올라와/색이`)은 매장·가구·간판·트리 주어(`_SPACE_SUBJECT`)가 같은 줄에 있을 때만 오탐을 제외하도록 구조화했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어 & 토큰 실측**: 독립 세션 **Gemini 4 Neon (High)** Plan 1R `APPROVE`(~12,130 tok) · Diff 1R `APPROVE`(~23,794 tok · Claude 사용량 **0** 소모)
- 차단(`blocking`) 결함은 0건이었으나, 리뷰어가 놓치기 쉬운 **경계 미탐 2건(Nit)**을 정확히 짚어 즉시 반영했습니다:
  1. **Plan R1 Nit — `_SPACE_SUBJECT`의 `'유리'` 과매칭**: `'유리'` 단독 키워드는 `'유리잔'`, `'유리컵'`, `'유리병'`에도 매칭되어 `"유리잔에 붉은 과실주가 담겨 있어요"` 같은 실제 음료 외관 묘사를 놓칠 수 있었음 → `'유리창|통유리|유리문'`으로 좁히고 회귀 테스트 추가.
  2. **Diff R1 Nit — `_SPACE_SUBJECT`의 `'홀'`·`'트리'` 단음절 과매칭**: 경계 없는 `'홀'`·`'트리'`가 `'홀케이크'`, `'홀그레인'`, `'페이스트리'`에 매칭될 위험을 포착 → `'크리스마스\s*트리|미니\s*트리'`, `'매장\s*홀|홀\s*(?:좌석|테이블|쪽|에는)'`으로 좁히고 `"페이스트리 위에 크림이 올라와 있어요"` 회귀 테스트를 추가해 차단 유지.

### 검증 및 테스트 결과
- **Failure-First 회귀 검증**: `formatting_test` 91/92 FAIL → **92/92 PASS**, `search_keywords_test` 16/18 FAIL → **18/18 PASS**, `gemini_writer_test` 500자 초과 FAIL → **ALL PASS**.
- **전체 V-모델 무결성 테스트 (`run_integrity.py --write-report`)**: **PASS 18 / FAIL 0 / SKIP 1** (`ruff` · L1 7종 · L2 8종 · L3 계약 20/20 · 픽스처 18/18 전부 통과).
- **완료 아카이브된 L4 항목**: `2026-12-14` `밤의한잔(26.12.11)` 전 과정 실포스팅(12키워드 사전 검색·메뉴 가격/영업시간 텍스트화·`badge_text=""` 6안 시트·102문장 검증 임시저장)으로 **직전 5대 버그 수정(L4 B-1)** 검증 완료 확인 후 [`latest_report.md`](./latest_report.md)에서 아카이브 처리.

<details>
<summary>기술 상세 보기 (변경 파일 · 리뷰 토큰 기록)</summary>

- 수정: `src/naver_blog_writer/core/writing/editorial_council.py`, `src/naver_blog_writer/core/analysis/search_keywords.py`, `src/naver_blog_writer/core/writing/formatting.py`, `tests/unit/formatting_test.py`, `tests/unit/search_keywords_test.py`, `tests/integration/gemini_writer_test.py`, `tests/reports/latest_report.md`, `tests/reports/history.md`
- 토큰 원장(`token_ledger.jsonl`): Plan R1 입력 ~11,815 / 출력 ~315 tok (55s) · Diff R1 입력 ~23,470 / 출력 ~324 tok (35s)

</details>

---

## 2026-12-14 01:36 — 실사용 5대 버그 구조적 근본 수정 (SERP 경계·제목 점수화·표절 골격·메타 능동화·빈 뱃지)

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: `노말키친 혜화` 실제 블로그 글을 처음부터 임시저장까지 돌려 보니 5가지 현장 버그가 드러났습니다. 단순 증상 패치(두더지 잡기) 대신 코드를 해부해 보니, **내부 설계 취약점 3가지(① 선착순·암묵 폴백 로직, ② 글쓰기 규칙과 검수 규칙의 정면 충돌, ③ 문맥 없는 광범위 정규식)**와 **외부 실시간 환경 변화 1가지(네이버 Fender/SDS 비동기 DOM 및 A/B 레이아웃)**가 결합해 반복 오류를 만들고 있었습니다.

- **버그 1 — 네이버 블로그 탭 제목 대신 `"1일 전"`, `"12시간 전"` 날짜만 잡힘 (`search_keywords.py`)**: 실제 네이버의 `.sds-comps-profile-source` 영역에 작성 날짜(`1일 전`)도 게시글과 똑같은 URL(`<a href="blog.naver.com/id/logNo">`)로 걸려 있었습니다. 기존 코드는 링크를 위에서부터 하나씩 보며 `closest('li')`로 카드를 잡다 보니 작은 날짜 `<li>` 안에 갇히거나 4글자짜리 날짜 링크를 제목으로 착각했고, 추가로 `"오늘도 뜬 썬"` 같은 블로그명의 `"오늘"`을 작성 날짜로 오판하는 숨은 버그도 함께 발견됐습니다.
- **버그 2 — 통합검색 AI 브리핑이 플레이스 인기 메뉴 순위를 긁어 오고, 일반 AI 브리핑(`대학로 데이트 코스`)은 통째로 놓침 (`search_keywords.py`)**:
  - **플레이스 메뉴 혼입**: `"노말키친 혜화"` 페이지에서 AI 브리핑 본문이 비동기로 늦게 뜨는 찰나, 기존 코드가 `<section>` 경계를 무시하고 부모 `#place-main-section-root`까지 올라가 버려 옆 섹션의 인기 메뉴 순위(`1 순위 변동 없음 봉골레&가리비 오일파스타`)를 AI 요약으로 긁었습니다. 또 실제 플레이스 AI 브리핑이 뜬 뒤에도 `map.naver.com` 리뷰 출처 카드 9건을 무시했습니다.
  - **Fender 인라인 AI 브리핑 누락**: `"대학로 데이트 코스"`의 실제 네이버 AI 브리핑은 `<li>`·`<p>` 태그가 **0개**이고 전부 `div.sds-comps-text-type-body1`로 그려져 있었는데, 기존 코드는 `li, p`만 뒤져 요약이 0건으로 처리됐습니다.
- **버그 3 — 순수 메뉴 가격(`16,000원`)과 브레이크타임(`15:00~17:00`)이 "타인 문장 표절" 치명 오류로 잡힘 (`archive.py`)**: 글쓰기 지침은 AI 브리핑 노출을 위해 메뉴 가격과 브레이크타임을 본문에 글자로 적으라고 지시하는데, 표절 검사기(`archive.py`)는 맨 위 이모지 정보 줄(`📍`/`⏰`)만 예외로 인정해 **두 시스템 규칙이 서로 충돌**했습니다.
- **버그 4 — 매장 내부 묘사 `"타일 장식이 나란히 붙어 있답니다"`가 "사진 배치 메타 문구"로 치명 차단됨 (`formatting.py`)**: `"사진 2장을 나란히 두었어요"` 같은 AI 편집 설명을 막으려 만든 정규식이 `나란히 붙/놓/배치`처럼 어간만 넓게 잡아, 매장 인테리어를 설명하는 정상 한국어(`붙어`, `놓여`, `배치되어`)까지 오탐했습니다.
- **버그 5 — 썸네일 `badge_text=""`로 비워도 초록색 `"국내여행"` 배지가 멋대로 찍힘 (`thumbnail.py`)**: `ref_13` 스타일의 추천 주제 목록 첫 칸이 `"국내여행"`이었는데, 미리보기 렌더러가 `badge_text or style.recommended_topics[0]`로 강제 폴백해 맛집 글에 `"국내여행"` 배지가 누수됐습니다.

### 어떻게 고쳤나요? (두더지 잡기 없는 구조적 수정)
- **블로그 탭: 선착순 폐기 → `key` 그룹화 + LCA 카드 + 다중 신호 점수화 (`search_keywords.py`)**: 먼저 같은 게시글 주소(`blogId/logNo`) 링크를 모두 한 그룹으로 묶고, 그룹 전체의 최소 공통 조상(LCA)에서 단일 게시물 최대 카드를 확장해 작은 `<li>` 함정을 원천 차단했습니다. 그다음 날짜·프로필·이미지 배지·스니펫(`.fds-ugc-ellipsis2`) 링크를 하드 배제한 뒤, 시맨틱 클래스와 **실제 렌더링 글자 크기(`fontSize`, 제목 18px > 본문 16px > 날짜 13px)** 점수화로 난독화 클래스가 바뀌어도 진짜 제목만 고르게 바꿨습니다. 날짜도 명시 패턴 우선 + `오늘/어제/방금` 독립 단어 경계 매칭으로 `"오늘도 뜬 썬"` 오탐을 막았습니다.
- **통합검색 AI 브리핑: 모듈 경계 고정 + 역할 분리 + 인라인 `div` 지원 (`search_keywords.py`)**: `#place-main-section-root` 등 다중 모듈 컨테이너로 절대 올라가지 않고 단일 `<section>`/`.api_subject_bx` 경계에서 멈추도록 고정해 비동기 로딩이 끝날 때까지 정상 대기합니다. 요약 불릿에서 인라인 출처 칩(`매리 +2`, `유체이 +1`)을 걷어 내고, 플레이스 리뷰 출처 `<li class="KYuWl">`를 구조적으로 분리해 출처로 수집하며, `<li>`/`<p>`가 0개인 Fender 인라인 AI 브리핑은 말단 `div.sds-comps-text-type-body`에서 본문을 추출합니다.
- **표절 예외: 단어 블랙리스트 대신 문장 구조 골격 검증 (`archive.py`)**: `_is_objective_fact_line()`이 ① 메뉴+가격 줄(`<=42자`)은 마지막 가격 뒤에 짧은 괄호·단순 계사만 허용하고 앞부분 서술어를 차단하며, ② 영업/브레이크타임/전화번호 줄(`<=48자`)은 일정 토큰·시간·전화를 지우고 남은 글자가 8자 이하일 때만 예외로 인정합니다. 덕분에 가격·시간이 들어가도 감상·서술이 붙은 타인 리뷰 복제는 계속 85% 차단됩니다.
- **메타 문구: 능동적 편집 동사와 수동적 물리 상태 분리 (`formatting.py`)**: `META_LINE`을 `담았/두었/놓았/배치했/붙였/모았/넣었` 같은 작성자 행위 동사로만 한정해 `"나란히 붙어"`, `"나란히 놓여"`, `"한 줄로 배치되어"` 같은 정상 매장 묘사 오탐을 없앴습니다.
- **썸네일 미리보기: 빈 문자열 계약 29종 전수 준수 (`thumbnail.py`)**: `_render_style_tile()`에서 임의 폴백(`style.recommended_topics[0]`, `"직접 다녀온 솔직 후기"`)을 삭제하고, 29종 전체 스타일에서 `badge_text=""`/`subtitle=""`일 때 배지 박스·빈 해시태그·구분자(`·`)를 그리지 않도록 가드했습니다.
- **실환경 캡처 기반 Failure-First 픽스처 3종 추가**: 실제 네이버 DOM을 익명화한 `naver_blog_tab_date_link.html`, `naver_nexearch_place_ai.html`, `naver_nexearch_fender_inline_ai.html`을 먼저 추가해 수정 전 실패(15/18)를 재현한 뒤 수정 후 **18/18 통과**를 확인했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어 & 토큰 실측**: 독립 세션 **Gemini 4 Neon (High)** Diff 1·2라운드 수행 · 총 **~67,011 tok** (R1 입력 ~32,689 + 출력 ~921 / R2 입력 ~33,206 + 출력 ~195 · Claude 사용량 **0** 소모)
- **Diff 1라운드(`REVISE`)에서 구조적 허점 2건 + 개선 1건을 정확히 포착해 2라운드(`APPROVE`)로 마무리**:
  1. **`archive.py` 단어 블랙리스트의 표절 우회 허점**: 초안 수정의 35개 단어 블랙리스트는 `"크림 리조또 18,000원인데 양이 푸짐하고 느끼하지 않아요"`, `"평일 11:30~15:00 런치 구성이 알차고 양이 푸짐해요"` 같은 감상 리뷰를 놓치는 허점이 있었습니다 → 가격 뒤 꼬리 검증(`_OBJ_PRICE_TAIL`) + 일정 토큰 제거 후 잔여 글자 `<=8자` 구조 골격 검증으로 교체하고 두 문장을 `archive_test.py` 회귀 테스트에 영구 고정했습니다.
  2. **`search_keywords.py` 출처 카드의 `'오늘/어제'` 부분 훼손 회귀**: 출처 스니펫 정리에서 명시적 날짜(`26.12.07.`)가 이미 잡혔는데도 경계 없는 `'오늘'`을 추가로 지워 `"오늘도 뜬 썬"` 작성자가 누락되고 `"오늘도 맛있게..."`가 `"도 맛있게..."`로 잘릴 위험이 있었습니다 → 명시적 날짜 부재 시에만 단독 토큰 경계로 상대 날짜를 제거하고, `naver_nexearch_place_ai.html` 픽스처 17에 `"오늘도 뜬 썬"` 회귀 검증을 추가했습니다.
  3. **Fender 인라인 폴백 자식 `div` 판별 개선(Nit) + `_OBJ_PRICE_TAIL` `'대'` 정리**: `hasBodyChildDiv`를 `textBullet(ch).length >= 15`로 개선해 출처 버튼 래퍼 `div` 오제외를 방지했습니다.

### 검증 및 테스트 결과
- **자동 테스트 (V-모델 L1~L3)**: **PASS 18 · FAIL 0 · SKIP 1** (`ruff` 통과, `formatting_test` 90/90, `archive_test` **22/22**, `thumbnail_test` **21/21**, `search_keywords_test` 16/16, `fixture_replay_test` **18/18** 포함 전체 통과)
- **실제 네이버 라이브 재검증 (읽기 전용 3키워드)**:
  - `혜화역 파스타`: 내 글(`왕성.zip`) **2위** 감지, `"오늘도 뜬 썬"` 날짜 **`"5일 전"`** 정확 추출, `related_keywords` 13건
  - `노말키친 혜화`: `has_ai_briefing: true`, 실제 AI 요약 **3건**(메뉴 순위 혼입 0건 · `+2` 칩 제거) + 방문자 리뷰 출처 **12건**, 내 글 **3위**
  - `대학로 데이트 코스`: `has_ai_briefing: true`, Fender 인라인 AI 요약 **3건** 정확 추출(`유체이 +1` 칩·플레이스 카드 제외)
- **완료 아카이브된 L4 항목**: `노말키친 혜화` 실사용에서 확인된 **초안 건조 캡션 0건 · 6개 구역 `fill` 18줄 품질**을 완료 아카이브하고 [`latest_report.md`](./latest_report.md)에서 정리했습니다.

<details>
<summary>기술 상세 보기 (변경 파일 · 리뷰 토큰 기록)</summary>

- 신규 픽스처: `tests/fixtures/naver_blog_tab_date_link.html`, `tests/fixtures/naver_nexearch_place_ai.html`, `tests/fixtures/naver_nexearch_fender_inline_ai.html`
- 수정: `src/naver_blog_writer/core/analysis/search_keywords.py`, `src/naver_blog_writer/core/editor/archive.py`, `src/naver_blog_writer/core/writing/formatting.py`, `src/naver_blog_writer/core/writing/thumbnail.py`, `tests/unit/archive_test.py`, `tests/unit/formatting_test.py`, `tests/unit/thumbnail_test.py`, `tests/system/fixture_replay_test.py`, `tests/fixtures/README.md`, `tests/reports/latest_report.md`, `tests/reports/history.md`
- 토큰 원장(`token_ledger.jsonl`): Diff R1 입력 ~32,689 / 출력 ~921 tok (152s) · Diff R2 입력 ~33,206 / 출력 ~195 tok (39s)

</details>

---

## 2026-12-13 20:15 — 단일 코드베이스 멀티 프로필 MCP 서버 분리 (`blog` 31개 / `youtube` 6개)

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: MCP 서버 1개에 블로그 글쓰기 도구(31개)와 유튜브 전략 동기화 도구(5개)를 모두 넣어 두니, **블로그를 쓸 때는 유튜브 설명서가, 반대로 3일마다 도는 유튜브 동기화(`/sync-youtube`) 때는 거대한 블로그 도구 31개와 8,640자 글쓰기 지침이 매 턴 불필요하게 딸려 올라가** 양쪽 모두 토큰을 낭비하고 있었습니다. 그렇다고 저장소나 폴더를 2개로 찢으면 공통 코드(`config`, `agy_acp`, `editorial_council`, `telemetry`, `youtube_guide.md`)를 두 군데서 중복 관리해야 하는 유지보수 문제가 생깁니다.

### 어떻게 고쳤나요?
- **단일 코드베이스 · 멀티 프로필(Single Codebase, Multi-Profile) 설계**: 주방(`naverblog-mcp` 폴더)은 1개 그대로 두고, `MCP_TOOL_PROFILE` 환경변수에 따라 Claude Desktop이 접속하는 창구(MCP 서버)만 역할별로 2개로 나누게 설계했습니다.
  - **`MCP_TOOL_PROFILE=blog`** (`naver-blog`): 블로그 도구 **31개** + `/write`·`/research` 프롬프트만 노출 → 고정 오버헤드 **`52,210자` (기존 `69,777자` 대비 -25.2%)**
  - **`MCP_TOOL_PROFILE=youtube`** (`naver-blog-youtube`): `sync_youtube.py`가 실제로 쓰는 **6개 도구**(유튜브 5종 + 토의 상태 조회 `discussion_status`) + `/sync-youtube` 프롬프트 + **548자 초경량 전용 지침(`YOUTUBE_INSTRUCTIONS`)**만 노출 → 고정 오버헤드 **`9,452자` (기존 대비 -86.5%, 약 1/8 수준!)**
  - **`MCP_TOOL_PROFILE=full`** (기본값): 기존 단일 서버 사용자와 100% 하위 호환(36개 도구 + 3개 프롬프트).
- **`check_setup` 가시화 및 로그 분리**: `check_setup`에 현재 `MCP 도구 프로필`을 표시하고, `youtube` 프로필은 `server-youtube.log`로 로그 파일을 분리해 두 서버가 동시에 떠 있어도 로그가 뒤섞이지 않게 했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어 & 토큰 실측**: 독립 세션 **Gemini 4 Neon (High)** Diff 1라운드 **`APPROVE`** · 총 **~23,710 tok** (입력 ~23,306 + 출력 ~404 · Claude 사용량 **0** 소모)
- 차단 결함 0건이었지만, 실사용 함정을 미리 막아 주는 **중요 운영 제안 2건**을 포착해 즉시 반영했습니다:
  1. **두 서버 동시 활성화 시 `discussion_status` 엇갈림 경고 명시 (`README.md`)**: 블로그·유튜브 서버 둘 다 `discussion_status`를 갖고 있고 토의 상태는 각 프로세스 메모리에 저장되므로, 한 채팅에 두 서버를 동시에 켜 두면 토큰 절감이 무효화될 뿐 아니라 엉뚱한 서버의 `discussion_status`가 호출될 수 있습니다 → 채팅/예약 작업마다 해당 서버 1개만 켜서 쓰도록 `README.md`에 주의 문구를 추가했습니다.
  2. **로그 파일 동시 쓰기 분리 (`server.py`)**: `youtube` 프로필은 `server-youtube.log`에 별도 기록하도록 분리했습니다.

### 검증 및 테스트 결과
- **자동 테스트**: **PASS 18 · FAIL 0 · SKIP 1** (`ruff` 통과, `telemetry_test` **9/9** — `full` 36/3 · `blog` 31/2 · `youtube` 6/1 + 548자 지침 검증, `mcp_contract_test` 20/20 포함 전체 통과)
- **상호 코드 리뷰**: 독립 세션 **Gemini 4 Neon (High)** Diff 1라운드 **`APPROVE`**
- **사람 최종 확인(L4)**: `claude_desktop_config.json` 2개 서버 등록·재시작 후 각 서버 토글 동작 확인 대기([`latest_report.md`](./latest_report.md) C-1)

<details>
<summary>기술 상세 보기 (변경 파일 · 리뷰 토큰 기록)</summary>

- 수정: `src/naver_blog_writer/config.py`, `src/naver_blog_writer/tools/__init__.py`, `src/naver_blog_writer/prompts/__init__.py`, `src/naver_blog_writer/server.py`, `src/naver_blog_writer/tools/system/check_setup.py`, `tests/unit/telemetry_test.py`, `README.md`, `src/naver_blog_writer/README.md`, `src/naver_blog_writer/tools/README.md`, `src/naver_blog_writer/prompts/README.md`
- 토큰 원장(`token_ledger.jsonl`): Diff R1 입력 ~23,306 / 출력 ~404 tok (95.0s)

</details>

---

## 2026-12-13 19:51 — Batch 3: 네이버 키워드 사전 검색 Fender/SDS 실환경 3대 버그 수정

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 테스트용 가상 화면(Mock)에서는 100% 통과했던 네이버 키워드 분석기가 실제 네이버 검색에 들어가자 화면 구조 개편(Fender/SDS UI) 때문에 **① 상위 글 제목 자리에 `"새 창 열림"` 같은 화면 보조 글자가 들어가고, ② AI 브리핑 출처 펼치기 버튼이 안 눌리고, ③ 관련 검색어가 통째로 비는 3가지 현장 오류**가 동시에 터졌습니다.

- **문제 1 — 블로그 상위 제목 대신 `"열림"`, `"1일"`, `"2주"`만 잡힘**: 실제 네이버 블로그 검색 화면을 열어 확인해 보니, 시각장애인용 스크린리더 안내 문구(`<span class="blind">새 창 열림</span>`)가 모든 링크 안에 숨어 있었습니다. 사진 썸네일 링크도 겉으로는 글자가 없지만 속으로는 `"새 창 열림"`(6글자)을 갖고 있어서, 기존 코드가 "4글자 이상이니 제목이다!"라고 착각해 진짜 제목 대신 `"새 창 열림"`을 가져갔습니다. 또 네이버가 옛 카드 태그(`li.bx`) 대신 여러 겹의 일반 상자(`div.sds-comps-vertical-layout`)로 바꾸는 바람에 작성자 이름과 작성 날짜(`1일 전`, `2주 전`)도 놓치고 있었습니다.
- **문제 2 — AI 브리핑 `'출처 9건 전체보기'`가 안 열리고 인용 문장이 비어 있음**: 플레이스형 AI 브리핑의 출처 펼치기 버튼이 `<button>`이 아니라 `<a href="#">` 링크 태그로 만들어져 있었습니다. 기존 코드는 "외부 사이트로 튀는 링크(`<a>`)는 절대 클릭하지 않는다"는 안전 규칙 때문에 `<a href="#">`까지 막아 버렸고, 펼쳐진 뒤에도 `"네이버 블로그"`라는 글자가 없는 한글 날짜(`2026년 07월 31일 금요일`) 형식 출처나 방문자 리뷰 출처가 버려졌습니다.
- **문제 3 — `'관련 검색어'`가 항상 빈 목록(`[]`)으로 나옴**: 기존 코드는 `<h2>`/`<h3>` 같은 전통적인 제목 태그 안에서 `"관련 검색어"`를 찾았는데, 바뀐 네이버 화면은 `<div data-sds-comp="Header"><span>관련 검색어</span>` 구조를 쓰고 있어 한 개도 찾지 못했습니다.

### 어떻게 고쳤나요?
- **숨겨진 화면 보조 글자 제거 공용 도우미(`textNoBlind`) 도입**: 텍스트를 읽을 때 눈에는 안 보이는 스크린리더/숨김 태그(`.blind`, `.screen_out`, `.sr-only`, `[hidden]`, `noscript`, `template`)와 `"새 창 열림"` 문구를 먼저 걷어 내고, 파이썬 단어 분석기(`_extract_tokens`)에서도 `"열림"`·`"새창"` 및 상대 날짜(`1일`, `2주`, `3개월` 등)를 걸러 내도록 고쳤습니다.
- **단일 글 경계까지 역추적하는 카드 찾기(Fender/SDS 대응)**: 특정 클래스 이름에 의존하지 않고, 블로그 글 링크에서 바깥 상자로 올라가며 **"블로그 글 주소가 딱 1개만 들어 있는 가장 넓은 상자"**를 1개의 카드로 자동 판별합니다. 덕분에 작성자·날짜·강조 키워드(`<mark>`)·진짜 제목을 한 번에 안정적으로 가져옵니다.
- **외부 이동은 계속 막고 같은 페이지 펼치기(`<a href="#">`)만 허용**: `target="_blank"`나 실제 다른 주소로 이동하는 `<a>`는 여전히 차단하되, 주소가 `#`이나 `javascript:`인 순수 펼치기 버튼만 누르도록 안전 경계를 정교화했습니다(클릭 직후에도 `search.naver.com` 도메인 이탈 여부를 재검사). 또 한글 날짜(`YYYY년 MM월 DD일`)를 파싱하고, 블로그 출처(`ai_cited_blog_snippets`, 85% 표절 검사 대상)와 비블로그 방문자 리뷰 출처(`ai_cited_other_snippets`)를 분리해 둘 다 누락 없이 활용하게 했습니다.
- **Fender/SDS 관련 검색어 인식 + 자동완성 함정 차단**: `[data-sds-comp="Header"] span` 제목을 인식하되, 자동완성 팝업(`.atcmp_*`의 `"추천 검색어"`)과 페이지 번호(`1`, `2`)는 제외해 진짜 관련 검색어만 추려 냈습니다.
- **실패 먼저 재현(Failure-First) 후 영구 고정**: 실제 네이버 구조를 익명화한 픽스처 2종(`naver_nexearch_fender_ai.html`, `naver_blog_tab_fender.html`)을 먼저 만들어 수정 전 `LEADING_KWS=['열림', ...]`, `CITED_SOURCES=[]`, `RELATED=[]` 실패를 그대로 재현한 뒤 `FAIL → PASS`를 확인했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어 & 토큰 실측**: 독립 세션 **Gemini 4 Neon (High)** Diff 1·2라운드 수행 · 총 **~52,542 tok** (입력 ~51,149 + 출력 ~1,393 · Claude 사용량 **0** 소모)
- **Diff 1라운드에서 차단급 실버그 2건 + 성능/안전 개선 3건 포착**:
  1. **프로필 아바타 링크 때문에 블로그 작성자 이름이 비는 버그 (`authorEl`)**: 실제 네이버 프로필 영역은 둥근 프로필 사진 링크(`<a><img><span class="blind">새 창 열림</span></a>`)가 작성자 이름 링크보다 앞에 옵니다. `querySelector`로 첫 번째 `<a>`만 잡으니 빈 아바타 링크에서 멈춰 `blog_name`이 `""`로 누락됐습니다 → `querySelectorAll`로 순회해 실제 글자가 1~40자 있는 첫 요소를 고르게 수정하고 픽스처에 아바타 링크를 추가했습니다.
  2. **난독화 링크 안쪽 `<span>` 제목 + 썸네일 `"사진 5장"` 배지 오매칭 + 다중 게시물 카드 오염**: 실제 네이버는 바깥 `<a>`에 난독화 이름을 쓰고 안쪽 `<span>`에 `headline1`을 붙입니다. 썸네일에 `"사진 5장"`(5글자) 배지가 있으면 썸네일이 제목으로 잘못 잡힐 수 있었고, 레거시 `<article>`/`<li>`가 글 여러 개를 감싸면 메타데이터가 섞일 위험이 있었습니다 → 내부 `[class*="headline"], [class*="title"]` 검사 + 이미지 포함 썸네일 링크 후순위화 + 레거시 분기에도 단일 글(`postKeysIn(card).size > 1`) 가드를 추가해 픽스처로 고정했습니다.
  3. **중복 제거·성능·안전 보강**: 두 스크립트에 중복된 `textNoBlind`를 `_TEXT_NO_BLIND_JS` 한 곳으로 합치고, 관련 검색어 탐색에서 수천 개 `div`마다 글자 길이를 세던 순서를 제목 매칭 뒤로 옮겼으며, `_CLICK_SOURCES_JS`에서 `target="_blank"`와 빈 `href=""`를 차단했습니다.

### 검증 및 테스트 결과
- **자동 테스트**: **PASS 18 · FAIL 0 · SKIP 1** (`ruff` 통과, `search_keywords_test` 16/16, `search_keywords_flow_test` 9/9, `fixture_replay_test` **15/15** 포함 전체 통과)
- **상호 코드 리뷰**: 독립 세션 **Gemini 4 Neon (High)** Diff 2라운드 **`APPROVE`** (1라운드 차단 2건 + 단순화/안전 3건 전부 반영)
- **사람 최종 확인(L4)**: 실제 네이버 검색 10개+ 키워드 재실행 시 `'열림'`/`'1일'`/`'2주'` 제거·출처·관련 검색어 추출 확인 대기([`latest_report.md`](./latest_report.md) B-1)

<details>
<summary>기술 상세 보기 (변경 파일 · 리뷰 토큰 기록)</summary>

- 신규: `tests/fixtures/naver_nexearch_fender_ai.html`, `tests/fixtures/naver_blog_tab_fender.html`
- 수정: `src/naver_blog_writer/core/analysis/search_keywords.py`, `src/naver_blog_writer/core/analysis/README.md`, `tests/unit/search_keywords_test.py`, `tests/system/fixture_replay_test.py`, `tests/fixtures/README.md`
- 토큰 원장(`token_ledger.jsonl`): Diff R1 입력 ~24,173 / 출력 ~1,253 tok (133.5s) · Diff R2 입력 ~26,976 / 출력 ~140 tok (26.8s)

</details>

---

## 2026-12-13 19:41 — Batch 2: 7개 협찬 체험단 실DOM 전수 실사 기반 배너 추출 개선

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: 체험단 사이트마다 배너를 숨겨 둔 방식이 제각각이었습니다. 실제 로그인된 **7개 체험단 사이트(서울오빠·4BLOG·리뷰노트·강남맛집·디너의여왕·리뷰플레이스·포포몬)**를 브라우저로 직접 들어가 구조를 비교해 보니, 추측으로 짜 둔 규칙이 걸리지 않는 **현장 함정 5가지**가 숫자와 화면으로 드러났습니다.

- **함정 1 — 배너가 생각보다 작음 (치수 하한 미달)**: 기존 코드는 아이콘 오탐을 막으려고 가로 `120px` 이상만 배너로 인정했는데, 실제 **강남맛집 `#협찬` 배지는 `86×35px`**, **리뷰노트 공정위 배지는 `100×51px`**이라 진짜 배너가 탈락했습니다.
- **함정 2 — 페이지 맨 아래 지연 로딩(`loading="lazy"`)**: **4BLOG(`301×62`)**와 **리뷰노트(`100×51`, `width="0" height="0"`)**는 배너가 화면 스크롤 한참 아래에 있어서, 페이지를 열자마자 바로 검사하면 브라우저가 이미지를 아직 안 불러와 크기가 `0×0`으로 잡히거나 배너 링크가 빠졌습니다.
- **함정 3 — 안내 문구 착시로 상단/하단 오판**: **리뷰플레이스**는 배너를 본문 위에 넣는 곳인데 버튼 설명에 `"하단의 링크를 복사해서 사용해주세요"`라고 적혀 있어, 기존 코드가 `"하단"` 단어만 보고 본문 맨 아래(`bottom`)에 넣어야 하는 배너로 착각했습니다.
- **함정 4 — 배너가 아예 없는 중간 페이지 진입**: **리뷰플레이스 일반 공고(`/pr/?id=...`)**, **디너의여왕 소개 페이지(`/taste/...`)**, **포포몬 목록(`/next/mycampaign`)**, **4BLOG 리뷰등록(`/user/reviewPage/...`)**처럼 로그인해도 배너 자체가 없는 페이지 URL을 넣었을 때 어디로 가야 하는지 플랫폼별 안내가 부족했습니다. (특히 크롤링·링크 자동 이동 금지 규칙을 지키면서도 정확히 안내해야 했습니다.)
- **함정 5 — 일괄 로그인 프리셋 누락**: 자주 쓰는 7곳 중 `4blog.net`이 `open_login_window(preset="sponsor_sites")` 목록(6곳)에 빠져 있었습니다.

### 어떻게 고쳤나요?
- **전수 실DOM 실패 재현(Failure-First)부터 시작**: 수정 전 익명화 실DOM 픽스처 5종(서울오빠·4BLOG·리뷰노트·강남맛집·리뷰플레이스)을 추가해 테스트를 돌려 **11/14 (`FAIL` 3건: 4BLOG 링크 누락, 리뷰노트 미탐지, 강남맛집 미탐지)**을 먼저 확인했습니다.
- **소형 배지 수용 + 장식 아이콘 정밀 차단**: 최소 크기를 `75×28px`로 낮추는 대신, 디너의여왕 경고 그림(`warning.png`, `132×80`, `.warning-title`), 리뷰노트 `VISIT.webp`, 리뷰플레이스 `ico_blog.png`, `.svg` 장식 아이콘을 URL·클래스 규칙으로 정밀 제외해 오탐 없이 소형 배지만 정확히 잡았습니다.
- **클릭 없는 읽기 전용 스크롤 로드(`_reveal_lazy_images`)**: 버튼 클릭이나 페이지 이동 없이 화면을 아래로 부드럽게 스크롤해 `loading="lazy"` 배너 이미지를 로드·디코딩한 뒤 원위치로 돌아오게 했습니다.
- **UI 복사 문구 제거 후 위치 판정(`_UI_COPY_HINT_RE`)**: `"하단의 링크를 복사"`, `"상단의 코드를 복사"`처럼 버튼 위치를 설명하는 말은 먼저 지운 뒤 본문 삽입 위치(`top`/`bottom`)를 판정해 리뷰플레이스 오판을 없앴습니다.
- **규칙 준수(Option A) 플랫폼별 전용 경로 안내 + 7곳 로그인 프리셋**: 외부 사이트 자동 크롤링이나 링크 따라가기를 절대 하지 않는 원칙을 유지하면서, 배너가 없는 URL이 들어오면 각 사이트에서 배너가 실제로 있는 정확한 메뉴/URL 패턴(예: 리뷰플레이스 `마이페이지 > 선정된 캠페인 > 리뷰등록` `&request=wrv`)을 바로 알려 주고, `SPONSOR_SITE_LOGIN_URLS`를 **7곳**으로 확장했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어 & 토큰 실측**: 독립 세션 **Gemini 4 Neon (High)** Diff 1·2라운드 수행 · 총 **~68,867 tok** (입력 ~68,071 + 출력 ~796 · Claude 사용량 **0** 소모)
- **Diff 1라운드에서 차단급 버그 1건 + 개선 2건 포착**:
  1. **가짜 링크(`<a href="#">`/`javascript:void(0)`)가 배너 클릭 주소로 잘못 붙는 버그 (`wrapFallbackLink`)**: `wrap.querySelector('a[href]')`가 래퍼 안 첫 번째 `<a>`를 무조건 고르다 보니, 복사 버튼 자체가 `<a href="#" data-banner-src="...">` 형태이면 배너의 클릭 이동 주소(`link_url`)가 현재 캠페인 주소(`https://...#`)로 오염되거나 `javascript:void(0)`에 막혀 진짜 배너 링크를 놓칠 수 있었습니다 → `#`·`javascript:` 더미 앵커를 걸러 내고 내부에 `<img>`를 감싼 실제 `<a>`를 최우선 선택하도록 고쳤으며, 회귀 테스트(`/dummy-anchor-dataset`)를 추가했습니다.
  2. **숨겨진 `lazy` 이미지 1.2초 헛대기 제거 & 상단 복사 문구 대칭 보완**: `display:none` 탭 안의 `lazy` 이미지는 스크롤해도 로드되지 않아 매번 1.2초 끝까지 기다릴 수 있어 화면에 보이는 이미지(`getClientRects().length > 0`)만 대기하도록 개선했고, `_UI_COPY_HINT_RE`에 `"상단|위"`도 대칭 추가해 `"상단의 코드를 복사해 본문 하단에 붙여넣기"` 오판까지 막았습니다.

### 검증 및 테스트 결과
- **자동 테스트**: **PASS 18 · FAIL 0 · SKIP 1** (`fixture_replay_test` 11/14 FAIL → **15/15 PASS**, `sponsor_banner_test` **55/55 PASS** — 디너의여왕 `warning.png` 단독 오탐 차단·더미 앵커 차단 포함)
- **상호 코드 리뷰**: 독립 세션 **Gemini 4 Neon (High)** Diff 2라운드 **`APPROVE`** (1라운드 차단 1건 + 개선 2건 전부 반영)
- **사람 최종 확인(L4)**: 포포몬 및 소형·Lazy·전용 경로 체험단 실사용 확인 대기([`latest_report.md`](./latest_report.md) A-1~A-2)

<details>
<summary>기술 상세 보기 (변경 파일 · 리뷰 토큰 기록)</summary>

- 신규: `tests/fixtures/seoulouba_campaign_banner.html`, `tests/fixtures/fourblog_campaign_banner.html`, `tests/fixtures/reviewnote_campaign_banner.html`, `tests/fixtures/gangnam_live_banner.html`, `tests/fixtures/reviewplace_wrv_banner.html`
- 수정: `src/naver_blog_writer/core/analysis/sponsor_banner.py`, `src/naver_blog_writer/tools/system/open_login_window.py`, `tests/integration/sponsor_banner_test.py`, `tests/system/fixture_replay_test.py`, `tests/system/live_readonly_smoke.py`, `README.md`, `CLAUDE.md`, `core/analysis/README.md`, `tools/README.md`, `tools/system/README.md`, `tests/fixtures/README.md`
- 토큰 원장(`token_ledger.jsonl`): Diff R1 입력 ~33,253 / 출력 ~647 tok (111.6s) · Diff R2 입력 ~34,818 / 출력 ~149 tok (19.8s)

</details>

---

## 2026-12-13 19:28 — Batch 1: 토큰 원장 계측 · 5대 하네스(Harness) 토큰 절감 · 리뷰어 동적 라우팅

### 무엇이 문제였나요?
> **한 줄 요약 (면접 설명용)**: AI 에이전트가 블로그 글을 1편 쓸 때마다 Claude 사용량이 너무 빨리 닳고 있었습니다. 감으로 추측하지 않고 **어디서 토큰이 새는지 숫자로 측정**해 보니, AI가 말을 주고받을 때마다 "대화 시작부터 등에 메고 다니는 무거운 기본 짐(고정 컨텍스트)"과 "불필요하게 큰 사진·중복 문서·잦은 상태 확인 왕복"이 눈덩이처럼 누적되고 있었습니다.

- **측정 부재 (보이지 않으면 줄일 수 없음)**: 어떤 도구가 몇 토큰을 쓰는지, 사진이 몇 토큰을 먹는지, 코드 리뷰에서 얼마나 소모되는지 기록하는 장치가 없었습니다.
- **숫자로 확인한 4대 토큰 누수 원인**:
  1. **매 턴 고정 짐(고정 지침 + 도구 설명)이 `69,777자`**: 블로그 글 1편을 쓰는 동안 25~35번 대화가 오가는데, 매 턴마다 서버 지침(`15,338자`)과 36개 도구 설명서(`54,439자`)가 반복 입력되고 있었습니다. 글쓰기할 때 쓰지도 않는 유튜브 도구 5개 설명까지 매번 딸려 갔습니다.
  2. **사진 해상도 과잉(`1024px` 일괄 전송)**: Claude 비전 모델은 `(가로 × 세로) ÷ 750` 공식으로 이미지 토큰을 계산합니다. 사진 25장을 처음부터 `1024×768`로 보내면 1장당 `~1,049 tok`(25장 `~26,225 tok`)를 한 번에 먹었습니다.
  3. **문서 중복 적재(Context Bloat)**: 실제 글은 `Gemini 4 Neon`이 쓰는데도, 지휘만 하는 Claude에게 스타일 가이드 전문(`12,949자`, 내 글·경향 포함 시 `20,000자+`)을 매번 통째로 돌려주고 있었습니다.
  4. **짧은 반복 폴링(`10초` 간격 왕복)**: 키워드 검색이나 원고 생성이 90초 걸릴 때 10초마다 `"다 됐어?"`를 물어보면, 매번 대화가 1턴씩 늘어나면서 앞에서 쌓인 모든 대화 기록과 고정 짐을 8~9번씩 통째로 다시 읽었습니다.
- **리뷰어 쿼터 소진 시 작업 중단**: 코드 리뷰 기본 모델이 Claude인데, Claude 사용량이 바닥났을 때 자동으로 다른 모델의 독립 세션으로 전환하고 복귀 시 되돌리는 장치가 없었습니다.

### 어떻게 고쳤나요?
> **핵심 원리 — 하네스 엔지니어링(Harness Engineering)**: 모델 자체를 바꾸지 않고, **모델 바깥의 작업 환경(도구 설명·입력 크기·상태 확인 주기·역할 분리·계측 장치)을 설계해 한정된 토큰으로 최대 성능을 끌어내는 방식**을 적용했습니다.

1. **비식별 3계층 토큰 원장 신설 (`common/telemetry.py`, `check_setup`)**:
   - 모든 MCP 도구 입출력·이미지 비전 추정 토큰(`max(85, round(W*H/750))`), `agy` Gemini 호출, `peer_review.py` 코드 리뷰 호출(Claude 실제 `modelUsage` + Gemini 추정치)을 개인정보·본문 없이 `~/.naver-blog-writer/telemetry/token_ledger.jsonl`에 자동 기록합니다.
   - `check_setup`("설치 점검해줘")에서 최근 24시간 사용량·상위 소모 도구·이미지 토큰·폴링 횟수를 한눈에 확인할 수 있습니다.
2. **레버 1 — 고정 짐 다이어트 & 프로필 분리 (`server.py`, `config.py`, `tools/__init__.py`)**:
   - 중복 표현을 덜어내 `server.INSTRUCTIONS`를 **`15,338자 → 8,640자`(-43.7%)**로 압축했습니다(핵심 안전 규칙 20개 계약 테스트 100% 유지).
   - `MCP_TOOL_PROFILE=blog` 옵션을 추가해 평소 블로그 글쓰기 시 유튜브 동기화 도구 5개를 숨기면 전체 고정 오버헤드가 **`69,777자 → 52,198자`(-25.2%)**(기본 `full` 모드도 `60,389자`, `-13.5%`)로 줄어듭니다.
3. **레버 2 — 2단계 점진적 사진 해상도 (`tools/blog/view_images.py`)**:
   - 1차 전체 훑기 기본 해상도를 `1024px → 512px`로 낮춰 사진 1장당 비전 토큰을 **`~1,049 tok → ~262 tok`(-75.0%, 25장 기준 약 20,000 tok 절약)**으로 줄였습니다. 메뉴판·가격표처럼 작은 글씨를 읽어야 하는 사진 1~2장만 선택적으로 `max_side=1024`로 다시 확대해 봅니다.
4. **레버 3 — 지휘자/집필자 컨텍스트 격리 (`core/writing/style.py`, `tools/blog/get_style_guide.py`)**:
   - `DRAFT_WRITER=gemini`일 때 스타일 가이드 전문(`12,949자+`)은 서버 메모리(`writing_sources`)에 보관해 집필자인 Gemini에게만 넘기고, 지휘자인 Claude에게는 핵심 규칙만 추린 **경량 조율 요약(`1,285자`, -90.1%)**만 반환합니다(필요 시 `full=True`로 전문 열람 가능).
5. **레버 4 — 5종 비동기 상태 조회 `45초` 롱폴링 통일**:
   - `search_keywords_status`, `gemini_draft_status`, `discussion_status`, `youtube_sync_status`, `draft_status`(ID 지정 시)의 대기 기본값을 `10초 → 45초`(상한 55초, Claude Desktop 80초 제한 안전 여유 확보)로 통일해 불필요한 폴링 턴을 **약 75% 줄였습니다**.
6. **레버 5 — 리뷰어 동적 라우팅 & 쿼터 보호 (`agents/peer_review/scripts/peer_review.py`)**:
   - `--set-claude-exhausted true`로 설정(상태 파일 `~/.naver-blog-writer/peer_review_mode.json`)하면 모든 코드 리뷰가 **세션이 완전히 분리된 `Gemini 4 Neon (High)`**로 자동 고정되며, Claude 사용량이 돌아왔을 때 `--set-claude-exhausted false` 한 줄로 원래 기본인 Claude Opus 5.5로 즉시 복귀합니다. `auto` 모드에서는 예기치 못한 Claude 쿼터 오류 시 1회 자동 폴백도 수행합니다.
7. **리포트 운영 규칙 개편 (`TESTING_POLICY.md`, `tests/reports/README.md`)**:
   - 완료된 `[x]` L4 항목은 `history.md`에 아카이브하고 `latest_report.md`에서 제거해 미완료 항목만 깔끔하게 유지하며, `history.md`는 비전공자·면접관도 이해할 수 있는 쉬운 스토리텔링으로 적도록 규약화했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **리뷰어 & 토큰 실측**: Batch 1을 가장 먼저 적용한 덕분에, **바로 이 Batch 1~3의 코드 리뷰 6회(총 ~250,391 tok) 자체가 전부 원장에 자동 기록되고 Claude 쿼터를 단 1토큰도 쓰지 않고 완료**되었습니다! (Batch 1 리뷰: **~128,982 tok** — R1 ~81,493 + R2 ~47,489)
- **Diff 1라운드에서 실제 누락 버그 1건 + 안전성/정확도 보강 4건 포착**:
  1. **런타임 안내 문구에 남아 있던 `wait_seconds=10` 잔존 10곳**: 도구 파라미터 기본값은 `45초`로 바꿨는데, 실제 실행 시 도구가 Claude에게 돌려주는 `"다음 단계(next)"` 안내 문자열(`write_post.py` 3곳, `search_keywords.py` 3곳, `discuss_post_plan.py` 등)에 `wait_seconds=10`이 그대로 남아 있었습니다. 이대로 두면 Claude가 안내 문구대로 `10`을 명시 전달해 롱폴링 절감 효과가 무효화될 뻔했습니다 → 코드 전수 검색(`grep`)으로 10곳 모두 `45`로 통일해 0건 잔존을 확인했습니다.
  2. **동기/비동기 도구 래퍼 호환, 미사용 파라미터 정리, 오류 시 토큰 기록 유실 방지**: `_wrap_with_telemetry`가 동기(`def`)·비동기(`async def`) 도구를 모두 감싸도록 보강하고, `load_coordinator_digest`의 미사용 인자를 제거했으며, 리뷰 검증 실패·자동 폴백 시에도 `usage`와 실제 사용 모델명이 원장에 정확히 남도록 수정했습니다.

### 검증 및 테스트 결과
- **전/후 핵심 지표 변화**:
  - 고정 프롬프트+스키마: `69,777자` → **`60,389자`(-13.5%, full)** / **`52,198자`(-25.2%, blog 프로필)** (`INSTRUCTIONS` 단독 `-43.7%`)
  - 사진 1장당 비전 토큰: `~1,049 tok` (`1024px`) → **`~262 tok` (`512px`, -75.0%)**
  - Gemini 모드 스타일 가이드 Claude 반환량: `12,949자+` → **`1,285자`(-90.1%)**
  - 비동기 상태 조회 폴링 턴: `10초` 간격 → **`45초` 롱폴링(왕복 ~75% 감소)**
  - Batch 1~3 코드 리뷰 6회 Claude 소모량: **`0 tok`** (독립 `Gemini 4 Neon (High)` 자동 라우팅, 총 `~250,391 tok` 원장 계측)
- **자동 테스트**: **PASS 18 · FAIL 0 · SKIP 1** (`telemetry_test` **9/9**, `peer_review_test` **14/14**, `draft_job_test` 3/3, `mcp_contract_test` 20/20 포함 전체 통과)
- **상호 코드 리뷰**: 독립 세션 **Gemini 4 Neon (High)** Diff 2라운드 **`APPROVE`**
- **사람 최종 확인(L4)**: Claude Desktop 재시작 후 `check_setup` 원장 출력 및 실글 1편 토큰 체감 확인 대기([`latest_report.md`](./latest_report.md) C-1)

<details>
<summary>기술 상세 보기 (변경 파일 · 리뷰 토큰 기록)</summary>

- 신규: `src/naver_blog_writer/common/telemetry.py`, `tests/unit/telemetry_test.py`
- 수정: `src/naver_blog_writer/config.py`, `src/naver_blog_writer/common/agy_acp.py`, `src/naver_blog_writer/server.py`, `src/naver_blog_writer/tools/__init__.py`, `src/naver_blog_writer/tools/system/check_setup.py`, `src/naver_blog_writer/tools/blog/{view_images,get_style_guide,write_post,draft_status,search_keywords,search_keywords_status}.py`, `src/naver_blog_writer/tools/writing/{discuss_post_plan,discussion_status,prepare_writing_packet,gemini_draft_status}.py`, `src/naver_blog_writer/tools/youtube/{fetch_youtube_updates,youtube_sync_status,discuss_youtube_strategy}.py`, `src/naver_blog_writer/core/writing/{style,writing_rules,editorial_council,gemini_writer}.py`, `src/naver_blog_writer/youtube/sync_job.py`, `src/naver_blog_writer/prompts/{write,sync_youtube}.py`, `agents/peer_review/{code_peer_review.md,scripts/peer_review.py}`, `tests/{TESTING_POLICY.md,run_integrity.py,reports/README.md,unit/README.md,unit/peer_review_test.py,integration/gemini_writer_test.py}`, `CLAUDE.md`, `README.md`, 각 폴더 `README.md`
- 토큰 원장(`token_ledger.jsonl`): Diff R1 입력 ~80,281 / 출력 ~1,212 tok (113.3s) · Diff R2 입력 ~47,211 / 출력 ~278 tok (33.9s)

</details>

---

## 2026-12-13 00:52 — 포포몬 등 중첩 Tailwind/React 래퍼 협찬 배너 추출 수정

### 무엇이 문제였나요?
- 포포몬 캠페인 페이지(`popomon.com/next/campaign/355998`)에 실제 스폰서 배너가 표시되어 있는데도 `fetch_sponsor_banner`가 2회 연속 `banner_not_found`를 반환했습니다.
- 실제 렌더링 DOM과 Next.js 번들을 확인한 결과, 포포몬은 선정된 체험단 로그인 시 `450×100` 실제 PNG 이미지(`bottomImgView/{id}/{uIdx}`, `alt=""`)를 텍스트가 없는 스타일 래퍼 `<div>` 안에 넣고, 복사 버튼도 `<button>`이 아닌 React `<div>`(`onClick` 클로저)로 렌더링했습니다. 기존 Tier 3의 `img.closest('..., div')`가 빈 `<div>`에서 바로 멈춰 상위 `"스폰서 배너"` 안내 문맥을 읽지 못한 것이 원인이었습니다.

### 어떻게 고쳤나요?
- **범용 상향 문맥 탐색 추가**: 특정 사이트 URL을 하드코딩하지 않고, `sponsor_banner.py`의 Tier 3 및 비활성 탭 폴백(`tabFallback`)에서 이미지 상위 컨테이너를 최대 6단계(`MAIN`/제외 영역 도달 전, 텍스트 400자 이하)까지 올라가며 협찬 문맥을 찾도록 개선했습니다.
- **오탐 차단 가드 강화**: 상위 탐색 중 다른 배너 크기 이미지가 공존하는 컨테이너를 만나면 즉시 중단(`hasOtherBannerImg`)해 매장 사진·썸네일에 배너 문맥이 전염되는 오탐을 막았고, `.svg` 장식 아이콘도 제외했습니다.
- **실패 재현(Failure-First) 픽스처 고정**: 포포몬 익명화 픽스처(`popomon_campaign_banner.html`)로 수정 전 `banner_not_found` 실패를 먼저 재현한 뒤 `FAIL → PASS` 전환을 확인하고, 모바일 오버레이·PHP 중첩 테이블·다중 이미지/미로드 숨김 이미지·대형 SVG 오탐 차단 회귀 테스트를 추가했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
- **Plan 리뷰(Claude Opus 5.5, 1라운드 `APPROVE`)**: 차단 0건. 보조 제안 2건(`hasOtherBannerImg` 불리언 함수명 단순화, 숨김·미로드 이미지 공존 오탐 회귀 테스트 추가)을 구현에 반영했습니다.
- **Diff 리뷰 1라운드(Claude Opus 5.5) — 실제 회귀 버그 1건 + 단순화 1건 포착**:
  1. **`depth 0` 400자 초과 긴 섹션의 기존 앞 400자 협찬 문맥 매칭 회귀** (`core/analysis/sponsor_banner.py`)
     - **놓쳤던 문제**: 기존 Tier 3·`tabFallback`은 첫 컨테이너(`depth 0`) 텍스트를 앞 400자로 잘라 `sponsorRe`를 검사했지만, 새 `findSponsorContext`가 `depth 0`에서 400자 초과 시 `break`하고 최종 반환을 `matched: false`로 고정해 버려 앞 400자 안에 `"스폰서 배너"`가 있는 긴 섹션/비활성 탭이 탈락하는 회귀가 생겼습니다.
     - **왜 꼭 고쳐야 했는가 (실사용 영향)**: 실제 체험단 페이지 중 본문 안내와 배너가 하나의 긴 `<section>`이나 비활성 탭(`textContent`가 400자 초과하기 쉬움) 안에 함께 들어 있는 사이트(강남맛집 등)에서 기존에 되던 배너 추출이 조용히 깨질 수 있었습니다.
     - **수정 및 회귀 방지**: 최종 반환의 `matched`를 `sponsorRe.test(baseTxt)`로 복원해 기존 `depth 0` 앞 400자 검사 동작을 그대로 유지(상위 `depth > 0` 400자 상한 가드는 유지)하고, `sponsor_banner_test`에 500자+ 긴 섹션 앞부분 배너 회귀 테스트(`long-section-depth0`)를 추가했습니다.
  2. **중복 이미지 URL 추출식 단순화**: 5곳에서 반복되던 `(el.currentSrc || el.src || el.getAttribute('data-src') || '').trim()`을 `imgSrc(el)` 한 줄 헬퍼로 통합했습니다.

### 검증 및 테스트 결과
- **자동 테스트**: **PASS 17 · FAIL 0 · SKIP 1** (`--live` 미지정 — `ruff` 통과, `sponsor_banner_test` 51/51, `fixture_replay_test` 9/9, `mcp_contract_test` 20/20 포함 전체 통과)
- **상호 코드 리뷰**: Claude Opus 5.5 Plan 1라운드 `APPROVE` + Diff 2라운드 **`APPROVE`** (Diff 1라운드 지적 1건·단순화 1건 전부 반영·회귀 검증 완료)
- **사람 최종 확인(L4)**: Claude Desktop 재시작 후 실제 포포몬 선정 캠페인 URL 배너 자동 추출 및 에디터 붙여넣기 확인 대기(`[latest_report.md](./latest_report.md)` A-4)

<details>
<summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- 신규: `tests/fixtures/popomon_campaign_banner.html`
- 수정: `src/naver_blog_writer/core/analysis/sponsor_banner.py`, `src/naver_blog_writer/core/analysis/README.md`, `tests/fixtures/README.md`, `tests/system/fixture_replay_test.py`, `tests/integration/sponsor_banner_test.py`, `tests/reports/latest_report.md`, `tests/reports/history.md`

</details>

---

## 2026-12-12 23:55 — 네이버 키워드 10~15개 사전 검색(AI 브리핑·블로그 탭 상위 10개) 및 초안·`fill` 고도화

### 무엇이 문제였나요?
- 기존 글 분석 4종(내 글 5 + 경향 10 + 같은 장소 리뷰 10 + 협찬 5)은 문체·포맷·차별화 중심이라, 바뀐 네이버 검색(통합검색 AI 브리핑 인용 + 블로그 탭 상위노출 어순)에 맞춰 글을 쓰기 전에 후보 키워드를 실제 네이버에 검색·검증하는 단계가 없었습니다.
- 또한 기존 초안 본문에 `"매장 외관 모습이에요"`, `"메뉴판이에요"` 같은 사진 캡션형 중계 문장이 들어가고 `fill` 추천 문구가 15~28자 추상 상투어에 머물러 사용자가 발행 전 직접 지우고 다시 쓰는 불필요한 과정이 많았습니다.

### 어떻게 고쳤나요?
- **네이버 키워드 10~15개 사전 검색 엔진 & 비동기 MCP 도구 2종 신설**: `core/analysis/search_keywords.py`, `tools/blog/search_keywords.py`, `tools/blog/search_keywords_status.py`를 추가해 통합검색(AI 브리핑 노출 여부·요약 불릿·`'출처 N건 전체보기'` 비-링크 안전 클릭 확장·출처 스니펫·상단 섹션·연관어), 블로그 탭 상위 10개(제목·스니펫·강조 키워드·내 블로그 순위), 보조 자동완성만 SERP로 수집합니다(타인 본문 열람 없음 · 기존 `place_reviews` 및 썸네일 3단계 100% 유지).
- **트래픽 보호 · 비동기 안정성 · 표절 범위 분리**: 키워드 간 2.5~4.5초 랜덤 휴식·5개마다 6.0~9.0초 배치 휴식, 24시간 원자적 캐시(100% 적중 시 Chrome 미실행 즉시 반환), `browser.is_busy()` 사전 잠금 충돌 차단, CAPTCHA/403/429 즉시 중단, 재귀 URL·로컬 경로·도메인 제거 + 25KiB 바이트 상한 보장, 전건 실패 시 `status="failed"` 및 기존 유효 evidence 보호, `archive.copied_lines()` AI 인용 스니펫 한정 표절 차단을 구현했습니다.
- **유튜브 `_ctEBxU2CmI` 전략 내재화(A안) + `style/default.md` 0절 최우선순위 반영**: AI 브리핑 3단계 전략, 도입 첫 1~2줄 가치 입증(헛인사 배제), 사진 속 메뉴판·가격표의 본문 텍스트화, `search_keywords` 인사이트의 0절 전략 1순위 적용을 고정 지침·토의·집필 프롬프트에 일괄 동기화했습니다.
- **초안 "사진 캡션 느낌 탈피" 및 다중 근거 `fill` 3줄 고도화**: `post_analysis.py`·`place_reviews.py`에 6개 구역 표현 재료(`section_expressions`)를 추가하고, `formatting.py`에 엄격 앵커링된 `CAPTION_NARRATION` 린트(20자 이하·무숫자·줄 전체 일치만 감지해 사실 텍스트화 오탐 0건)를 신설했으며, `fill` 추천 문구 3줄을 ① AI 인용·키워드 결합 완결형 / ② 내 말투 생생 경험형 / ③ 상황 추천·솔직 팁형(각 20~48자)으로 고도화했습니다.

### 독립 리뷰어(Clean-Context)가 잡아낸 핵심 결함과 수정 이유
> **왜 독립 세션 리뷰어가 필요했는가 (실증 사례)**: 구현자(Driver)가 직접 코드를 짜고 V-모델 자동 테스트 **17/17 전체 통과**를 확인한 직후였음에도, **구현 대화 맥락을 완전히 차단한 새 세션의 읽기 전용 리뷰어**(Gemini 4 Neon High)에게 설계안과 `git diff`만 넘기자 실사용에서 그대로 장애로 이어질 결함들이 대거 포착됐습니다. 같은 모델이라도 "내가 왜 이렇게 짰는지"에 갇힌 확증 편향을 끊어 주면 테스트 통과 너머의 실환경 버그를 잡아낼 수 있음을 보여 준 사례입니다.

#### 1) Diff 리뷰 1라운드 — 자동 테스트 17/17 통과 후에도 놓쳤던 실제 버그 4건
1. **AI 브리핑 요약 불릿의 출처 오분류 + `'출처 N건 전체보기'` 외부 `div` 우선 클릭 버그** (`core/analysis/search_keywords.py`)
   - **놓쳤던 문제**: AI 브리핑 영역(`aiRoot`)에서 출처 카드를 수집할 때 `li` 태그를 포함해 버려, AI 브리핑 요약 불릿 4개가 그대로 `cited_sources`(`source_type='기타'`)로 중복 잡혔습니다. 또한 `'출처 N건 전체보기'` 클릭 스크립트가 안쪽 `<button>`보다 바깥 감싸는 `<div>`를 먼저 찾도록 돼 있었습니다.
   - **왜 꼭 고쳐야 했는가 (실사용 영향)**: 실제 네이버 통합검색 AI 브리핑은 요약 불릿이 8~12개까지 뜨는데, 불릿이 출처 상한(12건)을 먼저 채워 버리면 **정작 분석해야 할 실제 인용 블로그 출처들이 조용히 잘려 나가는 데이터 손실**이 발생합니다. 바깥 `<div>`를 클릭하면 실제 네이버 React 버튼 핸들러가 반응하지 않아 우측 출처 패널이 아예 열리지 않는 실환경 장애로 이어집니다.
   - **수정 및 회귀 방지**: `aiRoot` 출처 탐색에서 요약 `li`·중복 불릿·네이버 안내 문구를 제외하고 블로그/방문자/날짜 메타가 있는 실제 출처 카드만 추출하게 고쳤으며, 클릭 대상을 `button, [role="button"]` 최우선으로 변경하고 `fixture_replay_test`(Replay 8: `bullets=4, sources=4`)에 회귀 검증을 고정했습니다.
2. **`sanitize_for_evidence` 따옴표 안 URL JSON 파싱 크래시 + 25KiB 바이트 상한 초과** (`core/analysis/search_keywords.py`)
   - **놓쳤던 문제**: `json.dumps()` 문자열 전체에 정규식(`re.sub`)으로 URL을 지우다 보니, JSON 안에 이스케이프된 따옴표와 URL(`"\"https://...\""`)이 함께 들어오면 닫는 따옴표 앞 역슬래시까지 잘라 먹어 **`json.JSONDecodeError` 런타임 크래시**가 발생했습니다. 또 직접 호출 시 로컬 경로(`/Users/...`)가 남았고, 15개 키워드에 AI 브리핑이 길게 붙으면 최종 페이로드가 **25KiB 상한을 넘어 35KiB+까지 팽창**할 수 있었습니다.
   - **왜 꼭 고쳐야 했는가 (실사용 영향)**: 실제 블로그 스니펫에는 인용 부호(`"`)와 주소가 수시로 섞여 있어, 검색을 다 마치고 글쓰기 패킷에 넣는 순간 **MCP 도구가 크래시해 작업 전체가 실패**하거나, 과도한 토큰 폭증·로컬 경로 유출이 벌어질 수 있는 치명적 결함이었습니다.
   - **수정 및 회귀 방지**: 문자열 일괄 치환 대신 딕셔너리·리스트·문자열을 재귀 순회하는 `_strip_locations_recursive`로 교체하고, 5단계 크기 축소 로직으로 어떤 입력에서도 `UTF-8 <= 25KiB`를 수학적으로 보장하도록 수정했습니다(`search_keywords_test`에 따옴표 URL 크래시·로컬 경로·15개 초대형 요약 25KiB 상한 회귀 테스트 추가).
3. **전건 네트워크 예외 실패 시 `status="ready"` 침묵 실패 + 기존 유효 근거 덮어쓰기 + `cache_hits` 모순** (`core/analysis/search_keywords.py`, `tools/blog/search_keywords.py`)
   - **놓쳤던 문제**: 10개 키워드가 전부 네트워크 예외로 실패(`records=[]`, `errors=[...]`)해도 작업 상태가 `"ready"`(성공)로 반환됐고, 이 빈 요약이 직전에 정상 수집해 둔 `search_keywords` 증거를 덮어써 지워 버렸습니다. 조기 차단(`blocked`) 시에도 실제 분석 건수(`analyzed_count`)보다 `cache_hits` 숫자가 더 크게 표시되는 논리 모순이 있었습니다.
   - **왜 꼭 고쳐야 했는가 (실사용 영향)**: 메인 에이전트(Claude)가 "키워드 검색 성공"으로 오판하고 빈 근거로 글을 써 버리거나, 일시적 네트워크 오류 한 번으로 정상 수집해 둔 검색 근거까지 통째로 날리는 **침묵 실패**(Silent Failure)였습니다.
   - **수정 및 회귀 방지**: `actual_cache_hits`로 실제 반환 레코드 기준 적중 수를 계산하고, `not records and errors`이면 `status="failed"`로 명확히 실패 반환하며, `analyzed_count > 0`일 때만 기존 evidence를 교체하도록 보호했습니다(`search_keywords_flow_test` 전건 실패·기존 evidence 보존 회귀 테스트 추가).
4. **검증 리포트(`latest_report.md`)·누적 이력(`history.md`) 동기화 누락 (Red Line 3)** (`tests/reports/`)
   - **놓쳤던 문제**: 통합 러너(`--write-report`)가 자동 표만 갱신해 주는 사이에 상단 요약·불변식·L4 체크리스트와 `history.md`가 직전 썸네일 작업 내용 그대로 남아 있었습니다.
   - **왜 꼭 고쳐야 했는가 (실사용 영향)**: 코드와 자동 테스트만 통과하고 사람 점검용 체크리스트와 이력이 과거 상태로 방치되면, V-모델 L4 인수 검증과 변경 추적 체계가 깨집니다.
   - **수정**: 리포트 1~5절과 `history.md`를 전면 갱신하고, 앞으로 모든 작업에서 리뷰어 포착 결함을 `history.md`에 기록하도록 `TESTING_POLICY.md`·`tests/reports/README.md` 규약까지 보강했습니다.
- **추가 단순화·세부 개선 3건**: ① 중복 `active_job()` 호출을 월러스 연산자(`:=`)로 정리, ② 출처 날짜/작성자 분리 시 첫 `·`만이 아니라 모든 가운뎃점(`replace(/·/g, ' ')`) 치환, ③ `analyzed_count == 0` 실패/차단 상태에서 오해 소지가 있는 `guide_ref 만료` 경고 억제.

#### 2) 설계(Plan) 리뷰 1라운드 — 코딩 착수 전에 사전 차단한 설계 결함 5건
- ① `youtube_guide.md` 수동 편집 시 다음 `/sync-youtube`에서 `items.json`으로 덮어쓰이는 SSOT 충돌 사전 차단(A안 고정 지침 내재화 확정), ② `browser.is_busy()` 선제 충돌 차단·100% 캐시 적중 시 Chrome 미실행 패스트패스·`asyncio.to_thread` 디스크 I/O 비동기화·evidence `replace` 정책 설계, ③ `archive.comparison_posts()`에 150편이 섞여 겹침 경고가 폭증하는 오염 차단(AI 인용 스니펫만 `copied_lines()` 85% 표절 검사에 한정), ④ `CAPTION_NARRATION` 정규식이 사실 텍스트화 문장(`"메뉴판 기준 18,900원이에요"`)을 오탐하지 않도록 20자 이하·무숫자·줄 전체 일치로 엄격 앵커링, ⑤ 신규 테스트 스위트의 `tests/run_integrity.py` 누락 사전 방지.

### 검증 및 테스트 결과
- **자동 테스트**: **PASS 17 · FAIL 0 · SKIP 1** (`--live` 미지정 — `ruff` 통과, `formatting_test` 90/90, `search_keywords_test` 15/15, `search_keywords_flow_test` 9/9, `place_blog_test` 50+, `mcp_contract_test` 20/20, `fixture_replay_test` 8/8 포함 전체 통과)
- **상호 코드 리뷰**: 독립 세션 읽기 전용 **Gemini 4 Neon (High)** Plan 2라운드 `APPROVE` + Diff 2라운드 **`APPROVE`** (위 Plan 5건 + Diff 4건 + 단순화/세부 3건 전부 수정·회귀 검증 완료)
- **사람 최종 확인(L4)**: 실제 Chrome 네이버 검색 10개+ 키워드 DOM 파싱·CAPTCHA 미발생 확인 및 실제 초안 캡션 탈피·`fill` 실사용 품질 확인 대기(`[latest_report.md](./latest_report.md)` D-1, D-2)

<details>
<summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- 신규: `core/analysis/search_keywords.py`, `tools/blog/search_keywords.py`, `tools/blog/search_keywords_status.py`, `tests/unit/search_keywords_test.py`, `tests/integration/search_keywords_flow_test.py`, `tests/fixtures/naver_nexearch_ai_briefing.html`, `tests/fixtures/naver_blog_tab_top10.html`
- 수정: `core/editor/browser.py`(`is_busy`), `core/editor/archive.py`(AI 인용 스니펫 `copied_lines` 한정), `core/analysis/post_analysis.py`·`place_reviews.py`·`tools/blog/place_reviews.py`(`section_expressions`), `core/writing/formatting.py`(`CAPTION_NARRATION`), `core/writing/editorial_council.py`(`AgreedPlan.ai_briefing_strategy`), `core/writing/writing_packet.py`, `core/writing/writing_rules.py`, `tools/__init__.py`(36개), `server.py`, `prompts/write.py`, `style/default.md`, `agents/writing_discussion/write_method_discussion.md`, `CLAUDE.md`, `README.md`, 각 폴더 `README.md`, `tests/run_integrity.py` 및 기존 테스트 스위트

</details>

---

## 2026-12-10 20:45 — 썸네일 6안(선호 17종 중 4 + 조합 2 · 분할 1)·리롤 추천 엔진 개편

### 무엇이 문제였나요?
- 기존 썸네일 추천은 고정된 7종 프리셋 중 주제별 3개만 매번 똑같이 추천해, 글을 쓸 때마다 비슷한 시안만 반복되고 `"다른 디자인으로 추천해 줘"`라고 요청해도 7종 밖의 새 디자인을 제안할 수 없었습니다.
- 구글 드라이브 `썸네일_예시` 폴더(54장) 중 사용자가 실제로 선호하는 17종(`05, 09, 10, 13, 14, 17, 19, 20, 21, 22, 24, 25, 30, 31, 32, 36, 41`)과 나머지 37장의 요소(명조·손글씨·이탤릭·하이라이트·분할 구도 등)가 추천 로직에 반영되어 있지 않았습니다.

### 어떻게 고쳤나요?
- **선호 17종 + 요소 조합 오리지널 12종(총 29종) 카탈로그 구축**: 선호 17종을 개별 정식 스타일(`ref_05`~`ref_41`)로 등록하고, 나머지 37장의 레이아웃·서체·글자 위치·강조 장식을 결합한 오리지널 리믹스 12종(`remix_*`)을 추가했습니다(번호 `05`/`#05` 및 기존 7종 별칭 호환).
- **기본 6안(선호 4안 + 조합 2안 · 폴더 사진 자동 분할 1안) 비교 시트**: 1단계에서 같은 글 폴더의 다른 사진을 자동 선별(NFC 정규화·보안 경로 검증·깨진 파일/썸네일 폴더 제외)해 6안 중 1안을 분할/인셋 시안으로 포함하고, 다중 폰트(고딕·명조·이탤릭) 조합형 렌더러로 3×2 비교 시트를 생성합니다.
- **진짜 "다른 디자인 추천"(`reroll=True`)과 글 간 자동 로테이션**: 직전 표시 스타일과 최근 확정 이력을 `style_history.json`에 원자적으로 기록해, `"다른 디자인으로 추천해 줘"` 요청 시 방금 본 안을 제외한 새 6안을 생성하고, 다음 글을 쓸 때도 최근에 쓴 스타일은 후순위로 자연스럽게 순환합니다.
- **2단계 분할 사진 일치 강제(개인정보 보호)**: 2단계(`user_confirmed=True`)에서는 폴더를 자동 재수집하지 않고, 1단계에서 사용자가 확인한 `split_source_paths`를 `extra_source_paths`로 명시 전달할 때만 GPS가 제거된 분할 배경 1장을 합성해 일회용 `cloudflared` 터널로 업로드합니다.

### 검증 및 테스트 결과
- **자동 테스트**: **PASS 15 · FAIL 0 · SKIP 1** (`--live` 미지정 — `ruff` 통과, `thumbnail_test` **20/20**, `thumbnail_flow_test` **17/17**, `mcp_contract_test` **19/19** 포함 전체 통과)
- **상호 코드 리뷰**: Claude(`claude-opus-5-5`) Plan 2라운드 `APPROVE` · Diff 2라운드 `APPROVE` (1라운드 피드백: 리포트·이력 갱신, `inset_circle` 2장 수량 일치, `get_shown_styles_for_source_sync` 재사용·미사용 `full_soft` 제거, `#19` 체크박스 직접 그리기 반영 완료)
- **사람 최종 확인(L4)**: **통과 완료 (Canva 4/4 확인 완료)** — `check_setup` `cloudflared` 확인, 1단계 6안 비교 시트 macOS 미리보기, 2·3단계 Canva 최종 검토 및 `썸네일/` 저장 통일, 리롤(`reroll=True`)·분할 시안 Canva 업로드 실사용 확인 완료 (`2026-12-13` `latest_report.md`에서 아카이브됨)

<details>
<summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- `core/writing/thumbnail.py`: 선호 17종(`PREFERRED_STYLES`) + 조합 리믹스 12종(`REMIX_STYLES`), `normalize_style_id()`(번호/별칭 호환), `_norm_path_key()` NFC 정규화, `collect_sibling_photos_sync()`·`validate_extra_source_paths_sync()`, `style_history.json` 원자적 저장(`shown_by_source`·`recent_confirmed`), 6안 추천·리롤 순환(`recommend_style_candidates`), 다중 폰트·분할/인셋 컴포저(`_compose_split_base`·`_render_style_tile`), Stage 2 분할 배경 터널 합성 및 `source_key` 구성별 격리
- `tools/blog/plan_thumbnail.py`: `style_ids`·`reroll`·`custom_design_note`·`extra_source_paths` 추가, Stage 1 자동 보조 사진 선별 및 `split_source_paths` 반환, Stage 2 자동 재수집 금지 및 분할 시안 `extra_source_paths` 필수 강제(`inset_circle` 2장 기준 일치)
- `server.py`, `prompts/write.py`, `style/default.md`, `CLAUDE.md`, `README.md`, `core/writing/README.md`, `tools/blog/README.md`: 6안·리롤·`extra_source_paths` 지침 및 문서 동기화
- `tests/unit/thumbnail_test.py`(20/20), `tests/integration/thumbnail_flow_test.py`(17/17), `tests/system/mcp_contract_test.py`(19/19), `tests/run_integrity.py`

</details>

---

## 2026-12-09 15:04 — 협찬 배너 상단·하단 위치 불일치 자동 차단 가드 추가

### 무엇이 문제였나요?
- 아실리아 청담점 실사용 테스트(L4)에서 디너의여왕 배너 추출과 썸네일 3단계·`썸네일/` 저장·임시저장이 모두 정상 통과했지만, **배너가 본문 맨 위가 아니라 맨 아래에 들어간 현상**이 로그에서 발견됐습니다.
- 원인을 확인해 보니 서버는 분명히 **"최상단 배치"**로 정확히 알려 주었지만, 디너의여왕 배너 파일명이 옛 이름(`1648730_footer.jpg`)이라 AI가 파일명의 `footer`만 보고 하단 배너로 착각했고, 임시저장 단계에서 이를 막아 주는 위치 검사 가드가 없었습니다.

### 어떻게 고쳤나요?
- **임시저장 단계 위치 일치 강제 가드 추가**: 캠페인 안내 기준이 **최상단**인 배너를 본문 아래에 두거나, 반대로 **하단** 배너를 본문 맨 위에 두면 미리 점검(`dry_run`)에서 경고하고 실제 임시저장 시에도 **저장을 즉시 거부**해 올바른 자리에 다시 넣도록 막았습니다.
- **안내 문구 보강**: 배너 안내에도 "이미지 파일명(`_footer` 등)에 속지 말고 캠페인 위치 기준대로 넣으라"는 주의 문구를 추가하고, 임시저장 도구 설명에 남아 있던 옛 링크 안내 1줄도 함께 정리했습니다.

### 검증 및 테스트 결과
- **자동 테스트**: **PASS 15 · FAIL 0 · SKIP 1** (`--live` 미지정 — 협찬 배너 통합 테스트 **46/46 통과**: `dry_run` 경고·`dry_run=False` 저장 거부·최상단 허용·하단 배너 상단 차단·마무리 상자 없음/구형 캐시 호환 모두 검증)
- **상호 코드 리뷰**: Claude(`claude-opus-5-5`) Plan 2라운드 승인 · Diff 1·2라운드 피드백(L4 부분 확인 경계 통일·`dry_run` 경고 테스트 추가·수치 일치) 반영 완료
- **사람 최종 확인(L4)**: **통과 완료 (A-1~A-3 확인 완료)** — 강남맛집 무크래시·배너 추출, 네이버 에디터 배너 표시·대표사진 배지·순서, 미사용 초대권 게이트 및 사용 후 배너 삽입 확인 완료 (`2026-12-13` `latest_report.md`에서 아카이브됨)

<details>
<summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- `tools/blog/write_post.py`: `_resolve_banners()` `position_hint` 보존, `_banner_position_errors()` 신설(`dry_run` 경고 + `dry_run=False` `ValueError` 저장 거부), `write_post.__doc__` 구식 `link` 설명 1줄 동기화
- `core/analysis/sponsor_banner.py`: `placement_guide`에 `_footer` 파일명 착시 금지 및 위치 불일치 저장 거부 명시
- `tests/integration/sponsor_banner_test.py`: 46/46 통과(상단/하단 오배치 `dry_run` 경고·저장 거부·정상 배치·무 `quote`·미기재 캐시 회귀 검증)

</details>

---

## 2026-12-09 14:03 — 썸네일 시각 비교 시트·최종 검토 강제·`썸네일/` 저장 통일 · 이력 가독성 개편

### 무엇이 문제였나요?
1. **디자인을 말로만 설명해 선택이 어려움**: 썸네일을 만들기 전 "화이트 라벨 테이프", "소프트 베일 프레임"처럼 글로만 설명해서 내 사진 위에 어떤 느낌으로 나올지 상상하기 어려웠습니다.
2. **캔바 제작 후 최종 검토 없이 바로 반영되는 일관성 부족**: 키테 글에서는 캔바 편집 링크를 먼저 보여 주고 사용자가 수정한 뒤 `"캔바 완료"`로 확인받았지만, 아실리아 글에서는 최종 검토를 묻지 않고 곧바로 글에 넣어 버렸습니다.
3. **구글드라이브 썸네일 저장 여부 불일치**: 아실리아 글에서는 완성된 썸네일이 구글드라이브에 저장됐는데, 키테 글에서는 내부 캐시 폴더에만 남고 구글드라이브에는 저장되지 않았습니다.
4. **이력 문서 가독성 및 문서 기준 정리 필요**: `history.md`가 넓은 4열 표로 되어 있어 GitHub에서 가로 스크롤과 줄바꿈 깨짐이 심했고, 코드 용어 위주라 한눈에 파악하기 어려웠습니다. 또한 문서마다 글 집필 주체(`Gemini 4 Neon`) 표기와 상호 코드 리뷰 시 상대 의견을 무조건 따르지 않는 원칙을 명확히 고정할 필요가 있었습니다.

### 어떻게 고쳤나요?
- **1단계(시각 예시 비교)**: 썸네일을 만들기 전 외부로 사진을 보내지 않고, 내 실제 대표사진에 추천 3종 레이아웃과 제안 문구를 입힌 비교 이미지를 로컬에서 만들어 **macOS 미리보기(Preview) 창으로 자동 표시**합니다. *(원하면 7종 전체 비교도 가능)*
- **2단계(최종 검토 강제)**: 캔바에서 썸네일을 만든 뒤에는 반드시 작업을 멈추고 편집 링크를 보여 주도록 **코드 레벨 차단 장치**를 넣었습니다. 사용자가 직접 확인·수정하고 `"캔바 완료"`라고 답하기 전에는 썸네일을 내려받거나 글에 넣을 수 없습니다.
- **3단계(구글드라이브 `썸네일/` 폴더 저장 통일)**: 완성된 썸네일은 매번 **해당 글의 구글드라이브 사진 폴더 안 `썸네일/` 하위 폴더**에 자동 저장되도록 통일했습니다. 나중에 같은 폴더를 다시 스캔해도 `썸네일/` 안의 파일은 일반 본문 사진으로 중복 수집되지 않게 막았습니다.
- **문서·규약 정리**: 모든 주요 문서의 글 집필 주체를 **`Gemini 4 Neon` 고정**으로 통일하고(토의는 Claude와 함께, 최종 글 집필은 항상 Gemini 4 Neon), 상호 코드 리뷰 규약에 "상대 피드백을 무조건 따르지 않고 타당성을 직접 재검토한 뒤 꼭 필요한 것만 수정한다"는 원칙을 추가했습니다. `history.md`도 가로 스크롤 없는 세로 카드 형식으로 전면 개편했습니다.

### 검증 및 테스트 결과
- **자동 테스트**: **PASS 15 · FAIL 0 · SKIP 1** (`--live` 미지정 — 썸네일 단위 17/17 · 썸네일 흐름 통합 13/13 · 계약 테스트 19/19 · 문법 검사 통과)
- **상호 코드 리뷰**: Claude(`claude-opus-5-5`) Plan 2라운드 승인 · Diff 1라운드 즉시 승인 (`blocking 0`)
- **사람 최종 확인(L4)**: **통과 완료 (`2026-12-09 14:35`, 아실리아 청담점 실사용 확인)** — macOS 미리보기 3종 비교 시트 표시 → 캔바 제작 후 4분간 사용자 최종 검토(`'캔바 완료'`) 대기 → 구글드라이브 `아실리아_청담점(26.12.08)/썸네일/canva_thumbnail_326d59c3.jpg` 자동 저장 → 임시저장 `saved` 확인 완료

<details>
<summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- `core/writing/thumbnail.py`, `tools/blog/plan_thumbnail.py`, `tools/blog/import_canva_thumbnail.py`: 추천 3종·전체 7종 Pillow 비교 시트 렌더링, `HEADLESS=false` macOS `open -a Preview`, `last_plan.json` 폴더 기억, `user_approved_final=False` 기본 차단 게이트, `<글 폴더>/썸네일/` 자동 저장 통일
- `common/media.py`, `tools/blog/scan_media.py`: 재귀 스캔 시 NFC 기준 `썸네일/` 하위 폴더 제외
- `agents/peer_review/code_peer_review.md`, `agents/peer_review/scripts/peer_review.py`: 4-2절 Driver 독립 재검토 원칙 추가
- `CLAUDE.md`, `README.md`, `agents/writing_discussion/write_method_discussion.md`, `style/default.md`, `server.py`, `prompts/write.py`, 폴더 `README.md`: `Gemini 4 Neon` 집필 주체 고정 및 3단계 썸네일 계약 동기화
- `tests/unit/thumbnail_test.py`(17/17), `tests/integration/thumbnail_flow_test.py`(13/13), `tests/system/mcp_contract_test.py`(19/19)

</details>

---

## 2026-12-09 13:17 — 미사용 초대권 안전 안내 및 디너의여왕 순수 이미지 주소 배너 추출

### 무엇이 문제였나요?
1. **사용처리 전 초대권 화면에는 배너가 아직 없음**: 디너의여왕 방문 초대권 화면을 직접 확인해 보니, 매장에서 `초대권 사용처리` 버튼을 누르기 전(`체험 필요` 상태)에는 페이지에 스폰서 배너가 아예 표시되지 않았습니다. 그렇다고 AI가 대신 버튼을 누르면 방문 전 체험권이 날아가는 사고가 납니다.
2. **사용처리 후 배너 코드 형식 불일치**: 사용처리를 누른 뒤 나타나는 `스폰서배너 코드 복사` 버튼은 HTML 태그(`<img ...>`)가 아니라 **이미지 주소 한 줄**(`..._footer.jpg`)을 숨겨 두고 있었는데, 기존 추출기가 HTML 태그만 찾도록 되어 있어 배너를 놓쳤습니다. 바로 위에 있는 작은 경고 그림을 배너로 착각할 위험도 있었습니다.

### 어떻게 고쳤나요?
- **특정 사이트에 묶이지 않는 범용 규칙**으로 미사용 초대권/체험권 감지 기능을 추가했습니다. 배너가 없고 화면에 `초대권 사용처리`·`체험권 사용` 같은 버튼이 보이면, AI가 절대 자동 클릭하지 않고 **이미 로그인된 크롬 창에 초대권 화면을 띄워** "매장 방문을 마치셨나요? 직접 사용처리를 누른 뒤 완료라고 알려 주세요"라고 묻게 했습니다.
- 복사 버튼이 가리키는 값이 HTML 태그뿐 아니라 **순수 이미지 주소 한 줄**이어도 배너로 정상 추출하고, 주변의 작은 경고 그림이나 키워드 복사 버튼은 오탐하지 않도록 우선순위와 크기·SVG 필터를 보강했습니다.

### 검증 및 테스트 결과
- **자동 테스트**: 실환경 초대권 사용 전·후 화면을 본뜬 실패 재현 테스트 **5/7 실패 → 7/7 통과**, 전체 **15/15 통과**
- **상호 코드 리뷰**: Claude(`claude-opus-5-5`) 설계 2라운드 승인 · 구현 2라운드 승인
- **사람 최종 확인(L4)**: **부분 통과 (`2026-12-09 14:35`, 아실리아 청담점 실사용 확인)** — 사용처리 완료된 디너의여왕 초대권에서 순수 이미지 주소 배너 자동 추출·임시저장 통과 완료 *(미사용 초대권 창 오픈 및 15:04 위치 가드 적용 후 최상단 자동 배치는 다음 체험단 진행 시 최종 확인 대기)*

<details>
<summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- `core/analysis/sponsor_banner.py`, `tools/blog/fetch_sponsor_banner.py`: 범용 `unusedVoucherButtonRe`(전체 텍스트 앵커로 `'초대권 사용완료'`·`'이용권 사용내역'` 비오탐), `plainImageUrlRe`(확장자 기반 단일 패턴 + 프로토콜 상대 URL 지원), `status="voucher_unused"` 시 로그인된 Chrome 창 자동 오픈
- `tests/fixtures/dinnerqueen_voucher_unused.html`, `dinnerqueen_post_use_banner.html`: 익명화 Failure-First 픽스처 2종
- `tests/system/fixture_replay_test.py`(7/7), `tests/integration/sponsor_banner_test.py`(43/43), `tests/system/mcp_contract_test.py`(19/19)

</details>

---

## 2026-12-09 01:29 — 디너의여왕 배너 크래시 및 캔바 사진 업로드 429·DNS 실패 해결

### 무엇이 문제였나요?
1. **실제 체험단 사이트에서 배너 수집이 3회 연속 오류로 중단**: 광고·추적 요청이 수십 개씩 뜨는 실제 체험단 페이지(디너의여왕 등)에서 보안 검사가 끝나기 전에 브라우저를 닫으며 내부 충돌이 대량 발생해 배너 수집 자체가 실패했습니다. 또한 여러 체험단 사이트가 쓰는 클립보드 복사 속성(`data-clipboard-*`)과 숨겨진 코드 영역을 읽지 못했습니다.
2. **캔바에 내 로컬 사진을 올리는 임시 연결이 실패**: 임시 인터넷 연결(`cloudflared`)을 연 직후 너무 빨리 접속을 확인해 맥에 "없는 주소" 기록이 남아버렸고, 바로 다시 시도할 때 기존 정상 연결을 닫고 새 연결을 열려다 속도 제한(`429` 오류)에 걸려 실패했습니다.

### 어떻게 고쳤나요?
- **배너 수집 안정화**: 페이지 주소 검사 결과를 호스트별로 기억해 불필요한 반복 조회를 줄이고, 페이지를 닫을 때 남은 요청을 안전하게 정리해 크래시를 원천 차단했습니다. 또한 범용 클립보드 복사 속성과 숨겨진 코드 박스 추출을 추가하고, `1×1` 크기의 추적용 투명 픽셀은 배너로 착각하지 않게 막았습니다.
- **캔바 사진 임시 연결 안정화**: 맥 로컬 주소 조회 전에 글로벌 DNS(`1.1.1.1`)로 연결 준비를 먼저 확인해 주소 캐시 오류를 없앴고, 같은 사진으로 다시 호출하면 이미 열려 있는 연결을 그대로 재사용(유효시간 120초·최대 5회 다운로드)해 속도 제한 오류를 막았습니다.

### 검증 및 테스트 결과
- **자동 테스트**: 실환경 읽기 스모크 포함 **16/16 전체 통과** (실패 재현 3/5 → 5/5 통과, 실환경 스모크 8/8 통과)
- **상호 코드 리뷰**: Claude(`claude-opus-5-5`) 구현 2라운드 승인
- **사람 최종 확인(L4)**: 실제 키테 협찬 글로 **6/7 항목 통과** 확인 (실제 내 1MB 사진 캔바 자동 업로드 성공 · 하단 추천 글 링크·이모지·굵게·임시저장 `saved` 확인 완료)

<details>
<summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- `core/analysis/sponsor_banner.py`: 호스트별 DNS 캐시, `_safe_continue`/`_safe_abort`, `page.unroute_all(behavior="ignoreErrors")`, Tier 2 클립보드 속성·숨김 `<textarea>`/`<input type="hidden">` 추출, Tier 3 실제 표시 크기 검사
- `core/writing/thumbnail.py`: Cloudflare `1.1.1.1` DoH 사전 확인, 활성 터널 재사용(`refresh_ttl`), 429 4초 백오프 1회 재시도, `TUNNEL_TTL_SEC=120`·`TUNNEL_MAX_GETS=5`
- `tests/fixtures/dinnerqueen_clip_banner.html`, `fixture_replay_test`(5/5), `thumbnail_flow_test`(10/10), `live_readonly_smoke --live`(8/8)

</details>

---

## 2026-12-08 23:46 — 글 하단 같은 카테고리 추천 글 링크 자동 삽입

### 무엇이 문제였나요?
- 독자가 글을 다 읽은 뒤 내 블로그의 다른 글까지 이어서 클릭하도록, **모든 글 맨 아래에 같은 주제(맛집·카페·여행 등)의 내 다른 글 1개**를 고정 안내 문구와 함께 자동으로 넣고 싶었습니다.
- 그런데 고정 안내 문구에 이모지와 굵은 글씨가 들어가고 매 글마다 반복되다 보니, 기존 글 검사기들이 이를 "이모지 과다", "이전 글과 문장 겹침", "허용되지 않은 임의 수정"으로 오해해 저장을 막는 충돌이 예상됐습니다.

### 어떻게 고쳤나요?
- 같은 카테고리의 내 발행글 1개만 골라 추천하고(해당 주제 글이 아직 0건이면 생략, 다른 주제로 대체 금지), 글 끝에 **`마무리 상자 → (하단 배너가 있으면 배너) → 고정 안내 4줄 → 추천 글 링크 1개`** 순서로 자동 배치하게 했습니다.
- 정확히 그 고정 안내 4줄에 한해서만 이모지 경고·이전 글 겹침 검사·원고 수정 범위 검사에서 예외 처리해 다른 본문 검사 기준은 전혀 느슨해지지 않게 지켰습니다.

### 검증 및 테스트 결과
- **자동 테스트**: 전체 **15/15 통과** (문장·형식 단위 87/87 · 겹침 검사 20/20 · 블로그 링크 통합 49/49 · 계약 18/18)
- **상호 코드 리뷰**: Claude(`claude-opus-5-5`) 설계 1라운드 승인 · 구현 2라운드 승인
- **사람 최종 확인(L4)**: 실제 네이버 블로그 임시저장 글에서 이모지·굵게·링크 카드 정상 표시 확인 완료 (`2026-12-09 02:17`)

<details>
<summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- `core/writing/formatting.py`, `core/editor/archive.py`, `core/writing/draft_review.py`: `own_link_intro_text`·`is_own_link_intro_line` 단일 원본 및 고정 4줄 한정 예외
- `core/analysis/blog_reader.py`, `tools/blog/my_post_links.py`: 같은 주제 필터·별칭(`음식`/`국내여행`)·`topic=None` 시 `recommended_post=None` 고정
- `write_post.py`, `writing_rules.py`, `server.py`, `prompts/write.py`, `style/default.md`, `README.md` 7곳 계약 동기화

</details>

---

## 2026-12-08 23:17 — Canva 연동 대표 썸네일 제작 기능 신규 도입

### 무엇이 문제였나요?
- 대표 이미지를 지정했을 때 사용자가 직접 수정할 수 있는 고화질 블로그 썸네일을 **Canva 계정에서 바로 제작해 블로그 대표사진에 반영**하는 기능이 필요했습니다.
- 실환경 테스트 중 임시 업로드 연결(`cloudflared`)이 주소를 띄운 직후 너무 빨리 접속하면 일시적으로 주소를 못 찾는 타이밍 문제도 사전에 발견했습니다.

### 어떻게 고쳤나요?
- 주제별 7종 썸네일 스타일 프리셋과 2단계 확인 흐름(임의 제작 금지)을 도입하고, 위치정보(GPS)를 지운 대표사진을 일회용 암호화 주소로 Canva에 전달한 뒤 Canva 공식 주소에서 내려받은 완성본만 보안 검사 후 저장하도록 구현했습니다.
- 연결 준비 완료 신호를 확인하고 잠시 대기한 뒤 주소를 넘겨주도록 타이밍을 보강해 실환경 테스트를 통과시켰습니다.

### 검증 및 테스트 결과
- **자동 테스트**: 실환경 읽기 스모크 포함 **16/16 전체 통과** (썸네일 단위 14/14 · 통합 9/9 · 실환경 터널 스모크 7/7)
- **상호 코드 리뷰**: Claude(`claude-opus-5-5`) 1라운드 즉시 승인
- **사람 최종 확인(L4)**: 실제 Canva 계정에서 내 사진 기반 썸네일 제작·수정·블로그 대표사진 반영 확인 완료 (`2026-12-09 02:17`)

<details>
<summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- `core/writing/thumbnail.py`, `tools/blog/plan_thumbnail.py`, `tools/blog/import_canva_thumbnail.py` 신규 추가(총 34개 도구)
- Canva 공식 도메인(`*.canva.com`, `*.canva-static.com`, `*.canva.cn`) 화이트리스트·SSRF 차단·Pillow 검증·GPS 제거
- `README.md`·`CLAUDE.md`·아키텍처/흐름도 그림 2종·`check_setup` 동기화

</details>

---

## 2026-12-07 23:34 — 강남맛집 숨김 탭 배너 추출 및 외부 주소 유지 설명 보강

### 무엇이 문제였나요?
- 실제 강남맛집 캠페인 페이지는 처음 열었을 때 숨겨져 있는 `'캠페인가이드'` 탭 안에 협찬 배너가 들어 있어, 기존 추출기가 배너를 찾지 못했습니다.
- 또한 서버 코드에는 외부 추적 주소를 그대로 유지해 붙여넣는 기능이 있었지만, AI에게 주는 도구 설명이 부족해 AI가 "파일 업로드만 가능하다"고 오해했습니다.

### 어떻게 고쳤나요?
- 첫 화면에서 배너를 못 찾았을 때만(모달 팝업·사이드바 위젯은 제외하고) **숨겨진 탭 안의 스폰서 배너까지 안전하게 읽어 오도록** 보강했습니다.
- 도구 설명과 작업 지침에 *"배너 참조를 쓰면 클립보드 붙여넣기로 외부 추적 주소를 그대로 유지한다"*는 내용을 명확히 적고 자동 계약 테스트로 고정했습니다.

### 검증 및 테스트 결과
- **자동 테스트**: 실환경 스모크 포함 **14/14 전체 통과** (실패 재현 테스트 실패 → 3/3 통과, 계약 테스트 실패 → 13/13 통과)
- **사람 최종 확인(L4)**: 실제 강남맛집 협찬 글 임시저장 시 배너 표시·대표사진 배지 유지 확인 완료 (`2026-12-09 02:17`)

<details>
<summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- `core/analysis/sponsor_banner.py`: 비활성 탭 패널 폴백 추출(`tabFallback`, 외부 버튼 클릭 없음)
- `write_post.py`, `fetch_sponsor_banner.py`, `server.py`, `prompts/write.py`: 클립보드 붙여넣기·외부 추적 URL 유지 계약 고정

</details>

---

## 2026-12-07 23:25 — 실사용·테스트 괴리 해결을 위한 V-모델 4계층 검증 체계 구축

### 무엇이 문제였나요?
- 기존 단위·가짜 화면(Mock) 테스트 10종이 모두 통과했는데도, 실제 Claude Desktop에서 강남맛집 협찬 배너를 넣으려다 실패하는 괴리가 발생했습니다.
- 가짜 화면이 실제 사이트의 숨김 탭 구조를 반영하지 못했고, 도구 설명 오해를 잡는 계약 테스트나 사람 확인 기록 체계도 없었습니다.

### 어떻게 고쳤나요?
- 테스트 구조를 **V-모델 4계층(단위 → 통합 → 시스템 계약·실패 화면 재현 → 사람 최종 확인)**으로 개편하고, 모든 테스트를 한 번에 돌리는 실행기와 검증 리포트(`latest_report.md` · `history.md`)를 신설했습니다.
- 실제 강남맛집 실패 화면을 익명화한 재현 테스트를 먼저 만들어 **수정 전 코드에서 실패가 정확히 재현되는지(Failure-First)** 확인했습니다.

### 검증 및 테스트 결과
- **실패 재현 확인 완료**: 단위 4/4 · 통합 6/6 통과 상태에서 시스템 계약 테스트와 실패 화면 재현 테스트가 정확히 실패를 포착(이후 23:34 작업에서 모두 통과로 전환)

<details>
<summary>기술 상세 보기 (변경 파일 · 세부 항목)</summary>

- `tests/TESTING_POLICY.md`, `tests/run_integrity.py`, `tests/fixtures/gangnam_tab_banner.html` 신설
- `tests/system/mcp_contract_test.py`, `tests/system/fixture_replay_test.py`, `tests/system/live_readonly_smoke.py` 신설

</details>
