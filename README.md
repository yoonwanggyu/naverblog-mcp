# naverblog-mcp

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-FastMCP%201.x-6E56CF)
![Playwright](https://img.shields.io/badge/Playwright-Chrome-2EAD33?logo=playwright&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

Google Drive for desktop으로 동기화한 사진·영상과 블로그 자료로 네이버 블로그 글을 만들어 **임시저장**하는 로컬 MCP 서버입니다. Claude Desktop에 연결한 뒤 “00월 00일에 다녀온 000 사진으로 써줘”처럼 요청합니다.

[![운영 중인 네이버 블로그](https://img.shields.io/badge/NAVER_BLOG-실제_운영_중인_블로그_구경하기_↗-03C75A?style=for-the-badge&logo=naver&logoColor=white)](https://blog.naver.com/wangseong230518)

> 👉 **실제 적용 사례 보기**: 이 MCP 서버로 작성·운영 중인 블로그 — [**blog.naver.com/wangseong230518 ↗**](https://blog.naver.com/wangseong230518) *(클릭하면 새 탭에서 열립니다)*

- 🔐 네이버·협찬 체험단 로그인은 사용자가 Chrome에서 직접 하고, 비밀번호는 저장하지 않으며 전용 브라우저 프로필 쿠키만 재사용합니다(네이버 등 소셜 OAuth 로그인 세션 쿠키 유지 지원).
- 👀 최근 글과 리뷰 읽기, 장소 검색, 협찬 배너 수집, 에디터 입력은 서버가 띄운 Chrome 창에서 직접 볼 수 있습니다.
- 🧑‍🍳 최소 기본 규약, **유튜브 블로그 작성 요령(부록 C)**, 같은 카테고리 최근 글 5편, **최근 30일 반응 상위 10편** 통계, **사람 글쓰기·네이버 AI 브리핑 리서치**를 종합해 사람이 쓴 듯한 호흡으로 작성합니다.
- ✍️ 메모에 없는 맛·분위기와 음식 사진 설명은 `[이 부분에 직접 입력하시기 바랍니다]`와 머리말 없는 추천 문구 3줄(`fill`)로 분리합니다.
- 🤝 **Claude가 메인 에이전트**로 수집·판단·검토·저장을 맡고, 집필 전·수정 토의는 **Claude ↔ Gemini 4 Neon**이 함께 진행하되 **토의 결과를 실제 블로그 글(1·2차 원고)로 적는 주체는 항상 `Gemini 4 Neon`으로 고정**합니다.
- 🛑 자동화는 임시저장까지만 수행합니다. 발행 버튼은 코드에서 두 겹으로 차단되며, 발행은 사용자가 직접 합니다.

---

## 프로젝트 구조

```text
naverblog-mcp/
├── src/naver_blog_writer/       # MCP 서버 본체 (+ 전 폴더 README.md)
│   ├── server.py, config.py     # MCP 등록·작업 지침, 환경 설정
│   ├── common/                  # 공통 기반 (agy_acp, media, folders, dates, notes, telemetry)
│   ├── youtube/                 # 유튜브 채널 수집·Map-Reduce 압축·가이드 생성
│   ├── core/                    # 블로그·인스타 핵심 로직 (editor/·analysis/·writing/·instagram/)
│   ├── tools/                   # Claude가 호출하는 MCP 도구 39개 (blog/·writing/·instagram/·youtube/·system/)
│   └── prompts/                 # 슬래시 프롬프트 (/write, /research, /insta, /sync-youtube)
├── agents/
│   ├── peer_review/             # 코드 작업 상호 리뷰 규약 및 scripts/peer_review.py
│   └── writing_discussion/      # 블로그 글쓰기 전 마케팅 토의 규약
├── docs/
│   ├── images/                  # README 아키텍처·요청·유튜브·무결성 테스트 흐름도
│   └── smarteditor_notes.md     # SmartEditor ONE DOM 함정·운영 노트
├── style/                       # default.md 기본 가이드, style_guide.md 개인 규칙, instagram_style.md 인스타 가이드, youtube_*.md (자동 갱신)
├── tests/                       # V-모델 4계층 무결성 테스트 (unit/·integration/·system/·acceptance/·fixtures/·reports/)
├── CLAUDE.md, AGENTS.md         # 프로젝트 지도·개발 규칙과 에이전트 진입 포인터
└── pyproject.toml, uv.lock      # 실행 명령과 의존성
```

---

## 동작 흐름

### 아키텍처

![Claude Desktop의 메인 에이전트가 로컬 MCP 서버로 Google Drive 사진·영상, Chrome 네이버 자료, 웹 리서치(사람 문체·네이버 AI 브리핑 인용), YouTube 채널 /videos 전략을 수집하고, Gemini와 상호 토의(글쓰기 2R·유튜브 3R) 및 Map 압축을 거치며, 원격 Canva MCP(OAuth)와 일회용 cloudflared 업로드·검증 저장으로 대표 썸네일을 제작하는 아키텍처](./docs/images/claude-gemini-architecture.png)

- **핵심 역할 분리**: `Claude Desktop`은 자료 수집·전략 판단·Canva 썸네일 지시·최종 검증을, `로컬 MCP 서버`는 파일·브라우저 제어와 안전 가드·썸네일 비교 시트/터널을, **Gemini 4 Neon**(`agy` ACP)은 공동 기획·요약 압축·**1·2차 고정 원고 집필**을, `Canva MCP`는 사용자 Canva 계정의 대표 썸네일 제작·편집을 맡습니다.
- **로컬 stdio MCP + 전용 Chrome 프로필**: 비밀번호를 코드나 파일에 저장하지 않고, 사용자가 직접 로그인한 Chrome 프로필만 재사용해 계정 보안과 실제 에디터 호환성을 확보했습니다.
- **Canva MCP 썸네일 연동(3단계 확인 · 저장 통일)**: 대표 이미지를 지정하면 ① 로컬에서 실제 내 사진에 추천 6안 레이아웃을 입힌 비교 시트를 macOS 미리보기로 보여 주고 문구·스타일을 고르게 한 뒤, ② `cloudflared` 일회용 HTTPS 터널(120초·최대 5회 GET·GPS 제거·동일 사진 재사용)로 Canva에 제작해 반드시 **사용자 최종 검토**('캔바 완료')를 받으며, ③ 확정된 `export-design` URL만 공식 도메인·SSRF·Pillow 검증 후 **해당 글 Google Drive 폴더의 `썸네일/` 하위 폴더**에 자동 저장합니다(`cloudflared` 미설치 시 수동 드래그 폴백).
- **왜 비동기 접수(ID 반환 + 45초 롱폴링)를 쓰는가**: Claude Desktop의 80초 도구 응답 제한을 넘지 않으면서, 불필요한 폴링 턴과 토큰 낭비 없이 토의·원고 생성·임시저장 진행 상황을 안정적으로 추적하기 위해서입니다.

---

### 사용자가 요청하면

![날짜·장소 사진 기반 블로그 글 요청(협찬·대표 썸네일 포함)에서 자료 수집(내 글 5·경향 10·장소 리뷰 10·네이버 키워드 10~15개 SERP 사전 검색), 대표사진 지정 시 Canva MCP 썸네일 3단계 확인·제작·썸네일/ 저장, 0절 최우선순위 기반 Claude↔Gemini 전략 토의, 사진 캡션 탈피 및 fill 3줄 고도화가 반영된 Gemini 1차 원고와 서버 자동 점검(치명·경미 분류), 수정 토의, Gemini 2차 원고, 치명 항목만 수정한 임시저장까지 보여 주는 흐름](./docs/images/blog-request-workflow.png)

- **근거 중심 자료 수집 + 네이버 키워드 10~15개 사전 검색**: 같은 카테고리 내 최근 글 5편, 최근 30일 반응 상위 10편(7일 캐시), 같은 장소 리뷰 최대 10편(구역별 표현 재료 포함), **네이버 키워드 10~15개 사전 검색**(`search_keywords`: 통합검색 AI 브리핑 요약·출처 스니펫 + 블로그 탭 상위 10개 제목·스니펫·강조 키워드·내 순위 · 2.5~4.5초 휴식·5개마다 6~9초 배치 쿨다운·24시간 캐시 · 타인 본문 미열람), 리서치 노트(`사람 글쓰기`·`네이버 AI 브리핑`), 협찬 시 참고 리뷰 5편과 체험단 배너(`fetch_sponsor_banner`)를 모아 사실 근거를 고정합니다.
- **0절 최우선 전략 토의 → 1·2차 단일 집필 (`Gemini 4 Neon` 고정)**: 집필 전 텍스트만으로 Claude ↔ Gemini 4 Neon 최대 2라운드 전략 토의를 거칩니다. 이때 **`search_keywords`에서 도출한 상위 키워드·어순·AI 브리핑 3단계 전략을 0절 최우선순위**로 합의하고, 도입 첫 1~2줄 가치 입증(헛인사 배제)과 사진 속 메뉴판·가격표의 본문 텍스트화까지 함께 정한 뒤 **항상 `Gemini 4 Neon`이 1차 원고를 통째 집필**합니다. 문제가 있으면 Claude가 직접 고치지 않고 수정 토의를 거쳐 **`Gemini 4 Neon`이 2차 원고를 집필**합니다(집필 최대 2회).
- **사진 캡션 탈피 · 다중 근거 `fill` 3줄 · 치명/경미 분리**: `"매장 외관 모습이에요"` 같은 사진 캡션형 중계 문장은 자동 점검(`CAPTION_NARRATION`)으로 걸러 내고, 메모에 없는 맛·분위기 주관 평가는 AI가 지어내지 않도록 `[이 부분에 직접 입력하시기 바랍니다]`와 추천 문구 3줄(`fill`)로 분리합니다. 추천 문구 3줄은 ① AI 인용·키워드 결합 완결형, ② 내 말투 생생 경험형, ③ 상황 추천·솔직 팁형(각 20~48자)으로 생성해 발행 전 수정 부담을 줄였습니다. 2차 원고 이후에는 경미한 문체 경고는 살린 채 치명 오류(타인·AI 출처 85% 표절, 사실 오류, 협찬 누락 등)만 `critical_edits` 사유와 함께 고칩니다.
- **대표 썸네일 3단계 확인 + Canva MCP 제작 · `썸네일/` 저장 통일**: 사용자가 대표 사진을 지정하면 임의로 만들지 않고 ① `plan_thumbnail`이 실제 사진 기반 **6안**(선호 17종 중 4안 + 요소 조합 오리지널 2안, 같은 글 폴더 사진 분할 1안 포함; 다른 디자인 요청 시 `reroll=true` 재추천) 시각 비교 시트를 macOS 미리보기로 띄워 문구·스타일을 고르게 하고, ② 선택 후 Canva 계정에서 제작 뒤 반드시 편집 링크를 보여 주고 `'캔바 완료'` 최종 검토를 기다리며, ③ 승인 후 `import_canva_thumbnail(user_approved_final=true)`로 검증 저장해 **해당 글의 `썸네일/` 하위 폴더**에 자동 보관하고 첫 대표 사진에 배치합니다(Canva 미로그인 시 커넥터 로그인 안내 후 중단).
- **협찬 배너 · 안전 저장 · 하단 추천 링크**: 체험단 배너는 로컬 재업로드가 아니라 클립보드 붙여넣기(`clipboard_paste`)로 원본 외부 추적 주소(`img src`)와 상단·하단 위치 일치를 유지하며, 모든 글 하단에 같은 카테고리 내 다른 발행글 1건을 자동 추천하고 `dry_run` 점검 후 `draft_status=saved` 확인 시에만 완료로 보고합니다.

---

### 유튜브로 네이버 블로그 작성 요령 요약 자동화

![Claude Desktop 예약(약 3일마다 09:00) 또는 수동 요청(/sync-youtube)으로 채널 /videos 최신순 수집 및 대량 Map 압축(Gemini), 전체 요약집 기반 Claude↔Gemini 최대 3라운드 Reduce 통합 수익화 토의, 120자 검증·중복 교체·오래된 순 정리 후 youtube_guide.md(부록 C 자동 우선 반영)와 youtube_issues.md를 갱신·알림 보고하는 흐름](./docs/images/youtube-sync-workflow.png)

- **신규 1년 백필 → 완료 후 3개월 증분 수집**: 처음 등록한 채널은 최근 1년 영상을 모두 훑고, 완료 뒤부터는 3개월 이내 신규 영상만 가볍게 수집합니다.
- **소량 Direct · 대량(11편+) Map-Reduce 자동 분기**: 미처리 영상이 많을 때 자막을 한꺼번에 넣으면 컨텍스트가 넘치므로, 백그라운드에서 배치별 Gemini Map 압축(`digests.json` 7일 캐시)을 거친 뒤 최대 3라운드 Reduce 토의로 핵심만 추립니다.
- **왜 글쓰기와 동기화를 분리했는가**: 매번 글을 쓸 때마다 유튜브를 수집하면 느려지므로 `/sync-youtube`로 `style/youtube_guide.md`(작성 요령, 최대 20개, 부록 C로 자동 반영)와 `style/youtube_issues.md`(최근 이슈, 최대 12개, 열람 전용)를 따로 갱신해 두고, 글쓰기 시에는 빠르고 일관되게 참조합니다.

### 인스타 게시물 만들기 (`/insta`, 원할 때만)

블로그 임시저장을 마친 뒤 같은 장소를 인스타에도 올리고 싶을 때 씁니다.

1. Google Drive에 `인스타/<장소(날짜)>/` 폴더를 만들고 올릴 사진만 넣어 둡니다(예: `인스타/히카루상암점(26.05.14,26.07.22)/`). `인스타` 폴더는 `MEDIA_ROOTS` 안에 있거나 `MEDIA_ROOTS` 자체여야 합니다(폴더 이름은 `INSTA_FOLDER_NAME`으로 변경 가능).
2. Claude Desktop에서 "인스타도 만들어줘" 또는 `+` 메뉴 `/insta`를 실행합니다.
3. 최근에 쓴 디자인과 겹치지 않는 후보 3안이 실제 사진 표지로 미리보기에 뜹니다. 하나를 고르거나 "다른 안"을 요청합니다.
4. 결과는 같은 폴더의 `_insta_ready/`에 저장됩니다: `01_cover.jpg, 02.jpg …`(1080×1350, 위치정보 제거), `preview_grid.jpg`, `caption.txt`(해시태그 정확히 5개), `alt_text.txt`, `post.json`. 다시 만들면 이전 결과는 `_insta_ready_이전/`에 한 번 보관됩니다.
5. 인스타그램은 웹 임시저장이 없어 **업로드는 직접** 합니다. 휴대폰 Google Drive 앱에서 이미지를 저장하고 인스타 앱에서 `caption.txt`를 붙여 넣으세요(협찬이면 앱의 '유료 광고 파트너십' 라벨도 켜기).

- 인스타 로그인·업로드는 하지 않습니다. 렌더용 브라우저는 네이버 프로필을 쓰지 않는 일회용 창이고, 외부 요청을 모두 막습니다.
- 캡션은 원칙상 Gemini가 쓰지만 현재는 Claude가 작성해 테스트하는 단계입니다. 규칙은 [`style/instagram_style.md`](./style/instagram_style.md)에 있습니다.

---

## MCP 도구 (총 39개)

기능별로 분류해 두었습니다. **각 항목을 클릭하면 해당 카테고리의 도구 목록이 펼쳐집니다.**

<details>
<summary><strong>1. 기준 · 스타일 · 경향 (3개)</strong> — <code>get_style_guide</code> · <code>recent_posts</code> · <code>refresh_trends</code></summary>

| 도구 | 하는 일 |
|---|---|
| [`get_style_guide`](./src/naver_blog_writer/tools/blog/get_style_guide.py) | 내 최근 글(10절)·주제 경향(부록 B)·유튜브 가이드(부록 C)·기본/개인 규칙을 묶고 `writing_ref`를 반환합니다. |
| [`recent_posts`](./src/naver_blog_writer/tools/blog/recent_posts.py) | 겹침 비교에 쓰는 내 최근 글과 임시저장 기록을 조회합니다. |
| [`refresh_trends`](./src/naver_blog_writer/tools/blog/refresh_trends.py) | 네이버 주제별 최근 30일 반응(공감·댓글) 상위 10편의 형식·자연 어미·문체 통계를 갱신합니다. |

</details>

<details>
<summary><strong>2. 미디어 · 사진 · 영상 · 썸네일 (6개)</strong> — <code>list_folders</code> · <code>scan_media</code> · <code>view_images</code> · <code>extract_video_frames</code> · <code>plan_thumbnail</code> · <code>import_canva_thumbnail</code></summary>

| 도구 | 하는 일 |
|---|---|
| [`list_folders`](./src/naver_blog_writer/tools/blog/list_folders.py) | 날짜·장소로 Google Drive 폴더를 찾고 후보가 애매하면 확인 질문을 반환합니다. |
| [`scan_media`](./src/naver_blog_writer/tools/blog/scan_media.py) | 사진·영상을 EXIF 촬영시각순으로 정리하고 사진 묶음(`photo_groups`)과 카메라 컷(`camera_groups`)을 분류합니다. |
| [`view_images`](./src/naver_blog_writer/tools/blog/view_images.py) | 사진을 한 번에 최대 10장씩 축소해 Claude에게 보여 주고 집필 자료에 연결합니다. |
| [`extract_video_frames`](./src/naver_blog_writer/tools/blog/extract_video_frames.py) | 영상에서 대표 프레임을 추출해 집필 자료에 연결합니다. |
| [`plan_thumbnail`](./src/naver_blog_writer/tools/blog/plan_thumbnail.py) | 대표 사진 지정 시 1단계 6안(선호 17종 중 4안 + 조합 2안 · 폴더 사진 분할 1안, `reroll=True` 재추천) 비교 시트 제안 → 승인 후 2단계 일회용 업로드 URL·Canva 브리프를 반환합니다. |
| [`import_canva_thumbnail`](./src/naver_blog_writer/tools/blog/import_canva_thumbnail.py) | 사용자가 Canva에서 확정·내보낸 `export-design` URL을 공식 도메인·SSRF·Pillow 검증 후 로컬 캐시에 저장하고 미리보기를 반환합니다. |

</details>

<details>
<summary><strong>3. 장소 · 리뷰 · 키워드 검색 · 협찬 · 리서치 (9개)</strong> — <code>find_place</code> · <code>place_reviews</code> · <code>search_keywords</code> · <code>search_keywords_status</code> · <code>sponsor_reviews</code> · <code>fetch_sponsor_banner</code> · <code>load_research</code> · <code>save_research</code> · <code>my_post_links</code></summary>

| 도구 | 하는 일 |
|---|---|
| [`find_place`](./src/naver_blog_writer/tools/blog/find_place.py) | 네이버 지도에서 지점을 찾고 사진 GPS와 대조해 장소 ID·주소·지도 블록을 반환합니다. |
| [`place_reviews`](./src/naver_blog_writer/tools/blog/place_reviews.py) | 같은 장소 최신 블로그 리뷰 최대 10편에서 차별점(`less_covered`), 사실 후보, 구역별 표현 재료(`section_expressions`)를 분석합니다. |
| [`search_keywords`](./src/naver_blog_writer/tools/blog/search_keywords.py) | 최소 10~15개 후보 키워드로 네이버 통합검색(AI 브리핑·출처 스니펫·연관어)과 블로그 탭 상위 10개를 사전 분석합니다(휴식·배치 쿨다운·24시간 캐시). |
| [`search_keywords_status`](./src/naver_blog_writer/tools/blog/search_keywords_status.py) | 비동기 접수된 네이버 키워드 사전 검색(`search_id`)의 진행률과 완료 요약을 조회합니다. |
| [`sponsor_reviews`](./src/naver_blog_writer/tools/blog/sponsor_reviews.py) | 협찬 글 작성 시 협찬 플랫폼을 언급한 공개 블로그 5편의 구성·표기 패턴을 분석합니다. |
| [`fetch_sponsor_banner`](./src/naver_blog_writer/tools/blog/fetch_sponsor_banner.py) | 사용자가 제공한 협찬 캠페인 URL 1건에서 배너(`banner_ref`, 비활성 탭 포함)와 가이드라인을 수집합니다(비로그인 시 로그인 창 자동 오픈·중단). |
| [`load_research`](./src/naver_blog_writer/tools/blog/load_research.py) | 저장해 둔 웹 리서치 노트(`사람 글쓰기`, `네이버 AI 브리핑` 등)를 읽고 30일 경과 여부를 확인합니다. |
| [`save_research`](./src/naver_blog_writer/tools/blog/save_research.py) | 출처가 있는 웹 리서치 결과를 로컬 노트로 원자적 저장합니다. |
| [`my_post_links`](./src/naver_blog_writer/tools/blog/my_post_links.py) | 모든 글 하단에 붙일 같은 카테고리 내 다른 발행글 1건과 고정 추천 안내 문구(`intro_text`)를 조회합니다(0건 시 생략). |

</details>

<details>
<summary><strong>4. 유튜브 블로그 작성 요령 동기화 (5개)</strong> — <code>manage_youtube_channels</code> · <code>fetch_youtube_updates</code> · <code>youtube_sync_status</code> · <code>discuss_youtube_strategy</code> · <code>save_youtube_guide_updates</code></summary>

| 도구 | 하는 일 |
|---|---|
| [`manage_youtube_channels`](./src/naver_blog_writer/tools/youtube/manage_youtube_channels.py) | 유튜브 참고 채널(`@블퇴기` 기본)을 조회·추가·삭제합니다. |
| [`fetch_youtube_updates`](./src/naver_blog_writer/tools/youtube/fetch_youtube_updates.py) | 등록 채널 `/videos` 탭에서 소량은 직접 수집, 대량(11편+)은 백그라운드 Map-Reduce 수집·압축을 시작합니다. |
| [`youtube_sync_status`](./src/naver_blog_writer/tools/youtube/youtube_sync_status.py) | 백그라운드 유튜브 Map-Reduce 수집·압축 작업의 진행 상태와 전체 요약집을 조회합니다. |
| [`discuss_youtube_strategy`](./src/naver_blog_writer/tools/youtube/discuss_youtube_strategy.py) | 유튜브 자막 또는 요약집(`sync_job_id`)을 기반으로 Claude↔Gemini 수익화 토의(최대 3라운드)를 수행합니다. |
| [`save_youtube_guide_updates`](./src/naver_blog_writer/tools/youtube/save_youtube_guide_updates.py) | 선별된 핵심 항목을 검증 저장하고 `youtube_guide.md`(최대 20개)·`youtube_issues.md`(최대 12개)를 갱신합니다. |

</details>

<details>
<summary><strong>5. Claude ↔ Gemini 토의 · 집필 (7개)</strong> — <code>discuss_post_plan</code> · <code>discussion_status</code> · <code>prepare_writing_packet</code> · <code>read_writing_packet</code> · <code>gemini_draft_status</code> · <code>discuss_draft_revision</code> · <code>revise_gemini_draft</code></summary>

| 도구 | 하는 일 |
|---|---|
| [`discuss_post_plan`](./src/naver_blog_writer/tools/writing/discuss_post_plan.py) | 집필 전 Claude↔Gemini 마케팅·구성 전략 토의(최대 2라운드, 텍스트 전용)를 시작·조율합니다. |
| [`discussion_status`](./src/naver_blog_writer/tools/writing/discussion_status.py) | `discussion_id`로 Gemini 토의 의견과 합의 준비 상태를 조회합니다. |
| [`prepare_writing_packet`](./src/naver_blog_writer/tools/writing/prepare_writing_packet.py) | 글감·합의안과 JPEG를 `packet_id`로 확정하고 Gemini 모드에서 1차 원고 생성을 즉시 시작합니다. |
| [`read_writing_packet`](./src/naver_blog_writer/tools/writing/read_writing_packet.py) | Claude 직접 작성 또는 Gemini 실패 폴백 시 확정 자료를 페이지별로 읽습니다. |
| [`gemini_draft_status`](./src/naver_blog_writer/tools/writing/gemini_draft_status.py) | `generation_id`로 Gemini 진행 상태, 원고, 서버 자동 점검(치명·경미)을 조회합니다. |
| [`discuss_draft_revision`](./src/naver_blog_writer/tools/writing/discuss_draft_revision.py) | 1차 원고의 점검 문제를 두고 Claude↔Gemini 수정 토의(최대 2라운드, 텍스트 전용)를 수행합니다. |
| [`revise_gemini_draft`](./src/naver_blog_writer/tools/writing/revise_gemini_draft.py) | 합의한 수정 방향으로 Gemini 2차 원고 집필을 시작합니다(묶음당 최대 2회). |

</details>

<details>
<summary><strong>6. 임시저장 · 로그인 · 운영 점검 (6개)</strong> — <code>write_post</code> · <code>draft_status</code> · <code>check_setup</code> · <code>open_login_window</code> · <code>login_status</code> · <code>inspect_editor</code></summary>

| 도구 | 하는 일 |
|---|---|
| [`write_post`](./src/naver_blog_writer/tools/blog/write_post.py) | `dry_run`으로 포맷·린트·겹침을 점검하거나 SmartEditor ONE 임시저장을 비동기 접수합니다(`banner_ref`는 클립보드 붙여넣기로 외부 추적 URL 유지). |
| [`draft_status`](./src/naver_blog_writer/tools/blog/draft_status.py) | `job_id`로 임시저장 진행 단계와 완료 신호(`saved`)를 확인합니다. |
| [`check_setup`](./src/naver_blog_writer/tools/system/check_setup.py) | 사진 폴더·가이드·브라우저·로그인·Gemini 경로 등 설치 상태를 한 번에 점검합니다. |
| [`open_login_window`](./src/naver_blog_writer/tools/system/open_login_window.py) | 네이버 또는 협찬 체험단 사이트(`url` 단일 / `preset="sponsor_sites"` 7곳 일괄) 로그인 Chrome 창을 엽니다(OAuth 세션 쿠키 영구화 지원). |
| [`login_status`](./src/naver_blog_writer/tools/system/login_status.py) | 영구 브라우저 프로필에 유효한 네이버 로그인이 있는지 확인합니다. |
| [`inspect_editor`](./src/naver_blog_writer/tools/system/inspect_editor.py) | 입력이나 저장 없이 실제 SmartEditor ONE DOM과 셀렉터 매칭을 진단합니다. |

</details>

<details>
<summary><strong>7. 인스타 게시물 (2개)</strong> — <code>plan_instagram_post</code> · <code>render_instagram_post</code></summary>

| 도구 | 하는 일 |
|---|---|
| [`plan_instagram_post`](./src/naver_blog_writer/tools/instagram/plan_instagram_post.py) | `인스타/<장소>` 폴더를 찾고(애매하면 확인), 최근 디자인을 피한 후보 3안을 실제 사진 표지로 렌더해 비교 시트로 보여 줍니다. |
| [`render_instagram_post`](./src/naver_blog_writer/tools/instagram/render_instagram_post.py) | 고른 디자인·슬라이드·캡션·해시태그 5개를 검증하고 캐러셀을 렌더해 `_insta_ready/`에 저장합니다(업로드 없음). |

</details>

> 전체 도구의 상세 설명과 계층별 규칙은 [`tools/README.md`](./src/naver_blog_writer/tools/README.md)와 각 하위 폴더(`blog/`·`writing/`·`instagram/`·`youtube/`·`system/`)의 `README.md`에서 확인할 수 있습니다.

---

## AI 에이전트 설계 철학 (Single / Multi-Agent Orchestration)

무조건 에이전트 수를 늘리는 멀티에이전트는 **조정 비용**(Coordination Tax)과 **암묵적 결정 충돌**(문체 혼용·중복 서술·브라우저 충돌)을 키웁니다. 이 프로젝트는 과제의 성격(결정론적 실행 vs 읽기·압축 vs 단일 쓰기 vs 독립 검증)에 따라 **단일 에이전트·격리 멀티에이전트·룰 베이스 코드**의 경계를 명확히 설계했습니다.

![좌측 실사용 런타임 오케스트레이션(Input → Claude Desktop Orchestrator → 결정론적 도구 30개·컨텍스트 격리 토의/압축·Single Writer → 코드 계약 검증 + Human-in-the-Loop → Result)과 우측 별도 분리된 개발·유지보수 단계(Driver 1명 ↔ Clean-Context 독립 리뷰어)를 보여 주는 AI 에이전트 오케스트레이션 다이어그램](./docs/images/agent-orchestration-architecture.png)

### 구간별 구조 선택 근거 (왜 나누고 왜 합쳤는가?)

| 구간 | 적용 구조 | 담당 주체 · 코드 근거 | 설계 이유 |
|---|---|---|---|
| **파일·미디어·크롤링·썸네일 시트·저장** | **결정론적 코드** (LLM 0) | 36개 도구 중 **30개** (`media`, `place_reviews`, `search_keywords`, `thumbnail`, `editor`) | 규칙으로 정확히 처리할 일에 LLM을 붙이지 않아 토큰 낭비와 오류 증폭을 원천 차단합니다. |
| **네이버 브라우저 조작** | **단일 직렬 실행** | [`browser.py`](./src/naver_blog_writer/core/editor/browser.py) (`asyncio.Lock`) | 영구 Chrome 프로필·에디터 상태 변경은 순차 과제이므로 병렬화를 금지하고 발행 버튼을 이중 차단합니다. |
| **전략 토의 · 대량 자막 압축** | **컨텍스트 격리** (Context Isolation) | [`editorial_council.py`](./src/naver_blog_writer/core/writing/editorial_council.py) · [`sync_job.py`](./src/naver_blog_writer/youtube/sync_job.py) · [`agy_acp.py`](./src/naver_blog_writer/common/agy_acp.py) | 매 호출 새 임시 세션·도구 권한 전면 차단(`deny: *`)으로 메인 대화창 오염 없이 합의서(`AgreedPlan`)와 180자 구조화 요약만 회수합니다. |
| **블로그 본문 집필** | **단일 작성자 고정** (Single Writer) | [`gemini_writer.py`](./src/naver_blog_writer/core/writing/gemini_writer.py) (`Gemini 4 Neon`) | 서론·본론·결론을 병렬 분할하지 않고 1명이 확정 `Packet`으로 통째 집필해 문체·호흡·사진 배치의 암묵적 결정 충돌을 없앱니다. |
| **원고 품질·표절 검증** | **기계적 코드 계약** | [`formatting.py`](./src/naver_blog_writer/core/writing/formatting.py) · [`archive.py`](./src/naver_blog_writer/core/editor/archive.py) · [`draft_review.py`](./src/naver_blog_writer/core/writing/draft_review.py) | LLM 자기점검에 의존하지 않고 85% 표절·메타 문구·협찬 누락·`critical_edits`를 서버 코드로 강제합니다. |
| **개발 단계 코드 리뷰** | **Driver + Clean-Context Reviewer** | [`code_peer_review.md`](./agents/peer_review/code_peer_review.md) · [`peer_review.py`](./agents/peer_review/scripts/peer_review.py) | 구현자(Driver 1명)의 대화 히스토리를 차단하고, 읽기 전용 새 세션의 Reviewer가 `git diff`와 `CLAUDE.md`만 보고 객관 판정합니다(최대 2R). |

- **실사용 런타임이 메인 오케스트레이션**: 사용자가 글쓰기를 요청(`Input`)하면 메인 오케스트레이터(`Claude Desktop`)가 결정론적 도구 30개, 도구 차단 격리 세션의 토의·압축(Gemini), **Single Writer**(Gemini)를 지휘한 뒤 코드 계약 검증과 사람 승인 게이트를 거쳐 임시저장(`Result`)을 마칩니다.
- **개발 단계는 별도 엔지니어링 워크플로**: 우측 패널의 코드 수정·리뷰는 블로그 글 작성 시 실행되는 것이 아니라 **코드를 개발·유지보수할 때만** 동작하는 독립 흐름입니다. 구현자(Driver 1명)의 대화 맥락을 끊은 **Clean-Context Reviewer**가 `git diff`와 `CLAUDE.md`만 보고 객관 판정하며, Driver가 최종 타당성을 재검토해 과잉 수정과 무한 루프를 막습니다.

---

## 무결성 테스트 로직 (V-모델 4계층)

AI 에이전트가 코드를 수정하고 **자신이 만든 단위·Mock 테스트만 통과시켜도 실제 환경(Claude Desktop·외부 웹사이트)에서는 실패할 수 있습니다.**  
이 프로젝트는 **V-모델 4계층 무결성 테스트**([`tests/TESTING_POLICY.md`](./tests/TESTING_POLICY.md))를 강제해, 단위 검증을 넘어 실환경 괴리까지 통제합니다.

![코드 변경 및 실환경 오류 발생 시 Failure-First 재현 후 01 단위 테스트(L1), 02 통합 테스트(L2), 03 시스템·무결성 테스트(L3), 04 인수 테스트(L4)를 거쳐 리포트와 이력을 누적하고, 실사용 오류를 익명화 픽스처로 승격해 영구 회귀를 방지하는 V-모델 4계층 무결성 테스트 흐름도](./docs/images/integrity-testing-workflow.png)

- **01. 단위 테스트 (`L1`, `tests/unit/` + `ruff`)**: 외부 네트워크·브라우저 없이 문법 린트(`ruff`), 본문 정리·제목·협찬·AI 티 검사, 겹침 경고, EXIF 촬영시각 정렬, 상호 코드 리뷰 CLI 분기를 3초 안에 검증합니다.
- **02. 통합 테스트 (`L2`, `tests/integration/`)**: 로컬 Mock 서버·가짜 SmartEditor ONE(`mock_editor`)·격리된 Chrome 프로필을 붙여 **발행 이중 차단**, stdio MCP 비동기 임시저장·재시작 복구, 체험단 OAuth 세션 쿠키 영구화, SSRF 차단, Claude↔Gemini 토의·유튜브 Map-Reduce 흐름을 검증합니다.
- **03. 시스템·무결성 테스트 (`L3`, `tests/system/` + `tests/fixtures/`)**: Mock과 실사용의 괴리를 막는 핵심 단계입니다.
  - `mcp_contract_test`: LLM이 도구 설명만 읽고 오판하지 않도록 도구 스키마·`INSTRUCTIONS`·프롬프트 계약, 보안 불변식, 전 폴더 `README.md` 존재 여부를 자동 검사합니다.
  - `fixture_replay_test`: 실제 운영 중 발생한 실패 사례(예: 강남맛집 비활성 `'캠페인가이드'` 탭 안 스폰서배너)를 개인정보·토큰을 제거한 익명화 픽스처(`fixtures/`)로 먼저 실패 재현(Failure-First)한 뒤 영구 회귀를 차단합니다.
  - `live_readonly_smoke --live`: 쓰기·발행 없이 격리된 Chrome으로 주요 체험단 7개 사이트 도달성과 발행 가드 오탐 0건을 점검합니다.
- **04. 인수 테스트 (`L4`, `tests/acceptance/` + `tests/reports/`)**: 자동 실행기([`tests/run_integrity.py`](./tests/run_integrity.py))가 [`latest_report.md`](./tests/reports/latest_report.md)에 통과 결과뿐 아니라 **Mock 한계**(실환경 미검증 경계)와 **사람이 Claude Desktop에서 1~2분 안에 확인할 체크리스트**를 정리하고, 모든 수정·장애 해결 이력은 [`history.md`](./tests/reports/history.md)에 날짜·문제점·해결 방법·결과 순으로 누적합니다.

```bash
# 전체 무결성 테스트 실행 (ruff + L1 + L2 + L3 계약·픽스처) + 리포트 자동 갱신
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --write-report

# 실환경 읽기 전용 스모크(--live) 포함 실행
BROWSER_CHANNEL=chrome uv run python tests/run_integrity.py --write-report --live
```

> 검증 규약과 실제 점검 기록: [`tests/TESTING_POLICY.md`](./tests/TESTING_POLICY.md) · [`tests/reports/latest_report.md`](./tests/reports/latest_report.md) · [`tests/reports/history.md`](./tests/reports/history.md)

---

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

글 집필 주체는 **Gemini 4 Neon**으로 고정해 사용합니다. `brew install --cask antigravity-cli`로 CLI를 설치하고 `agy`를 실행해 Google OAuth로 로그인한 뒤 `.env`에 다음을 추가합니다. `AGY_PATH`는 `command -v agy` 결과로 바꿉니다.

```dotenv
DRAFT_WRITER=gemini
AGY_PATH=/opt/homebrew/bin/agy
AGY_MODEL=gemini-4-neon-high
EDITORIAL_DISCUSSION=true
DISCUSSION_TIMEOUT_S=180
SPONSOR_REVIEWS_LIMIT=5
```

Gemini 모드에서는 확정한 글감과 Claude가 본 축소 JPEG(영상 장면 포함)가 Google에 전달됩니다. Claude만 사용하려면 `DRAFT_WRITER=claude`로 둡니다.

#### (선택) Canva MCP 대표 썸네일 자동 업로드 설정

대표 이미지로 지정한 로컬 사진을 **Claude Desktop의 Canva MCP**로 바로 올려 썸네일을 만들려면, 아래 두 가지를 추가로 준비합니다(`cloudflared`가 없어도 수동 드래그 방식으로 동작합니다).

1. **Canva 커넥터 연결**: Claude Desktop의 **설정 → 커넥터**(Connectors)에서 공식 **Canva**를 연결하고 본인 Canva 계정으로 로그인합니다.
2. **`cloudflared` 설치 (macOS Homebrew)**: 로컬 사진을 120초 일회용 HTTPS 주소(GPS 제거 · 최대 5회 GET · 192비트 난수 토큰 · 동일 사진 재사용)로 Canva에 안전하게 전달하기 위한 CLI입니다.

```bash
brew install cloudflared
```

설치 여부는 Claude Desktop에서 “설치 점검해줘”(`check_setup`)를 실행하면 `Canva 썸네일 업로드(cloudflared)` 항목으로 바로 확인할 수 있습니다.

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

#### (권장 · 토큰 절감) 블로그 / 유튜브 2개 서버 프로필 분리 등록
같은 `naverblog-mcp` 코드베이스 그대로 `MCP_TOOL_PROFILE` 환경변수만 나누면, 평소 블로그 글쓰기(`blog`, 도구 34개)와 유튜브 전략 동기화(`youtube`, 도구 6개 + 초경량 지침)가 서로의 도구 스키마를 전혀 올리지 않아 고정 토큰을 크게 절약할 수 있습니다.

> **중요**: 두 서버를 한 채팅에 동시에 켜 두면 도구가 합쳐져(`34+6=40개`) 절감 효과가 사라지고 각 서버 메모리에 저장되는 `discussion_status`가 엇갈릴 수 있습니다. Claude Desktop의 **도구(커넥터) 스위치**에서 평소 글쓰기 대화에는 `naver-blog`만 켜고, `/sync-youtube` 대화·예약 작업에는 `naver-blog-youtube`만 켜서 사용하세요.

```json
{
  "mcpServers": {
    "naver-blog": {
      "command": "/opt/homebrew/bin/uv",
      "args": ["--directory", "/Users/내이름/naverblog-mcp", "run", "naver-blog-writer"],
      "env": { "MCP_TOOL_PROFILE": "blog" }
    },
    "naver-blog-youtube": {
      "command": "/opt/homebrew/bin/uv",
      "args": ["--directory", "/Users/내이름/naverblog-mcp", "run", "naver-blog-writer"],
      "env": { "MCP_TOOL_PROFILE": "youtube" }
    }
  }
}
```

### 3. 로그인과 첫 요청

Claude Desktop을 `⌘Q`로 완전히 종료한 뒤 다시 열고 **설정 → 개발자**에서 `naver-blog`가 표시되는지 확인합니다. 새 대화에서 “네이버 로그인 창 열어줘”로 네이버에 직접 로그인하고(협찬 체험단 7곳을 한꺼번에 로그인하려면 `open_login_window(preset="sponsor_sites")` 요청), “설치 점검해줘”로 확인한 뒤 글을 요청합니다. 코드나 `.env`를 바꾼 뒤에도 Claude Desktop을 재시작합니다.

연결이 안 되면 설정의 두 절대경로를 먼저 확인합니다. 저장 결과가 애매하면 같은 글을 다시 요청하기 전에 “최근 임시저장 상태 확인해 줘”라고 물어봅니다. 개발 규칙과 상세 문서는 [`CLAUDE.md`](./CLAUDE.md), 기본 서버 로그는 `~/.naver-blog-writer/server.log`에 있습니다. 라이선스는 [MIT](./LICENSE)입니다.
