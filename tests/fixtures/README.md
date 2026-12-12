# `tests/fixtures/` — 실환경 실패 사례 익명화 DOM 픽스처

실제 Claude Desktop 운영 중 발생한 장애를 **코드 수정 전에 먼저 실패로 재현(Failure-First)**하고, 이후 영구 회귀 방지에 사용하는 정제된 HTML/DOM 스냅샷 폴더입니다.

## 파일 목록
- `gangnam_tab_banner.html`: 강남맛집 로그인 후 캠페인 페이지의 실제 구조 재현본 — 기본 탭(`캠페인정보`)이 열려 있고 비활성 `'캠페인가이드'` 탭(`display:none`) 안에 링크 없는 추적 이미지(`/_sp/wgs.php?ctf=...`, `alt="#협찬"`)와 단순 `'복사'` 버튼이 있으며, 별도 숨김 `.modal` `#widget`도 함께 존재하는 케이스
- `dinnerqueen_clip_banner.html`: 디너의여왕 선정 초대권 및 범용 clipboard.js 체험단 사이트 재현본 — 숨겨진 `<textarea style="display:none">` + `data-clipboard-target` 스폰서 소스 코드 복사 버튼, 다량 지연 서브리소스(`slow-pixel`) 경합, 1×1 픽셀·위젯·키워드 복사 오탐 배제 검증용
- `dinnerqueen_voucher_unused.html`: 실환경 초대권 사용처리 전(`/i/...`, `체험 필요`) 익명화 재현본 — 배너 DOM 없이 보이는 `초대권 사용처리` 버튼과 캠페인 가이드라인만 존재할 때 `status="voucher_unused"` 감지 및 가이드라인 확보 검증용
- `dinnerqueen_post_use_banner.html`: 실환경 초대권 사용처리 후(`/i2/...`, `리뷰 필요`) 익명화 재현본 — `data-clipboard-target="#sponcerBannerCode"`가 숨김 `<pre>` 안의 **순수 이미지 URL**(`999001_footer.jpg`)을 가리키고 경고 일러스트(`132×80` PNG, `70×59` SVG) 및 키워드 복사(`#MainKeyword`)가 공존할 때 실제 배너 URL만 정확히 추출하는 검증용
- `naver_nexearch_ai_briefing.html`: 네이버 통합검색 AI 브리핑·요약 불릿·`'출처 12건 전체보기'` 비-링크 토글 버튼·우측 출처 패널(네이버 블로그/방문자 리뷰 혼재)·상단 섹션·연관검색어 익명화 재현본
- `naver_blog_tab_top10.html`: 네이버 블로그 탭(관련도순) 상위 카드·`<mark>` 강조 키워드·작성 시점·내 블로그(`testblog`) 순위 판별 익명화 재현본

## 보안 및 익명화 규칙 (필수)
- 실제 계정 ID, 쿠키, 인증 토큰, 개인정보, 실매장 전화번호·주소, 실제 추적 토큰 값은 **절대 커밋하지 않습니다.**
- URL은 `{{BASE}}` 치환자와 더미 값(`ctf=demo123`)으로 바꾼 뒤 저장합니다.
- 새 픽스처를 추가하면 반드시 `tests/system/fixture_replay_test.py`에 검증 케이스를 연결하고 이 `README.md`도 함께 갱신합니다.
