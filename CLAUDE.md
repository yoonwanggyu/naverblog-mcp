# naverblog-mcp

## 프로젝트 개요
Google Drive for desktop이 동기화한 로컬 사진 폴더에서 Claude가 글 폴더를 찾아 사진과 영상을 보고 글을 쓴 뒤, 네이버 블로그에 **임시저장**하는 로컬 MCP 서버.
Claude Desktop에 stdio 서버로 등록해서 쓴다. 사용자는 경로가 아니라 "11월 15일 성수 데이트 글 써줘"처럼 말한다.

## 목적과 방향성
- 블로그 주제는 "커플 데이트의 모든 것"(맛집, 카페, 여행, 결혼 준비, 취업 준비)이다. 주제별 고정 입력 필드를 만들지 않는다.
- 블로그 목표: 블로그 방문자 수를 늘리고 광고 수익(체험단, 협찬, 애드포스트)을 얻는 것. 사람이 직접 쓴 후기처럼 읽히는 글이 우선이다.
  글 형식의 기준은 최소 기본 규약(`style/default.md` 3·4절)이다: 한 줄 한 호흡, 가운데 정렬, 짧은 이름표 소제목(질문형은 1개까지, '자주 묻는 질문' 없음), 지도와 정보 줄은 글 앞쪽, 끝은 마무리 상자.
  제목 형식은 카테고리별 `.zip |` 형식을 따른다(음식 이름 나열 없음):
  - 음식점 리뷰: `(이모지) FOOD.zip | 식당명, (내돈내산·후기 등 자유롭게)`
  - 카페 리뷰: `(이모지) CAFE.zip | 카페명, (자유롭게)`
  - 여행 리뷰: `(이모지) TRIP.zip | 여행지명, (자유롭게)`
  - 쇼핑 리뷰: `(이모지) SHOP.zip | 상품명, (자유롭게)`
  - 데이트 리뷰: `(이모지) DATE.zip | 위치명, 하루 일과 (자유롭게)`
  - 협찬 글: `[협찬] (이모지) <분류>.zip | 대상명, ...` (제목 맨 앞 `[협찬]` 필수, 누락 시 저장 거부, '내돈내산' 금지)
  태그는 최소 10개~최대 30개(네이버 한도)로 식당명·위치·커플데이트·핵심 키워드를 충실히 넣는다.
- 품질 기준 두 가지: 도구를 정확한 순서로 호출할 것. 스타일 가이드(`style/default.md`)대로 글과 사진을 배치할 것.
- 판단 기준은 `default.md` 0절: 평소에는 모든 자료(요청, 11절 개인 규칙, 부록 C 유튜브 글 작성 요령, 10절 내 글 5개, 같은 장소 리뷰, 부록 B 경향, 기본 가이드)를 종합하고, 부딪칠 때만 **이번 사용자 요청 > 바꿀 수 없는 규칙 > 11절 > 부록 C(youtube_guide.md) > 10절 > 같은 장소 리뷰 > 부록 B > 기본 가이드** 순(단, 발행 금지·하루 한도·경로 제한·협찬 `[협찬]` 표기 등 시스템/법적 안전 가드는 코드에서 유지). 예외로 `부록 C(youtube_guide.md)`가 상위 일반 기준(이번 사용자 요청·11절)과 충돌할 때만(안전 가드 제외) `prepare_writing_packet` 직전에 한 번에 모아 추천안과 함께 사용자에게 선택을 묻는다. 이 순서를 바꾸면 `default.md` 0절, `core/writing_rules.py`, `server.py` INSTRUCTIONS, `prompts/write.py`를 함께 고친다.
- 배포 목표: GitHub에서 clone한 다른 사람의 macOS나 Windows에서도 README 절차만으로 동작해야 한다.
- 역할 분리: 서버는 이미지를 인식하지 않는다. 메타데이터를 읽고, 축소 이미지를 Claude에게 보여 주고, 지정된 파일을 업로드할 뿐이다.
- 사용자는 화면에 뜬 크롬 창으로 최근 글 읽기, 경향 분석, 장소 검색, 같은 장소 리뷰 읽기, 로그인, 글 입력을 지켜본다. 브라우저는 이 서버가 Playwright로 직접 띄운다(별도 Playwright MCP를 쓰지 않는다).
- 사진, 장소, 날짜와 함께 들어오는 글 요청은 '블로그'라는 말이 없어도 네이버 블로그 초안 요청이며 항상 스타일 가이드대로 쓴다.

## 블로그 글쓰기: 메인 에이전트와 서브에이전트
- **메인 에이전트 — Claude**: 검색·도구 호출·장소 선택을 담당한다. 이번 가이드 참조로 사진·영상 장면과 노트를 모은 뒤 요청·메모·정정·외부 검색 근거·문안 자리를 `prepare_writing_packet`으로 확정한다. 두 모드 모두 이 묶음만 집필 근거로 쓴다. Claude 직접 작성은 `read_writing_packet` 전체 페이지를 쓴다. Gemini 모드에서는 `prepare_writing_packet`이 자료를 확정하면서 Gemini 작성을 바로 시작하고(`generation_id` 반환, Claude가 Gemini를 따로 부르는 도구는 없다), `read_writing_packet`은 Gemini가 `failed`일 때만 열린다. `ready` 원고의 사실을 대조하고 첨부를 조립한 뒤 `dry_run`과 임시저장을 진행한다. Gemini가 `failed`면 다시 요청하지 않고 사용자에게 이유를 한 줄로 알린 뒤, 같은 `packet_id`를 `read_writing_packet`으로 읽어 Claude가 직접 쓴다(이후 단계 동일, `gemini_writer.FALLBACK`). `write_post`(dry_run 포함)는 `packet_id`를 받아, `DRAFT_WRITER=gemini`면 그 묶음의 Gemini 결과가 `ready`이거나 `failed` 뒤 `read_writing_packet`으로 모든 쪽을 읽었을 때만 통과시키고 결과에 `writer`를 적는다(`_require_writer`). 안내문과 별도 도구(`generate_gemini_draft`)만 있을 때 Desktop의 Claude가 Gemini 단계를 건너뛰고 직접 써서 저장했다(2026-11-25). 그래서 Gemini 호출을 자료 확정 도구 안으로 옮기고 세 겹(확정 시 시작, 읽기 잠금, 저장 거부)으로 막는다.
- **Gemini 2회 집필과 치명 항목만 Claude 수정(2026-12-02):** 더타코부스 글에서 Claude가 Gemini 원고 66줄 중 56줄을 다시 썼다(경고가 요구한 수정은 10줄 안팎). 원인은 Claude의 수정 범위를 제한하는 규칙이 없던 것. 지금 흐름: Gemini 1차 원고가 나오면 서버가 `core/draft_review.py`로 한 번 점검해(`review`: critical 치명 / minor 경미, 백그라운드 `asyncio.to_thread`, 폴링마다 재계산 없음) 결과에 붙인다. 문제가 있으면 `discuss_draft_revision`(1차 원고·점검·Claude 의견, 텍스트 전용, 최대 2라운드, `editorial_council` stage="revision", ID 접두사 `rev_`) → `revise_gemini_draft`(같은 묶음 텍스트+사진 + 1차 원고 + 합의한 수정 방향)로 Gemini가 2차 원고를 쓴다. 집필은 묶음당 2번(`gemini_writer.MAX_ATTEMPTS`, 1·2차를 `_attempts`에 따로 보관). 치명 = 메타 문구, 촬영 시각 추정, 같은 장소·협찬 리뷰와 거의 같은 문장, 협찬 제목의 '내돈내산'(+ write_post의 저장 거부 항목). 그 밖은 경미라 고치지 않고 저장한다. `write_post`는 ① 1차 점검에 문제가 있는데 2차 시도가 없으면 거부 ② 최신 ready 원고(2차 우선, 2차 실패면 1차) 대비 Claude가 바꾸거나 새로 쓴 줄(제목·글·소제목·마무리·추천 문구, 정보 줄 제외)이 `critical_edits`(사유: 타인 문장·사실 오류·촬영 시각 추정·메타 문구·협찬 표기·저장 거부 규칙·사용자 요청)에 없으면 실제 저장 거부(dry_run은 `draft_review`로 표시) ③ 치명 항목이 남으면 거부. `read_writing_packet`은 1차 집필 실패 때만 열린다(2차 실패로는 열리지 않음). 수정 토의 ID는 `prepare_writing_packet`에 못 쓰고, `EDITORIAL_DISCUSSION=true`면 2차 집필에 같은 묶음의 수정 토의 ID가 필수. 겹침 오탐 제외: 상호명만 있는 줄(`archive._name_only`, 장소 이름 변형 `draft_review.place_names`)과 정보 줄 바로 다음의 영업시간·전화 이어짐 줄(`_FACT_CONT`). 일반 문장은 계속 검사.
- **글쓰기 서브에이전트 — Gemini 4 Neon (High, 추론 높음)**: `DRAFT_WRITER=gemini`일 때 블로그 제목과 문안을 작성해 Claude에게 반환한다. 두 모델은 작성 지침(`core/writing_rules.py`)을 공유한다. Gemini는 참조로 연결된 같은 가이드(10절 내 글 예시 포함)·선택한 장소·공개 리뷰 분석을 사용하고, 겹침 검사용 본문 캐시는 읽지 않는다.
- 설정은 `DRAFT_WRITER`(기본 `claude`), `AGY_PATH`, `AGY_MODEL`(코드 기본 `gemini-3.8-flash-medium`), `EDITORIAL_DISCUSSION`(기본 `true`, gemini 모드에서 글 작성 전·수정 토의 최대 2라운드 및 유튜브 수익화 토의 `youtube` stage 최대 3라운드 수행 — 유튜브 토의도 `DRAFT_WRITER=gemini` + `EDITORIAL_DISCUSSION=true` 조건을 따름), `DISCUSSION_TIMEOUT_S`(기본 180초). 이 맥은 `.env`에서 `AGY_MODEL=gemini-4-neon-high`다. `agy acp`에서 지정 모델의 가용성을 확인하고 `session/set_model`로 고정한 뒤 같은 텍스트와 같은 JPEG 바이트를 순서대로 준다. 누락·한도 초과 시 중단하며 관찰 텍스트로 대체하지 않는다.
- `agy acp`는 `--sandbox --disable-telemetry --include-default-customizations=false`와 임시 `--cli_dir_name`으로 띄우고 도구 권한 요청은 모두 거부한다. 생성 제한 `AGY_TIMEOUT_S`(기본 900초, 250초일 때 93장·138자리 모음집이 시간 초과). 응답 JSON(`{"title","parts":[{"slot","lines"}]}`)은 `gemini_writer`가 문안 자리와 대조해 블록으로 바꾼다.
- Gemini 원고의 `text` 자리는 문단 사이 빈 줄을 `""`로 넣는다(가이드의 '생각이 바뀌는 곳에 빈 줄'). 줄 형식은 빈 문자열을 허용하고 `text`는 60줄까지, fill/subtitle/quote는 빈 줄을 뺀 뒤 개수를 센다. 이 빈 줄을 1글자 이상으로 막아 두어 실제 원고가 모두 '형식 오류'로 거부됐다(가짜 agy와 실모델 테스트는 한두 줄짜리 원고라 놓침, 2026-11-25). 앞뒤 설명 문장과 코드 울타리는 허용하고 JSON 객체는 하나만 받는다. 실패한 원문은 `NBW_HOME/gemini_failed/`에 최근 5개만 남는다.
- 자료 모음(`writing_sources`)은 `get_style_guide`의 `writing_ref`마다 모은다. 장수 제한은 없다(`view_images`가 10장마다 약 900KB로 줄임). Gemini 모드에서만 묶음 확정 때 JPEG 합계 12MiB(`writing_packet.GEMINI_IMAGE_BYTES`, Gemini 요청 크기 한계)를 넘으면 아무것도 보내지 않고 멈춘다. `view_images`와 `extract_video_frames`는 `guide_ref`가 필수다. 같은 사진(경로)과 같은 영상 장면(경로+JPEG 해시)은 한 번만 담고 같은 V번호를 돌려준다. 더 크게 다시 본 사진은 그 자리의 JPEG만 큰 것으로 바꾼다. `visual_count`는 서로 다른 V번호 개수다.
- 자료 묶음(`writing_packet`)은 텍스트 512KiB 이하, 경로와 URL 없음, `packet_id`는 sha256, 최근 4개를 1시간 메모리에 둔다. Gemini 생성 결과는 최근 1건만 메모리에 두고 재시작하면 사라진다.

## 80초 응답 없음 문제와 접수·조회 구조
- 원인: 실제 `write_post` 한 번이 브라우저 입력, 사진·영상 업로드, 저장 확인까지 붙잡아 Claude Desktop의 도구 대기 시간(약 80초)을 넘겼다. 동기 파일 작업(`_media_inputs`, `overlap_warnings`)이 이벤트 루프를 막아 진행 알림도 늦었다.
- 해결: `write_post`는 검증 뒤 `core/draft_jobs.py`에 작업을 만들고 `job_id`를 1초 안에 돌려준다. 브라우저 작업은 서버 안의 백그라운드 작업이 한다. `draft_status(job_id, wait_seconds≤10)`는 조회만 한다. 무거운 동기 작업은 `asyncio.to_thread`.
- 상태: `running` / `saved` / `unconfirmed`(저장 버튼을 누른 뒤 확인 못 함, 한도에 셈) / `failed` / `unknown`(재시작 전 진행 중이던 작업). 같은 요청(digest)은 같은 작업을 돌려주고, 진행 중에 다른 글은 거부한다. 이력은 작업 ID별로 원자적으로(임시 파일 + `os.replace`) 쓰고, 깨진 JSON은 빈 목록으로 덮지 않고 예외로 멈춘다.
- Gemini 문안도 같은 방식이다: `prepare_writing_packet`(gemini 모드) → `generation_id`, `gemini_draft_status`로 `ready`/`failed` 조회. 같은 묶음을 다시 확정해도 끝난 결과(실패 포함)를 그대로 돌려주고 재요청하지 않는다. agy가 없어도 `failed`로 기록해 대체 작성으로 넘어간다.

## 사진 폴더 규칙
- 루트는 `MEDIA_ROOTS`(예: `~/Library/CloudStorage/GoogleDrive-<이메일>/내 드라이브/블로그사진`).
- 글 1편 = 폴더 1개. 이름에 장소명과 날짜가 있으면 형식은 자유다(`젠스시(26.11.14)`, `2026-11-15_성수데이트`, `놀숲 11.17` 등). 날짜가 없으면 첫 사진의 EXIF 촬영일을 쓴다.
- 하루 여러 장소는 하위 폴더 `1_장소`, `2_장소`. 하위 폴더는 상위 폴더의 날짜를 물려받는다.
- **카메라 컷:** 핸드폰이 아닌 카메라 사진은 `media.camera_kind()`가 가린다. ① 파일 이름(NFC 정규화 후)의 `필름`·`film`·`DSLR`·`미러리스`·`디카` ② EXIF 제조사·모델: 필름 스캐너(NORITSU, Frontier 등)는 필름카메라, 카메라 제조사는 기종으로 DSLR·미러리스·카메라. 핸드폰은 제외. `scan_media`가 `camera_groups`(종류별, 촬영 순서)로 돌려주고, 글에서는 본문 시간 흐름에 넣지 않고 **마무리 상자 바로 위**에 종류별 소제목 '○○ 컷'과 사진 묶음으로 모은다(사진별 설명 없음, 배치는 작성자가 고름, 이 구역은 fill 경고 제외). 카메라 사진은 시간 순서 검사와 이름 묶음에서 빠진다. 실제 폴더: 춘천 133장 중 Canon EOS 5D Mark II 102장(DSLR), 후쿠오카_Day1 36장 중 필름 스캔 29장. Drive의 한글 파일 이름은 NFD라 `find -iname`으로는 안 잡힌다. 필름 스캔의 시각 정보는 스캔 시각이라 필름 묶음은 파일 번호순(번호 없는 첫 장이 1번, `_film_key`), 스캔 결과의 같은 시각은 숫자순(`natural_key`)으로 정렬한다(후쿠오카에서 22 → 26 → 11로 섞였음).
- Gemini 원고의 subtitle 자리 `visuals`는 소제목 바로 아래에 놓인다(카메라 컷 구역). 한 자리에 한도(나란히 3장, 콜라주·슬라이드 10장)보다 많이 놓으면 같은 배치로 고르게 나눈다(`media.split_even`, 29장 → 10·10·9). 이름 묶음 안이 파일 번호순이 아니면 경고한다(실제 Gemini 원고에서 '오한수우육면관2 → 1 → 3').
- 사진 이름이 같고 끝 번호만 다르면(`만복국수집1~3`, `뽀끼당`과 `뽀끼당2`, `JTBC구내식당 (2)`) 한 묶음이다(`media.photo_groups`, 묶음 안은 번호순, 10장씩 나눔). 카메라 기본 이름(IMG_, PXL_, KakaoTalk_, 스크린샷, 날짜 숫자)은 묶지 않는다. 서로 다른 장소 이름이 5개 이상이고 사진 대부분에 붙어 있으면 `scan_media`가 `post_kind: collection`(모음집) 힌트를 준다. 글 유형 판단은 Claude가 요청과 함께 한다.
- 폴더 이름의 날짜와 장소명, `find_place` 결과(주소, 업종, 전화)는 사실로 취급한다. 그 밖의 사실은 메모, 리서치 노트, 웹 검색 확인값만 쓴다.
- 날짜 해석은 `core/dates.py`(폴더 이름과 사용자 입력 공통), 폴더 검색과 오타 비교와 확인 질문은 `core/folders.py`. 정확히 하나만 일치할 때만 바로 진행하고, 그 밖에는 "이게 맞습니까?" 확인 전에 `scan_media`가 읽지 않는다.

## 절대 규칙
- **발행 기능을 만들지 않는다.** 발행 버튼은 `core/browser.py`의 가드 스크립트(캡처 단계 차단)와 `core/editor.py`의 `safe_click()` 두 겹으로 막는다. 가드 설치에 실패하면 작업을 중단한다. 이 가드를 제거하거나 우회하지 않는다.
- 네이버 비밀번호를 받거나 저장하는 코드를 만들지 않는다. 로그인은 사용자가 브라우저 창에서 직접 하고, 영구 프로필 쿠키만 재사용한다.
- 파일 접근은 `media.check_allowed()`를 반드시 통과시킨다. `MEDIA_ROOTS`와 캐시 폴더 밖은 읽지도 올리지도 않는다.
- 하루 임시저장 한도(`DAILY_DRAFT_LIMIT`, 기본 2)를 도구 인자로 우회할 수 없게 둔다.
- 고정 좌표 클릭과 추측성 대체 동작을 넣지 않는다. 요소 기준 클릭은 결과(커서 위치)를 확인할 때만 쓴다.
- 검증은 텍스트 전문 대조 1회다. 스크린샷 검증과 자동 재시도를 넣지 않는다. 실패 스크린샷은 디스크에만 저장한다(`RETURN_ERROR_SCREENSHOT=true`일 때만 반환).
- 외부 공개 글·영상 읽기는 다섯 가지뿐이다. 모두 공개 콘텐츠만 읽는다(블로그 1~4는 화면에 보이는 브라우저로 천천히, 5는 Python `yt-dlp` `/videos` 탭).
  1. 내 블로그(`NAVER_BLOG_ID`)의 **같은 카테고리(예: `FOOD.zip`) 기준** 최근 게시물 최대 5개, 글쓰기마다(`core/blog_reader.py`, 같은 카테고리 글이 0편일 때만 전체 최근 글로 대체). `NBW_HOME/my_style.md`(10절)를 새로 쓰고 겹침 비교 대상으로 쓴다.
  2. 같은 장소의 최신 블로그 리뷰 최대 `PLACE_REVIEWS_LIMIT`(10)편, 장소 글의 장소마다 반드시(`write_post`가 24시간 안의 읽은 기록이나 실패 기록이 없으면 거부)(`core/place_reviews.py`, 플레이스 '블로그 리뷰' 최신순). Claude에게는 수치, 제목, 소제목, 60자 이하 정보 줄과 감상 줄(리뷰당 최대 6개, `feeling_samples`, 추천 문구 재료)만 보낸다. 추천 문구도 겹침 검사 대상이다. 이모지 머리표로 시작하는 가게 정보 줄(📍 주소, 📞 전화, ⏰ 영업시간 등, `formatting.fact_line`)은 사실이라 겹침 문장 비교에서 뺀다. 본문 줄은 `NBW_HOME/place_reviews/`에만 두고 24시간 동안 겹침 검사에만 쓴다.
  3. 네이버 주제별 **최근 30일 반응 상위 `TREND_POSTS`(10)편**(공감 + 댓글×2 기준, 동점 시 인기글 우선, 30일 내 후보가 부족할 때만 최신글 2~3페이지 추가 조회, 0건이면 전체 기간 fallback), `TREND_MAX_AGE_DAYS`(7)일마다(`core/trends.py`). 형식·문체 수치(반응 중간값, 2편 이상 공통 2~4자 자연 어미 `top_endings`, 구어체 비율, 줄 길이 편차, AI 상투어 미포함 비율)만 `NBW_HOME/trends/`에 저장하고 본문과 글 주소는 저장하지 않는다. 가이드의 '부록 B. 최신 경향'이 된다.
  4. 협찬 사이트·플랫폼을 언급한 공개 블로그 최대 `SPONSOR_REVIEWS_LIMIT`(5)편, 협찬 글 작성 시(`core/sponsor_reviews.py`). 구성·소제목·협찬 표기 위치·제목 패턴 요약만 반환하고, 본문 줄은 `NBW_HOME/sponsor_reviews/`에 24시간만 보관해 겹침 검사에만 쓴다(글 주소 미저장).
  5. 유튜브 공개 채널 수집(`READ_YOUTUBE=true`, 기본 `true`, `core/youtube_guide.py`·`core/youtube_sync_job.py`): 등록 채널(`NBW_HOME/youtube/channels.json`, 최초 `@블퇴기` 자동 시드)의 `/videos` 탭(최신순, Shorts 제외)에서 신규 채널은 최근 1년(365일, 최대 500편 스캔)을 확인하고 다음 조회에서 완료 확인 시 최근 3개월(90일, 최대 150편 스캔) 증분으로 자동 전환한다. 미처리 영상이 10편 이하이거나 토의 게이트(`DRAFT_WRITER=gemini` + `EDITORIAL_DISCUSSION=true`) 비활성 시 원문 자막을 직접 반환(`direct`)하고, 미처리 11편 이상 + 게이트 활성 시 백그라운드 Map-Reduce 잡(`ytsync_...`, `youtube_sync_status` 조회)으로 전체 자막을 병렬 수집(`Semaphore(4)`)·Gemini 배치 압축(`NBW_HOME/youtube/digests.json` 스테이징: `summary` 180자·`points` 120자 이내, 7일 TTL, 저장 완료 시 정리)한 뒤 전체 요약집으로 1회 통합 토의(`discuss_youtube_strategy(sync_job_id=...)`)를 진행한다. 자막 원문은 디스크에 저장하지 않으며, 최종 120자 이내 요약 항목만 `NBW_HOME/youtube/items.json`에 보관해 `youtube_guide.md`(부록 C, 최대 15개)와 `youtube_issues.md`(보고·열람 전용, 최대 12개, 글쓰기 컨텍스트 미주입)로 결정론 렌더링한다. `READ_YOUTUBE=false`면 수집과 부록 C 부착 모두 비활성화한다.
  2, 3, 4는 `READ_OTHER_BLOGS=false`면 읽지 않고 장소 리뷰 필수 확인과 `사람 글쓰기`·`네이버 AI 브리핑` 외부 웹 검색도 끈다. 장소·협찬 리뷰 파일은 24시간 뒤 `place_reviews.purge_expired()`가 지우고, 경향·협찬 파일에는 글 주소를 저장하지 않는다.
  다른 사람 글의 문장, 제목, 소제목을 글에 쓰지 않는다(`archive.overlap_warnings`가 같은 장소 리뷰와 거의 같은 문장을 한 문장부터 경고).
- `write_post`는 최근 게시물을 읽은 지 `STYLE_SYNC_MAX_AGE_MIN`분이 지났으면 거부한다. 이 조건을 도구 인자로 우회할 수 없게 둔다.
- **사진 수를 제한하지 않는다.** 서버에 글당 장수 상한을 두지 않고(`MAX_IMAGES_PER_POST` 삭제), Claude·Gemini도 스스로 줄이지 않는다(흐린 사진, 거의 같은 사진, 개인정보 사진만 빼고 보고). 이 한도 30장 때문에 93장 모음집이 30장만 올라가고 '1탄'으로 쪼개졌다(2026-11-26).
- **사진 배치는 작성자(Claude 또는 Gemini)가 글마다 정한다. 서버는 기본값을 두지 않는다.** 쓰는 배치는 세 가지: 개별(`image`), 나란히(`gallery` `strip` 2~3장, `editor.insert_strip`), 슬라이드(`gallery` `slide` 2~10장, `editor.insert_gallery`). `gallery`는 `layout`이 필수다. **콜라주는 쓰지 않는다**(사용자 요청, 발행 전에 사진 크기를 조절할 수 없음, 3장이면 위 2장 + 아래 1장): `Block`이 거부하고 Gemini가 고르면 2~3장은 나란히, 4장 이상은 슬라이드로 바꾼다. 같은 곳·같은 장면 사진은 2~3장이면 나란히, 4장 이상이면 슬라이드(가이드 4-6절). 2~3장 슬라이드는 `Block`이 거부하고 Gemini 원고는 나란히로 바꾼다. 근거: 사용자가 상암 1편을 발행하며 2~3장 묶음 8곳을 모두 나란히로 바꿨다(2026-11-28 발행 글과 임시저장 원본 비교). `insert_gallery()`의 콜라주 경로는 남아 있지만 쓰지 않는다. 판단 재료는 사진 이름 묶음(`photo_groups`), 글 유형(`post_kind`), 사진 내용, 다른 글의 배치 분석(`photo_layout`: 10절 내 글, `place_reviews` 같은 장소 리뷰, 부록 B 최신 경향)이고 부딪치면 0절 순서. 기준표는 가이드 4-6절. 서버는 한도(나란히 3장, 그룹 10장, 촬영 순서, 사진 중복)만 검사하고, `dry_run`이 `layout_preview`(모바일 화면 순서)와 `photo_layout` 요약, '사진 블록 4개 이상 글 없이 이어짐' 경고를 돌려준다. 가독성 판단은 저장 전 `dry_run`에서 한다(저장 후 화면 캡처 검증은 하지 않음). 모음집은 가이드 5절 '모음집' 틀.
- 배치 분석(`post_analysis.layout_summary`/`layout_text`): 공개 글의 사진 블록 클래스로 나눈다. `se-image`=개별, `se-imageStrip`(`se-imageStrip2/3`)=나란히, `se-imageGroup se-l-collage`=콜라주, `se-imageGroup se-l-slide`=슬라이드. 글마다 배치별 블록·장수와 '글 없이 이어진 개별 사진 최대 수', 집계는 배치별 사용 글 수·사진 비율·블록당 장수. 같은 장소 리뷰 40편 조사에서 개별 426블록, 나란히 60, 콜라주 7, 슬라이드 1(2026-11-26).
- 사진은 `scan_media`의 `order`(촬영 시각순: EXIF 원본 시각과 시간대 → 파일 이름 날짜 → 파일 수정 시각, `media.capture_time()`)대로 넣는다. 영상은 `com.apple.quicktime.creationdate`(아이폰 실제 촬영 시각)를 `creation_time`(Drive 업로드 때 바뀜)보다 먼저 읽는다.
- 영상은 `video` 블록으로 그대로 올린다(`media.prepare_video_for_upload()`가 재인코딩 없이 위치 정보 메타데이터를 지운 사본). 폴더에 영상이 2개 이상이면 `scan_media`의 `video_question`으로 사용자에게 고르게 하고, `user_selected=true`가 없으면 `write_post`가 거부한다.
- 이모지는 적극적으로(글당 12~25개, `default.md` 3-1절). 10절 내 스타일보다 이 절이 우선한다. 적거나 한 줄에 몰리면 lint가 경고한다. 두 사람이 같은 Drive 폴더에 올리므로 파일 이름순을 쓰지 않는다. 순서가 다르면 `write_post`가 경고만 한다(대표 사진, 영상 장면 제외).
- 내 블로그 다른 글 링크(`link` 블록, `my_post_links`)는 사용자가 요청할 때만 마무리 상자 뒤에 넣는다. 내 블로그 주소만 허용한다(`Block` 검증).
- 사진 속 음식의 이름과 설명도 본문에 쓰지 않고 fill로 넣는다(추천 문구에 정식 메뉴명). 제목에 음식 이름을 넣지 않는다. 글 끝은 `quote` 블록(말풍선, 포스트잇, 프레임)이다.
- 주관 평가(맛, 외관 후기, 분위기, 느낀 점, 추천)는 쓰지 않고 `fill` 블록으로 `[이 부분에 직접 입력하시기 바랍니다]`(`formatting.PLACEHOLDER`)와 그 아래 추천 문구 3줄을 **머리말 없이** 넣는다(`(추천 문구)` 머리말은 지우는 데 시간이 많이 든다는 사용자 피드백으로 뺐다, 2026-11-28. `formatting.fill_paragraphs`, 추천 문구 줄은 자동으로 나누지 않음, 3개가 아니면 lint 경고). 추천 문구는 사용자가 고르는 예시이고 사실로 쓰지 않는다. 사용자 메모의 평가만 `text`로 그대로 쓴다. 사진 글에 fill이 하나도 없으면 `prepare_writing_packet`(Brief 검증)과 `write_post`가 거부하고, 사진은 있는데 fill이 없는 소제목 구역은 경고한다(`slot_warnings`, lint). 사진 촬영 날짜·시각은 순서용이며 방문 시기·끼니·횟수를 추정해 본문에 쓰지 않는다(lint `CAPTURE_GUESS`). fill 자리 없이 Gemini에 맡긴 시험 글이 추천 문구 없이 '도락은 1월 첫 평일 점심에 찾았어요' 같은 줄로 채워졌다(180줄 중 74줄, 2026-11-26).
- **본문에 사진·배치 설명과 작업 과정을 쓰지 않는다.** '라멘 사진 2장을 나란히', '사진 3장을 콜라주로 묶었어요', '버거 세트 사진 한 장', '지도 미등록', '상호를 몰라 지도는 빠졌어요', '폴더 이름 그대로' 같은 줄이 상암 모음 1~3탄에 26줄 들어갔다(2026-11-27). 원인은 Gemini 원고가 사진을 글 자리에 붙이되 글을 최소 1줄 요구해 할 말이 없으면 사진 설명으로 채운 것, 배치 근거를 '보고에 적으라'는 지시가 본문으로 샌 것, 금지 규칙·점검이 없던 것. 지금은 사진만 놓는 text 자리는 `lines: []`로 비울 수 있고(글 블록을 만들지 않음), 발행 글 비교에서 사용자가 지운 사진·작업 과정 줄 9개를 모두 잡고 사용자가 쓴 문장 107줄은 하나도 잡지 않도록 맞췄다('여러 메뉴를 한 상에 모았어요'는 잡고, 사용자가 남긴 '이번 1탄은 1번~22번 가게예요'는 잡지 않음). `formatting.META_LINE`/`meta_lines()`가 글·소제목·마무리 상자(추천 문구 제외)에서 이런 줄을 찾아 `dry_run`은 경고, 실제 `write_post`는 거부, Gemini 결과는 `remove_lines`로 알린다. 배치 근거는 대화 보고에만 쓴다. Gemini 실패 이유는 server.log와 `gemini_failed/` 파일 첫 줄에 남긴다.
- 저장은 완료 신호(알림, 저장 글 수, 저장 응답)를 확인한 뒤에만 성공으로 보고한다. 미확인 저장도 하루 한도와 중복 방지에 센다.
- 실제 `write_post`는 서버 안에서 작업 하나를 시작하고 접수 ID를 즉시 반환한다(`dry_run`은 기존처럼 점검 결과 반환). `draft_status(job_id, wait_seconds=10)`로 조회만 반복하고 `saved`일 때만 저장을 보고한다. 응답을 놓치면 `draft_status()`로 최근 작업을 찾는다. 서버 재시작 뒤에는 이력에서 확인 가능한 결과만 보여 주며 자동 재시도하지 않는다.
- 실계정 테스트는 임시저장까지만, 하루 1~2건만 한다. `~/.naver-blog-writer/browser-profile`은 읽거나 커밋하지 않는다.

## 기술 스택
- Python 3.10 이상, uv (`uv.lock` 커밋 유지)
- MCP Python SDK **1.x의 FastMCP** (`mcp[cli]>=1.25,<2`). 2.x는 API가 달라 올리지 않는다.
- Playwright async API(Chrome 채널 권장), Pillow와 pillow-heif, imageio-ffmpeg
- 외부: Google Chrome, Google Drive for desktop, Claude Desktop. Google Drive API 연동은 넣지 않는다.

## 명령어
```bash
uv sync                                                    # .venv 생성 (uv.lock 기준)
BROWSER_CHANNEL=chrome uv run python tests/mock_editor_test.py   # 가짜 에디터 회귀 테스트 61항목(나란히 끌어다 놓기, 그룹사진, 업로드 오류, [협찬] 필수, 태그 한도 포함, 네이버 접속 없음)
uv run python tests/folders_test.py                        # 폴더 찾기(날짜 형식, 오타, 확인 질문), 두 사람 사진과 영상 촬영 시각 정렬, 사진 묶음과 모음집 힌트, 카메라 컷과 필름 번호순 35항목
BROWSER_CHANNEL=chrome uv run python tests/place_blog_test.py    # 장소, 같은 카테고리 내 스타일, 같은 장소 리뷰(감상 줄 포함), 협찬 참고 블로그 분석, 최근 30일 반응 상위 경향·자연 어미·문체 지표, 사진 배치 분석, 다른 블로그 끄기 46항목
uv run python tests/archive_test.py                        # 겹침 경고(정보 줄 제외, 상호명·영업시간 이어짐 오탐 제외, 치명 분류, 수정 범위 포함) 17항목
uv run python tests/formatting_test.py                     # 줄 정리, 추천 문구, 말투와 .zip 제목 형식, [협찬], 태그 10~30개, 이모지, 내 글 링크, 개인 규칙 파일 점검, 사진 배치 미리보기와 가독성 경고, 촬영 시각 추정과 fill 없는 구역 경고, 사진만 모은 구역, 폴더 날짜 줄, 사진·배치 설명과 작업 과정 줄, 추천 문구 머리말 없음과 3개, AI 상투어·키워드 스터핑·사람 말투 경계·draft_review minor 분류 72항목
BROWSER_CHANNEL=chrome uv run python tests/draft_job_test.py     # stdio MCP 접수·조회·중복·재시작 (NBW_TEST_SAVE_DELAY_S=81로 장시간 재현)
uv run python tests/gemini_writer_test.py                       # 가짜 agy로 마케팅 토의(라운드·게이트·대체 작성)·웹 리서치 2종(사람 글쓰기·네이버 AI 브리핑 인용) 연결 및 중복 방지·유튜브 수익화 토의(직접 3라운드·Map-Reduce 27항목 통합 토의·단계 ID 격리·크기 상한·Fallback)·문안 생성·회수·실패, 1차 점검 → 수정 토의 → 2차 집필 → 수정 범위 검사, dry_run, 외부 전송 없음
uv run python tests/youtube_guide_test.py                       # 유튜브 채널 시드·추가·삭제, /videos 탭 1년 백필→3개월 증분 전환·빈목록/잘림 감지·라운드 로빈·VTT 파싱, 120자/replaces_id 검증, 중복 교체·오래된 순 삭제, 부록 C 조립 순서(10절 뒤·11절 앞)·이슈 미주입, Map-Reduce 백그라운드 수집·압축(게이트·바이트 분할·실행 중 TTL 미제거·완료 후 보존 연장·digests 7일 TTL/스키마 상한/재시작 재개·실패 재시도), 손상 JSON 보호 44항목
uv run python tests/peer_review_test.py                         # 가짜 agy/claude로 상호 코드 리뷰(1~2라운드·차단·Fallback) 10항목
uvx ruff check src tests scripts
uv run naver-blog-writer                                   # 서버 직접 실행 (보통은 Claude Desktop이 실행)
uv run mcp dev src/naver_blog_writer/server.py             # MCP Inspector (Node 필요)
uv run naver-blog-login                                    # 터미널 로그인 도우미
```
코드를 바꾼 뒤에는 ruff와 아홉 테스트를 통과시킨 다음 보고한다. 실제 Gemini 이미지 입력 확인은 선택: `uv run python tests/gemini_image_live_test.py --live`(계정 한도 사용, 네이버 저장 없음).

## 폴더 구조
```
style/default.md          # 글쓰기 스타일 가이드 (get_style_guide가 읽음)
style/style_guide.md      # 개인 고정 규칙 틀(11절). STYLE_GUIDE_PATH로 연결, 주석은 빼고 읽음, 비면 붙지 않음
src/naver_blog_writer/
├── server.py             # FastMCP 생성, INSTRUCTIONS, 등록, main(). 로직 없음
├── config.py             # 환경 변수와 경로 (모두 절대경로)
├── login_cli.py          # 터미널 로그인 도우미 (print 허용)
├── tools/                # MCP 도구. 파일 1개 = 도구 1개, 파일명 = 함수명 = 도구명
│   ├── __init__.py       # TOOLS 목록(노출 순서)과 register_all()
│   ├── get_style_guide.py  recent_posts.py  list_folders.py  scan_media.py  view_images.py
│   ├── extract_video_frames.py  find_place.py  place_reviews.py  sponsor_reviews.py  load_research.py  save_research.py
│   ├── manage_youtube_channels.py  fetch_youtube_updates.py  youtube_sync_status.py  discuss_youtube_strategy.py  save_youtube_guide_updates.py  # 유튜브 채널 관리·수집(direct/Map-Reduce)·상태 조회·3라운드 수익화 토의·저장
│   ├── discuss_post_plan.py  discussion_status.py  # 글 작성 전 마케팅·구성 토의(최대 2라운드, 텍스트 전용) 및 조회
│   ├── prepare_writing_packet.py  read_writing_packet.py   # 집필 자료 묶음 확정(gemini 모드면 생성 시작), 페이지 읽기
│   ├── gemini_draft_status.py    # Gemini 문안 결과(원고 + 서버 점검) 조회
│   ├── discuss_draft_revision.py  revise_gemini_draft.py   # 1차 원고 수정 토의, Gemini 2차 집필
│   ├── write_post.py  draft_status.py   # 접수, 입력, 검증, 저장 및 읽기 전용 상태 조회
│   └── my_post_links.py  refresh_trends.py  check_setup.py  login_status.py  open_login_window.py  inspect_editor.py
├── prompts/              # MCP 프롬프트(+ 메뉴의 /write, /research, /sync-youtube). 파일명 = 프롬프트명
│   ├── write.py          # 입력 모두 선택: 폴더 또는 주제, 제목, 큰 틀, 메모
│   ├── research.py       # 최근 N개월, 출처 5개 이상, 광고 제외, 충돌 병기
│   └── sync_youtube.py   # 등록 유튜브 채널 수집 → 최대 3라운드 수익화 토의 → youtube_guide.md/youtube_issues.md 갱신·보고
└── core/                 # 공유 로직. MCP를 import하지 않는다
    ├── media.py  browser.py  editor.py  selectors.py
    ├── dates.py          # 날짜 표현 해석 (폴더 이름, 사용자 입력)
    ├── folders.py        # 폴더 검색, 오타 비교, "이게 맞습니까?" 확인 상태
    ├── place.py          # 네이버 지도 장소 검색
    ├── blog_reader.py    # 내 블로그 최근 게시물 읽기, my_style.md 생성
    ├── post_analysis.py  # 다른 사람 글 하나의 형식 분석과 집계 (place_reviews, trends 공용)
    ├── place_reviews.py  # 같은 장소 최신 리뷰 목록, 요약, 겹침 검사용 24시간 캐시(일반화)
    ├── sponsor_reviews.py  # 협찬 사이트 언급 공개 블로그 검색·요약, 24시간 겹침 캐시(place_reviews 재사용)
    ├── trends.py         # 주제별 최근 30일 반응 상위 10편 최신 경향·사람 문체 지표 (7일 캐시, 부록 B)
    ├── formatting.py     # 한 줄 한 호흡 정리, fill 렌더링, lint(말투·AI 상투어·키워드 스터핑 점검 포함)
    ├── archive.py        # 최근 글 5개 기록과 겹침 경고 (블로그 사이트를 읽지 않음)
    ├── style.py  notes.py  history.py
    ├── draft_jobs.py     # 임시저장 작업 접수, 진행 단계, 결과, 재시작 뒤 상태
    ├── writing_rules.py  # PRIORITIES, COPY_RULES, GEMINI_HANDOFF (server INSTRUCTIONS, prompts/write.py, Gemini 공용)
    ├── writing_sources.py  # writing_ref별 자료 모음과 미리보기 JPEG
    ├── writing_packet.py   # Brief 검증, 묶음 고정(packet_id), 페이지 읽기
    ├── agy_acp.py        # agy acp stdio JSON-RPC 클라이언트(모델 확인, set_model, 도구 거부, 공용 JSON/실패 저장 헬퍼)
    ├── editorial_council.py  # Claude↔Gemini 토의 상태 머신(plan·revision 최대 2라운드, youtube 직접/Reduce 수익화 토의 최대 3라운드, 텍스트 전용, 게이트·Fallback)
    ├── youtube_guide.py  # 유튜브 채널 관리, /videos 탭 최신순(신규 1년 백필→3개월 증분)+yt-dlp 자막 수집, 중복 교체·오래된 순 삭제, youtube_guide.md/youtube_issues.md 결정론 렌더링
    ├── youtube_sync_job.py  # 대량 미처리(>10편) 백그라운드 Map-Reduce 수집·Gemini 배치 압축, digests.json(7일 TTL 스테이징) 관리·재개(완료 결과 메모리 1시간 보존, 조회 시 연장)
    ├── gemini_writer.py  # 묶음별 1·2차 집필 관리, 응답 JSON 검증과 블록 변환
    ├── draft_review.py   # Gemini 원고 점검(치명/경미 분류), Claude 수정 범위 비교
tests/mock_editor/         # 가짜 SmartEditor (빈 문단을 대체하는 블록 삽입, Enter 직후 버려지는 ArrowUp, 정렬, 굵게, 인용구 모양과 여러 줄, 구분선, 장소, 링크 카드, 동영상 업로더, 사진 여러 장 선택 시 '사진 첨부 방식' 창과 그룹사진(슬라이드, 콜라주, 10장 초과 disabled), '파일 전송 오류' 창, 캡션, 늦게 뜨는 '작성 중인 글' 창, 이모지 손실, 발행 버튼)
```

## 도구 작성 규칙
- 새 도구는 `tools/<도구명>.py`에 만들고 `ANNOTATIONS = ToolAnnotations(...)`를 정의한 뒤 `tools/__init__.py`의 `TOOLS`에 추가한다.
- docstring이 Claude가 보는 도구 설명이다. 한국어로 언제 쓰는지와 주의점을 2~5줄로 쓴다.
- 입력 검증 실패는 예외로 던진다. 브라우저 작업 실패는 `FAILED ...` 텍스트로 반환한다.
- 이미지는 `mcp.server.fastmcp.Image`로 반환하고 한 번에 최대 10장, 긴 변 1024px 기본.
- 작업 순서(블로그: 스타일 가이드와 같은 카테고리 최근 글과 최신 경향 → `writing_ref`, 폴더 찾기와 확인, 스캔, 보기(`guide_ref`), 장소 찾기, 같은 장소 리뷰, 협찬 글이면 `sponsor_reviews`, 요청 시 내 글 링크, gemini 토의 활성 시 `discuss_post_plan`→`discussion_status`, `prepare_writing_packet`, 작성자별 `read_writing_packet` 또는 `gemini_draft_status`, 1차 원고에 문제가 있으면 `discuss_draft_revision`→`discussion_status`→`revise_gemini_draft`→`gemini_draft_status`, 사실 대조와 조립(치명 항목만 수정, `critical_edits`), dry_run, 임시저장 접수→`draft_status`; 유튜브 동기화: `fetch_youtube_updates` → 대량 시 `youtube_sync_status` → `discuss_youtube_strategy`→`discussion_status` → `save_youtube_guide_updates`)는 `server.py`의 `INSTRUCTIONS`, `prompts/write.py`, `prompts/sync_youtube.py`에 있다. 바꾸면 함께 고친다.
- 파일, 이미지, ffmpeg처럼 오래 걸리는 동기 작업은 `asyncio.to_thread`로 돌린다. 오래 걸리는 도구는 `ctx.report_progress`로 진행 상황을 보낸다.
- 사용자를 기다리는 도구(로그인)는 호출을 붙잡지 않는다. 창을 띄우고 바로 돌아온 뒤 상태 도구로 확인한다.

## 코딩 규칙
- stdio MCP라서 stdout은 프로토콜 전용이다. `print()` 금지(`login_cli.py` 제외). 로그는 stderr와 `~/.naver-blog-writer/server.log`.
- 브라우저는 `core.browser.browser_session()`으로만 연다. 도구 호출마다 열고 닫고, 잠금으로 동시 실행을 막는다.
- 셀렉터는 `core/selectors.py`에만 둔다. 해시 클래스는 `[class*='publish_btn']`처럼 앞부분만 매칭하고, 툴바 버튼은 `*_NAMES`(버튼 글자) 대체 수단을 같이 둔다.
- 클릭은 항상 `editor.safe_click()`을 쓴다.
- 플랫폼 차이는 코드에서 분기한다(macOS 줄 끝 이동 `Meta+ArrowRight`, 그 외 `End`). 한글 경로는 비교 전에 NFC로 정규화한다.
- 사용자에게 보이는 메시지는 한국어, 식별자와 로그 키는 영어. 새 의존성은 `uv add`로만 추가한다.

## SmartEditor ONE 함정
- 에디터는 `iframe#mainFrame` 안에 있다. `find_editor_frame()`으로 찾는다.
- "작성 중인 글이 있습니다(이어서 작성하시겠습니까?)" 창은 저장하지 않고 편집하다 만 내용이 있으면 에디터가 보이고 1~3초 뒤에 늦게 뜨고, 화면 전체를 덮어 제목 칸과 툴바 클릭을 막는다. `open_editor()`의 `settle_draft_popup()`이 4초 동안 지켜보다 '취소'를 눌러 항상 새 글로 시작한다('저장' 목록의 임시저장 글은 지워지지 않음). `click_paragraph_end()`와 `_click_toolbar()`도 막히면 이 창을 닫는다.
- "작성 중인 글이 있습니다" 팝업은 글쓰기 중간에도 뜬다. `dismiss_popups()`를 블록 전후와 저장 직전에 호출한다. Playwright `add_locator_handler`는 쓰지 않는다(팝업이 사라진 뒤 30초 대기가 생김). 이 팝업의 '취소'만 문구로 골라 누른다. 범용 `.se-popup-button-cancel`은 사진 업로드 진행 팝업의 취소를 눌러 업로드를 끊으므로 쓰지 않는다.
- 사진은 블록이 먼저 생기고 업로드가 나중에 끝난다. `wait_upload_done()`이 이미지 주소가 http(s)로 바뀌고 로딩 표시가 사라질 때까지 기다린다.
- 글쓰기 주소는 로그인이 만료되면 몇 초 뒤 자바스크립트로 nid.naver.com으로 넘어간다. 공개 블로그 주소는 만료돼도 열리므로 로그인 확인에 쓰지 않는다.
- 사진은 사진 버튼과 `page.expect_file_chooser()`로 넣고, 대체 경로는 `input#hidden-file`.
- 사진을 여러 장 고르면 '사진 첨부 방식' 창(`.se-popup-image-type`)이 뜬다: 개별사진(`#image-type-list`), 콜라주(`#image-type-collage`), 슬라이드(`#image-type-slide`). 콜라주와 슬라이드는 그룹사진 블록 하나(`se-imageGroup se-l-collage`/`se-l-slide`)가 되고 최대 10장이다(11장 이상이면 두 선택지가 disabled, 안내문 '그룹사진은 최대 10장'). `insert_gallery()`는 `label[for=image-type-…]`를 누르고, 사진 칸(`.se-module-image`) 수가 맞고 `se-is-progress`가 모두 빠지고 진행 창(`.se-popup-progress`)이 사라질 때까지 기다린다. 슬라이드는 화면에 보이는 사진만 실제 주소로 불러오고 나머지는 자리 이미지(`data:image/svg`)로 두므로, 모든 사진이 http 주소가 되기를 기다리면 끝나지 않는다(5장 슬라이드에서 240초 대기 후 실패, 2026-11-26).
- 나란히(`se-imageStrip`)는 업로드 창의 선택지가 아니다. 개별 사진을 넣은 뒤 다음 사진을 줄의 마지막 사진 오른쪽으로 끌어다 놓으면 한 줄로 합쳐진다(`insert_strip()`). ① 방금 넣어 선택된 사진(초록 테두리)은 끌리지 않으므로 끌기 전마다 아래 문단을 눌러 선택을 푼다. ② 끄는 동안 대상 위에 `.se-drop-indicator-right`가 뜬 자리에서만 놓는다. ③ 오른쪽 표시는 가장자리 쪽 어디서나 뜨지만 2장 줄의 마지막 사진은 97%에서 놓으면 합쳐지지 않고 85%에서 합쳐졌다. 그래서 안쪽부터(`STRIP_DROP_SPOTS`) 놓고 결과(줄의 사진 수 증가, 그 id의 개별 사진 블록 사라짐)로 확인하며, 합쳐지지 않으면(사진은 제자리) 다음 자리로, 모두 안 되면 저장 전에 멈춘다. ④ 합쳐진 줄은 옮긴 블록의 id를 이어받기도 한다. ⑤ 사진이 화면 높이만큼 커서 두 장이 한 화면에 안 들어오면 끄는 동안만 창 높이를 늘렸다가 돌려놓는다(2026-11-26 실제 에디터, 3장 줄 약 18초).
- 한 번에 고를 수 있는 파일은 50개이고 넘는 파일은 '첨부 개수 오류'로 지워진다. 글 전체로는 나눠 넣으면 93장이 들어갔다. 93장을 1분 안에 몰아 올리면 '일시적으로 파일전송을 사용할 수 없습니다'가 떴다. 이런 '파일 전송 오류' 창이 뜨면 `_upload_error()`로 잡아 저장 전에 멈춘다(2026-11-26 실제 에디터).
- 블록(사진, 인용구, 구분선, 지도) 안에서 아래 문단으로 빠져나가는 키 조작은 없다. 인용구 안의 Enter는 같은 인용구 안에 새 줄을 만든다(소제목은 한 줄로만 넣고, 마무리 상자 `insert_quote()`는 이것으로 여러 줄을 넣는다). 실행 취소도 엉뚱한 글자를 지운다. 그래서 블록을 넣기 전에 `prepare_block_slot()`(마지막 문단 클릭 → Enter, 문단 수 증가 확인 → 윗 문단을 직접 클릭)으로 아래에 빈 문단을 남겨 두면 텍스트 블록이 나뉘어 블록 아래에 문단이 생긴다. 인용구와 사진은 커서가 있는 빈 문단을 대체해서 들어가므로, 커서가 맨 끝 문단에 있으면 블록이 글의 끝이 되어 빠져나올 수 없다. 윗 문단으로 ArrowUp을 쓰지 않는다: 46블록 글에서 Enter 직후의 ArrowUp이 버려져 포스트잇 마무리 상자가 맨 끝 빈 문단을 대체했고 해시태그 단계에서 저장 전에 멈췄다(2026-11-25 실제 에디터). 블록마다 `ensure_text_after()`로 아래 문단이 남았는지 확인하고, 없으면 그 블록에서 바로 멈춘다. `move_to_end()`는 그 문단을 클릭할 뿐 블록 안에서 Enter를 누르지 않는다.
- 브라우저의 선택 영역(getSelection)은 에디터 내부 커서와 다르다. 글을 입력한 직후 키보드 위치를 믿지 말고 블록을 넣기 전에 마지막 문단을 직접 클릭한다. 위치 확인은 결과(블록 배치 순서, `verify_text`의 layout)로 한다.
- 이모지(4바이트 문자)가 섞인 글자를 한 번에 넣으면 이모지만 남는다. `type_text()`가 이모지 앞뒤로 나눠 입력한다.
- 변형 선택자가 붙은 2바이트 기호(✔️ ❤️ ☀️의 U+FE0F)는 따로 넣어도 그다음 입력과 Enter가 사라진다. `editor_text()`가 입력 전에 선택자만 지운다(✔로 들어감). 검증 `_norm`도 선택자를 무시한다.
- 정렬: '정렬 열기'(`data-name='align-drop-down-with-justify'`) → `se-toolbar-option-align-center-button`. 정렬은 Enter로 만든 새 문단과 블록 아래로 나뉜 문단에 이어진다. 커서가 제목에서 본문으로 넘어갈 때 툴바가 다시 그려지므로(제목용 `align-drop-down-without-right`) 열린 메뉴와 같은 `data-name`의 항목만 누른다(`set_align()`).
- 가운데 정렬 문단의 한가운데를 누르면 `.se-selection` 레이어가, 사진을 넣은 직후에는 오른쪽 사이드바가 클릭을 가로챈다. `click_paragraph_end()`가 문단의 오른쪽 끝, 왼쪽 끝, 가운데를 시험 클릭(trial)해 누를 수 있는 자리만 누른다. 제목과 본문 첫 줄 클릭도 같은 함수로 하며, 막히면 '작성 중인 글' 창을 닫고 기다린다.
- 인용구 모양: '인용구 선택'(`se-text-icon-toolbar-select-option-button[data-name='quotation']`) → `se-toolbar-option-insert-quotation-{style}-button`. 소제목 기본은 `quotation_line`.
- 입력을 너무 빠르게 넣으면 에디터가 잠깐 바쁜 순간(굵게 전환 직후 등)에 들어온 줄과 Enter를 통째로 버린다(24줄 중 1~15줄 손실). `write_paragraphs()`가 줄마다 `LINE_PACE_S`(0.12초), 굵게 전환마다 `BOLD_SETTLE_S`(0.15초) 쉰다. 이 간격을 줄이지 않는다.
- 굵게는 Cmd/Ctrl+B로 켜고 끈다. 툴바 굵게 버튼의 `se-is-selected`는 줄을 바꾼 직후 이전 상태로 남아 있으므로 상태 판단에 쓰지 않는다.
- 사진 설명칸은 사진을 선택해야 보인다.
- 동영상: '동영상'(`data-name='video'`) → '동영상 업로더'(`.se-popup-video-upload`) → '동영상 추가'(`nvu_local`, 파일 선택) → 창에 '업로드 완료'가 뜰 때까지 대기 → 제목(`#nvu_inp_box_title`, 필수 40자) → '완료'(`nvu_btn_submit`)(`insert_video()`). '완료' 글자는 진행 상태 버튼(`nvu_btn_select`)에도 있으므로 클래스로 고른다.
- 링크 카드: 툴바 '링크'(`data-name='oglink'`)는 눌러도 입력 창이 뜨지 않는다. 본문의 빈 줄에 주소를 입력하고 Enter를 누르면 에디터가 미리보기 카드(`se-oglink`)를 만들고 카드 아래 빈 문단으로 커서를 옮긴다(`insert_link()`). 주소 줄은 카드 위에 링크로 남는다. 붙여넣기 이벤트를 흉내 내면 무시된다.
- 장소 팝업: Enter로는 검색되지 않고 '검색' 버튼을 누른다. '추가'는 결과 항목에 마우스를 올려야 보인다. '추가' 적용(`se-is-attached`) 후 '확인'을 누른다. Esc로 닫히지 않는다('팝업 닫기'). 화면 밖의 '글감 검색' 입력칸과 '추가' 버튼이 많으므로 반드시 팝업 안에서만 찾는다.
- 장소 '검색' 클릭이 가끔 무시된다(결과 영역에 '검색 전' 안내문이 그대로 남음). `_search_place()`는 '검색 전' 상태면 다시 입력하고 다시 검색하며, '검색 전'이 사라졌는데 결과가 없을 때만 0건으로 본다. 0건이면 `insert_place()`가 상호명만(마지막 단어 제외)으로 다시 검색하고 주소로 지점을 고른다.
- 장소 첫 첨부는 지도 이미지 생성 요청(staticmap)이 실패해 '확인'이 먹지 않는 경우가 많다. `insert_place()`가 최대 3번 다시 시도한다. 숨김 창(HEADLESS=true)에서는 지도 이미지를 못 만들어 첨부가 실패한다.
- 저장 글 수는 `save_count_btn`(저장 확인 신호로 사용).
- 태그는 본문 끝 `#태그`로 넣는다. 카테고리와 정식 태그는 발행 레이어에 있어 사용자가 발행할 때 고른다.
- 실제 화면과 셀렉터가 어긋나면 `inspect_editor` 결과를 보고 `selectors.py`를 고치고, mock HTML도 같이 고친다.

## 참고 문서
- 설치, 환경 변수, Claude Desktop 설정, 문제 해결: `README.md`
- 에이전트 상호 토의·협업 규약 (코드 리뷰 및 블로그 글쓰기 전 마케팅 토의에 관한 상세 방향성·과정·규칙은 아래 두 문서를 참고한다):
  - 코드 작업 시 Claude ↔ Gemini 상호 코드 리뷰 규약: `code_peer_review.md`
  - 블로그 글쓰기 전 Claude ↔ Gemini 마케팅·작성 방향 토의 규약: `write_method_discussion.md`
- 개인 값(블로그 ID, Drive 경로)은 레포에 넣지 않는다. 로컬 실행 값은 `.env`(gitignore 대상, 형식은 README '설정하기'), 메모는 `CLAUDE.local.md`.
- 설정은 환경 변수(Claude Desktop의 env)가 `.env`보다 우선한다. 테스트는 `NBW_NO_DOTENV=1`로 `.env`를 읽지 않는다.
