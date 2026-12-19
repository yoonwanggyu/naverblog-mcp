"""/insta: Google Drive '인스타/<장소>' 폴더의 선별 사진으로 인스타 캐러셀과 캡션을 만들어 `_insta_ready/`에 저장합니다."""

TITLE = "인스타 게시물 만들기"


def insta(place: str = "", memo: str = "") -> str:
    """인스타 폴더(장소명)로 캐러셀 이미지와 캡션을 만들어 같은 폴더의 _insta_ready에 저장합니다. 업로드는 하지 않습니다."""
    target = place.strip() or "(미지정) 방금 블로그를 쓴 장소, 없으면 plan_instagram_post(query='')로 폴더 목록을 보여 주고 고르게 할 것"
    m = memo.strip() or "(없음)"
    return f"""인스타 게시물을 만들어서 구글 드라이브 인스타 폴더의 _insta_ready에 저장해 줘. 업로드는 내가 휴대폰에서 직접 한다.

[입력값]
- 장소(인스타 폴더): {target}
- 메모: {m}

[진행 순서]
1. style/instagram_style.md 규칙을 따른다(get_style_guide와 별개). 디자인이 지루하지 않게 load_research(query="인스타 디자인 트렌드")를
   확인하고, 없거나 stale=true(30일 초과)면 웹 검색으로 최신 인스타 캐러셀 디자인 트렌드(비-AI 감성, 타이포, 레이아웃)를 조사해
   save_research("인스타 디자인 트렌드", ...)로 저장한다(READ_OTHER_BLOGS=false면 웹 검색 생략). 인스타그램 페이지를 직접 수집하지 않는다.
2. plan_instagram_post(query=장소, packet_id=같은 대화의 블로그 packet_id가 있으면)로 폴더·사진·디자인 후보 3개 비교 시트를 띄운다.
   STOP_AND_ASK_USER_CONFIRMATION이면 confirm_question을 그대로 묻고 답을 기다린다.
3. view_images로 사진을 확인한다(얼굴·휴대폰 화면 반사·영수증 등 개인정보 점검). 사진 수를 임의로 줄이지 않고, 20장을 넘으면 어떤 사진을 뺄지 묻는다.
4. 후보 A~C 중 하나를 사용자에게 고르게 한다(같은 턴에 임의 선택 금지). 마음에 안 들면 reroll=True → 그래도 아니면 Drive '인스타_예시' 폴더의
   레퍼런스 캡처나 1단계 리서치 노트를 보고 가장 가까운 패밀리를 다시 제안한다.
5. 캡션은 같은 대화의 네이버 블로그 최종 원고의 사실(메뉴·가격·위치·시간·주차)만으로 인스타 말투로 새로 쓴다. 블로그 문장 복붙 금지.
   (원칙상 작성 주체는 Gemini지만 현재 Gemini 사용량 문제로 Claude가 작성해 테스트한다.)
   해시태그는 인스타 상한에 맞춰 정확히 5개: 상호·장소 이름 / 지역 / 카테고리 / 니치 / 브랜드.
6. render_instagram_post(folder, style_id, slides, caption, hashtags, wordmark, is_sponsored, packet_id)로 렌더·저장한다.
   warnings와 unused_photos를 보고하고, preview_grid로 검토를 받은 뒤 수정 요청이 있으면 다시 렌더한다.
7. 끝나면 저장 경로, 장수, 고른 디자인, 캡션 전문, 해시태그 5개, 내가 앱에서 할 일(사진 순서대로 선택·caption.txt 붙여넣기·
   위치 태그·협찬이면 유료 광고 파트너십 라벨·대체 텍스트)을 짧게 알려 준다.
"""
