# naverblog-mcp

## 1. 이 프로젝트가 무엇인가요?
- **하는 일**: Google Drive for desktop이 동기화한 로컬 사진·영상 폴더에서 Claude Desktop이 글감을 모아 네이버 블로그 초안을 쓰고, Playwright(Chrome)로 **임시저장까지만** 자동화하는 로컬 stdio MCP 서버입니다.
- **블로그 목표**: "커플 데이트의 모든 것"(맛집, 카페, 데이트, 여행, 쇼핑, 결혼 준비, 취업 준비). **사람이 직접 쓴 후기처럼 읽히는 글**로 방문자를 늘려 애드포스트·체험단·협찬 수익을 얻는 것이 목표입니다.
- **역할 분리**:
  - **Claude Desktop**: 폴더 탐색, 사진 확인, 자료 수집, 토의, 최종 사실 대조, 임시저장 접수
  - **Gemini 4 Neon**: Claude와 토의한 뒤 1·2차 원고 집필 (집필 주체 고정)
  - **MCP 서버**: 파일, 메타데이터, 브라우저 조작, 안전 검증. 이미지는 인식하지 않음
  - **인스타(`/insta`)**: 사용자가 요청할 때만 캐러셀 이미지와 캡션을 로컬 폴더에 저장 (업로드 없음)
- **기술**: Python 3.10+, `uv`(새 패키지는 `uv add`, `uv.lock` 유지), MCP Python SDK **1.x FastMCP**(`mcp[cli]>=1.25,<2`), Playwright async API, Pillow + pillow-heif, imageio-ffmpeg, yt-dlp, (선택) `cloudflared`

---

## 2. 지침이 있는 곳
같은 내용을 두 곳에 적지 않는다. **특정 파일을 열지 않아도 어길 수 있는 규칙은 이 파일에, 특정 폴더를 고칠 때만 필요한 규칙은 `rules/`에** 둔다.

| 위치 | 내용 | 읽는 때 |
|---|---|---|
| `CLAUDE.md` | 목적, 폴더 지도, 절대 규칙, 변경 등급 | 항상 |
| `.claude/rules/*.md` | 폴더별 규칙 | `paths`에 맞는 파일을 읽거나 고칠 때 자동 |
| `.claude/skills/` | `/peer-review`, `/integrity` 절차 | 실행할 때 |
| 폴더의 `README.md` | 폴더 역할과 파일 목록 | 폴더 구조를 파악할 때 |
| `style/` | 블로그·인스타 글의 기준 | 글쓰기 기준을 바꿀 때 |

---

## 3. 폴더 지도
```text
naverblog-mcp/
├── .claude/            # Claude Code 작업 환경: rules, skills, agents, hooks
├── docs/               # SmartEditor 운영 노트, 다이어그램
├── style/              # 글쓰기 기준 (default, 개인 규칙, 인스타, 유튜브 자동 갱신)
├── src/naver_blog_writer/
│   ├── server.py · config.py · login_cli.py
│   ├── common/         # 여러 기능이 함께 쓰는 유틸
│   ├── youtube/        # 유튜브 채널 수집, 압축, 가이드 만들기
│   ├── core/
│   │   ├── editor/     # 브라우저 세션, 발행 차단, 에디터 조작, 임시저장, 이력
│   │   ├── analysis/   # 내 블로그, 장소, 리뷰, 키워드, 협찬, 경향 분석
│   │   ├── writing/    # 스타일 조립, 문장 검사, 토의, 집필, 썸네일
│   │   └── instagram/  # 인스타 디자인, 캡션, 렌더, 로컬 저장
│   ├── tools/          # MCP 도구 (blog, writing, instagram, youtube, system). 파일 1개 = 도구 1개
│   └── prompts/        # 슬래시 프롬프트 (/write, /research, /insta, /sync-youtube)
└── tests/              # V-모델 4계층 테스트
```

---

## 4. 새 파일을 둘 곳과 의존성
- **두 기능 이상이 쓰면 `common/`**, 한 기능만 쓰면 그 기능 폴더에 둔다. 새로 만들기 전에 이미 있는 함수인지 먼저 찾는다.
- **의존성 방향**: `prompts/ · tools/ → core/ · youtube/ → common/ → config`. `common/`은 위쪽 폴더를 import하지 않고, `common/`·`youtube/`·`core/`는 `mcp`를 import하지 않는다.
- 모든 폴더에는 `README.md`가 있다(`.claude/` 하위 제외). 파일을 추가, 이동, 삭제하면 그 폴더의 목록도 고친다.

---

## 5. 절대 규칙 (하나라도 위반 금지)
- **발행 금지**: 발행 버튼은 `core/editor/browser.py`의 가드 스크립트와 `core/editor/editor.py`의 `safe_click()` 두 겹으로 막는다. 제거하거나 우회하지 않는다.
- **비밀 정보**: 네이버 비밀번호를 저장하지 않는다. `~/.naver-blog-writer/browser-profile`과 `.env`는 읽거나 커밋하지 않으며, `.env`는 사용자가 직접 고친다.
- **파일 접근**은 반드시 `common.media.check_allowed()`를 통과한다.
- **임시저장 한도**: 하루 한도(`DAILY_DRAFT_LIMIT`, 기본 2)와 최근 글 동기화 확인은 도구 인자로 우회할 수 없다. 실계정 테스트는 하루 1~2건 임시저장까지만 한다.
- **협찬 표기**: 협찬 글은 본문 첫 블록에 협찬 표기를 넣고, 제목에 `'내돈내산'`을 쓰지 않는다.
- **사진 수**를 임의로 줄이지 않는다. 흐림, 중복, 개인정보 사진만 빼고 보고한다.
- **`print()` 금지**: stdio 통신이 깨진다(`login_cli.py` 제외).
- **외부 콘텐츠 읽기는 9가지만** 한다. 항목별 한도는 `.claude/rules/external-content.md`에 있다.
  ① 내 블로그 글 ② 같은 장소 리뷰 ③ 최근 30일 경향 ④ 협찬 참고 블로그 ⑤ 유튜브 공개 채널 ⑥ 사용자가 준 협찬 캠페인 주소 1건 ⑦ 사용자가 확정한 Canva 썸네일 1건 ⑧ 네이버 검색 결과 ⑨ 썸네일 참고 예시

---

## 6. 변경 등급: 리뷰와 테스트를 어디까지 할지
작업을 시작할 때 등급을 정한다. **크기보다 위험도를 먼저 보고**, 애매하면 한 단계 높게 잡는다. 완료 보고에 등급과 이유를 한 줄 적는다.

| 등급 | 대상 | 순서 |
|---|---|---|
| **가벼움** | 오타, 주석, 사람이 읽는 문서 | 수정 → 보고 (리뷰·테스트 생략) |
| **보통** | 함수 하나의 버그 수정, 작은 기능, 에이전트가 따르는 지침(`CLAUDE.md`, `rules/`, skill, `style/`, 도구 설명)의 작은 수정 | 구현 → 관련 테스트 → `/peer-review diff` → 보고 → 커밋 직전 `/integrity` |
| **위험하거나 큼** | 새 기능, 여러 모듈 수정, 재현이 어려운 버그, 저장 형식 변경, 아래 위험 영역 | `/peer-review plan` → 구현 → (코드가 많이 늘었으면 `/simplify`) → 관련 테스트 → `/peer-review diff` → (실행해야 알 수 있으면 `/verify`) → `/integrity` → 보고 → 커밋 직전 `/code-review medium` |

- **요청한 일만 한다**: 함께 고쳐야 하는 테스트, README 목록, 지침은 포함한다. 그 밖에 발견한 문제는 고치지 말고 마지막에 목록으로 알린다.
- **불필요한 실행을 하지 않는다**: 벤치마크, 신구 비교, 코드가 그대로인데 통과한 테스트를 다시 돌리는 것은 요청받았을 때만 한다. 단, 이 절에서 등급별로 정한 리뷰와 테스트는 요청이 없어도 건너뛰지 않는다. 위험하거나 큼 등급은 반복 실행과 전후 비교를 포함해 필요한 만큼 확인한다.
- **위험 영역 (한 줄만 고쳐도 해당)**: 발행 차단, 임시저장과 하루 한도, 로그인·비밀 정보, 파일 경로 검사, 외부 주소 접속, 협찬 표기.
- **관련 테스트**: `ruff`, 고친 모듈의 테스트, `mcp_contract_test`. 수정을 마친 뒤 한 번 실행하고, 실패하거나 코드가 다시 바뀌었을 때만 다시 돌린다(위험하거나 큼 등급은 예외).
- **`/peer-review`**: 리뷰어는 `reviewer` 서브에이전트(`.claude/agents/reviewer.md`, Claude Opus 5.6 medium, 읽기 전용)다. **개발 대화는 모르고 저장소 코드는 직접 읽는다**(2026-12-31 사용자 요청으로 Gemini 독립 세션에서 변경). 위험 영역의 diff는 Gemini 의견도 1회 듣는다. 지적은 사실인지 확인하고 필요한 것만 반영한다.
- **`/integrity`**: 보통 등급은 여러 수정을 모아 커밋 직전에 한 번만 돌린다. 그 전의 보고에는 "전체 테스트는 커밋 전에 실행"이라고 적는다. 통과한 뒤 코드가 바뀌었으면 커밋 전에 다시 돌린다. 하나라도 실패하면 완료 보고와 커밋을 하지 않는다. 가짜 환경에서 확인하지 못한 것과 사람이 확인할 항목(L4)을 `tests/reports/`에 남긴다.
- **커밋 전 확인 hook**: 리뷰받지 않은 변경을 커밋하려 하면 `.claude/hooks/check_review.py`가 사용자에게 묻는다. 이 질문을 피하려고 다른 방법으로 커밋하지 않는다.
- **`/code-review medium`**: `--fix`를 쓰지 않는다. 지적이 사실인지 확인한 뒤 고친다. 네이버 실계정으로 `/verify`를 하지 않는다.

---

## 7. 명령어와 문서
```bash
uv sync                                                                     # .venv 생성 (uv.lock 기준)
uv run naver-blog-writer                                                    # 서버 직접 실행
uv run naver-blog-login                                                     # 터미널 로그인
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --write-report  # 전체 테스트 (/integrity 절차로 실행)
```

- 환경 변수 우선순위: Claude Desktop `env` > 레포 `.env`(gitignore) > 코드 기본값
- 설치·사용법 [`README.md`](./README.md) · 테스트 절차 [`.claude/skills/integrity/SKILL.md`](./.claude/skills/integrity/SKILL.md) · 최신 검증 리포트 [`tests/reports/latest_report.md`](./tests/reports/latest_report.md) · 에디터 DOM 함정 [`docs/smarteditor_notes.md`](./docs/smarteditor_notes.md)
