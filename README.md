# naverblog-mcp

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-FastMCP%201.x-6E56CF)
![Playwright](https://img.shields.io/badge/Playwright-Chrome-2EAD33?logo=playwright&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

Google Drive for desktop으로 동기화한 사진·영상과 블로그 자료로 네이버 블로그 글을 만들어 **임시저장**하는 로컬 MCP 서버입니다. Claude Desktop에 연결한 뒤 “11월 14일에 다녀온 젠스시 사진으로 써줘”처럼 요청합니다.

- 🔐 네이버 로그인은 사용자가 Chrome에서 직접 하고, 서버는 비밀번호를 저장하지 않고 전용 브라우저 프로필을 재사용합니다.
- 👀 최근 글과 리뷰 읽기, 장소 검색, 에디터 입력은 서버가 띄운 Chrome 창에서 볼 수 있습니다.
- 🧑‍🍳 최소 기본 규약, **유튜브 수익화 글 작성 요령(부록 C)**, 같은 카테고리 내 최근 글 5편, **최근 30일 반응(공감·댓글) 상위 10편**의 자연 어미·구어체·리듬 통계, **사람 글쓰기·AI 티 배제 + 네이버 AI 브리핑 인용 리서치**를 종합해 사람이 직접 쓴 듯한 호흡과 말투로 작성합니다.
- ✍️ 메모에 없는 맛·분위기와 메뉴 사진 설명은 `[이 부분에 직접 입력하시기 바랍니다]`와 머리말 없는 추천 문구 3줄로 남깁니다.
- 🤝 **Claude가 메인 에이전트**로 수집·판단·검토·저장을 맡습니다. 기본 작성자는 Claude이고, `DRAFT_WRITER=gemini`로 바꾸면 집필 전에 **Claude와 Gemini가 최대 2라운드 마케팅·구성 토의**(텍스트 전용)로 방향을 합의한 뒤, **Gemini**가 합의안과 같은 자료로 제목·문안과 사진 배치안을 작성합니다.
- ⏱️ Gemini 마케팅 토의, 원고 생성, 네이버 임시저장은 각각 접수 ID를 먼저 반환하고, 상태를 한 번에 최대 10초씩 조회합니다.
- 🛑 자동화는 임시저장까지만 합니다. 발행 버튼은 코드에서 차단되며 사용자가 직접 발행합니다.

## 프로젝트 구조

```text
naverblog-mcp/
├── src/naver_blog_writer/
│   ├── server.py, config.py     # MCP 등록·작업 지침, 환경 설정
│   ├── common/                  # 공통 기반 (agy_acp, media, folders, dates, notes)
│   ├── youtube/                 # 유튜브 채널 수집·Map-Reduce 압축·가이드 생성
│   ├── core/                    # 네이버 블로그 핵심 로직 (editor/·analysis/·writing/)
│   ├── tools/                   # Claude가 호출하는 MCP 도구 (blog/·writing/·youtube/·system/)
│   └── prompts/                 # 슬래시 프롬프트 (/write, /research, /sync-youtube)
├── agents/
│   ├── peer_review/             # 코드 작업 상호 리뷰 규약 및 scripts/peer_review.py
│   └── writing_discussion/      # 블로그 글쓰기 전 마케팅 토의 규약
├── docs/
│   ├── images/                  # README 아키텍처·요청 흐름 그림
│   └── smarteditor_notes.md     # SmartEditor ONE DOM 함정·운영 노트
├── style/                       # default.md 기본 가이드, style_guide.md 개인 규칙, youtube_*.md (자동 갱신)
├── tests/                       # 로컬 회귀 테스트 10종
├── CLAUDE.md, AGENTS.md         # 프로젝트 지도·개발 규칙과 에이전트 진입 포인터
└── pyproject.toml, uv.lock      # 실행 명령과 의존성
```

## 동작 흐름

### 아키텍처

![Claude Desktop의 메인 에이전트가 로컬 MCP 서버로 Google Drive 사진·영상, Chrome 네이버 자료, 웹 리서치(사람 문체·네이버 AI 브리핑 인용), YouTube 채널 /videos 전략을 수집하고, Gemini와 상호 토의(글쓰기 2R·유튜브 3R) 및 Map 압축을 거쳐 원고·요약을 주고받는 아키텍처](./docs/images/claude-gemini-architecture.png)

### 사용자가 요청하면

![날짜·장소 사진 기반 블로그 글 요청(협찬 포함)에서 자료 수집(내 글 5편·최근 30일 반응 상위 10편·장소/협찬 리뷰·유튜브 가이드 부록 C·사람 글쓰기 및 네이버 AI 브리핑 조사), Claude↔Gemini 전략 토의, Gemini 1차 원고와 서버 자동 점검(치명·경미 분류), 수정 토의, Gemini 2차 원고, 치명 항목만 수정한 임시저장까지 보여 주는 흐름](./docs/images/blog-request-workflow.png)

### 유튜브 수익화 요약 자동화 (예약 동기화)

![Claude Desktop 예약(약 3일마다 09:00) 또는 수동 요청(/sync-youtube)으로 채널 /videos 최신순 수집 및 대량 Map 압축(Gemini), 전체 요약집 기반 Claude↔Gemini 최대 3라운드 Reduce 통합 수익화 토의, 120자 검증·중복 교체·오래된 순 정리 후 youtube_guide.md(부록 C 자동 우선 반영)와 youtube_issues.md를 갱신·알림 보고하는 흐름](./docs/images/youtube-sync-workflow.png)

분석 편수는 기본값입니다. 내 글은 **같은 카테고리(예: `FOOD.zip`) 최신 5편**을 글을 쓸 때마다 읽고, 주제별 경향은 **최근 30일 반응 상위 10편**(공감 + 댓글×2 기준, `TREND_POSTS`)의 형식·자연 어미·구어체·줄 길이 리듬 수치만 **7일** 동안 재사용합니다. 같은 장소 리뷰는 장소마다 최대 **10편**, 협찬 글 작성 시 해당 협찬 사이트 참고 블로그는 최대 **5편**(`SPONSOR_REVIEWS_LIMIT`)을 읽습니다. 여기에 더해 `load_research("사람 글쓰기")`(**AI 글 티 배제 및 사람 문체 특징**)와 `load_research("네이버 AI 브리핑")`(**네이버 AI 검색 출처 인용 글쓰기 요령**) 두 리서치 노트를 확인(각각 30일 초과 시 웹 조사로 갱신)해 본문 구조·호흡과 `fill` 추천 문구에 반영합니다. `READ_OTHER_BLOGS=false`면 주제별 경향·같은 장소 리뷰·협찬 참고 분석과 두 주제의 외부 웹 검색을 생략합니다.

Gemini 모드에서는 집필 전 `discuss_post_plan` → `discussion_status`로 **Claude와 Gemini가 최대 2라운드 상호 토의**(사진 없이 텍스트 근거만으로 구성·말투·용어·키워드 차별화 합의)를 마친 뒤, `prepare_writing_packet`이 합의안과 사진 JPEG로 원고 생성을 바로 시작합니다. Claude는 `gemini_draft_status`로 결과를 기다리고, 1차 원고에 점검 문제가 있으면 직접 고치지 않고 `discuss_draft_revision`으로 Gemini와 **수정 토의**(최대 2라운드)를 한 뒤 `revise_gemini_draft`로 **Gemini가 2차 원고**를 씁니다(Gemini 집필은 총 2번). 2차 원고의 경미한 경고(문체, 줄 길이, 제목 길이 등)는 그대로 두고, 치명 항목(다른 사람 문장, 사실 오류, 촬영 시각 추정, 사진·배치 설명, 협찬 표기 등)만 Claude가 고쳐 `critical_edits`에 사유를 남깁니다. 사유 없이 바뀐 줄이 있으면 저장을 거부합니다. 1차 집필이 실패하면 이유를 알린 뒤 같은 자료를 전부 읽어 직접 씁니다. 원고는 `dry_run`으로 점검한 뒤 임시저장하며, `draft_status`가 `saved`일 때만 완료로 보고합니다.

## MCP 도구

| 구분 | 도구 | 하는 일 |
|---|---|---|
| 기준 | [`get_style_guide`](./src/naver_blog_writer/tools/blog/get_style_guide.py) | 내 최근 글·주제 경향·기본 및 개인 규칙을 묶고 `writing_ref`를 반환합니다. |
| 기준 | `recent_posts` | 겹침 비교에 쓰는 내 최근 글과 임시저장 기록을 조회합니다. |
| 기준 | `refresh_trends` | 네이버 주제별 최근 30일 반응(공감·댓글) 상위 10편의 형식·자연 어미·문체 통계를 갱신합니다. |
| 미디어 | `list_folders` | 날짜·장소로 폴더를 찾고 후보가 애매하면 확인 질문을 반환합니다. |
| 미디어 | `scan_media` | 사진·영상을 촬영순으로 정리하고 사진 묶음과 카메라 컷을 알려 줍니다. |
| 미디어 | `view_images` | 사진을 한 번에 최대 10장씩 축소해 보여 주고 집필 자료에 연결합니다. |
| 미디어 | `extract_video_frames` | 영상에서 미리보기 장면을 뽑아 집필 자료에 연결합니다. |
| 장소 | `find_place` | 네이버 지도에서 지점을 찾아 장소 ID, 주소, 지도 블록을 반환합니다. |
| 장소 | `place_reviews` | 같은 장소 리뷰에서 글 형식, 정보 줄, 감상, 자주 다루는 주제를 분석합니다. |
| 참고 | `sponsor_reviews` | 협찬 글 작성 시 협찬 사이트 언급 공개 블로그의 구성·표기 패턴을 분석합니다. |
| 참고 | `fetch_sponsor_banner` | 사용자가 직접 제공한 협찬 체험단 캠페인 URL에서 배너(이미지·링크)와 가이드라인을 수집합니다(비로그인 시 로그인 창 자동 오픈·중단). |
| 참고 | `load_research` | 저장해 둔 리서치 노트를 읽습니다. |
| 참고 | `save_research` | 출처가 있는 리서치 결과를 로컬 노트로 저장합니다. |
| 유튜브 | `manage_youtube_channels` | 유튜브 참고 채널(`@블퇴기` 기본)을 채팅 링크로 조회·추가·삭제합니다. |
| 유튜브 | `fetch_youtube_updates` | 등록 채널 `/videos` 탭(신규 1년 전체 → 완료 후 최근 3개월)에서 소량은 직접 수집, 대량(11편 이상)은 백그라운드 Map-Reduce 전체 수집·압축을 시작합니다. |
| 유튜브 | `youtube_sync_status` | 대량 Map-Reduce 유튜브 수집·압축 작업의 진행 상태와 전체 요약집 결과를 조회합니다. |
| 유튜브 | `discuss_youtube_strategy` | 유튜브 자막 또는 전체 요약집(`sync_job_id`)을 기반으로 Claude↔Gemini 수익화 전문가 토의(최대 3라운드, 텍스트 전용)를 합니다. |
| 유튜브 | `save_youtube_guide_updates` | 합의된 핵심 항목을 검증 저장하고 중복 교체·오래된 순 삭제 후 `youtube_guide.md`·`youtube_issues.md`를 갱신합니다. |
| 참고 | `my_post_links` | 사용자가 요청한 경우에만 글에 넣을 내 블로그 링크를 찾습니다. |
| 토의 | `discuss_post_plan` | 집필 전 Claude↔Gemini 마케팅·구성 전략 토의(최대 2라운드, 텍스트 전용)를 시작·조율합니다. |
| 토의 | `discussion_status` | `discussion_id`로 Gemini의 토의 의견과 합의 준비 상태를 조회합니다. |
| 집필 | `prepare_writing_packet` | 글감·합의안과 JPEG를 `packet_id`로 확정하고 Gemini 모드에서 생성을 시작합니다. |
| 집필 | `read_writing_packet` | Claude 직접 작성 또는 Gemini 실패 시 확정 자료를 페이지별로 읽습니다. |
| 집필 | `gemini_draft_status` | `generation_id`로 Gemini 진행 상태, 원고, 서버 점검(치명·경미)을 조회합니다. |
| 집필 | `discuss_draft_revision` | 1차 원고의 점검 문제를 두고 Claude↔Gemini 수정 토의(최대 2라운드, 텍스트 전용)를 합니다. |
| 집필 | `revise_gemini_draft` | 합의한 수정 방향으로 Gemini 2차 원고를 맡깁니다(묶음당 2번까지). |
| 저장 | `write_post` | `dry_run`으로 원고를 점검하거나 에디터 임시저장을 접수합니다. |
| 저장 | `draft_status` | `job_id`로 저장 진행 단계와 완료 신호를 확인합니다. |
| 운영 | `check_setup` | 사진 폴더·가이드·브라우저·로그인 등 설치 상태를 점검합니다. |
| 운영 | `open_login_window` | 네이버 또는 협찬 체험단 사이트(`url` 단일 / `preset="sponsor_sites"` 6곳 일괄)에 로그인할 Chrome 창을 엽니다. |
| 운영 | `login_status` | 브라우저 프로필에 유효한 네이버 로그인이 있는지 확인합니다. |
| 운영 | `inspect_editor` | 입력이나 저장 없이 SmartEditor 화면 요소를 진단합니다. |

전체 도구의 정의와 등록 순서는 [`tools/`](./src/naver_blog_writer/tools)와 [`tools/__init__.py`](./src/naver_blog_writer/tools/__init__.py)에서 확인합니다.

## 프롬프트와 글쓰기 규칙

| 프롬프트·가이드 | 쓰이는 지점 |
|---|---|
| [`server.py`의 `INSTRUCTIONS`](./src/naver_blog_writer/server.py) | MCP 연결 시 Claude에 전달되어 일반 요청을 해석하고 호출할 도구와 순서를 정합니다. |
| [`/write`](./src/naver_blog_writer/prompts/write.py) | 입력창 `+` 메뉴에서 대상·제목·개요·메모를 지정해 블로그 글을 요청할 때 사용합니다. |
| [`/research`](./src/naver_blog_writer/prompts/research.py) | 입력창 `+` 메뉴에서 출처를 확인하고 글에 쓸 리서치 노트를 만들 때 사용합니다. |
| [`/sync-youtube`](./src/naver_blog_writer/prompts/sync_youtube.py) | 예약 작업(약 3일마다) 또는 수동 채팅에서 유튜브 채널 신규 영상을 분석·토의하고 `youtube_guide.md`·`youtube_issues.md`를 갱신합니다. |
| [`writing_rules.py`](./src/naver_blog_writer/core/writing/writing_rules.py), [`writing_packet.py`](./src/naver_blog_writer/core/writing/writing_packet.py) | 자료 확정 시 공통 작성 규칙과 자리별 원고 형식을 가이드·요청·확인한 사실·JPEG에 합칩니다. |
| [`default.md`](./style/default.md), [`style_guide.md`](./style/style_guide.md) | 기본 형식과 선택한 개인 규칙에 내 최근 글 예시(10절)와 최신 경향(부록 B)을 붙입니다. |

규칙이 충돌할 때는 **이번 요청 → 바꿀 수 없는 규칙 → 개인 규칙(11절) → 유튜브 글 작성 요령(`youtube_guide.md`, 부록 C) → 같은 카테고리 내 최근 글(10절) → 같은 장소 리뷰 → 최신 경향(부록 B) → 기본 가이드** 순으로 판단합니다(발행 금지·하루 한도·경로 제한·협찬 본문 상단 표기 및 제목 '내돈내산' 금지는 코드에서 유지). 예외로 `youtube_guide.md`가 상위 일반 기준(이번 사용자 요청·11절)과 충돌할 때만 글쓰기 직전에 한 번에 모아 추천안과 함께 사용자에게 선택을 묻습니다. 유튜브 수집과 부록 C 부착은 `.env`의 `READ_YOUTUBE=false`로 끌 수 있으며, 유튜브 수익화 토의(최대 3라운드)도 `DRAFT_WRITER=gemini`와 `EDITORIAL_DISCUSSION=true` 설정을 따릅니다. 제목은 카테고리별 `(이모지) FOOD/CAFE/TRIP/SHOP/DATE.zip |` 형식에 실제 네이버 검색 어순 핵심 키워드와 클릭하고 싶은 경험 후킹을 조합하며(협찬 글은 클릭률을 위해 제목 `[협찬]`을 빼고 본문 첫 블록에만 협찬 표기, '내돈내산' 금지), 태그는 최소 10개에서 최대 30개로 작성합니다. 확인 못 한 사실은 `[[확인필요: 항목]]`으로 남기고, 지도와 정보는 도입 뒤, 마무리 인용 상자는 글 끝에 둡니다. 사진은 개별·나란히(2–3장)·슬라이드(4장 이상)로 배치하며 사진 배치나 도구 작업 과정은 본문에 설명하지 않습니다.

### 예시: “만화 말투로 써줘”

> 11월 14일 젠스시 사진으로 블로그 써줘. 만화 말투로 써줘.

1. **Claude가 요청과 근거를 나눕니다.** 위 문장은 `brief.request`에 그대로 들어갑니다. 날짜와 상호만 확인했다고 가정하면 그 둘을 `facts`에 넣고, 글의 자리는 `slots`에 도입(`text`)·소제목(`subtitle`)·맛 평가(`fill`)·마무리(`quote`)처럼 정합니다.
2. **작성자가 말투를 해석합니다.** `prepare_writing_packet`이 요청·사실·공통 규칙·가이드·사진을 묶고, Gemini 모드에서는 이 자료로 Gemini가 제목·문안·사진 배치를 반환합니다. ‘만화 말투’ 전용 프리셋은 없어서 표현은 매번 달라질 수 있지만, 기존 말투와 충돌하면 이번 요청을 우선합니다.
3. **Claude가 결과를 확인합니다.** `dry_run`에서 사용자 요청 때문에 생긴 말투 경고는 “요청대로 유지”로 보고합니다. 확인하지 않은 방문 시간이나 맛을 본문에 썼다면 수정하고, 가격이 필요한데 확인하지 못했으면 `[[확인필요: 가격]]`으로 남깁니다.

**가능한 원고 일부** (동작을 설명하기 위한 예시이며, 실제 모델 출력은 아닙니다)

| 자리 | 원고에 들어갈 내용 |
|---|---|
| 도입 | 11월 14일, 오늘의 목적지는… 젠스시! 🍣 |
| 소제목 | 메뉴 |
| 맛 평가 | `[이 부분에 직접 입력하시기 바랍니다]`와 아래 추천 문구 3줄 |
| 마무리 | 오늘 이야기는 여기까지! / 궁금한 점은 댓글로 남겨 주세요 💬 |

맛 평가는 본문에 단정하지 않고, 초안에 아래처럼 한 줄씩 넣어 사용자가 골라 고치도록 합니다.

```text
[이 부분에 직접 입력하시기 바랍니다]
한입 먹고 잠깐 멈췄어요!
간이 제 입엔 조금 셌어요.
담백해서 제 취향이었어요.
```

말투 우선순위를 바꾸려면 [`writing_rules.py`의 `PRIORITIES`](./src/naver_blog_writer/core/writing/writing_rules.py#L3), 작성자에게 넘기는 자리별 출력 형식을 바꾸려면 [`writing_packet.py`의 `OUTPUT`](./src/naver_blog_writer/core/writing/writing_packet.py#L67)를 보면 됩니다.

## Claude Desktop 연결 (macOS)

### 1. 설치와 로컬 설정

[Claude Desktop](https://claude.ai/download), [Google Chrome](https://www.google.com/chrome/), [Google Drive for desktop](https://www.google.com/drive/download/)을 설치하고 사진 폴더를 동기화합니다. `uv`가 없다면 `curl -LsSf https://astral.sh/uv/install.sh | sh`로 설치한 뒤 터미널을 다시 엽니다.

```bash
git clone https://github.com/yoonwanggyu/naverblog-mcp.git
cd naverblog-mcp
uv sync
```

이미 받은 맥에서는 저장소 폴더에서 `git pull --ff-only`와 `uv sync`만 실행합니다. 이 서버는 레포를 클론해 `uv sync`로 설치하는 방식을 기준으로 동작합니다(`uv tool install` 같은 비편집 설치를 쓸 경우 `YOUTUBE_GUIDE_DIR`을 별도 지정해야 합니다). `.env`는 Git에 올라가지 않으므로 맥마다 저장소 루트에서 따로 설정합니다.

```dotenv
NAVER_BLOG_ID=내블로그ID
MEDIA_ROOTS=/Users/내이름/Library/CloudStorage/GoogleDrive-내계정/내 드라이브/네이버블로그
BROWSER_CHANNEL=chrome
```

`NAVER_BLOG_ID`는 `blog.naver.com/` 뒤의 ID입니다. 사진 폴더의 실제 경로는 Finder에서 선택한 뒤 `⌥⌘C`로 복사합니다. 글 한 편의 사진은 `젠스시(26.11.14)`처럼 날짜와 장소가 있는 폴더 하나에 둡니다.

Gemini 4 Neon High로 쓰려면 `brew install --cask antigravity-cli`로 CLI를 설치하고 `agy`를 실행해 Google OAuth로 로그인한 뒤 `.env`에 다음을 추가합니다. `AGY_PATH`는 `command -v agy` 결과로 바꿉니다.

```dotenv
DRAFT_WRITER=gemini
AGY_PATH=/opt/homebrew/bin/agy
AGY_MODEL=gemini-4-neon-high
EDITORIAL_DISCUSSION=true
DISCUSSION_TIMEOUT_S=180
SPONSOR_REVIEWS_LIMIT=5
```

Gemini 모드에서는 확정한 글감과 Claude가 본 축소 JPEG(영상 장면 포함)가 Google에 전달됩니다. Claude만 사용하려면 `DRAFT_WRITER=claude`로 둡니다.

### 2. Claude Desktop에 MCP 등록

저장소 폴더에서 `command -v uv`와 `pwd`로 절대경로를 확인합니다. Claude Desktop의 **설정 → 개발자 → 구성 편집**에서 `claude_desktop_config.json`을 열고 아래 `command`와 `--directory` 뒤의 값을 이 맥의 경로로 바꿉니다. 기존 MCP 서버가 있으면 `mcpServers` 안에 `naver-blog` 항목만 추가합니다.

```json
{
  "mcpServers": {
    "naver-blog": {
      "command": "/opt/homebrew/bin/uv",
      "args": ["--directory", "/Users/내이름/naverblog-mcp", "run", "naver-blog-writer"]
    }
  }
}
```

### 3. 로그인과 첫 요청

Claude Desktop을 `⌘Q`로 완전히 종료한 뒤 다시 열고 **설정 → 개발자**에서 `naver-blog`가 표시되는지 확인합니다. 새 대화에서 “네이버 로그인 창 열어줘”라고 요청해 Chrome에서 직접 로그인하고, “설치 점검해줘”로 확인한 뒤 글을 요청합니다. 코드나 `.env`를 바꾼 뒤에도 Claude Desktop을 재시작합니다.

연결이 안 되면 설정의 두 절대경로를 먼저 확인합니다. 저장 결과가 애매하면 같은 글을 다시 요청하기 전에 “최근 임시저장 상태 확인해 줘”라고 물어봅니다. 테스트 명령과 구현 상세는 [`CLAUDE.md`](./CLAUDE.md), 기본 서버 로그는 `~/.naver-blog-writer/server.log`에 있습니다. 라이선스는 [MIT](./LICENSE)입니다.
