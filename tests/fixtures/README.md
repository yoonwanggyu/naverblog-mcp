# `tests/fixtures/` — 실환경 실패 사례 익명화 DOM 픽스처

실제 Claude Desktop 운영 중 발생한 장애를 **코드 수정 전에 먼저 실패로 재현(Failure-First)**하고, 이후 영구 회귀 방지에 사용하는 정제된 HTML/DOM 스냅샷 폴더입니다.

## 파일 목록
- `gangnam_tab_banner.html`: 강남맛집 로그인 후 캠페인 페이지의 실제 구조 재현본 — 기본 탭(`캠페인정보`)이 열려 있고 비활성 `'캠페인가이드'` 탭(`display:none`) 안에 링크 없는 추적 이미지(`/_sp/wgs.php?ctf=...`, `alt="#협찬"`)와 단순 `'복사'` 버튼이 있으며, 별도 숨김 `.modal` `#widget`도 함께 존재하는 케이스
- `dinnerqueen_clip_banner.html`: 디너의여왕 선정 초대권 및 범용 clipboard.js 체험단 사이트 재현본 — 숨겨진 `<textarea style="display:none">` + `data-clipboard-target` 스폰서 소스 코드 복사 버튼, 다량 지연 서브리소스(`slow-pixel`) 경합, 1×1 픽셀·위젯·키워드 복사 오탐 배제 검증용
- `dinnerqueen_voucher_unused.html`: 실환경 초대권 사용처리 전(`/i/...`, `체험 필요`) 익명화 재현본 — 배너 DOM 없이 보이는 `초대권 사용처리` 버튼과 캠페인 가이드라인만 존재할 때 `status="voucher_unused"` 감지 및 가이드라인 확보 검증용
- `dinnerqueen_post_use_banner.html`: 실환경 초대권 사용처리 후(`/i2/...`, `리뷰 필요`) 익명화 재현본 — `data-clipboard-target="#sponcerBannerCode"`가 숨김 `<pre>` 안의 **순수 이미지 URL**(`999001_footer.jpg`)을 가리키고 경고 일러스트(`132×80` PNG, `70×59` SVG) 및 키워드 복사(`#MainKeyword`)가 공존할 때 실제 배너 URL만 정확히 추출하는 검증용
- `popomon_campaign_banner.html`: 실환경 포포몬 Next.js/Tailwind 캠페인 페이지(`/next/campaign/...`) 익명화 재현본 — `alt=""`인 `450×100` PNG(`bottomImgView/...`)가 텍스트 없는 스타일 `<div>`에 감싸여 있고 복사 버튼도 React `<div>`이며 캠페인 썸네일·`exclamation_icon.svg`·`commonBanner.svg`·키워드 복사 버튼이 공존할 때 상향 문맥 탐색으로 실제 배너만 정확히 추출하고 `clipboard_paste` 원본 URL을 유지하는 검증용
- `seoulouba_campaign_banner.html`: 실환경 서울오빠(`/campaign/?c=...`) 익명화 재현본 — 중복 `#form_apply`, 복사 버튼 없음, `450×77` `/traking_code/?key=...` 대가성 라벨 추출 검증용
- `fourblog_campaign_banner.html`: 실환경 4BLOG(`/campaign/...`) 익명화 재현본 — 뷰포트 하단 `loading="lazy"` `301×62` 배너 스크롤 로드·`a[href]` 링크 병합·플로팅 중복 버튼 대응 검증용
- `reviewnote_campaign_banner.html`: 실환경 리뷰노트(`/campaigns/...`) 익명화 재현본 — 뷰포트 하단 `loading="lazy" width="0" height="0"` `100×51` WEBP 배너 추출 및 동일 `alt="Image"` `VISIT.webp` 아이콘 오탐 차단 검증용
- `gangnam_live_banner.html`: 실환경 강남맛집(`/cp/?id=...`) 익명화 재현본 — 실크기 `86×35` `#협찬` 배지(`/_sp/wgs.php`) 추출 및 헤더 `"회원가입하기"` placeholder 무시 검증용
- `reviewplace_wrv_banner.html`: 실환경 리뷰플레이스(`/pr/?id=...&request=wrv`) 익명화 재현본 — `300×70` `/blog_traffic.php` 배너 추출, `"하단의 링크를 복사"` UI 문구의 `position_hint="top"` 유지 및 `ico_blog.png` 오탐 차단 검증용
- `naver_nexearch_ai_briefing.html`: 네이버 통합검색 AI 브리핑·요약 불릿·`'출처 12건 전체보기'` 비-링크 토글 버튼·우측 출처 패널(네이버 블로그/방문자 리뷰 혼재)·상단 섹션·연관검색어 익명화 재현본
- `naver_blog_tab_top10.html`: 네이버 블로그 탭(관련도순) 상위 카드·`<mark>` 강조 키워드·작성 시점·내 블로그(`testblog`) 순위 판별 익명화 재현본
- `naver_nexearch_fender_ai.html`: 실환경 네이버 Fender/SDS 통합검색 익명화 재현본 — `<a href="#" class="L7AUC">출처 9건 전체보기</a>` 동적 마운트 출처 드로어(한글 날짜·블로그/비블로그 출처 혼재), `<div data-sds-comp="Header"><span>관련 검색어</span>` 추출 및 `.atcmp_wrap` 자동완성 오탐 차단 검증용
- `naver_blog_tab_fender.html`: 실환경 네이버 Fender/SDS 블로그 탭 익명화 재현본 — 중첩 `div.sds-comps-vertical-layout` 단일 게시글 카드 역추적, 모든 링크의 `<span class="blind">새 창 열림</span>` 제거(썸네일 링크 오매칭 차단), 작성자·상대 날짜(`1일 전`/`2주 전`)·내 블로그 3위 검증용
- `naver_blog_tab_date_link.html`: 실환경 네이버 Fender/SDS 블로그 탭 날짜 링크 함정 익명화 재현본 — `.sds-comps-profile-source` 및 중첩 `<ul><li>` 안의 게시물 동일 URL 날짜 링크(`1일 전`/`12시간 전`) 선행 + 난독화 제목 클래스(`font-size: 18px`) + 블로그명(`오늘도 뜬 썬`) 내 `'오늘'` 날짜 오탐 방지 검증용
- `naver_nexearch_place_ai.html`: 실환경 네이버 플레이스 통합검색 AI 브리핑 익명화 재현본 — `#place-app-root > #place-main-section-root` 내부에서 인기 메뉴 순위 섹션(`1 순위 변동 없음 ...`)과 비동기 지연 렌더링되는 플레이스 AI 브리핑 섹션(요약 `<li>` + `map.naver.com` 리뷰 출처 카드 `<li>`)이 공존할 때 상위 모듈 탈출·메뉴 순위 오추출 0건 및 요약·출처 정확 추출 검증용
- `naver_nexearch_fender_inline_ai.html`: 실환경 네이버 Fender 인라인 AI 브리핑(`data-block-id="ai-briefing/..."`) 익명화 재현본 — `<li>`/`<p>` 0개, 본문이 `div.sds-comps-text-type-body1` + 인라인 `<button>` 출처 배지 + `.fds-aib-placeitem-card`로 구성된 구조에서 요약 문단 정확 추출 검증용

## 보안 및 익명화 규칙 (필수)
- 실제 계정 ID, 쿠키, 인증 토큰, 개인정보, 실매장 전화번호·주소, 실제 추적 토큰 값은 **절대 커밋하지 않습니다.**
- URL은 `{{BASE}}` 치환자와 더미 값(`ctf=demo123`)으로 바꾼 뒤 저장합니다.
- 새 픽스처를 추가하면 반드시 `tests/system/fixture_replay_test.py`에 검증 케이스를 연결하고 이 `README.md`도 함께 갱신합니다.
