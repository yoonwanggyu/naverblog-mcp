# `core/instagram/` — 인스타 캐러셀 렌더 · 캡션 · 로컬 스테이징 (4개 + `fonts/`)

Google Drive `인스타/<장소(날짜)>/`에 사용자가 미리 골라 둔 사진으로 인스타그램 캐러셀 이미지와 캡션을 만들어 같은 폴더의 `_insta_ready/`에 저장하는 **인스타 전용 핵심 로직**입니다. 인스타그램은 웹 임시저장이 없으므로 업로드는 하지 않고 로컬 스테이징까지만 합니다(사용자가 휴대폰에서 직접 업로드).

## 파일 목록
- `styles.py`: 디자인 패밀리 5종(`editorial_scrim`·`pill_curation`·`paper_gallery`·`film_contact`·`handnote`)과 로테이션(`pick_candidates`: 최근 3개 게시물에 쓴 패밀리를 피하고 오래전에 쓴 순, reroll은 이미 보여 준 후보 제외)
- `caption.py`: 해시태그 **정확히 5개**(상호·지역·카테고리·니치·브랜드 역할별, `normalize_hashtags`), 캡션 린트(본문 해시태그·협찬 앞 두 줄 표기·협찬 시 '내돈내산' 거부, 과장·AI 상투어 경고), `caption.txt` 조립(2200자 상한)
- `render.py`: 슬라이드 검증(`parse_slides`: cover/photo/split/info, 최대 20장, 글자 수 상한), 패밀리별 사진 배치(`photo_boxes`), 초점 크롭·밝기 측정, HTML/CSS 조립, **비영구 headless Chromium** 렌더(가상 호스트 `https://nbw-render.invalid/`만 route fulfill, 그 밖 모든 요청 abort), 2배 렌더 후 1080px LANCZOS 축소·EXIF 없는 JPEG, 미리보기 격자·후보 비교 시트
- `staging.py`: 인스타 루트 찾기(`MEDIA_ROOTS` 안 NFC `인스타` 폴더), 글 폴더·사진 경로 제한(`media.check_allowed` + 글 폴더 바로 아래 사진만, 파일 이름만 주면 폴더 안에서 찾음), 디자인 이력(`~/.naver-blog-writer/insta_history.json`, 원자적 쓰기), `_insta_ready` 교체 저장(임시 폴더 → 기존본은 `_insta_ready_이전` 1세대 보관 → `os.replace`)
- [`fonts/`](./fonts/README.md): 번들 Pretendard woff2(OFL)

## 이 폴더만의 세부 규칙
- **렌더 브라우저 예외**: `render.py`는 네이버용 `core.editor.browser.browser_session()`을 쓰지 않고, 로컬 HTML 렌더 전용 비영구 Chromium을 따로 띄웁니다(네이버 프로필·쿠키 미사용, 외부 요청 전면 차단, 서비스 워커 차단). 이 격리를 풀지 않습니다.
- 원본 사진은 읽기만 하고 수정·삭제하지 않습니다. 결과물은 반드시 `_insta_ready/`에만 쓰며, 사진 수를 서버가 임의로 줄이지 않습니다(20장 초과 시 사용자에게 질문).
- 사진·폰트 디코딩, 파일 쓰기는 `asyncio.to_thread`로 호출합니다. `mcp`를 import하지 않으며 `__init__.py`는 빈 파일로 유지합니다.
- 디자인 패밀리를 추가하면 `styles.py`·`render.py`(`photo_boxes`·CSS·HTML)·`style/instagram_style.md` 2절·`tests/unit/instagram_test.py`를 함께 갱신합니다.
