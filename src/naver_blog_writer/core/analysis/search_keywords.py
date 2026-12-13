"""네이버 통합검색(AI 브리핑·출처 스니펫·연관키워드) 및 블로그 탭 상위 10개 SERP 분석 엔진.

- 타인 블로그 본문은 절대 열지 않고 검색 결과 화면(SERP) 2장만 읽습니다.
- 키워드 최소 10개~최대 15개를 대상으로 하며, 미적중 키워드 사이 랜덤 휴식(2.5~4.5초)과
  5개마다 배치 휴식(6.0~9.0초), 24시간 원자적 디스크 캐시로 트래픽 차단을 예방합니다.
- HTTP 403/429 또는 보안문자(CAPTCHA) 감지 시 우회·재시도 없이 즉시 중단하고 수집 완료분과
  status='blocked'를 반환합니다.
- 10~15개 검색은 65~120초가 걸릴 수 있어 draft_jobs와 동일한 비동기 잡(SearchJob)으로 관리합니다.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import random
import re
import tempfile
import time
import unicodedata
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urlparse
from uuid import uuid4

from playwright.async_api import Page

from ... import config
from . import sponsor_reviews

log = logging.getLogger(__name__)

# 검색·휴식·캐시·크기 상수 (테스트에서 함수 인자로 주입 가능)
MIN_KEYWORDS = 10
MAX_KEYWORDS = 15
DELAY_MIN_S = 2.5
DELAY_MAX_S = 4.5
BATCH_SIZE = 5
BATCH_COOLDOWN_MIN_S = 6.0
BATCH_COOLDOWN_MAX_S = 9.0
CACHE_HOURS = 24
EVIDENCE_MAX_BYTES = 25 * 1024
TOP_POSTS_LIMIT = 10
AI_SOURCES_LIMIT = 12
AI_BRIEFING_WAIT_S = 3.0
MAX_CITED_SNIPPETS = 25
TTL_SECONDS = 3600
MAX_KEEP = 4

NEXEARCH_URL = "https://search.naver.com/search.naver?where=nexearch&query={query}"
BLOG_TAB_URL = "https://search.naver.com/search.naver?ssc=tab.blog.all&sm=tab_jum&query={query}"
AUTOCOMPLETE_URL = (
    "https://ac.search.naver.com/nx/ac?q={query}&con=1&frm=nv&ans=2"
    "&r_format=json&r_enc=UTF-8&r_unicode=0&t_koreng=1&run=2&rev=4&q_enc=UTF-8&st=100"
)

_URL_OR_PATH = re.compile(
    r"https?://|file://|(?:^|[\s\"'])~[/\\]|/(?:Users|Volumes|home|private|mnt)/|[a-z]:[\\/]",
    re.I,
)
_BLOCK_PAT = re.compile(
    r"비정상적인\s*접근|자동\s*입력\s*방지|보안\s*문자|일시적으로\s*제한|captcha|access\s*denied",
    re.I,
)
_RECENT_7D_PAT = re.compile(r"방금|분\s*전|시간\s*전|어제|[1-7]\s*일\s*전|오늘")
_TOKEN_STOP = frozenset({
    "후기", "리뷰", "추천", "맛집", "방문", "다녀온", "솔직", "내돈내산", "포스팅", "정리",
    "있는", "좋은", "하는", "에서", "으로", "까지", "부터", "열림", "새창",
    "feat", "zip", "food", "cafe", "trip", "shop", "date", "the", "and",
})
_REL_DATE_TOK_RE = re.compile(r"^\d+(?:분|시간|일|주|개월|년)$")
_WORD_RE = re.compile(r"[가-힣A-Za-z0-9]{2,}")

# 공통 blind/숨김 텍스트 제거 JS 헬퍼 (_EXTRACT_NEXEARCH_JS · _EXTRACT_BLOG_TAB_JS 공용)
_TEXT_NO_BLIND_JS = r"""
  const clean = s => (s || '').replace(/[\u200b\ufeff\u00a0]/g, ' ').replace(/\s+/g, ' ').trim();
  const textNoBlind = (el) => {
    if (!el) return '';
    if (!el.querySelector('.blind, .screen_out, .sr-only, [hidden], noscript, template')) {
      return clean(el.innerText).replace(/새\s*창\s*열림/g, ' ').replace(/\s+/g, ' ').trim();
    }
    let out = '';
    let lastBlock = null;
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = w.nextNode())) {
      const p = n.parentElement;
      if (p && p.closest('.blind, .screen_out, .sr-only, [hidden], script, style, noscript, template')) continue;
      const blk = p ? p.closest('div,p,li,tr,td,th,h1,h2,h3,h4,section,article,header,footer,dt,dd') : null;
      if (out && blk !== lastBlock && !/\s$/.test(out)) out += ' ';
      lastBlock = blk;
      out += (n.nodeValue || '');
    }
    return clean(out).replace(/새\s*창\s*열림/g, ' ').replace(/\s+/g, ' ').trim();
  };
"""

# 시맨틱·텍스트 기반 방어적 통합검색 추출 스크립트 (난독화 CSS 클래스 의존 최소화)
_EXTRACT_NEXEARCH_JS = (
    "() => {"
    + _TEXT_NO_BLIND_JS
    + r"""
  const bodyText = clean(document.body ? document.body.innerText : '').slice(0, 6000);

  // 1) AI 브리핑 영역 탐색 (Fender/SDS data-block-id 우선 + 시맨틱 라벨 역추적)
  let aiRoot = null;
  for (const el of document.querySelectorAll('[data-block-id*="ai-briefing"], .fds-aib-root')) {
    const txt = textNoBlind(el);
    if (txt.includes('AI 브리핑') && txt.length >= 40 && txt.length <= 4500 && el.querySelectorAll('li,p,a').length >= 2) {
      aiRoot = el;
      break;
    }
  }
  if (!aiRoot) {
    const headingCandidates = [...document.querySelectorAll('h1,h2,h3,h4,strong,span,div,p')];
    for (const el of headingCandidates) {
      const t = textNoBlind(el);
      if (t === 'AI 브리핑' || (t.startsWith('AI 브리핑') && t.length <= 24)) {
        let cur = el.parentElement;
        for (let d = 0; d < 7 && cur && cur !== document.body; d++) {
          const txt = textNoBlind(cur);
          if (txt.length >= 40 && txt.length <= 4500 && (cur.querySelectorAll('li,p,a').length >= 2)) {
            aiRoot = cur;
            if (cur.tagName === 'SECTION' || cur.getAttribute('role') === 'region' || txt.includes('출처')) break;
          }
          cur = cur.parentElement;
        }
        if (aiRoot) break;
      }
    }
  }

  const bullets = [];
  const sources = [];
  const seenBullets = new Set();
  const seenSources = new Set();

  if (aiRoot) {
    // 요약 불릿 추출
    for (const el of aiRoot.querySelectorAll('li, p, [data-ai-bullet]')) {
      if (el.closest('button, a, [data-ai-source], .source_card')) continue;
      const t = textNoBlind(el).replace(/^[•◦·\-–]\s*/, '');
      if (t.length < 12 || t.length > 260) continue;
      if (/^(AI 브리핑|출처\s*\d+|AI 답변으로|도움이 되셨)/.test(t)) continue;
      if (/(?:정리|요약)하면\s*다음과\s*같습니다/.test(t)) continue;
      if (t.includes('출처') && t.includes('전체보기')) continue;
      if (!seenBullets.has(t)) {
        seenBullets.add(t);
        bullets.push(t);
      }
      if (bullets.length >= 10) break;
    }
  }

  // 출처 카드 추출 (AI 브리핑 내부 카드 + 클릭 후 열린 우측 출처 패널 모두 탐색)
  const sourceRoots = [];
  if (aiRoot) sourceRoots.push(aiRoot);
  for (const el of document.querySelectorAll('aside, section, [role="dialog"], [role="region"], [data-ai-sources-drawer], div')) {
    const txt = textNoBlind(el);
    if (txt.length >= 20 && txt.length <= 6000 && /^출처\s*\d+건/.test(txt)) {
      if (!sourceRoots.includes(el)) sourceRoots.push(el);
    }
  }

  const pushSource = (card, requireMeta) => {
    const txt = textNoBlind(card);
    if (txt.length < 12 || txt.length > 500) return;
    if (/^(AI 브리핑|출처\s*\d+건|AI 답변으로)/.test(txt)) return;
    const strippedBullet = txt.replace(/^[•◦·\-–]\s*/, '');
    if (seenBullets.has(strippedBullet)) return;
    const link = card.matches('a[href]') ? card : card.querySelector('a[href]');
    const href = link ? (link.getAttribute('href') || '') : '';
    const isBlog = /blog\.naver\.com/i.test(href) || txt.includes('네이버 블로그');
    const isVisitor = txt.includes('방문자 리뷰');
    const dateM = txt.match(/\d{4}년\s*\d{1,2}월\s*\d{1,2}일(?:\s*[월화수목금토일]요일)?|\d{2,4}\.\d{1,2}\.\d{1,2}\.?|\d+\s*(?:일|주|시간)\s*전|어제|오늘/);
    const dateStr = dateM ? dateM[0] : '';
    if (requireMeta && !isBlog && !isVisitor && !dateStr) return;
    const sourceType = isBlog ? '네이버 블로그' : (isVisitor ? '방문자 리뷰' : '기타');
    const authorEl = card.querySelector('[data-author], .author, .name, strong, cite');
    const author = authorEl ? textNoBlind(authorEl).slice(0, 30) : '';
    // 스니펫 정리: 날짜/출처유형/작성자 헤더 및 모든 가운뎃점 제거
    let snippet = txt;
    for (const rm of [author, dateStr, '네이버 블로그', '방문자 리뷰']) {
      if (rm) snippet = snippet.replace(rm, ' ');
    }
    snippet = clean(snippet.replace(/·/g, ' ')).replace(/^["“”'\s]+|["“”'\s]+$/g, '').slice(0, 180);
    if (snippet.length < 10) return;
    if (seenBullets.has(snippet)) return;
    const key = snippet.slice(0, 40);
    if (seenSources.has(key)) return;
    seenSources.add(key);
    sources.push({source_type: sourceType, author, date: dateStr, snippet, is_blog: isBlog});
  };

  for (const root of sourceRoots) {
    const isAiRoot = root === aiRoot;
    const sel = isAiRoot
      ? '[data-ai-source], .source_card, a[href*="blog.naver.com"]'
      : '[data-ai-source], .source_card, article, li, a[href*="blog.naver.com"]';
    const cards = root.querySelectorAll(sel);
    for (const c of cards) {
      if (sources.length >= 12) break;
      pushSource(c, !isAiRoot);
    }
  }

  // 2) 상단 섹션 순서 추정
  const sectionLabels = [
    ['AI 브리핑', /AI\s*브리핑/],
    ['플레이스', /플레이스|이 장소와 비슷한|장소\s*정보|지도/],
    ['블로그·스마트블록', /인기글|블로그|스마트블록|리뷰/],
    ['클립', /클립|숏폼/],
    ['카페', /네이버\s*카페|카페글/],
    ['지식iN', /지식iN/],
  ];
  const topSections = [];
  for (const sec of document.querySelectorAll('section, [data-section], .sc_new')) {
    const headEl = sec.querySelector('h1,h2,h3,strong,[data-sds-comp="Header"] span');
    const headTxt = textNoBlind(headEl) || textNoBlind(sec).slice(0, 80);
    if (!headTxt) continue;
    for (const [label, pat] of sectionLabels) {
      if (pat.test(headTxt) && !topSections.includes(label)) {
        topSections.push(label);
        break;
      }
    }
    if (topSections.length >= 8) break;
  }

  // 3) 연관검색어 / 함께 많이 찾는 검색어 / 관련 검색어 (Fender/SDS Header 지원 · 자동완성 레이어 제외)
  const related = [];
  const seenRel = new Set();
  for (const sec of document.querySelectorAll('section, aside, div')) {
    if (sec.closest('.atcmp_wrap, .atcmp_layer, [class*="atcmp"]')) continue;
    const headEl = sec.querySelector('h2, h3, strong, [data-sds-comp="Header"] span, .sds-comps-header-title');
    if (!headEl || headEl.closest('.atcmp_wrap, .atcmp_layer, [class*="atcmp"]')) continue;
    const head = textNoBlind(headEl);
    if (!head || head.length > 24 || /추천\s*검색어/.test(head)) continue;
    if (!/(연관\s*검색어|함께\s*많이\s*찾는|관련\s*검색어)/.test(head)) continue;
    if (textNoBlind(sec).length > 2500) continue;
    for (const a of sec.querySelectorAll('a')) {
      if (a.closest('.atcmp_wrap, .atcmp_layer, [class*="atcmp"]')) continue;
      const kw = textNoBlind(a);
      if (
        kw.length >= 2 && kw.length <= 40 && !seenRel.has(kw)
        && !/^\d+$/.test(kw)
        && !/(더보기|닫기|도움말|신고|접기|펼치기)/.test(kw)
      ) {
        seenRel.add(kw);
        related.push(kw);
      }
      if (related.length >= 15) break;
    }
    if (related.length >= 15) break;
  }

  return {
    has_ai_briefing: Boolean(aiRoot && (bullets.length > 0 || sources.length > 0)),
    summary_bullets: bullets,
    cited_sources: sources,
    top_sections: topSections,
    related_keywords: related,
    body_sample: bodyText.slice(0, 1200),
  };
}
"""
)

# 외부 <a href> 이동을 금지하고 button/[role="button"] 및 동일 페이지 토글(<a href="#">) 우선 클릭 스크립트
_CLICK_SOURCES_JS = r"""
() => {
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const isMatch = t => Boolean(t && t.length <= 30 && (/출처\s*\d+건\s*전체보기/.test(t) || (/^출처/.test(t) && t.includes('전체보기'))));
  const isExternalAnchor = (el) => {
    const a = el.tagName === 'A' ? el : el.closest('a');
    if (!a) return false;
    if ((a.getAttribute('target') || '').trim().toLowerCase() === '_blank') return true;
    const rawHref = a.getAttribute('href');
    if (rawHref === null) return false;
    const href = rawHref.trim().toLowerCase();
    return !(href === '#' || href.startsWith('javascript:'));
  };
  for (const el of document.querySelectorAll('button, [role="button"], a')) {
    if (isExternalAnchor(el)) continue;
    if (isMatch(clean(el.innerText))) {
      el.click();
      return true;
    }
  }
  const leaves = [...document.querySelectorAll('span, div')].filter(el => {
    if (isExternalAnchor(el)) return false;
    if (!isMatch(clean(el.innerText))) return false;
    return ![...el.querySelectorAll('button, [role="button"], a, span, div')].some(ch => isMatch(clean(ch.innerText)));
  });
  if (leaves.length > 0) {
    leaves[0].click();
    return true;
  }
  return false;
}
"""

# 네이버 블로그 탭(관련도순) 상위 10개 카드 추출 스크립트 (Fender/SDS 중첩 div + span.blind 제거 지원)
_EXTRACT_BLOG_TAB_JS = (
    "() => {"
    + _TEXT_NO_BLIND_JS
    + r"""
  const extractKey = (href) => {
    const m = (href || '').match(/blog\.naver\.com\/([A-Za-z0-9_-]+)\/(\d{6,})/) ||
              (href || '').match(/blogId=([A-Za-z0-9_-]+).*?logNo=(\d{6,})/);
    return m ? {blogId: m[1], key: m[1].toLowerCase() + '/' + m[2]} : null;
  };
  const postKeysIn = (root) => {
    const keys = new Set();
    for (const lnk of root.querySelectorAll('a[href*="blog.naver.com/"]')) {
      const k = extractKey(lnk.getAttribute('href') || '');
      if (k) keys.add(k.key);
      if (keys.size > 1) break;
    }
    return keys;
  };
  const isSnippetLink = (el) => Boolean(
    el.matches('.dsc_link, .dsc_txt, .api_txt_lines.dsc_txt, .fds-ug-body, .fds-ug-content, [data-snippet]')
    || el.closest('.fds-ug-body, .fds-ug-content')
  );
  const isTitleStyled = (el) => Boolean(
    /(?:headline|title|tit)/i.test(el.className || '')
    || el.querySelector('[class*="headline"], [class*="title"]')
  );

  const bodySample = clean(document.body ? document.body.innerText : '').slice(0, 1200);
  const items = [];
  const seen = new Set();

  // 블로그 글 링크(blog.naver.com/<id>/<logNo>)를 기준으로 카드 단위 역추적
  const postLinks = [...document.querySelectorAll('a[href*="blog.naver.com/"]')];
  for (const a of postLinks) {
    if (items.length >= 10) break;
    const parsed = extractKey(a.getAttribute('href') || '');
    if (!parsed) continue;
    const key = parsed.key;
    if (seen.has(key)) continue;
    const linkText = textNoBlind(a);
    if (linkText.length < 4) continue;

    // 카드 루트 찾기: 레거시 태그 우선(단일 게시물 검증), Fender/SDS는 단일 게시글(key 1개)만 포함하는 가장 넓은 조상 탐색
    let card = a.closest('li, article, [data-blog-card], .bx, .view_wrap, .detail_box');
    if (card && postKeysIn(card).size > 1) card = null;
    if (!card) {
      let cur = a.parentElement;
      for (let d = 0; d < 8 && cur && cur !== document.body; d++) {
        if (postKeysIn(cur).size > 1) break;
        const cLen = textNoBlind(cur).length;
        if (cLen <= 1800) {
          card = cur;
        } else {
          break;
        }
        cur = cur.parentElement;
      }
    }
    if (!card) card = a.parentElement || a;

    // 같은 카드에서 썸네일(배지 텍스트 포함)·스니펫 링크가 아니라 실제 제목 링크를 우선 선택
    let titleEl = card.querySelector('.title_link, .api_txt_lines.total_tit, a.tit, [data-title]');
    if (!titleEl) {
      const sameKeyLinks = [...card.querySelectorAll('a[href*="blog.naver.com/"]')].filter(el => {
        const p = extractKey(el.getAttribute('href') || '');
        return p && p.key === key && textNoBlind(el).length >= 4;
      });
      titleEl =
        sameKeyLinks.find(el => !isSnippetLink(el) && isTitleStyled(el)) ||
        sameKeyLinks.find(el => !isSnippetLink(el) && !el.querySelector('img') && textNoBlind(el).length <= 120) ||
        sameKeyLinks.find(el => !isSnippetLink(el) && textNoBlind(el).length <= 120) ||
        sameKeyLinks.find(el => !isSnippetLink(el)) ||
        a;
    }
    const title = textNoBlind(titleEl) || linkText;
    if (title.length < 4) continue;

    // 스니펫 탐색
    let snippet = '';
    const snipEl = card.querySelector('.dsc_link, .dsc_txt, .api_txt_lines.dsc_txt, .fds-ug-body, .fds-ug-content, [data-snippet], p');
    if (snipEl && snipEl !== titleEl) {
      snippet = textNoBlind(snipEl);
    } else {
      const rest = textNoBlind(card).replace(title, '').trim();
      snippet = rest.slice(0, 220);
    }

    // 작성자(블로그명) 및 날짜 추출: 아바타 이미지 링크(빈 텍스트)를 건너뛰고 실제 텍스트 작성자 요소 선택
    const authorCandidates = [
      ...card.querySelectorAll('.name, .user_info a, .sub_txt.sub_name, [data-author], .sds-comps-profile a, [class*="profile"] a'),
    ];
    let authorEl = authorCandidates.find(el => {
      const t = textNoBlind(el);
      return t.length >= 1 && t.length <= 40;
    }) || null;
    if (!authorEl) {
      authorEl = [...card.querySelectorAll('a[href*="blog.naver.com/"]')].find(el => {
        const href = el.getAttribute('href') || '';
        const t = textNoBlind(el);
        return !extractKey(href) && t.length >= 1 && t.length <= 40;
      }) || null;
    }
    const blogName = authorEl ? textNoBlind(authorEl).slice(0, 40) : '';
    const cardTxt = textNoBlind(card);
    const dateM = cardTxt.match(/\d{4}\.\d{1,2}\.\d{1,2}\.?|\d{4}년\s*\d{1,2}월\s*\d{1,2}일|\d+\s*(?:분|시간|일|주|개월|년)\s*전|방금|어제|오늘/);
    const dateText = dateM ? dateM[0] : '';

    // <mark>/<b>로 강조된 매칭 키워드 수집
    const hl = [];
    const seenHl = new Set();
    for (const mk of card.querySelectorAll('mark, b, strong')) {
      if (mk.closest('.user_info, .sub_name, .sds-comps-profile')) continue;
      const t = textNoBlind(mk);
      if (t.length >= 2 && t.length <= 30 && !seenHl.has(t)) {
        seenHl.add(t);
        hl.push(t);
      }
      if (hl.length >= 12) break;
    }

    seen.add(key);
    items.push({
      rank: items.length + 1,
      blog_id: parsed.blogId,
      blog_name: blogName,
      date_text: dateText,
      title: title.slice(0, 120),
      snippet: snippet.slice(0, 220),
      highlighted_terms: hl,
    });
  }
  return {top_posts: items, body_sample: bodySample};
}
"""
)


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", (s or "").strip())


def _clean_text(s: str) -> str:
    s = _nfc(s).replace("\u200b", "").replace("\ufeff", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def _norm_key(s: str) -> str:
    return re.sub(r"\s+", " ", _nfc(s)).casefold()


def normalize_keywords(
    raw: list[str],
    *,
    min_count: int = MIN_KEYWORDS,
    max_count: int = MAX_KEYWORDS,
) -> list[str]:
    """키워드 목록을 NFC 정규화·중복 제거하고 개수(기본 10~15개)와 URL/경로 유입을 검증합니다."""
    if not isinstance(raw, list):
        raise ValueError("keywords는 문자열 목록이어야 합니다.")
    out: list[str] = []
    seen: set[str] = set()
    for item in raw:
        kw = _clean_text(str(item or ""))
        if not kw:
            continue
        if _URL_OR_PATH.search(kw):
            raise ValueError(f"키워드에 URL이나 파일 경로를 넣을 수 없습니다: {kw[:40]}")
        if len(kw) > 60:
            raise ValueError(f"키워드는 60자 이내여야 합니다: {kw[:40]}")
        key = _norm_key(kw)
        if key not in seen:
            seen.add(key)
            out.append(kw)
    if len(out) < min_count:
        raise ValueError(
            f"사전 검색 키워드는 중복 제외 최소 {min_count}개 이상 필요합니다(현재 {len(out)}개). "
            "장소명+지역·역명·동네·업종·상황·메뉴·롱테일 조합으로 최소 10개를 구성해 주세요."
        )
    if len(out) > max_count:
        raise ValueError(
            f"트래픽 차단 방지를 위해 1회 검색 키워드는 최대 {max_count}개까지 허용합니다(현재 {len(out)}개)."
        )
    return out


def cache_dir() -> Path:
    d = config.HOME / "search_keywords"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _cache_path(keyword: str, folder: Path | None = None) -> Path:
    target = folder or cache_dir()
    digest = hashlib.sha256(_norm_key(keyword).encode("utf-8")).hexdigest()[:16]
    return target / f"kw_{digest}.json"


def _write_atomic_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def purge_expired_sync(folder: Path | None = None, *, now_ts: float | None = None) -> int:
    """CACHE_HOURS(24시간)가 지난 키워드 캐시 파일을 삭제합니다."""
    target = folder or cache_dir()
    if not target.is_dir():
        return 0
    now = time.time() if now_ts is None else now_ts
    removed = 0
    for p in target.glob("kw_*.json"):
        try:
            ts = float(json.loads(p.read_text(encoding="utf-8")).get("fetched_ts", 0))
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            ts = 0.0
        if now - ts > CACHE_HOURS * 3600:
            p.unlink(missing_ok=True)
            removed += 1
    return removed


def load_cached_sync(keyword: str, folder: Path | None = None, *, now_ts: float | None = None) -> dict[str, Any] | None:
    """24시간 이내 유효한 캐시가 있으면 반환하고, 없거나 만료되면 None."""
    target = folder or cache_dir()
    p = _cache_path(keyword, target)
    if not p.is_file():
        return None
    now = time.time() if now_ts is None else now_ts
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        ts = float(data.get("fetched_ts", 0))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return None
    if now - ts > CACHE_HOURS * 3600:
        p.unlink(missing_ok=True)
        return None
    return data


def save_cached_sync(keyword: str, record: dict[str, Any], folder: Path | None = None) -> Path:
    """단일 키워드 분석 결과를 24시간 캐시로 원자적 저장합니다."""
    target = folder or cache_dir()
    p = _cache_path(keyword, target)
    payload = {**record, "keyword": keyword, "fetched_ts": time.time()}
    _write_atomic_json(p, payload)
    return p


def load_recent_cited_snippets(folder: Path | None = None, *, limit: int = MAX_CITED_SNIPPETS) -> list[str]:
    """24시간 캐시에서 AI 브리핑 인용 블로그 스니펫만 읽어 archive.copied_lines()에 제공합니다.

    comparison_posts()에는 합류시키지 않고 문장 85% 유사 표절 차단 전용으로만 씁니다.
    """
    target = folder or (config.HOME / "search_keywords")
    if not target.is_dir():
        return []
    purge_expired_sync(target)
    out: list[str] = []
    seen: set[str] = set()
    for p in sorted(target.glob("kw_*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for src in data.get("cited_sources") or []:
            if not isinstance(src, dict) or not src.get("is_blog"):
                continue
            snip = _clean_text(str(src.get("snippet") or ""))
            if len(snip) < 12:
                continue
            k = _norm_key(snip)[:40]
            if k not in seen:
                seen.add(k)
                out.append(snip)
                if len(out) >= limit:
                    return out
    return out


def detect_block(status_code: int | None, page_text: str, url: str = "") -> str | None:
    """HTTP 403/429 또는 보안문자/비정상 접근 차단을 감지합니다."""
    if status_code in (403, 429):
        return f"네이버 검색 응답 제한(HTTP {status_code})"
    low_url = (url or "").lower()
    if "captcha" in low_url or "nidlogin" in low_url:
        return "네이버 보안문자 또는 접근 제한 화면으로 이동됨"
    if _BLOCK_PAT.search(page_text or ""):
        return "네이버 비정상 접근 차단 또는 보안문자(CAPTCHA) 감지"
    return None


def _is_safe_search_host(url: str, expected_host: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return False
    if expected_host in ("127.0.0.1", "localhost"):
        return host in ("127.0.0.1", "localhost")
    return host == "search.naver.com" or host.endswith(".search.naver.com")


async def fetch_autocomplete(page: Page, seeds: list[str]) -> list[str]:
    """앞쪽 시드 1~2개에 대해 네이버 자동완성 후보를 보조 조회합니다(실패 시 빈 목록)."""
    out: list[str] = []
    seen: set[str] = set()
    for seed in seeds[:2]:
        try:
            r = await page.context.request.get(AUTOCOMPLETE_URL.format(query=quote_plus(seed)), timeout=8000)
            if not r.ok:
                continue
            data = json.loads(await r.text())
            items = data.get("items") or []
            for group in items:
                if not isinstance(group, list):
                    continue
                for entry in group:
                    kw = _clean_text(str(entry[0] if isinstance(entry, list) and entry else entry))
                    if len(kw) >= 2 and _norm_key(kw) not in seen:
                        seen.add(_norm_key(kw))
                        out.append(kw)
                    if len(out) >= 15:
                        return out
        except Exception as e:
            log.debug("자동완성 보조 조회 생략(%s): %s", seed, e)
    return out


async def analyze_single_keyword(
    page: Page,
    keyword: str,
    *,
    ai_wait_s: float | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """단일 키워드의 통합검색(AI 브리핑+출처+연관어)과 블로그 탭 상위 10개를 분석합니다(본문 열람 없음)."""
    wait_s = AI_BRIEFING_WAIT_S if ai_wait_s is None else ai_wait_s
    nex_url = NEXEARCH_URL.format(query=quote_plus(keyword))
    expected_host = (urlparse(nex_url).hostname or "").lower()
    resp = await page.goto(nex_url, wait_until="domcontentloaded", timeout=25000)
    status = resp.status if resp else None

    # AI 브리핑 비동기 렌더링 대기(최대 wait_s)
    nex: dict[str, Any] = {}
    deadline = time.monotonic() + max(0.0, wait_s)
    while True:
        nex = await page.evaluate(_EXTRACT_NEXEARCH_JS) or {}
        block = detect_block(status, nex.get("body_sample", ""), page.url)
        if block:
            return None, block
        if nex.get("has_ai_briefing") or time.monotonic() >= deadline:
            break
        await page.wait_for_timeout(400)

    # AI 브리핑 '출처 N건 전체보기' 비-링크 버튼 안전 클릭 후 재추출
    if nex.get("has_ai_briefing"):
        try:
            clicked = await page.evaluate(_CLICK_SOURCES_JS)
            if clicked:
                await page.wait_for_timeout(500)
                if _is_safe_search_host(page.url, expected_host):
                    expanded = await page.evaluate(_EXTRACT_NEXEARCH_JS) or {}
                    if len(expanded.get("cited_sources") or []) >= len(nex.get("cited_sources") or []):
                        nex = expanded
                else:
                    log.warning("출처 버튼 클릭 후 예상 외 호스트 이탈 감지(%s) — 이전 스냅샷 유지", page.url)
        except Exception as e:
            log.debug("출처 전체보기 클릭 생략(%s): %s", keyword, e)

    # 블로그 탭(관련도순) 상위 10개 추출
    blog_url = BLOG_TAB_URL.format(query=quote_plus(keyword))
    resp_b = await page.goto(blog_url, wait_until="domcontentloaded", timeout=25000)
    status_b = resp_b.status if resp_b else None
    await page.wait_for_timeout(400)
    blog_raw = await page.evaluate(_EXTRACT_BLOG_TAB_JS) or {}
    block_b = detect_block(status_b, blog_raw.get("body_sample", ""), page.url)
    if block_b:
        return None, block_b

    my_id = (config.BLOG_ID or "").strip().casefold()
    top_posts: list[dict[str, Any]] = []
    my_rank: int | None = None
    for row in (blog_raw.get("top_posts") or [])[:TOP_POSTS_LIMIT]:
        bid = str(row.get("blog_id") or "").strip()
        is_mine = bool(my_id) and bid.casefold() == my_id
        rank = int(row.get("rank") or (len(top_posts) + 1))
        if is_mine and my_rank is None:
            my_rank = rank
        top_posts.append({
            "rank": rank,
            "blog_name": _clean_text(str(row.get("blog_name") or "")),
            "is_mine": is_mine,
            "date_text": _clean_text(str(row.get("date_text") or "")),
            "title": _clean_text(str(row.get("title") or "")),
            "snippet": _clean_text(str(row.get("snippet") or "")),
            "highlighted_terms": [_clean_text(str(t)) for t in (row.get("highlighted_terms") or []) if _clean_text(str(t))],
        })

    record = {
        "keyword": keyword,
        "has_ai_briefing": bool(nex.get("has_ai_briefing")),
        "summary_bullets": [_clean_text(str(b)) for b in (nex.get("summary_bullets") or []) if _clean_text(str(b))][:10],
        "cited_sources": [
            {
                "source_type": _clean_text(str(s.get("source_type") or "기타")),
                "author": _clean_text(str(s.get("author") or "")),
                "date": _clean_text(str(s.get("date") or "")),
                "snippet": _clean_text(str(s.get("snippet") or "")),
                "is_blog": bool(s.get("is_blog")),
            }
            for s in (nex.get("cited_sources") or [])[:AI_SOURCES_LIMIT]
            if isinstance(s, dict) and _clean_text(str(s.get("snippet") or ""))
        ],
        "top_sections": [_clean_text(str(s)) for s in (nex.get("top_sections") or []) if _clean_text(str(s))][:8],
        "related_keywords": [_clean_text(str(k)) for k in (nex.get("related_keywords") or []) if _clean_text(str(k))][:15],
        "top_posts": top_posts,
        "my_rank": my_rank,
    }
    return record, None


def _extract_tokens(text: str) -> list[str]:
    out = []
    for tok in _WORD_RE.findall(_nfc(text)):
        low = tok.casefold()
        if low in _TOKEN_STOP or tok.isdigit() or _REL_DATE_TOK_RE.match(tok):
            continue
        out.append(tok)
    return out


def summarize_results(
    keywords: list[str],
    records: list[dict[str, Any]],
    *,
    autocomplete: list[str] = (),
    place_name: str = "",
    blocked_reason: str | None = None,
    errors: list[str] | None = None,
    cache_hits: int = 0,
) -> dict[str, Any]:
    """10~15개 키워드 검색 결과를 AI 브리핑·블로그 탭 상위 10개 관점으로 종합 집계합니다."""
    ai_kws: list[str] = []
    no_ai_kws: list[str] = []
    ai_summaries: list[dict[str, Any]] = []
    cited_blog_snippets: list[dict[str, str]] = []
    cited_other_snippets: list[dict[str, str]] = []
    seen_snippets: set[str] = set()
    ai_topic_counter: Counter[str] = Counter()
    title_token_counter: Counter[str] = Counter()
    lead_token_counter: Counter[str] = Counter()
    hl_counter: Counter[str] = Counter()
    related_counter: Counter[str] = Counter()
    my_rankings: list[dict[str, Any]] = []
    scorecard: list[dict[str, Any]] = []

    for rec in records:
        kw = rec["keyword"]
        has_ai = bool(rec.get("has_ai_briefing"))
        bullets = rec.get("summary_bullets") or []
        sources = rec.get("cited_sources") or []
        blog_sources = [s for s in sources if s.get("is_blog")]
        posts = rec.get("top_posts") or []
        sections = rec.get("top_sections") or []

        if has_ai:
            ai_kws.append(kw)
            ai_summaries.append({
                "keyword": kw,
                "bullets": bullets[:6],
                "blog_sources_count": len(blog_sources),
                "total_sources_count": len(sources),
            })
        else:
            no_ai_kws.append(kw)

        for b in bullets:
            ai_topic_counter.update(set(_extract_tokens(b)))
        for s in blog_sources:
            snip = _clean_text(str(s.get("snippet") or ""))
            ai_topic_counter.update(set(_extract_tokens(snip)))
            sk = _norm_key(snip)[:40]
            if len(snip) >= 12 and sk not in seen_snippets and len(cited_blog_snippets) < MAX_CITED_SNIPPETS:
                seen_snippets.add(sk)
                cited_blog_snippets.append({
                    "keyword": kw,
                    "author": s.get("author", ""),
                    "date": s.get("date", ""),
                    "snippet": snip,
                })
        for s in sources:
            if s.get("is_blog"):
                continue
            snip = _clean_text(str(s.get("snippet") or ""))
            sk = _norm_key(snip)[:40]
            if len(snip) >= 12 and sk not in seen_snippets and len(cited_other_snippets) < 10:
                seen_snippets.add(sk)
                cited_other_snippets.append({
                    "keyword": kw,
                    "source_type": s.get("source_type", "기타"),
                    "author": s.get("author", ""),
                    "date": s.get("date", ""),
                    "snippet": snip,
                })

        recent_7d = 0
        for p in posts:
            title = p.get("title") or ""
            toks = _extract_tokens(title)
            title_token_counter.update(set(toks))
            if toks:
                lead_token_counter.update(toks[:3])
            for h in p.get("highlighted_terms") or []:
                if h.casefold() not in _TOKEN_STOP:
                    hl_counter[h] += 1
            if _RECENT_7D_PAT.search(p.get("date_text") or ""):
                recent_7d += 1

        if rec.get("my_rank") is not None:
            my_rankings.append({"keyword": kw, "rank": rec["my_rank"]})

        for rk in rec.get("related_keywords") or []:
            related_counter[rk] += 1

        scorecard.append({
            "keyword": kw,
            "has_ai_briefing": has_ai,
            "ai_blog_sources": len(blog_sources),
            "top_section_has_blog": any("블로그" in s or "스마트블록" in s for s in sections[:4]),
            "top_sections": sections[:4],
            "top10_count": len(posts),
            "recent_7d_in_top10": recent_7d,
            "my_rank": rec.get("my_rank"),
            "top_titles_sample": [p.get("title", "") for p in posts[:3] if p.get("title")],
        })

    # 본문 반영 후보(AI 브리핑 요약 불릿 중복 제거 상위 12개)
    must_cover: list[str] = []
    seen_mc: set[str] = set()
    for item in ai_summaries:
        for b in item["bullets"]:
            bk = _norm_key(b)[:35]
            if bk not in seen_mc:
                seen_mc.add(bk)
                must_cover.append(b)
            if len(must_cover) >= 12:
                break
        if len(must_cover) >= 12:
            break

    out: dict[str, Any] = {
        "place_name": place_name,
        "requested_count": len(keywords),
        "analyzed_count": len(records),
        "cache_hits": cache_hits,
        "ai_briefing_keywords": ai_kws,
        "no_ai_briefing_keywords": no_ai_kws,
        "ai_briefing_summaries": ai_summaries,
        "ai_briefing_core_topics": [tok for tok, _ in ai_topic_counter.most_common(20)],
        "ai_cited_blog_snippets": cited_blog_snippets,
        "ai_cited_other_snippets": cited_other_snippets,
        "top_title_patterns": {
            "frequent_keywords": [tok for tok, _ in title_token_counter.most_common(20)],
            "leading_keywords": [tok for tok, _ in lead_token_counter.most_common(15)],
            "highlighted_terms": [tok for tok, _ in hl_counter.most_common(15)],
            "my_rankings": my_rankings,
        },
        "keyword_scorecard": scorecard,
        "must_cover_candidates": must_cover,
        "related_keywords": [k for k, _ in related_counter.most_common(15)],
        "autocomplete_suggestions": list(autocomplete)[:15],
        "rules": [
            "AI 브리핑이 노출된 키워드(ai_briefing_keywords)와 상위 블로그 제목 앞배치 어순(leading_keywords)을 최우선 참고해 메인·보조 키워드와 제목을 정한다.",
            "must_cover_candidates와 ai_briefing_core_topics 중 내 사진·메모·확인 사실과 교집합인 항목만 사실로 본문에 반영한다(겪지 않은 내용은 절대 지어내지 않음).",
            "ai_cited_blog_snippets와 상위 블로그 제목·스니펫 문장을 그대로 복사하지 않는다(write_post의 85% 표절 검사 대상). 내 말투와 키워드로 재구성한다.",
        ],
    }
    if blocked_reason:
        out["blocked_reason"] = blocked_reason
    if errors:
        out["errors"] = errors[:5]
    return out


_URL_RE = re.compile(r"(?:https?|file)://[^\s<>\"'`)\]]+", re.I)
_LOCAL_PATH_RE = re.compile(r"(?:~[/\\]|/(?:Users|Volumes|home|private|mnt|tmp)/|[A-Za-z]:[\\/]|\\\\[^\\\s]+\\)[^\n\r\"'`<>]*")


def _strip_locations_recursive(value: Any) -> Any:
    """JSON 문자열 정규식 파싱 없이 dict/list/str을 안전하게 재귀 순회해 URL·로컬 경로를 제거합니다."""
    if isinstance(value, str):
        s = _URL_RE.sub("[URL 생략]", value)
        return _LOCAL_PATH_RE.sub("[로컬 경로 생략]", s)
    if isinstance(value, list):
        return [_strip_locations_recursive(v) for v in value]
    if isinstance(value, dict):
        return {k: _strip_locations_recursive(v) for k, v in value.items() if k != "url"}
    return value


def sanitize_for_evidence(summary: dict[str, Any], *, max_bytes: int = EVIDENCE_MAX_BYTES) -> dict[str, Any]:
    """URL·로컬 경로·베어 도메인을 재귀 제거하고 UTF-8 바이트 상한(25KiB) 이내를 보장합니다."""
    cleaned: dict[str, Any] = sponsor_reviews.strip_domains(_strip_locations_recursive(summary))

    def _size(obj: dict[str, Any]) -> int:
        return len(json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    if _size(cleaned) <= max_bytes:
        return cleaned

    # 1) cited snippets 축소
    if isinstance(cleaned.get("ai_cited_blog_snippets"), list):
        while len(cleaned["ai_cited_blog_snippets"]) > 5 and _size(cleaned) > max_bytes:
            cleaned["ai_cited_blog_snippets"].pop()
    # 2) scorecard의 top_titles_sample 축소
    if isinstance(cleaned.get("keyword_scorecard"), list) and _size(cleaned) > max_bytes:
        for row in cleaned["keyword_scorecard"]:
            if isinstance(row, dict) and isinstance(row.get("top_titles_sample"), list):
                row["top_titles_sample"] = row["top_titles_sample"][:1]
    # 3) ai_briefing_summaries bullets 2개 → 1개 순차 축소
    if isinstance(cleaned.get("ai_briefing_summaries"), list) and _size(cleaned) > max_bytes:
        for cap in (2, 1):
            for item in cleaned["ai_briefing_summaries"]:
                if isinstance(item, dict) and isinstance(item.get("bullets"), list):
                    item["bullets"] = [b[:120] for b in item["bullets"][:cap]]
            if _size(cleaned) <= max_bytes:
                return cleaned
    # 4) 부가 목록 및 scorecard 샘플 제거
    for field_name in ("related_keywords", "autocomplete_suggestions", "ai_cited_other_snippets", "ai_cited_blog_snippets", "must_cover_candidates"):
        vals = cleaned.get(field_name)
        while isinstance(vals, list) and vals and _size(cleaned) > max_bytes:
            vals.pop()
    if isinstance(cleaned.get("keyword_scorecard"), list) and _size(cleaned) > max_bytes:
        for row in cleaned["keyword_scorecard"]:
            if isinstance(row, dict):
                row.pop("top_titles_sample", None)
    # 5) 초대용량 요약 자체 초과 시 ai_briefing_summaries → keyword_scorecard 순으로 최종 트림해 상한 보장
    for field_name in ("ai_briefing_summaries", "keyword_scorecard"):
        vals = cleaned.get(field_name)
        while isinstance(vals, list) and vals and _size(cleaned) > max_bytes:
            vals.pop()
    return cleaned


async def run_keyword_batch(
    page: Page,
    keywords: list[str],
    *,
    cached_records: dict[str, dict[str, Any]] | None = None,
    place_name: str = "",
    expand_autocomplete: bool = True,
    delay_range: tuple[float, float] | None = None,
    batch_size: int | None = None,
    batch_cooldown_range: tuple[float, float] | None = None,
    ai_wait_s: float | None = None,
    cache_folder: Path | None = None,
    on_progress: Callable[[int, int, str], None] | None = None,
) -> tuple[str, dict[str, Any]]:
    """캐시 미적중 키워드를 휴식·배치 쿨다운과 함께 순차 검색하고 종합 요약을 반환합니다."""
    d_range = (DELAY_MIN_S, DELAY_MAX_S) if delay_range is None else delay_range
    b_size = BATCH_SIZE if batch_size is None else batch_size
    c_range = (BATCH_COOLDOWN_MIN_S, BATCH_COOLDOWN_MAX_S) if batch_cooldown_range is None else batch_cooldown_range
    cached = cached_records or {}
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    blocked_reason: str | None = None
    live_done = 0
    actual_cache_hits = 0
    total = len(keywords)

    autocomplete: list[str] = []
    if expand_autocomplete and keywords:
        autocomplete = await fetch_autocomplete(page, keywords[:2])

    for idx, kw in enumerate(keywords, 1):
        if on_progress:
            on_progress(idx - 1, total, kw)
        if kw in cached:
            records.append(cached[kw])
            actual_cache_hits += 1
            if on_progress:
                on_progress(idx, total, kw)
            continue

        # 미적중 키워드 간 휴식 및 배치 쿨다운
        if live_done > 0:
            d_min, d_max = d_range
            if d_max > 0:
                await asyncio.sleep(random.uniform(d_min, d_max))
            if b_size > 0 and live_done % b_size == 0:
                c_min, c_max = c_range
                if c_max > 0:
                    log.info("네이버 키워드 검색 배치 휴식(%d건 완료, %.1f~%.1f초)", live_done, c_min, c_max)
                    await asyncio.sleep(random.uniform(c_min, c_max))

        try:
            rec, block = await analyze_single_keyword(page, kw, ai_wait_s=ai_wait_s)
        except Exception as e:
            errors.append(f"{kw}: {str(e).splitlines()[0][:80]}")
            live_done += 1
            if on_progress:
                on_progress(idx, total, kw)
            continue

        if block:
            blocked_reason = f"'{kw}' 검색 중 {block} — 자동 재시도·우회 없이 중단합니다."
            log.warning("네이버 키워드 검색 차단 감지: %s", blocked_reason)
            break

        if rec is not None:
            records.append(rec)
            await asyncio.to_thread(save_cached_sync, kw, rec, cache_folder)
        live_done += 1
        if on_progress:
            on_progress(idx, total, kw)

    summary = summarize_results(
        keywords,
        records,
        autocomplete=autocomplete,
        place_name=place_name,
        blocked_reason=blocked_reason,
        errors=errors,
        cache_hits=actual_cache_hits,
    )
    if blocked_reason:
        status = "blocked"
    elif not records and errors:
        status = "failed"
    else:
        status = "ready"
    return status, summary


# ---------------------------------------------------------------- 비동기 잡 관리 (SearchJob)


@dataclass
class SearchJob:
    search_id: str
    keywords: tuple[str, ...]
    guide_ref: str
    place_name: str
    status: str = "running"  # running | ready | blocked | failed
    done: int = 0
    total: int = 0
    current_keyword: str = ""
    result: dict[str, Any] | None = None
    evidence_attached: bool = False
    error: str | None = None
    expires: float = field(default_factory=lambda: time.monotonic() + TTL_SECONDS)
    finished: asyncio.Event = field(default_factory=asyncio.Event)
    task: asyncio.Task | None = None

    def progress(self, done: int, total: int, keyword: str) -> None:
        self.done, self.total, self.current_keyword = done, total, keyword

    def finish(self, status: str, result: dict[str, Any] | None = None, *, evidence_attached: bool = False, error: str | None = None) -> None:
        self.status = status
        self.result = result
        self.evidence_attached = evidence_attached
        self.error = error
        self.expires = time.monotonic() + TTL_SECONDS
        self.finished.set()

    def snapshot(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "search_id": self.search_id,
            "status": self.status,
            "done": self.done,
            "total": self.total,
            "current_keyword": self.current_keyword,
        }
        if self.status != "running":
            out["evidence_attached"] = self.evidence_attached
            if not self.evidence_attached and self.status in ("ready", "blocked") and (self.result or {}).get("analyzed_count", 0) > 0:
                out["warning"] = "완료 시점에 guide_ref가 만료되어 토의·집필 패킷에 자동 부착되지 않았습니다. 검색 결과 요약을 직접 참고하세요."
            if self.result is not None:
                out["summary"] = self.result
            if self.error:
                out["error"] = self.error
        else:
            out["next"] = f"검색이 진행 중입니다({self.done}/{self.total}). search_keywords_status(search_id='{self.search_id}', wait_seconds=45)로 완료까지 조회하세요."
        return out


_jobs: dict[str, SearchJob] = {}
_latest_id: str | None = None


def _purge_jobs() -> None:
    now = time.monotonic()
    for sid in list(_jobs):
        job = _jobs[sid]
        if job.status != "running" and job.expires <= now:
            del _jobs[sid]
    while len(_jobs) > MAX_KEEP:
        victim = next((sid for sid, j in _jobs.items() if j.status != "running"), None)
        if not victim:
            break
        del _jobs[victim]


def active_job() -> SearchJob | None:
    _purge_jobs()
    for j in _jobs.values():
        if j.status == "running" and j.task is not None and not j.task.done():
            return j
    return None


def start_job(
    keywords: list[str],
    guide_ref: str,
    place_name: str,
    work: Callable[[SearchJob], Awaitable[None]],
) -> SearchJob:
    global _latest_id
    running = active_job()
    if running is not None:
        raise RuntimeError(
            f"다른 네이버 키워드 검색 작업이 진행 중입니다. search_keywords_status(search_id='{running.search_id}', wait_seconds=45)로 확인하세요."
        )
    sid = "kwsearch_" + uuid4().hex[:12]
    job = SearchJob(
        search_id=sid,
        keywords=tuple(keywords),
        guide_ref=guide_ref,
        place_name=place_name,
        total=len(keywords),
    )
    _jobs[sid] = job
    _latest_id = sid

    async def runner() -> None:
        try:
            await work(job)
        except asyncio.CancelledError:
            if not job.finished.is_set():
                job.finish("failed", error="네이버 키워드 검색 작업이 취소되었습니다.")
            raise
        except Exception as e:
            log.exception("네이버 키워드 검색 작업 실패(%s)", sid)
            if not job.finished.is_set():
                job.finish("failed", error=f"FAILED 네이버 키워드 검색 실패: {e}")

    job.task = asyncio.create_task(runner())
    return job


async def lookup_job(search_id: str | None = None, wait_seconds: int = 45) -> dict[str, Any]:
    _purge_jobs()
    if not 0 <= wait_seconds <= 55:
        raise ValueError("wait_seconds는 0~55초 사이여야 합니다.")
    sid = search_id or _latest_id
    job = _jobs.get(sid) if sid else None
    if job is None:
        raise ValueError("현재 서버에 해당 네이버 키워드 검색 작업 기록이 없습니다.")
    if wait_seconds and not job.finished.is_set():
        try:
            await asyncio.wait_for(job.finished.wait(), timeout=wait_seconds)
        except asyncio.TimeoutError:
            pass
    if job.status != "running":
        job.expires = time.monotonic() + TTL_SECONDS
    return job.snapshot()
