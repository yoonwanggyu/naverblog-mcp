# `core/analysis/` — 네이버 블로그 · 장소 · 리뷰 · 경향 분석 (6개)

공개 네이버 블로그 글과 네이버 지도에서 글쓰기 근거·차별화 포인트·문체 통계를 추출하는 폴더입니다.

## 파일 목록
- `blog_reader.py`: 내 블로그(`NAVER_BLOG_ID`) 같은 카테고리 최근 5편 분석 및 `my_style.md`(10절) 생성
- `post_analysis.py`: 공개 블로그 글 1편의 분량·소제목·어미·구어체·줄 길이·사진 배치(`se-image*`) 집계 공용 모듈
- `place.py`: 네이버 지도 장소 검색 및 사진 GPS 좌표 거리 비교
- `place_reviews.py`: 같은 장소 최신 블로그 리뷰 10편 요약(`less_covered`, `feeling_samples`) 및 24시간 겹침 캐시
- `sponsor_reviews.py`: 협찬 플랫폼 언급 공개 블로그 5편 구성·표기 위치 분석 및 24시간 겹침 캐시
- `trends.py`: 주제별 최근 30일 반응(공감+댓글×2) 상위 10편 경향·자연 어미 통계(부록 B, 7일 캐시)

## 이 폴더만의 세부 규칙
- 공개 블로그·지도 읽기는 반드시 `core.editor.browser.browser_session()`을 통해 화면에 보이는 Chrome 창으로 천천히 수행합니다.
- 타인 블로그 본문 원문은 외부로 반환하지 않으며, 겹침 검사용 캐시(`place_reviews/`, `sponsor_reviews/`)는 24시간 만료 자동 삭제·글 주소 미저장 원칙을 지킵니다.
- `READ_OTHER_BLOGS=false`일 때는 `place_reviews`, `sponsor_reviews`, `trends` 수집을 생략합니다.
- 이 폴더의 `__init__.py`는 빈 파일로 유지합니다.
