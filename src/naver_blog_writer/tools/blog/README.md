# `tools/blog/` — 글감 수집부터 임시저장까지

블로그 글 한 편을 준비하고 임시저장하는 도구입니다.

## 내 글과 스타일
- `get_style_guide.py`: 최근 글과 경향을 갱신하고 글쓰기 기준 반환
- `recent_posts.py`: 겹침을 비교할 최근 글 목록
- `read_my_posts.py`: 사용자가 주소를 준 내 글 읽기
- `my_post_links.py`: 글 아래에 붙일 내 다른 글 추천
- `refresh_trends.py`: 주제별 최신 경향 갱신

## 사진과 썸네일
- `list_folders.py`: 날짜와 장소로 사진 폴더 찾기
- `scan_media.py`: 사진·영상 목록과 촬영 순서
- `view_images.py`: 사진을 줄여서 Claude에게 보여 주기
- `extract_video_frames.py`: 영상의 대표 장면 뽑기
- `plan_thumbnail.py`: 썸네일 후보 6안 비교와 Canva 준비
- `discover_thumbnail_refs.py`: 썸네일 참고 예시 모으기
- `import_canva_thumbnail.py`: 확정한 Canva 썸네일 가져오기

## 장소, 검색, 협찬
- `find_place.py`: 네이버 지도에서 장소 찾기
- `place_reviews.py`: 같은 장소 리뷰 분석
- `search_keywords.py`: 네이버 키워드 검색 접수
- `search_keywords_status.py`: 키워드 검색 결과 확인
- `sponsor_reviews.py`: 협찬 글 구성 분석
- `fetch_sponsor_banner.py`: 협찬 배너와 가이드라인 가져오기
- `load_research.py`: 웹 리서치 노트 읽기
- `save_research.py`: 웹 리서치 노트 저장

## 임시저장
- `write_post.py`: 글 점검(`dry_run`)과 임시저장 접수
- `draft_status.py`: 임시저장 결과 확인

규칙: `.claude/rules/tools.md`
