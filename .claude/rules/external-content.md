---
paths:
  - "src/naver_blog_writer/core/analysis/**"
  - "src/naver_blog_writer/core/writing/thumbnail*.py"
  - "src/naver_blog_writer/common/net_guard.py"
  - "src/naver_blog_writer/youtube/**"
  - "src/naver_blog_writer/tools/blog/**"
  - "src/naver_blog_writer/tools/system/open_login_window.py"
  - "src/naver_blog_writer/prompts/research.py"
---

# 외부 콘텐츠 읽기 규칙

읽을 수 있는 것은 `CLAUDE.md` 5절의 9가지뿐이다. 여기에는 항목별 한도와 조건을 적는다.

## 공통
- 공개 블로그, 지도, 캠페인 페이지는 `core.editor.browser.browser_session()`으로 읽는다.
- 다른 사람의 블로그 본문 원문은 밖으로 돌려주지 않는다. 겹침 검사용 캐시(`place_reviews/`, `sponsor_reviews/`)는 24시간 뒤 자동 삭제한다. `sponsor_reviews/`에는 글 주소도 저장하지 않는다.
- CAPTCHA나 HTTP 403·429가 나오면 우회하지 않고 즉시 멈춘다.
- 외부 주소는 `common.net_guard`로 검사한다. `http`/`https`가 아닌 주소와 사설·루프백·메타데이터 IP(NAT64 포함)를 막고, 리다이렉트마다 다시 검사한다.
- `READ_OTHER_BLOGS=false`면 ②③④⑧⑨와 외부 웹 리서치(`/research`, `/insta`의 '인스타 디자인 트렌드' 노트)를 생략한다. ⑥은 사용자가 직접 준 주소이므로 허용한다. `READ_YOUTUBE=false`면 ⑤를 생략한다.

## 항목별 한도
- **① 내 블로그**: 같은 카테고리 최근 5편, 사용자가 주소를 준 내 글 최대 5편(`read_my_posts`). 다른 블로그 주소는 거부한다.
- **② 같은 장소 리뷰**: 10편.
- **③ 최근 30일 경향**: 반응 상위 10편, 7일 캐시.
- **④ 협찬 참고 블로그**: 5편, 24시간 캐시.
- **⑤ 유튜브**: 공개 채널의 `/videos` 탭.
- **⑥ 협찬 캠페인 주소**: 사용자가 직접 준 1건의 페이지와 배너 이미지만 읽는다. 링크 따라가기, 크롤링, 외부 버튼 클릭은 금지한다. 로그인 창(`preset="sponsor_sites"` 7곳 포함)이나 미사용 초대권 페이지를 사용자가 직접 처리하도록 **창만 여는 것**은 괜찮다.
- **⑧ 네이버 검색**(`search_keywords`): 통합검색(AI 브리핑 요약, 출처 스니펫, 연관검색어), 블로그 탭 상위 10개의 목록 정보, 보조 자동완성(`ac.search.naver.com/nx/ac`)만 읽고 본문은 열지 않는다. 키워드 10~15개, 키워드 사이 2.5~4.5초, 5개마다 6.0~9.0초 쉬고 24시간 캐시한다.
- **⑨ 썸네일 참고 예시**(`discover_thumbnail_refs`): 사용자가 6안의 재추천을 요청할 때만 검색 결과의 썸네일을 최대 10건 모은다. 5MiB 상한, Pillow 재인코딩, 24시간 캐시. 사용자가 고른 번호만 구글 드라이브 `'썸네일 예시'` 폴더에 다음 순번으로 저장한다. 구도 참고로만 쓰고 원본을 Canva에 올리지 않는다.

## ⑦ Canva 썸네일
1. **1단계** `plan_thumbnail(user_confirmed=false)`: 로컬 Pillow로 실제 대표사진의 반반 6안(선호 3안 + 역동·이모지·다중사진 3안, 폴더에 사진이 2장 이상이면 다중사진 2~3안) 비교 시트를 만들어 macOS 미리보기로 보여 준다. 외부로 보내지 않는다.
2. **2단계** `user_confirmed=true`: 사용자가 고른 시안 1~3개만 진행한다. 단일 `cloudflared` 터널의 192비트 난수 경로로 내 사진 2~4장을 120초/경로별 최대 5회 GET 한도로 GPS를 지워 전달한다.
   - 다중 사진이면 1단계의 `split_source_paths`를 `extra_source_paths`로 넘긴다. 2단계에서 자동으로 다시 모으지 않는다.
   - `reference_image_path`는 설명 참고용이며 터널로 올리지 않는다.
3. **가져오기** `import_canva_thumbnail`: 사용자가 최종 확인한 뒤(`user_approved_final=true`) Canva 공식 `export-design` HTTPS 주소 1건만 받는다. 공식 호스트 목록, 리다이렉트 재검사, Pillow 검증, GPS 제거를 거쳐 로컬 캐시와 글 폴더의 `썸네일/`에 저장한다.
