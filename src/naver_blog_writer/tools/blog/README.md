# `tools/blog/` — 글감 수집 · 블로그 분석 · 썸네일 · 임시저장 MCP 도구 (22개)

블로그 글쓰기 준비(가이드·폴더·사진/영상·장소·리뷰·협찬·리서치)부터 최종 임시저장 접수·상태 조회까지 담당하는 MCP 도구 폴더입니다.

## 파일 목록 (파일 1개 = 도구 1개)

### 스타일 가이드 · 내 글 · 경향 (5개)
- `get_style_guide.py`: 내 블로그 최근 게시물(10절)과 주제별 최신 경향(부록 B)을 갱신하고 `writing_ref` 반환(`DRAFT_WRITER=gemini` 기본 `full=False` 시 전문은 서버 측에 보관하고 Claude에는 경량 조율 요약만 반환해 토큰 절감)
- `recent_posts.py`: 겹침 비교 대상인 최근 글 목록(내 블로그 최근 게시물 + 임시저장 기록) 조회
- `read_my_posts.py`: 사용자가 준 내 블로그 글 주소 1~5개의 본문 전문 읽기(다른 블로그 주소 거부, 최근 글 기록·'내 스타일' 미변경)
- `my_post_links.py`: 모든 글 하단에 붙일 같은 카테고리 내 다른 발행글 후보(최대 5개·추천 1건)와 고정 추천 안내 문구(`intro_text`) 조회(0건 시 생략)
- `refresh_trends.py`: 네이버 주제별 인기글 기반 최신 경향(부록 B) 수동 갱신

### 폴더 · 사진 · 영상 · 썸네일 (7개)
- `list_folders.py`: Google Drive 사진 루트에서 날짜·장소로 글 폴더 검색(오타 비교·확인 질문 포함)
- `scan_media.py`: 폴더 내 사진·영상 목록, EXIF 촬영시각순 정렬, 묶음(`photo_groups`)·카메라 컷(`camera_groups`) 메타데이터 추출
- `view_images.py`: 사진을 긴 변 기본 512px(메뉴판·가격표 등 작은 글씨 확대 재조회 시 최대 1024px)로 축소해 최대 10장씩 Claude에게 `Image`로 전달
- `extract_video_frames.py`: 영상에서 대표 프레임을 추출해 `Image`로 전달
- `plan_thumbnail.py`: 대표 이미지 지정 시 1단계(`user_confirmed=False`)에서 반반 6안(선호 3안 + 역동·이모지·다중사진 신규/조합 3안, 폴더 사진 2장+ 시 다중사진 2~3안) 시각 비교 시트를 macOS 미리보기로 띄워 1~3개 선택받고, 2단계(`user_confirmed=True`, 다중사진 시 `split_source_paths`를 `extra_source_paths`로 명시 전달)에서 단일 `cloudflared` 터널 다중 경로로 내 사진 2~4장 개별 원본 에셋 URL과 Canva 멀티 시안 브리프(`reference_image_path` 재현 포함) 반환
- `discover_thumbnail_refs.py`: 1단계 6안이 마음에 안 들어 재추천을 요청할 때 네이버 검색 SERP에서 주제별 썸네일 참고 예시 최대 10건을 수집해 5×2 비교 시트를 macOS 미리보기로 띄우고, 사용자가 선택한 번호를 구글 드라이브 `'썸네일 예시'` 폴더에 다음 순번으로 저장한 뒤 Claude 분석용 512px 이미지 반환
- `import_canva_thumbnail.py`: 사용자가 Canva 편집 링크에서 직접 확인·수정 후 `'캔바 완료'`를 알린 뒤에만(`user_approved_final=True` 강제 게이트) `export-design` URL을 공식 도메인·SSRF+NAT64·Pillow 검증해 로컬 캐시 및 해당 글 Google Drive 폴더 내 `썸네일/` 하위 폴더에 자동 저장 통일

### 장소 · 리뷰 · 키워드 검색 · 협찬 · 리서치 (8개)
- `find_place.py`: 네이버 지도에서 장소 검색 및 사진 GPS 좌표 거리 대조(`place_block` 반환)
- `place_reviews.py`: 같은 장소 최신 블로그 리뷰 10편 분석(차별점 `less_covered`·사실 후보·구역별 표현 `section_expressions`·감상 샘플)
- `search_keywords.py`: 네이버 키워드 10~15개 사전 검색 비동기 접수(통합검색 AI 브리핑 요약·출처 스니펫·블로그 탭 상위 10개 SERP 분석, 휴식·배치 쿨다운·24시간 캐시·100% 캐시 즉시 반환)
- `search_keywords_status.py`: 접수된 네이버 키워드 사전 검색(`search_id`) 진행률과 완료 결과 조회
- `sponsor_reviews.py`: 협찬 사이트·플랫폼을 언급한 공개 블로그 5편의 구성·표기 패턴 분석
- `fetch_sponsor_banner.py`: 사용자가 직접 제공한 협찬 체험단 캠페인 URL 1건에서 배너(`banner_ref`)·가이드라인 수집(비로그인 시 로그인 창 자동 오픈 및 중단, 미사용 초대권 감지 시 초대권 창 오픈 및 사용자 직접 사용처리 대기, 세션 쿠키 영구화 포함)
- `load_research.py`: 저장된 웹 리서치 노트(`사람 글쓰기`, `네이버 AI 브리핑` 등) 조회 및 30일 경과 여부 확인
- `save_research.py`: 웹 리서치 결과를 노트로 원자적 저장

### 임시저장 · 상태 조회 (2개)
- `write_post.py`: `dry_run` 포맷·린트·겹침 점검 및 비동기 임시저장 접수(`job_id` 즉시 반환, 발행 기능 없음)
- `draft_status.py`: 접수된 임시저장 작업(`job_id`)의 진행 단계와 완료 결과 조회

## 이 폴더만의 규칙
- 모든 파일은 `파일명 = 함수명 = MCP 도구명`을 지키고 `ANNOTATIONS = ToolAnnotations(...)`를 정의한 뒤 `tools/__init__.py`의 `TOOLS`에 등록합니다.
- 입력 검증 실패는 `ValueError`, 브라우저 작업 실패는 `"FAILED ..."` 문자열로 반환합니다.
- `core.writing`/`youtube` 참조 시 절대 import(`from naver_blog_writer.core.writing import ...`)를 사용하며, 도구 추가·변경 시 상위 [`tools/README.md`](../README.md)도 함께 갱신합니다.
