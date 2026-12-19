"""/write: 사진 폴더 또는 주제로 블로그 초안을 만들어 임시저장합니다. 모든 입력은 선택입니다."""

from naver_blog_writer.core.writing.writing_rules import COPY_RULES, GEMINI_HANDOFF, PRIORITIES

TITLE = "블로그 글쓰기"


def write(folder_or_topic: str = "", title: str = "", outline: str = "", memo: str = "") -> str:
    """사진 폴더(장소, 날짜) 또는 주제로 글을 써서 임시저장합니다. 제목, 큰 틀(소주제 순서), 소재와 한 줄 메모는 선택 입력입니다."""
    target = folder_or_topic.strip() or "(미지정) list_folders를 query 없이 호출해 최근 폴더 5개를 보여 주고 고르게 할 것"
    t = title.strip() or "(미지정) 스타일 가이드의 제목 규칙으로 정할 것"
    o = outline.strip() or "(미지정) 사진의 시간 흐름과 스타일 가이드의 구성 규칙으로 정할 것"
    m = memo.strip() or "(없음)"
    return f"""네이버 블로그 초안을 작성해서 임시저장해 줘. 채워진 입력값은 그대로 따르고, 미지정 항목은 네가 정한다.

[입력값]
- 대상 폴더 또는 주제: {target}
- 제목: {t}
- 큰 틀(다룰 소주제 순서): {o}
- 소재와 한 줄 메모: {m}

{PRIORITIES}

[진행 순서]
1. get_style_guide(topic=글 주제: 맛집, 카페, 데이트, 여행, 해외여행, 쇼핑, 결혼준비, 취업준비)를 호출한다. 내 블로그에서 같은 카테고리(예: FOOD.zip) 최근 게시물(최대 5개)로 갱신된 '내 스타일'과 주제별 '최신 경향'(최근 30일 반응 상위 10편, 7일마다 갱신)을 따르고, 그 글들과 제목, 메인 키워드, 도입 유형, 도입과 마무리 문장, 소제목 표현이 겹치지 않게 계획한다.
2. 사진 글이면 list_folders(query=대상)로 폴더를 찾는다. needs_confirmation=true면 confirm_question을 그대로 보여 주고 "이게 맞습니까?"에 대한 내 답을 기다린다. 맞다고 하면 scan_media(user_confirmed=true), 그다음 view_images로 사진을 확인한다. 영상은 extract_video_frames로 본다. 스캔·미리보기·협찬 참고·리서치·내 글 링크에는 이번 가이드의 writing_ref를 guide_ref로 준다.
   사용자가 대표 이미지(썸네일)로 쓸 사진을 지정한 경우 임의로 만들지 말고 ① 먼저 plan_thumbnail(user_confirmed=false)로 실제 대표사진 기반 **반반 6안(선호 3안 + 역동·이모지·다중사진 신규/조합 3안, 폴더 사진 2장+ 시 다중사진 2~3안 포함)** 시각 비교 시트(macOS 미리보기 자동 오픈; 마음에 안 들어 "다시 추천해 줘 / 새 디자인 찾아줘" 시 우선 discover_thumbnail_refs로 네이버 SERP 썸네일 레퍼런스 10개를 검색해 5×2 시트로 보여 주고 선택 시 구글 드라이브 '썸네일 예시' 폴더에 저장 후 그 구도대로 제작, 외부 검색 불가 시 reroll=true, 특정 번호 style_ids, 선호 17종 전체 show_all_styles=true)와 문구·스타일 제안안을 보여 주고 1~3개 선택을 받는다. ② 선택 후 plan_thumbnail(user_confirmed=true, 복수 선택 시 style_ids 최대 3개, 다중사진 시 1단계 split_source_paths를 extra_source_paths로 전달해 단일 터널로 내 사진 2~4장을 개별 에셋 업로드, 레퍼런스 기반 시 reference_image_path 전달) → Claude Desktop Canva MCP(사용자 Canva 계정 직접 제작, Artifacts 금지, 텍스트·이모지·스티커·개별 사진 분리 레이어 유지, 미로그인 시 커넥터 로그인 안내 후 중단)로 제작한 직후 반드시 턴을 멈추고 Canva 편집 링크를 보여 주어 최종 검토('캔바 완료')를 요청한다(같은 턴에서 임의 반영 금지). ③ 사용자가 '캔바 완료'라고 답한 다음 턴에만 Canva MCP export-design → import_canva_thumbnail(export_url=..., user_approved_final=true)로 해당 글 폴더의 '썸네일/' 하위 폴더에 자동 저장하고 write_post 첫 image 블록에 넣는다.
3. 장소 글이면 find_place(query=장소명, folder=폴더 경로)로 위치를 찾는다. place_block은 place 블록으로(도입 바로 다음), checklist_line은 지도 아래 정보 줄(📍)에 쓴다. confident=false면 후보를 보여 주고 나에게 묻는다.
   위치가 정해지면 장소마다 반드시 place_reviews(place_id=...)로 같은 장소의 최신 리뷰 10편을 분석한다(안 하면 저장이 거부된다). 그 글들의 문장, 제목, 소제목은 쓰지 않고,
   less_covered(덜 다룬 내용)를 내 사진과 메모로 채워 차별점을 만들고, section_expressions(구역별 표현 재료)는 fill 추천 문구에 재구성해 활용한다.
   place_reviews 직후(토의 전)에는 search_keywords(keywords=최소 10개~최대 15개 후보 키워드, guide_ref=writing_ref, place_name=...)로 네이버 통합검색(AI 브리핑·출처 스니펫·연관어)과 블로그 탭 상위 10개(제목·스니펫·강조 키워드·내 순위)를 사전 분석하고, search_keywords_status(search_id, wait_seconds=45)로 완료(ready/blocked)까지 확인한다(실행 중 다른 브라우저 도구 동시 호출 금지; READ_OTHER_BLOGS=false면 생략). 완료 직후 summary.report_markdown을 바탕으로 ① 검색한 키워드 전체 목록(완료/중단·미검색 구분), ② 키워드별 네이버 검색 결과 요약 표, ③ AI 브리핑 분석 결과, ④ 제목 앞배치 추천 키워드(recommended_title_keywords)를 사용자에게 반드시 보고한다.
   협찬 글일 때만 search_keywords 뒤(토의 전)에 sponsor_reviews(platform=협찬 사이트/플랫폼명, topic=글 주제, guide_ref=writing_ref)를 호출해 해당 사이트 언급 블로그들의 협찬 글 구성과 표기 패턴을 참고한다. 체험단 캠페인 URL이 주어지면 다른 브라우저로 우회하지 말고 fetch_sponsor_banner(url=캠페인 URL, guide_ref=writing_ref)로 배너(banner_ref)와 가이드라인을 함께 수집한다(write_post의 banner_ref는 클립보드 붙여넣기로 원본 외부 추적 img src와 링크를 그대로 유지한다). needs_login=True가 반환되면 로그인 창이 자동으로 열리므로 즉시 중단하고, 사용자가 '로그인 완료'라고 답한 뒤에만 fetch_sponsor_banner를 재호출한다(로그인 중 미리 재호출 금지; skip_login=True는 사용자가 로그인·배너 없이 진행하겠다고 직접 말한 경우에만 사용). status=voucher_unused(STOP_AND_WAIT_FOR_USER_ACTION)가 반환되면 미사용 초대권·체험권 상태이므로 즉시 중단하고 방문 완료 여부를 먼저 물은 뒤, 방문 완료 시 열린 초대권 창에서 사용자가 직접 사용처리를 누르고 '사용처리 완료'라고 답했을 때만 같은 URL로 재호출한다(방문 전이면 누르지 않도록 안내). 협찬 글은 discuss_post_plan·prepare_writing_packet에 is_sponsored=True를 전달해 순수 네이버 검색 키워드 조합 3단 파이프 제목으로 바로 진행하며, 제목에 '[협찬]'·'내돈내산'을 쓰지 않고(사용자 직접 요청 시 '[협찬]' 예외) 본문 첫 블록(sponsored)에 명확한 협찬 표기를 반드시 둔다. 배너(banner 블록)는 sponsored를 대체하지 않으며 상단 배너는 blocks[0](sponsored 직후), 하단 배너는 마무리 상자 뒤에 둔다.
   반면 일반(비협찬) 글은 search_keywords 결과 보고 직후(discuss_post_plan 전), 추천 검색 키워드 앞배치 초안을 먼저 보여 주고 사용자에게 "이곳에서 실제로 겪으신 인상적인 경험·이득·꿀팁이 있으신가요?"라고 되물어 답변을 받은 뒤(user_updates 반영) 토의·집필을 진행한다(초기 메모·지정 제목에 구체 경험이 이미 충분하면 확인만, 사용자가 "키워드만"을 선택하면 순수 키워드 조합 적용).
4. {COPY_RULES}
5. 웹 리서치 기준 확인(사람 글쓰기 · 네이버 AI 브리핑 인용):
   - load_research(query="사람 글쓰기", guide_ref=writing_ref)로 최신 'AI 글 특징 제외·사람 글쓰기 특징' 노트를 불러온다. 없거나 stale=true(30일 초과, notes.STALE_DAYS 기준)면 웹 검색으로 최신 AI 티 배제·사람 문체 특징을 조사해 save_research("사람 글쓰기", ...)로 저장한 뒤 다시 load_research(..., guide_ref=writing_ref)로 연결한다.
   - load_research(query="네이버 AI 브리핑", guide_ref=writing_ref)로 최신 '네이버 검색 AI 브리핑 출처 인용 글쓰기 요령' 노트를 불러온다. 없거나 stale=true(30일 초과)면 웹 검색으로 네이버 AI 브리핑에 출처 블로그로 채택·인용되는 최신 구조·작성 요령(공식 발표와 개인 분석·충돌 의견 병기)을 조사해 save_research("네이버 AI 브리핑", ...)로 저장한 뒤 다시 load_research(..., guide_ref=writing_ref)로 연결한다.
   - 단, READ_OTHER_BLOGS=false면 두 주제의 외부 웹 검색은 생략하고 저장된 노트와 기본 가이드만 사용한다. AI 브리핑 요령을 반영할 때도 0절 우선순위와 에디터 규약(표 금지, '자주 묻는 질문' 금지, 주관 평가는 fill 분리, 사실만 쓰기, AI 티 배제)을 지킨다. 미확인 사실은 load_research나 웹 검색으로 확인한다. 모든 글에서 my_post_links(topic=글 주제, guide_ref=writing_ref)를 호출해 같은 카테고리 내 다른 발행글 1개를 고르고(0건이면 생략, 이번 글과 같은 장소·제목 글이면 그다음 후보 선택), '마무리 상자(quote) → (하단 협찬 배너가 있으면 banner) → intro_text(text 블록 그대로) → link 1개' 순서로 글 끝에 붙인다.
6. 사진과 영상은 scan_media의 order대로 배치한다. 영상이 여러 개면 video_question을 보여 주고 내가 고른 영상만 video 블록으로 넣는다.
   사진 수를 스스로 줄이지 않는다(흐린 사진, 거의 같은 사진, 개인정보 사진만 빼고 이유를 알려 준다). 사진 배치(개별, 나란히 2~3장, 슬라이드 4장 이상. 콜라주는 크기 조절이 안 돼 쓰지 않음)는
   photo_groups, post_kind, 내 글·같은 장소 리뷰·최신 경향의 photo_layout을 보고 가이드 4-6절 기준으로 고르고, dry_run의 layout_preview로
   가독성을 확인한다. post_kind가 collection이면 가이드 5절 '모음집' 틀로 장소마다 짧게 쓴다. 고른 배치와 근거는 대화 보고에 한 줄로 적고 본문에는 쓰지 않는다(사진·배치 설명, 작업 과정 줄은 저장 거부).
   camera_groups(핸드폰이 아닌 필름·DSLR 등 카메라 사진)는 본문 시간 흐름에 넣지 않고 마무리 상자 바로 위에 종류별로 소제목 '○○ 컷'과 사진 묶음으로 모은다(사진별 설명 없음).
7. 비협찬 글의 실제 경험·이득 되묻기(초기 메모·지정 제목에 없을 때), 필수 사실 누락, 또는 부록 C(youtube_guide.md)가 상위 일반 기준(이번 사용자 요청·11절)과 충돌할 때(안전 가드 충돌 및 협찬 글의 순수 키워드 제목 원칙 제외)는 토의(discuss_post_plan) 직전(또는 prepare_writing_packet 직전)에 같은 글의 확인 사항을 한 번에 모아 추천안·선택지와 함께 질문한다("10분 동안 입력이 없으면 돌아오셨을 때 '진행해'라고 말씀하시면 추천안대로 이어서 진행합니다"). 그 밖에는 구성안 승인을 따로 받지 않고 바로 진행한다.
8. {GEMINI_HANDOFF}
   write_post(dry_run=true, main_keyword=..., hook_pattern=...)로 정리 결과를 확인한다. claude 모드면 lint_warnings(마침표, 같은 어미 반복, 촬영 시각, 긴 줄 같은 말투 경고 포함)는 고칠 수 있는 만큼, overlap_warnings는 모두 고친다.
   gemini 모드면 Gemini 원고를 직접 고치지 않는다: 1차 원고에 문제가 있으면 수정 토의(discuss_draft_revision) 뒤 Gemini 2차 집필(revise_gemini_draft),
   2차 원고의 경미한 경고는 그대로 두고 치명 항목만 고쳐 critical_edits에 사유를 적는다(draft_review로 확인).
9. write_post로 작업을 접수한다. 접수는 성공이 아니다. draft_status(job_id, wait_seconds=45)로 확인하고 running이면 같은 ID로 조회만 계속한다. 접수 응답을 놓치면 draft_status()로 최근 작업 제목과 상태를 확인한다. saved일 때만 임시저장을 보고한다. 검증은 1회만 하고, 불일치·저장 미확인·실패·상태 불명이면 재전송하지 말고 결과를 알린다.
10. 끝나면 제목(적용한 키워드·후킹 근거), 검색한 키워드·AI 브리핑 핵심 요약, 소제목 목록, 사진 수, 글자 수, 검증 결과, 내가 발행 전에 할 일(직접 입력 자리 N곳과 주제, 추천 문구 줄 정리, 확인필요 N곳, 카테고리 선택, 사진 모자이크 확인 등)을 짧게 알려 준다.
11. 사용자가 인스타 게시물도 원하면(요청 시에만) 임시저장 확인 뒤 /insta 순서(plan_instagram_post → 디자인 선택 → render_instagram_post)로 같은 장소의 Drive '인스타' 폴더에서 이어서 만든다(packet_id 전달).
"""
