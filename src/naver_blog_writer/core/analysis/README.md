# `core/analysis/` — 네이버 블로그 · 장소 · 리뷰 · 키워드/AI 브리핑 · 경향 · 협찬 배너 · 썸네일 레퍼런스 분석 (9개)

공개 네이버 블로그 글, 네이버 지도, 사용자가 직접 제공한 협찬 캠페인 페이지에서 글쓰기 근거·차별화 포인트·문체 통계·협찬 배너를 추출하는 폴더입니다.

## 파일 목록
- `blog_reader.py`: 내 블로그(`NAVER_BLOG_ID`) 같은 카테고리 최근 5편 분석 및 `my_style.md`(10절) 생성
- `post_analysis.py`: 공개 블로그 글 1편의 분량·소제목·어미·구어체·줄 길이·사진 배치(`se-image*`) 집계 공용 모듈
- `place.py`: 네이버 지도 장소 검색 및 사진 GPS 좌표 거리 비교
- `place_reviews.py`: 같은 장소 최신 블로그 리뷰 10편 요약(`less_covered`, 구역별 표현 재료 `section_expressions`, `feeling_samples`) 및 24시간 겹침 캐시
- `search_keywords.py`: 네이버 통합검색(AI 브리핑 요약·`<a href="#">` 동일 페이지 토글 포함 출처 스니펫·블로그/비블로그 출처 분리·Fender/SDS `관련 검색어` 및 자동완성 레이어 배제)·블로그 탭 상위 10개 SERP(Fender/SDS 중첩 `div` 단일 게시글 역추적·`<span class="blind">새 창 열림</span>` 제거·상대 날짜 토큰 필터링) 및 보조 자동완성 사전 분석(키워드 10~15개, 휴식·배치 쿨다운, 24시간 원자적 캐시, CAPTCHA 즉시 중단 시 완료/미검색 분리, 비동기 잡 `SearchJob`, 사용자 보고용 `report_markdown`·`recommended_title_keywords` 산출, 25KiB 압축 부착)
- `sponsor_reviews.py`: 협찬 플랫폼 언급 공개 블로그 5편 구성·표기 위치 분석 및 24시간 겹침 캐시
- `sponsor_banner.py`: 사용자가 직접 제공한 협찬 체험단 캠페인 URL 1건에서 배너(이미지·링크)와 가이드라인을 읽기 전용 추출(7개 주요 체험단 로그인 URL 프리셋·클립보드 HTML 스니펫 및 순수 이미지 URL 추출·미사용 초대권/체험권 `voucher_unused` 감지·PHP 테이블 `'스폰서배너'` 및 Tailwind/React 중첩 래퍼 상향 문맥 탐색·소형 `#협찬` 배지(`75×28`+) 수용·뷰포트 하단 `loading="lazy"` 스크롤 로드·UI 복사 문구 위치 오탐 차단·플랫폼별 배너 전용 경로 안내·다중 대형 이미지 및 아이콘/경고/SVG 오탐 차단·비활성 탭 패널 폴백 추출·HTTP 403 차단 판정·`common.net_guard` SSRF+NAT64 차단·`max_redirects=0` 리다이렉트 재검증·24시간 원자적 캐시·HTML 이스케이프 재조립)
- `thumbnail_refs.py`: 네이버 검색 SERP(이미지·블로그 썸네일 카드, 타인 본문 미열람)에서 주제별 썸네일 참고 예시 최대 10건 수집(`READ_OTHER_BLOGS=false` 생략·CAPTCHA 즉시 중단·`common.net_guard` SSRF+NAT64·5MiB 스트리밍·25초 예산·Pillow 재인코딩·24시간 캐시), 5×2 비교 시트 생성 및 선택 번호 구글 드라이브 `'썸네일 예시'` 폴더 순번 저장(NFC 정규화·`media.check_allowed()` 강제)
- `trends.py`: 주제별 최근 30일 반응(공감+댓글×2) 상위 10편 경향·자연 어미 통계(부록 B, 7일 캐시)

## 이 폴더만의 세부 규칙
- 공개 블로그·지도·캠페인 페이지 읽기는 반드시 `core.editor.browser.browser_session()`을 통해 수행합니다.
- 타인 블로그 본문 원문은 외부로 반환하지 않으며, 겹침 검사용 캐시(`place_reviews/`, `sponsor_reviews/`)는 24시간 만료 자동 삭제·글 주소 미저장 원칙을 지킵니다.
- `READ_OTHER_BLOGS=false`일 때는 `place_reviews`, `search_keywords`, `sponsor_reviews`, `trends` 수집을 생략합니다(단, `sponsor_banner.py`는 사용자가 직접 제공한 자신의 캠페인 URL 1건만 여는 예외이므로 동작).
- `sponsor_banner.py`는 외부 사이트 버튼 클릭·링크 따라가기·크롤링을 금지하며, `http`/`https` 외 스킴과 사설·루프백·메타데이터 IP를 차단합니다.
- 이 폴더의 `__init__.py`는 빈 파일로 유지합니다.
