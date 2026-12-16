"""스타일 가이드 조립.

순서와 우선순위 (뒤로 갈수록 우선, 단 기본 가이드 2절 '절대 규칙'은 항상 지킴)
1. 기본 가이드(최소 규약): style/default.md
2. 최신 경향(자동, 부록 B): NBW_HOME/trends/. 네이버 주제별 인기글의 형식 수치, TREND_MAX_AGE_DAYS일마다 갱신
3. 내 스타일(자동, 10절): NBW_HOME/my_style.md. get_style_guide가 매번 내 블로그 최근 게시물 5개를 읽어 새로 씀
4. 유튜브 글 작성 요령(선택·자동, 부록 C): NBW_HOME/youtube_guide.md (READ_YOUTUBE=true, youtube_issues.md는 미주입)
5. 개인 고정 규칙(선택, 11절): STYLE_GUIDE_PATH 파일. 사용자가 직접 관리
"""

from __future__ import annotations

import re

from naver_blog_writer.core.analysis import trends
from naver_blog_writer.youtube import guide as youtube_guide

from ... import config

MY_STYLE_HEADER = """

---

# 10절. 내 스타일 (최근 게시물에서 자동 추출, 1~9절보다 우선)

- 문체(어미, 말투, 문장 길이), 문단 길이, 사진과 글의 배치 리듬, 소제목 표현 방식, 이모지 사용량, 분량은 아래 게시물을 따른다.
- 단, 2절 절대 규칙(사실만 쓰기, 주관 평가는 fill 블록의 '[이 부분에 직접 입력하시기 바랍니다]'와 추천 문구, 협찬 표기)은 내 스타일보다 우선한다.
- 내 글이 아직 적거나 한 줄이 길고 왼쪽 정렬이면, 4-4절(한 줄 한 호흡, 가운데 정렬)을 따른다. 어미와 말투는 내 글을 따른다.
- 아래 게시물의 제목, 소제목, 도입 문장, 마무리 문장, 문장을 그대로 다시 쓰지 않는다. write_post가 이 게시물들과 겹치는지 검사한다.

"""


def personal_rules(text: str) -> str:
    """개인 고정 규칙 파일에서 주석(<!-- -->)을 뺀 내용. 제목 줄만 남으면 빈 문자열(11절을 붙이지 않음)."""
    body = re.sub(r"<!--.*?-->", "", text, flags=re.S).strip()
    has_rule = any(ln.strip() and not ln.lstrip().startswith("#") for ln in body.splitlines())
    return body if has_rule else ""


def load_style_guide(topic: str | None = None) -> dict:
    parts: list[str] = []
    sources: list[str] = []
    if config.DEFAULT_STYLE_GUIDE.is_file():
        parts.append(config.DEFAULT_STYLE_GUIDE.read_text(encoding="utf-8"))
        sources.append(str(config.DEFAULT_STYLE_GUIDE))
    trend = trends.load(topic) if topic and config.READ_OTHER_BLOGS else None
    if trend and trend.get("aggregate", {}).get("posts"):
        parts.append("\n\n---\n\n" + trends.render(trend))
        sources.append(f"최신 경향: {trend['directory_name']} ({trend['updated_at']})")
    if config.MY_STYLE_PATH.is_file():
        parts.append(MY_STYLE_HEADER + config.MY_STYLE_PATH.read_text(encoding="utf-8"))
        sources.append(str(config.MY_STYLE_PATH))
    yt_md = youtube_guide.load_guide_markdown()
    if yt_md:
        parts.append("\n\n---\n\n" + yt_md)
        sources.append(str(youtube_guide.guide_path()))
    if config.STYLE_GUIDE_PATH:
        if config.STYLE_GUIDE_PATH.is_file():
            rules = personal_rules(config.STYLE_GUIDE_PATH.read_text(encoding="utf-8"))
            if rules:
                parts.append("\n\n---\n\n# 11절. 개인 고정 규칙 (위 규칙과 충돌하면 이쪽을 따른다)\n\n" + rules)
                sources.append(str(config.STYLE_GUIDE_PATH))
            else:
                sources.append(f"(비어 있음) {config.STYLE_GUIDE_PATH}")
        else:
            sources.append(f"(없음) {config.STYLE_GUIDE_PATH}")
    if not parts:
        raise FileNotFoundError(f"스타일 가이드가 없습니다: {config.DEFAULT_STYLE_GUIDE}")
    return {"sources": sources, "guide": "".join(parts)}


def load_coordinator_digest(*, full_guide_chars: int = 0) -> str:
    """DRAFT_WRITER=gemini일 때 메인 에이전트(Claude) 컨텍스트용 경량 조율 요약본을 조립합니다.

    상세 문체·어미·분량 규칙(style/default.md·10절 내 스타일·부록 B)은 writing_ref를 통해
    서버가 Gemini 집필 패킷에 직접 주입하므로 Claude 대화창에는 중복 적재하지 않습니다.
    """
    from . import writing_rules

    sections = [
        "# 조율자(Claude)용 경량 가이드 요약 (DRAFT_WRITER=gemini)",
        f"- 전체 스타일 가이드({full_guide_chars:,}자: 기본 가이드·부록 B·10절 내 스타일·부록 C·11절)는 서버가 `writing_ref`로 Gemini 집필 패킷에 직접 주입합니다.",
        "- Claude 역할: 폴더·사진(기본 512px, 메뉴판·가격표만 1024px)·장소·리뷰·키워드·협찬 배너·리서치 수집 → 충돌 점검 → 토의·패킷 확정 → 2차 원고 치명 항목만 수정 후 임시저장.",
        "- 절대 규칙: 사실만 쓰기(추측·촬영시각 추정 금지), 주관 평가는 `fill` 분리, 협찬 글은 본문 첫 블록 `sponsored` 필수·제목 `'내돈내산'`/`[협찬]` 금지, 콜라주 금지, 발행 차단.",
        "- 키워드 보고·제목 이원화: `search_keywords` 완료 직후 검색 키워드 목록·검색 결과 표·AI 브리핑 분석 결과를 사용자에게 보고한다. 협찬 글(`is_sponsored=True`)은 서술형 후킹 없이 3단 파이프 순수 검색 키워드 조합 제목, 일반(비협찬) 글은 앞쪽 추천 검색 키워드 배치 후 사용자에게 실제 경험·이득을 되물어 뒤쪽 후킹을 완성한다.",
        f"\n{writing_rules.PRIORITIES}",
    ]
    yt_md = youtube_guide.load_guide_markdown()
    if yt_md:
        sections.append("\n---\n" + yt_md)
    if config.STYLE_GUIDE_PATH and config.STYLE_GUIDE_PATH.is_file():
        rules = personal_rules(config.STYLE_GUIDE_PATH.read_text(encoding="utf-8"))
        if rules:
            sections.append("\n---\n# 11절. 개인 고정 규칙\n\n" + rules)
    return "\n".join(sections)
