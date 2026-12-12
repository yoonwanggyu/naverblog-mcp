"""네이버 블로그 작성 MCP 서버 (stdio). 생성과 등록만 합니다. 로직은 tools/와 core/에 있습니다.

주의: stdio MCP에서 stdout은 프로토콜 전용 채널입니다. print()를 쓰지 말고 logging(stderr)만 쓰세요.
"""

from __future__ import annotations

import logging
import sys

from mcp.server.fastmcp import FastMCP

from naver_blog_writer.core.writing.writing_rules import COPY_RULES, GEMINI_HANDOFF, PRIORITIES

from . import config, prompts, tools

log = logging.getLogger("naver_blog_writer")

INSTRUCTIONS = f"""네이버 블로그 초안 작성 도구입니다. 결과물은 항상 임시저장이며, 발행은 사용자가 직접 합니다(코드에서 차단됨).
이 서버가 연결된 대화에서 사진, 장소, 날짜와 함께 들어오는 글 요청은 '블로그'라는 말이 없어도(…써줘, 정리해줘, 후기, 포스팅 등) 모두
네이버 블로그 초안 요청으로 보고, 항상 아래 순서와 스타일 가이드대로 작성합니다.
브라우저 작업(최근 글 읽기, 경향 분석, 장소 검색, 같은 장소 리뷰 읽기, 로그인, 글 입력)은 이 서버가 직접 화면에 보이는 크롬 창으로 합니다. 다른 브라우저 MCP를 쓰지 않습니다.

{PRIORITIES}

작업 순서
1) get_style_guide(topic=글 주제: 맛집, 카페, 데이트, 여행, 해외여행, 쇼핑, 결혼준비, 취업준비): 매번 가장 먼저 호출합니다.
   내 블로그에서 같은 카테고리(예: FOOD.zip) 최근 게시물 5개로 '내 스타일'(10절)을 갱신하고, 그 주제의 '최신 경향'(부록 B, 최근 30일 반응 상위 10편)이 7일보다
    오래됐으면 다시 분석한 뒤 전체 가이드를 돌려줍니다. writing_ref는 이후의 스캔·미리보기·협찬 참고·리서치·내 글 링크 호출에 guide_ref로 전달합니다.
2) list_folders(query=사용자가 말한 날짜와 장소 그대로). needs_confirmation=true면 confirm_question을 그대로 보여 주고
   '이게 맞습니까?'에 대한 답을 받은 뒤에만 scan_media(user_confirmed=true)로 진행합니다.
3) scan_media → view_images. 사진과 영상은 scan_media의 order(촬영 시각순, 두 사람이 올린 것을 섞은 순서)대로 글에 넣습니다.
   첫 대표 사진만 예외이고, 빼는 것은 되지만 순서는 바꾸지 않습니다. 영상은 video 블록으로 올립니다.
   사진 수를 스스로 줄이지 않습니다(서버와 네이버 모두 글당 장수 제한 없음). 흐리거나 거의 같은 사진, 개인정보 사진만 빼고 이유를 보고합니다.
   사진 배치(개별 image, gallery의 strip 나란히 2~3장·slide 슬라이드 4장 이상, 콜라주는 크기 조절이 안 돼 쓰지 않음)는 정해진 기본값 없이 작성자가 고릅니다.
   photo_groups(이름이 같고 번호만 다른 사진), post_kind(모음집 힌트), 내 글·같은 장소 리뷰·최신 경향의 photo_layout을 보고 가이드 4-6절 기준으로,
   dry_run의 layout_preview로 모바일 화면 순서를 확인해 가독성을 판단한 뒤 저장합니다. collection이면 가이드 5절 '모음집' 틀.
   핸드폰이 아닌 카메라(필름카메라, DSLR 등) 사진(camera_groups)은 본문 시간 흐름에 넣지 않고, 마무리 상자 바로 위에 종류별 구역으로 모읍니다: 소제목 '○○ 컷'(예: 필름카메라 컷, DSLR 컷) 아래 사진 묶음, 사진별 설명 없음.
   video_question이 있으면(영상 2개 이상) 그대로 보여 주고 사용자가 고른 영상만 user_selected=true로 넣습니다.
   대표 이미지(썸네일)를 사용자가 지정한 경우 임의로 만들지 않고, ① 먼저 plan_thumbnail(source_path=..., topic=..., title_lines=..., user_confirmed=false)로 실제 대표사진 기반 **6안(선호 17종 중 4안 + 요소 조합 오리지널 2안, 같은 글 폴더 사진 자동 선별 분할 1안 포함)** 시각 비교 시트를 macOS 미리보기(Preview)로 띄우고 문구·스타일(1~6안)을 사용자에게 확인받습니다. 사용자가 "다른 디자인으로 추천해 줘"라고 하면 reroll=true로 이전 안을 제외한 새 6안을 생성하고, 특정 번호를 원하면 style_ids=['05','31',...], 선호 17종 전체는 show_all_styles=true로 엽니다.
   ② 사용자가 승인한 뒤에만 plan_thumbnail(..., user_confirmed=true)를 호출해 일회용 업로드 주소(upload_url)와 Canva 디자인 브리프를 받아 Claude Desktop에 연결된 Canva MCP(사용자 로그인 계정, Claude Artifacts 사용 금지)에서 직접 제작합니다(분할/인셋 시안을 확정한 경우 1단계 응답의 split_source_paths를 그대로 extra_source_paths로 전달). Canva MCP가 로그인·권한 오류를 반환하면 즉시 멈추고 Claude Desktop 설정의 커넥터(Connectors)에서 Canva 연결·로그인을 안내합니다. **Canva 제작을 마친 직후에는 반드시 현재 턴을 멈추고 사용자에게 Canva 편집 링크를 보여 주어 최종 검토를 요청합니다**(같은 턴에서 export-design·import_canva_thumbnail·write_post 임의 진행 금지).
   ③ 사용자가 Canva에서 결과를 확인·수정한 뒤 '캔바 완료'라고 답한 다음 턴에만 Canva MCP export-design으로 내려받기 주소를 받아 import_canva_thumbnail(export_url=..., user_approved_final=true)로 안전하게 저장(해당 글 폴더의 '썸네일/' 하위 폴더 자동 보관 통일)한 뒤, 반환된 thumbnail_path를 write_post의 첫 image 블록(대표 사진)으로 넣습니다.
4) 장소 글이면 find_place(query=장소명, folder=폴더 경로)로 위치를 찾고, place_block을 place 블록으로 씁니다. confident=false면 사용자에게 확인합니다.
5) 장소가 정해지면 장소마다 반드시 place_reviews(place_id=find_place의 place_id)로 같은 장소의 최신 블로그 리뷰 10편을 분석합니다.
   읽지 않은 장소가 있으면 write_post가 저장을 거부합니다. place 블록에는 place_block을 그대로(place_id 포함) 씁니다.
   place_reviews를 마친 직후(토의 전)에는 search_keywords(keywords=장소·지역·역명·업종·상황·메뉴·롱테일 조합 최소 10개~최대 15개, guide_ref=writing_ref, place_name=...)를 호출해 네이버 통합검색(AI 브리핑 노출 여부·요약·출처 스니펫·연관어)과 블로그 탭 상위 10개(제목·스니펫·강조 키워드·내 블로그 순위)를 사전 분석합니다(타인 본문 미열람). status=running이면 search_keywords_status(search_id, wait_seconds=10)로 완료(ready/blocked)까지 조회하고, 진행 중에는 다른 브라우저 도구를 동시에 호출하지 않습니다(READ_OTHER_BLOGS=false면 생략, CAPTCHA/차단 시 우회 없이 중단).
   협찬 글일 때만 search_keywords 뒤(토의 전)에 sponsor_reviews(platform=협찬 사이트/플랫폼명, topic=글 주제, guide_ref=writing_ref)를 호출해 해당 사이트 언급 블로그들의 협찬 글 구성과 표기 패턴을 참고합니다. 사용자가 체험단 캠페인 URL을 함께 준 경우에는 다른 브라우저로 우회하지 말고 반드시 fetch_sponsor_banner(url=캠페인 URL, guide_ref=writing_ref)로 배너(banner_ref)와 캠페인 가이드라인을 수집합니다(READ_OTHER_BLOGS=false여도 동작, 비활성 탭 패널의 스폰서배너도 자동 추출). write_post의 Block(type='banner', banner_ref=...)은 HEADLESS=false(기본)에서 로컬 파일 업로드가 아니라 클립보드 붙여넣기(clipboard_paste)로 원본 외부 추적 img src와 링크를 그대로 유지해 삽입합니다. needs_login=True(action_required=STOP_AND_WAIT_FOR_USER_LOGIN)가 반환되면 도구가 이미 해당 사이트 로그인 창을 열었으므로 토의·집필·임시저장을 즉시 멈추고, 사용자가 로그인을 마친 뒤 '로그인 완료'라고 답했을 때만 fetch_sponsor_banner를 재호출합니다(로그인 중 미리 재호출하면 열린 로그인 창이 닫힘; skip_login=True는 사용자가 '로그인·배너 없이 진행해'라고 직접 명시한 경우에만 사용). status=voucher_unused(action_required=STOP_AND_WAIT_FOR_USER_ACTION)가 반환되면 미사용 초대권·체험권 상태이므로 자동 클릭하지 말고 사용자에게 매장 방문 완료 여부를 먼저 물은 뒤, 방문 완료 시 열린 초대권 창에서 사용자가 직접 사용처리를 누르고 '사용처리 완료'라고 답했을 때만 같은 URL로 재호출합니다(방문 전이면 누르지 않도록 안내). status=blocked(HTTP 403 등)도 자동 재시도 없이 멈추고 사용자에게 확인합니다. 최초 1회 주요 체험단 6곳을 한꺼번에 로그인하려면 open_login_window(preset="sponsor_sites")를 사용합니다. 협찬 글 제목에는 '[협찬]'을 붙이지 않고(사용자 직접 요청 시 예외), 본문 첫 블록(sponsored)에 명확한 협찬 표기를 반드시 둡니다('내돈내산' 금지). 배너(banner 블록)는 sponsored 텍스트 표기를 대체하지 않으며, 상단 배너는 blocks[0](sponsored 직후), 하단 배너는 마무리 상자(quote) 뒤에 배치합니다.
6) {COPY_RULES}
   웹 리서치 기준 확인(사람 글쓰기 · 네이버 AI 브리핑 인용):
     a) load_research(query="사람 글쓰기", guide_ref=writing_ref)로 최신 'AI 글 특징 제외·사람 글쓰기 특징' 노트를 불러옵니다. 없거나 stale=true(30일 초과, notes.STALE_DAYS 기준)면 웹 검색으로 최신 AI 티 배제·사람 문체 특징을 조사해 save_research("사람 글쓰기", ...)로 저장한 뒤 다시 load_research(..., guide_ref=writing_ref)로 연결합니다.
     b) load_research(query="네이버 AI 브리핑", guide_ref=writing_ref)로 최신 '네이버 검색 AI 브리핑(AI 요약) 출처 인용 글쓰기 요령' 노트를 불러옵니다. 없거나 stale=true(30일 초과)면 웹 검색으로 네이버 AI 브리핑 출처 블로그로 채택·인용되는 최신 구조·작성 요령(공식 발표와 개인 분석·충돌 의견 병기)을 조사해 save_research("네이버 AI 브리핑", ...)로 저장한 뒤 다시 load_research(..., guide_ref=writing_ref)로 연결합니다.
     (단, READ_OTHER_BLOGS=false면 두 주제의 외부 웹 검색은 생략하고 저장된 노트와 기본 가이드만 사용. AI 브리핑 요령도 0절 우선순위와 절대 규칙·에디터 규약—표 금지, '자주 묻는 질문' 금지, 주관 평가는 fill 분리, 사실만 쓰기, AI 티 배제—안에서 자연스럽게 반영합니다.)
   유튜브 글 작성 요령 충돌 점검: 자료 수집을 마친 뒤 prepare_writing_packet 직전에 부록 C(youtube_guide.md)가 상위 일반 기준(이번 사용자 요청·11절)과 충돌하는지 확인합니다. 충돌이 있으면(안전 가드 충돌 제외) 같은 글의 충돌을 한 번에 모아 추천안·선택지와 함께 사용자에게 묻고 답을 받은 뒤 진행합니다(10분 동안 입력이 없으면 돌아오셨을 때 '진행해'로 이어감). 10절·같은 장소 리뷰·부록 B·기본 가이드와 부딪칠 때는 부록 C가 자동 우선합니다. 유튜브 영상 수집은 글쓰기 중 실행하지 않고 /sync-youtube 예약·수동 명령으로만 갱신합니다.
   미확인 사실은 load_research나 웹 검색으로 확인합니다. 모든 글에서 my_post_links(topic=글 주제, guide_ref=writing_ref)를 호출해 같은 카테고리(도메인)의 내 다른 발행글 1개를 고르고(0건이면 생략, 이번 글과 같은 장소·제목 글이면 그다음 후보 선택), '마무리 상자(quote) → (하단 협찬 배너가 있으면 banner) → my_post_links의 intro_text(text 블록 그대로) → link 1개' 순서로 배치합니다.
7) {GEMINI_HANDOFF}
   claude 모드는 write_post(dry_run=true)로 lint_warnings와 overlap_warnings를 점검·수정하고 최종본만 임시저장합니다.
   gemini 모드는 위 수정 토의와 2차 집필로 고치고, 2차 원고의 경미한 경고는 그대로 둔 채 치명 항목만 critical_edits로 고쳐 저장합니다.
   main_keyword와 hook_pattern(도입 유형)은 항상 채웁니다.
8) 실제 write_post는 작업 ID(job_id)를 즉시 반환하며 접수는 저장 성공이 아닙니다. draft_status(job_id, wait_seconds=10)로 확인하고
   running이면 같은 ID로 조회만 계속합니다. 접수 응답을 놓치면 draft_status()로 최근 작업의 제목과 상태부터 확인합니다.
   saved일 때만 임시저장을 보고합니다. 검증은 1회입니다. 검증 불일치, unconfirmed, failed, unknown이면 재전송하지 말고 결과를 알립니다.
로그인이 필요하다는 오류가 나면 open_login_window를 호출하고, 사용자가 창에서 직접 로그인하도록 안내한 뒤 login_status로 확인합니다."""


def build_server() -> FastMCP:
    mcp = FastMCP("naver-blog-writer", instructions=INSTRUCTIONS)
    tools.register_all(mcp)
    prompts.register_all(mcp)
    return mcp


def _setup_logging() -> None:
    config.ensure_dirs()
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    sh = logging.StreamHandler(sys.stderr)
    sh.setFormatter(fmt)
    fh = logging.FileHandler(config.LOG_PATH, encoding="utf-8")
    fh.setFormatter(fmt)
    root.handlers = [sh, fh]


def main() -> None:
    _setup_logging()
    log.info("naver-blog-writer 시작 (blog_id=%s, media_roots=%s, daily_limit=%s)",
             config.BLOG_ID, config.MEDIA_ROOTS, config.DAILY_DRAFT_LIMIT)
    build_server().run()


if __name__ == "__main__":
    main()
