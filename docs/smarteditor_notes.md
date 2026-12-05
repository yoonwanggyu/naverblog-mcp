# SmartEditor ONE DOM 함정 & 운영 노트

`src/naver_blog_writer/core/editor/editor.py` 또는 `src/naver_blog_writer/core/editor/selectors.py`를 수정하기 전에 반드시 이 문서를 먼저 확인합니다.  
네이버가 웹 에디터를 업데이트해 새로운 동작 변화나 셀렉터 불일치가 생기면 `inspect_editor`로 진단한 뒤 `core/editor/selectors.py`·`tests/mock_editor/`·이 문서를 함께 갱신합니다.

## 프레임·팝업·로그인
- 에디터는 `iframe#mainFrame` 안에 있다. `find_editor_frame()`으로 찾는다.
- "작성 중인 글이 있습니다(이어서 작성하시겠습니까?)" 창은 저장하지 않고 편집하다 만 내용이 있으면 에디터가 보이고 1~3초 뒤에 늦게 뜨고, 화면 전체를 덮어 제목 칸과 툴바 클릭을 막는다. `open_editor()`의 `settle_draft_popup()`이 4초 동안 지켜보다 '취소'를 눌러 항상 새 글로 시작한다('저장' 목록의 임시저장 글은 지워지지 않음). `click_paragraph_end()`와 `_click_toolbar()`도 막히면 이 창을 닫는다.
- "작성 중인 글이 있습니다" 팝업은 글쓰기 중간에도 뜬다. `dismiss_popups()`를 블록 전후와 저장 직전에 호출한다. Playwright `add_locator_handler`는 쓰지 않는다(팝업이 사라진 뒤 30초 대기가 생김). 이 팝업의 '취소'만 문구로 골라 누른다. 범용 `.se-popup-button-cancel`은 사진 업로드 진행 팝업의 취소를 눌러 업로드를 끊으므로 쓰지 않는다.
- 글쓰기 주소는 로그인이 만료되면 몇 초 뒤 자바스크립트로 `nid.naver.com`으로 넘어간다. 공개 블로그 주소는 만료돼도 열리므로 로그인 확인에 쓰지 않는다.

## 사진·그룹사진·나란히·동영상 업로드
- 사진은 블록이 먼저 생기고 업로드가 나중에 끝난다. `wait_upload_done()`이 이미지 주소가 `http(s)`로 바뀌고 로딩 표시가 사라질 때까지 기다린다.
- 사진은 사진 버튼과 `page.expect_file_chooser()`로 넣고, 대체 경로는 `input#hidden-file`.
- 사진을 여러 장 고르면 '사진 첨부 방식' 창(`.se-popup-image-type`)이 뜬다: 개별사진(`#image-type-list`), 콜라주(`#image-type-collage`), 슬라이드(`#image-type-slide`). 콜라주와 슬라이드는 그룹사진 블록 하나(`se-imageGroup se-l-collage`/`se-l-slide`)가 되고 최대 10장이다(11장 이상이면 두 선택지가 disabled, 안내문 '그룹사진은 최대 10장'). `insert_gallery()`는 `label[for=image-type-…]`를 누르고, 사진 칸(`.se-module-image`) 수가 맞고 `se-is-progress`가 모두 빠지고 진행 창(`.se-popup-progress`)이 사라질 때까지 기다린다. 슬라이드는 화면에 보이는 사진만 실제 주소로 불러오고 나머지는 자리 이미지(`data:image/svg`)로 두므로, 모든 사진이 `http` 주소가 되기를 기다리면 끝나지 않는다(5장 슬라이드에서 240초 대기 후 실패, 2026-11-26).
- 나란히(`se-imageStrip`)는 업로드 창의 선택지가 아니다. 개별 사진을 넣은 뒤 다음 사진을 줄의 마지막 사진 오른쪽으로 끌어다 놓으면 한 줄로 합쳐진다(`insert_strip()`).
  1. 방금 넣어 선택된 사진(초록 테두리)은 끌리지 않으므로 끌기 전마다 아래 문단을 눌러 선택을 푼다.
  2. 끄는 동안 대상 위에 `.se-drop-indicator-right`가 뜬 자리에서만 놓는다.
  3. 오른쪽 표시는 가장자리 쪽 어디서나 뜨지만 2장 줄의 마지막 사진은 97%에서 놓으면 합쳐지지 않고 85%에서 합쳐졌다. 그래서 안쪽부터(`STRIP_DROP_SPOTS`) 놓고 결과(줄의 사진 수 증가, 그 id의 개별 사진 블록 사라짐)로 확인하며, 합쳐지지 않으면(사진은 제자리) 다음 자리로, 모두 안 되면 저장 전에 멈춘다.
  4. 합쳐진 줄은 옮긴 블록의 id를 이어받기도 한다.
  5. 사진이 화면 높이만큼 커서 두 장이 한 화면에 안 들어오면 끄는 동안만 창 높이를 늘렸다가 돌려놓는다(2026-11-26 실제 에디터, 3장 줄 약 18초).
- 한 번에 고를 수 있는 파일은 50개이고 넘는 파일은 '첨부 개수 오류'로 지워진다. 글 전체로는 나눠 넣으면 93장이 들어갔다. 93장을 1분 안에 몰아 올리면 '일시적으로 파일전송을 사용할 수 없습니다'가 떴다. 이런 '파일 전송 오류' 창이 뜨면 `_upload_error()`로 잡아 저장 전에 멈춘다(2026-11-26 실제 에디터).
- 사진 설명칸은 사진을 선택해야 보인다.
- 동영상: '동영상'(`data-name='video'`) → '동영상 업로더'(`.se-popup-video-upload`) → '동영상 추가'(`nvu_local`, 파일 선택) → 창에 '업로드 완료'가 뜰 때까지 대기 → 제목(`#nvu_inp_box_title`, 필수 40자) → '완료'(`nvu_btn_submit`)(`insert_video()`). '완료' 글자는 진행 상태 버튼(`nvu_btn_select`)에도 있으므로 클래스로 고른다.

## 커서·문단·정렬·굵게·이모지·인용구
- 블록(사진, 인용구, 구분선, 지도) 안에서 아래 문단으로 빠져나가는 키 조작은 없다. 인용구 안의 Enter는 같은 인용구 안에 새 줄을 만든다(소제목은 한 줄로만 넣고, 마무리 상자 `insert_quote()`는 이것으로 여러 줄을 넣는다). 실행 취소도 엉뚱한 글자를 지운다. 그래서 블록을 넣기 전에 `prepare_block_slot()`(마지막 문단 클릭 → Enter, 문단 수 증가 확인 → 윗 문단을 직접 클릭)으로 아래에 빈 문단을 남겨 두면 텍스트 블록이 나뉘어 블록 아래에 문단이 생긴다. 인용구와 사진은 커서가 있는 빈 문단을 대체해서 들어가므로, 커서가 맨 끝 문단에 있으면 블록이 글의 끝이 되어 빠져나올 수 없다. 윗 문단으로 `ArrowUp`을 쓰지 않는다: 46블록 글에서 Enter 직후의 `ArrowUp`이 버려져 포스트잇 마무리 상자가 맨 끝 빈 문단을 대체했고 해시태그 단계에서 저장 전에 멈췄다(2026-11-25 실제 에디터). 블록마다 `ensure_text_after()`로 아래 문단이 남았는지 확인하고, 없으면 그 블록에서 바로 멈춘다. `move_to_end()`는 그 문단을 클릭할 뿐 블록 안에서 Enter를 누르지 않는다.
- 브라우저의 선택 영역(`getSelection`)은 에디터 내부 커서와 다르다. 글을 입력한 직후 키보드 위치를 믿지 말고 블록을 넣기 전에 마지막 문단을 직접 클릭한다. 위치 확인은 결과(블록 배치 순서, `verify_text`의 layout)로 한다.
- 이모지(4바이트 문자)가 섞인 글자를 한 번에 넣으면 이모지만 남는다. `type_text()`가 이모지 앞뒤로 나눠 입력한다.
- 변형 선택자가 붙은 2바이트 기호(`✔️` `❤️` `☀️`의 `U+FE0F`)는 따로 넣어도 그다음 입력과 Enter가 사라진다. `editor_text()`가 입력 전에 선택자만 지운다(`✔`로 들어감). 검증 `_norm`도 선택자를 무시한다.
- 정렬: '정렬 열기'(`data-name='align-drop-down-with-justify'`) → `se-toolbar-option-align-center-button`. 정렬은 Enter로 만든 새 문단과 블록 아래로 나뉜 문단에 이어진다. 커서가 제목에서 본문으로 넘어갈 때 툴바가 다시 그려지므로(제목용 `align-drop-down-without-right`) 열린 메뉴와 같은 `data-name`의 항목만 누른다(`set_align()`).
- 가운데 정렬 문단의 한가운데를 누르면 `.se-selection` 레이어가, 사진을 넣은 직후에는 오른쪽 사이드바가 클릭을 가로챈다. `click_paragraph_end()`가 문단의 오른쪽 끝, 왼쪽 끝, 가운데를 시험 클릭(trial)해 누를 수 있는 자리만 누른다. 제목과 본문 첫 줄 클릭도 같은 함수로 하며, 막히면 '작성 중인 글' 창을 닫고 기다린다.
- 인용구 모양: '인용구 선택'(`se-text-icon-toolbar-select-option-button[data-name='quotation']`) → `se-toolbar-option-insert-quotation-{style}-button`. 소제목 기본은 `quotation_line`.
- 입력을 너무 빠르게 넣으면 에디터가 잠깐 바쁜 순간(굵게 전환 직후 등)에 들어온 줄과 Enter를 통째로 버린다(24줄 중 1~15줄 손실). `write_paragraphs()`가 줄마다 `LINE_PACE_S`(0.12초), 굵게 전환마다 `BOLD_SETTLE_S`(0.15초) 쉰다. 이 간격을 줄이지 않는다.
- 굵게는 `Cmd/Ctrl+B`로 켜고 끈다. 툴바 굵게 버튼의 `se-is-selected`는 줄을 바꾼 직후 이전 상태로 남아 있으므로 상태 판단에 쓰지 않는다.

## 링크·배너·장소·저장·태그
- 링크 카드: 툴바 '링크'(`data-name='oglink'`)는 눌러도 입력 창이 뜨지 않는다. 본문의 빈 줄에 주소를 입력하고 Enter를 누르면 에디터가 미리보기 카드(`se-oglink`)를 만들고 카드 아래 빈 문단으로 커서를 옮긴다(`insert_link()`). 주소 줄은 카드 위에 링크로 남는다. 붙여넣기 이벤트를 흉내 내면 무시된다.
- 협찬 배너(`insert_banner()`, 2026-12-05 실제 SmartEditor ONE에서 확인):
  - **클립보드 붙여넣기(`clipboard_paste`)**: `blog.naver.com` 오리진에서 `navigator.clipboard.write([new ClipboardItem({'text/html': ..., 'text/plain': ...})])`로 서버가 재조립·이스케이프한 `<a href="..."><img src="..."></a>`를 기록하고 실제 `Meta+v`(비macOS `Control+v`)를 누르면 `.se-component.se-image`가 생성된다. 이 방식은 **원본 외부 `img src`를 네이버 CDN으로 재업로드하지 않고 그대로 핫링크 유지**하며(체험단 자동 검수 트래킹 이미지 호환; 반대로 원본 CDN에서 이미지를 삭제하면 깨질 수 있음), 내부 이미지 링크(`input.se-custom-layer-link-input`)와 `.se-image-link-icon`도 자동 보존되고 블로그 **`대표` 사진 배지를 뺏지 않는다.** 합성 `ClipboardEvent('paste')`는 무시된다.
  - **이미지 업로드 + 툴바 링크(`upload_and_link`)**: 로컬 파일(`path`) 또는 `HEADLESS=true` 모드에서 사용. `insert_image()`로 올린 뒤 이미지를 클릭하면 나타나는 속성 툴바의 링크 버튼(`button[data-name='image-link']`, 클래스 `se-link-toolbar-button`) → URL 입력칸(`input.se-custom-layer-link-input`) → 적용 버튼(`button.se-custom-layer-link-apply-button`) 순서로 링크를 부착하고 `.se-image-link-icon` 표시로 확인한다. (이미지는 `blogfiles.pstatic.net`에 업로드되므로 외부 트래킹 `img src`는 유지되지 않는다.)
  - 실행 전 조건에 따라 두 경로 중 하나만 결정적으로 1회 실행하며, 붙여넣기 실패 시 자동 업로드 전환·자동 재시도를 하지 않는다(이중 배너 방지).
- 장소 팝업: Enter로는 검색되지 않고 '검색' 버튼을 누른다. '추가'는 결과 항목에 마우스를 올려야 보인다. '추가' 적용(`se-is-attached`) 후 '확인'을 누른다. Esc로 닫히지 않는다('팝업 닫기'). 화면 밖의 '글감 검색' 입력칸과 '추가' 버튼이 많으므로 반드시 팝업 안에서만 찾는다.
- 장소 '검색' 클릭이 가끔 무시된다(결과 영역에 '검색 전' 안내문이 그대로 남음). `_search_place()`는 '검색 전' 상태면 다시 입력하고 다시 검색하며, '검색 전'이 사라졌는데 결과가 없을 때만 0건으로 본다. 0건이면 `insert_place()`가 상호명만(마지막 단어 제외)으로 다시 검색하고 주소로 지점을 고른다.
- 장소 첫 첨부는 지도 이미지 생성 요청(`staticmap`)이 실패해 '확인'이 먹지 않는 경우가 많다. `insert_place()`가 최대 3번 다시 시도한다. 숨김 창(`HEADLESS=true`)에서는 지도 이미지를 못 만들어 첨부가 실패한다.
- 저장 글 수는 `save_count_btn`(저장 확인 신호로 사용).
- 태그는 본문 끝 `#태그`로 넣는다. 카테고리와 정식 태그는 발행 레이어에 있어 사용자가 발행할 때 고른다.
- 실제 화면과 셀렉터가 어긋나면 `inspect_editor` 결과를 보고 `core/editor/selectors.py`를 고치고, `tests/mock_editor/`도 같이 고친다.
