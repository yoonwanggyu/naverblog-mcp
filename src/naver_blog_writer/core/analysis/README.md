# `core/analysis/` — 글감 분석

공개 블로그, 네이버 지도와 검색, 협찬 캠페인 페이지에서 글의 근거를 모으는 폴더입니다.

## 파일
- `blog_reader.py`: 내 블로그의 최근 글 스타일 분석
- `post_analysis.py`: 블로그 글 1편의 분량, 어미, 사진 배치 집계 (다른 분석이 함께 씀)
- `place.py`: 네이버 지도 장소 검색과 사진 위치 비교
- `place_reviews.py`: 같은 장소 리뷰 요약
- `search_keywords.py`: 네이버 키워드, AI 브리핑, 블로그 탭 상위 글 사전 검색
- `sponsor_reviews.py`: 협찬 글의 구성과 표기 위치 분석
- `sponsor_banner.py`: 협찬 캠페인 페이지에서 배너와 가이드라인 읽기
- `thumbnail_refs.py`: 썸네일 참고 예시 모으기
- `trends.py`: 주제별 최근 30일 인기 글 경향

규칙: `.claude/rules/external-content.md`
