"""인스타 캐러셀 오프라인 렌더러 (Pillow 전처리 → HTML/CSS → 비영구 Chromium → JPEG).

보안 경계(.claude/rules/instagram.md 예외 조건):
- 네이버 영구 프로필(`core.editor.browser`)을 쓰지 않는 비영구·headless Chromium만 띄웁니다.
- 사진·폰트는 가상 호스트(RENDER_HOST)로 메모리에서 fulfill하고, 그 밖의 모든 요청은 abort합니다.
- 출력 JPEG에는 EXIF를 넣지 않아 GPS 등 메타데이터가 남지 않습니다.
"""

from __future__ import annotations

import html
import io
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageOps, ImageStat

from naver_blog_writer import config
from naver_blog_writer.core.writing.thumbnail_render import load_font

log = logging.getLogger(__name__)

RENDER_HOST = "https://nbw-render.invalid/"
FONT_DIR = Path(__file__).resolve().parent / "fonts"
ASPECTS: dict[str, tuple[int, int]] = {"4:5": (1080, 1350), "3:4": (1080, 1440)}
KINDS = ("cover", "photo", "split", "info")
SCALE = 2                      # 2배로 렌더 후 축소해 글자 가장자리를 매끈하게
JPEG_QUALITY = 92

# 글자 수 상한(모바일에서 한 장 = 한 포인트, 1~2줄)
LIMITS = {"title_lines": 2, "title_chars": 16, "text_lines": 2, "text_chars": 22,
          "label_chars": 24, "rows": 5, "row_label_chars": 8, "row_value_chars": 30, "cta_chars": 32}

_GRAIN_SVG = (
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'>"
    "<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/>"
    "<feColorMatrix values='0 0 0 0 .5 0 0 0 0 .5 0 0 0 0 .5 0 0 0 .9 0'/></filter>"
    "<rect width='100%' height='100%' filter='url(%23n)'/></svg>"
)


@dataclass
class Slide:
    kind: str
    photos: list[Path] = field(default_factory=list)
    title: list[str] = field(default_factory=list)
    text: list[str] = field(default_factory=list)
    label: str = ""
    rows: list[tuple[str, str]] = field(default_factory=list)
    cta: str = ""
    focus_y: float = 0.5
    alt: str = ""


def _lines(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        out = [str(x).strip() for x in raw]
    else:
        out = [x.strip() for x in str(raw).split("\n")]
    return [x for x in out if x]


def parse_slides(raw_slides: list[dict], photo_resolver) -> list[Slide]:
    """도구 입력을 검증해 Slide 목록으로 바꿉니다. 글자 수·장수·사진 수가 어긋나면 ValueError."""
    if not raw_slides:
        raise ValueError("slides가 비어 있습니다.")
    if len(raw_slides) > 20:
        raise ValueError(f"인스타 캐러셀은 최대 20장입니다(현재 {len(raw_slides)}장). 사용자에게 어떤 장을 뺄지 물어보세요.")
    out: list[Slide] = []
    for i, r in enumerate(raw_slides, 1):
        if not isinstance(r, dict):
            raise ValueError(f"{i}번 장 형식이 올바르지 않습니다.")
        kind = str(r.get("kind") or "").strip()
        if kind not in KINDS:
            raise ValueError(f"{i}번 장 kind는 {KINDS} 중 하나여야 합니다: {kind!r}")
        need = {"cover": 1, "photo": 1, "split": 2}.get(kind, 0)
        photos = [photo_resolver(p) for p in (r.get("photos") or [])]
        if kind == "info" and photos:
            raise ValueError(f"{i}번 정보 카드(info)에는 사진을 넣지 않습니다.")
        if kind != "info" and len(photos) != need:
            raise ValueError(f"{i}번 장({kind})에는 사진이 정확히 {need}장 필요합니다(현재 {len(photos)}장).")
        s = Slide(kind=kind, photos=photos, title=_lines(r.get("title")), text=_lines(r.get("text")),
                  label=str(r.get("label") or "").strip(), cta=str(r.get("cta") or "").strip(),
                  alt=str(r.get("alt") or "").strip())
        try:
            s.focus_y = min(1.0, max(0.0, float(r.get("focus_y", 0.5))))
        except (TypeError, ValueError):
            raise ValueError(f"{i}번 장 focus_y는 0~1 숫자입니다.") from None
        for row in r.get("rows") or []:
            if not (isinstance(row, (list, tuple)) and len(row) == 2):
                raise ValueError(f"{i}번 장 rows는 [라벨, 값] 쌍의 목록입니다.")
            s.rows.append((str(row[0]).strip(), str(row[1]).strip()))
        _check_limits(i, s)
        out.append(s)
    if out[0].kind != "cover":
        raise ValueError("첫 장은 표지(kind='cover')여야 합니다(인스타는 첫 장 비율·인상으로 캐러셀 전체가 결정됩니다).")
    if any(s.kind == "cover" for s in out[1:]):
        raise ValueError("표지(cover)는 첫 장 하나만 둡니다.")
    return out


def _check_limits(i: int, s: Slide) -> None:
    L = LIMITS
    if s.kind == "cover":
        if not s.title:
            raise ValueError("표지(cover)에는 title(1~2줄)이 필요합니다.")
        if len(s.title) > L["title_lines"] or any(len(x) > L["title_chars"] for x in s.title):
            raise ValueError(f"표지 제목은 {L['title_lines']}줄, 줄당 {L['title_chars']}자 이내입니다: {s.title}")
    elif s.title:
        raise ValueError(f"{i}번 장: title은 표지에서만 씁니다(본문 장은 text·label).")
    if len(s.text) > L["text_lines"] or any(len(x) > L["text_chars"] for x in s.text):
        raise ValueError(f"{i}번 장 text는 {L['text_lines']}줄, 줄당 {L['text_chars']}자 이내입니다: {s.text}")
    if len(s.label) > L["label_chars"]:
        raise ValueError(f"{i}번 장 label은 {L['label_chars']}자 이내입니다: {s.label}")
    if s.kind == "info":
        if len(s.rows) < 2:
            raise ValueError("정보 카드(info) rows는 2줄 이상입니다. 첫 줄 값은 카드 제목(상호)으로 쓰입니다"
                             "(예: [['PLACE','히카루 상암점'], ['HOURS','11:30~24:00']]).")
        if len(s.rows) > L["rows"]:
            raise ValueError(f"정보 카드 rows는 {L['rows']}줄 이내입니다.")
        for a, b in s.rows:
            if not a or not b or len(a) > L["row_label_chars"] or len(b) > L["row_value_chars"]:
                raise ValueError(f"정보 카드 줄은 라벨 {L['row_label_chars']}자·값 {L['row_value_chars']}자 이내, 둘 다 필수입니다: {a} / {b}")
    elif s.rows:
        raise ValueError(f"{i}번 장: rows는 정보 카드(info)에서만 씁니다.")
    if len(s.cta) > L["cta_chars"]:
        raise ValueError(f"{i}번 장 cta는 {L['cta_chars']}자 이내입니다.")


# ---------------------------------------------------------------- 레이아웃 치수(CSS px)

def photo_boxes(style_id: str, kind: str, W: int, H: int) -> list[tuple[int, int, int, int]]:
    """(left, top, width, height) 목록. HTML 배치와 Pillow 크롭이 같은 치수를 씁니다."""
    if kind == "info":
        return []
    if style_id == "paper_gallery":
        m, cap = 72, (300 if kind == "cover" else 230)
        h = H - m - cap
        if kind == "split":
            w = (W - 2 * m - 24) // 2
            return [(m, m, w, h), (m + w + 24, m, w, h)]
        return [(m, m, W - 2 * m, h)]
    if style_id == "film_contact":
        m, top, cap = 56, 92, (270 if kind == "cover" else 210)
        h = H - top - cap
        if kind == "split":
            hh = (h - 20) // 2
            return [(m, top, W - 2 * m, hh), (m, top + hh + 20, W - 2 * m, hh)]
        return [(m, top, W - 2 * m, h)]
    if kind == "split":
        if style_id == "pill_curation":
            w = (W - 12) // 2
            return [(0, 0, w, H), (w + 12, 0, W - w - 12, H)]
        if style_id == "handnote":
            return [(70, 150, 470, 590), (540, H - 150 - 590 - 40, 470, 590)]
        hh = (H - 12) // 2
        return [(0, 0, W, hh), (0, hh + 12, W, H - hh - 12)]
    return [(0, 0, W, H)]


def _crop(im: Image.Image, w: int, h: int, focus_y: float) -> Image.Image:
    sw, sh = im.size
    if sw / sh > w / h:
        nw = int(sh * w / h)
        left = (sw - nw) // 2
        box = (left, 0, left + nw, sh)
    else:
        nh = int(sw * h / w)
        top = int((sh - nh) * focus_y)
        box = (0, top, sw, top + nh)
    return im.crop(box).resize((w, h), Image.Resampling.LANCZOS)


def prepare_assets_sync(style_id: str, slides: list[Slide], W: int, H: int) -> tuple[dict[str, bytes], list[float]]:
    """사진을 상자 크기(2배)로 크롭한 JPEG와 장별 하단 휘도(0~1)를 만듭니다."""
    assets: dict[str, bytes] = {}
    lum: list[float] = []
    for si, s in enumerate(slides):
        boxes = photo_boxes(style_id, s.kind, W, H)
        bottom = 0.0
        for pi, (path, (_x, _y, bw, bh)) in enumerate(zip(s.photos, boxes, strict=True)):
            with Image.open(path) as raw:
                im = ImageOps.exif_transpose(raw).convert("RGB")
            im = _crop(im, bw * SCALE, bh * SCALE, s.focus_y)
            if pi == len(s.photos) - 1:
                strip = im.crop((0, int(im.height * 0.7), im.width, im.height)).convert("L")
                bottom = ImageStat.Stat(strip).mean[0] / 255
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=90)
            assets[f"img/{si}_{pi}.jpg"] = buf.getvalue()
        lum.append(bottom)
    return assets, lum


def scrim_alpha(lum: float) -> float:
    """밝은 사진은 진하게(최대 0.62), 어두운 사진은 옅게(최소 0.30)."""
    return round(0.30 + 0.32 * max(0.0, min(1.0, lum)), 3)


# ---------------------------------------------------------------- HTML

def _e(s: str) -> str:
    return html.escape(s, quote=True)


def _br(lines: list[str]) -> str:
    return "<br>".join(_e(x) for x in lines)


def _mark_parts(wordmark: str) -> tuple[str, str]:
    a, _, b = wordmark.partition("|")
    return a.strip(), b.strip()


def _wordmark_html(wordmark: str, cls: str) -> str:
    a, b = _mark_parts(wordmark)
    if not a:
        return ""
    tail = f'<span class="bar">|</span>{_e(b)}' if b else ""
    return f'<div class="{cls}">{_e(a)}{tail}</div>'


BASE_CSS = """
@font-face{font-family:"Pretendard";font-weight:400;src:url("%(host)sfonts/Pretendard-Regular.woff2") format("woff2")}
@font-face{font-family:"Pretendard";font-weight:600;src:url("%(host)sfonts/Pretendard-SemiBold.woff2") format("woff2")}
@font-face{font-family:"Pretendard";font-weight:700;src:url("%(host)sfonts/Pretendard-Bold.woff2") format("woff2")}
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:%(W)dpx;height:%(H)dpx;overflow:hidden;background:#111}
body{font-family:"Pretendard","Apple SD Gothic Neo",sans-serif;word-break:keep-all;overflow-wrap:break-word;
 -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
.s{position:relative;width:%(W)dpx;height:%(H)dpx;overflow:hidden}
.ph{position:absolute;display:block;object-fit:cover}
.grain{position:absolute;inset:0;pointer-events:none;background-image:url("%(grain)s");background-size:240px 240px;
 opacity:.09;mix-blend-mode:overlay}
.serif{font-family:"Nanum Myeongjo","NanumMyeongjo","AppleMyungjo",serif}
.hand{font-family:"Nanum Pen Script","NanumPen","Nanum Brush Script","NanumBrush","Nanum Myeongjo","AppleMyungjo",serif}
.mono{font-family:"SF Mono","Menlo",monospace}
.bar{display:inline-block;margin:0 .45em;opacity:.55;font-weight:400}
.scrim{position:absolute;left:0;right:0;bottom:0;height:62%%}
.rows{width:100%%;border-collapse:collapse}
.rows td{padding:22px 0;vertical-align:top}
.rows .k{width:190px;font-size:22px;font-weight:600;letter-spacing:.16em;text-transform:uppercase;padding-top:28px}
.rows .v{font-size:33px;font-weight:600;letter-spacing:-.02em;line-height:1.35}
/* editorial_scrim */
.ed-block{position:absolute;left:80px;right:80px;bottom:128px;color:#fff}
.ed-kicker{font-weight:600;font-size:30px;letter-spacing:.005em;opacity:.93;text-shadow:0 1px 8px rgba(0,0,0,.25)}
.ed-rule{width:72px;height:2px;background:rgba(255,255,255,.78);margin:22px 0 26px}
.ed-title{font-weight:700;font-size:80px;line-height:1.2;letter-spacing:-.04em;text-shadow:0 2px 16px rgba(0,0,0,.22)}
.ed-mark{position:absolute;top:64px;right:70px;color:#fff;font-weight:600;font-size:25px;opacity:.9;
 text-shadow:0 1px 10px rgba(0,0,0,.35)}
.ed-cap{position:absolute;left:80px;right:80px;bottom:118px;color:#fff;text-shadow:0 1px 12px rgba(0,0,0,.3)}
.ed-cap .lb{font-size:26px;font-weight:600;opacity:.86;margin-bottom:14px}
.ed-cap .tx{font-size:44px;font-weight:600;line-height:1.36;letter-spacing:-.025em}
.ed-info{background:#151413;color:#EFE9DF;padding:190px 88px}
/* pill_curation */
.pl-pill{position:absolute;top:84px;left:72px;background:var(--accent);color:#fff;font-weight:700;font-size:26px;
 padding:13px 28px;border-radius:999px;letter-spacing:.01em}
.pl-block{position:absolute;left:72px;right:72px;bottom:112px;color:#fff;text-shadow:0 2px 14px rgba(0,0,0,.25)}
.pl-title{font-weight:700;font-size:76px;line-height:1.22;letter-spacing:-.045em}
.pl-sub{margin-top:26px;font-size:27px;font-weight:600;opacity:.88}
.pl-tag{display:inline-block;background:rgba(255,255,255,.95);color:#1c1b19;font-weight:700;font-size:26px;
 padding:11px 22px;border-radius:14px;margin-bottom:22px;text-shadow:none}
.pl-tx{font-size:44px;font-weight:700;line-height:1.34;letter-spacing:-.03em}
.pl-info{background:#F7F4EF;color:#1d1c1a;padding:200px 80px 100px}
/* paper_gallery */
.pg{background:#F3EFE7;color:#24211d}
.pg .ph{box-shadow:0 1px 0 rgba(0,0,0,.04)}
.pg-cap{position:absolute;left:72px;right:72px;display:flex;gap:40px;align-items:flex-start}
.pg-meta{width:250px;flex:none;font-size:21px;font-weight:600;letter-spacing:.16em;text-transform:uppercase;color:#8a8174;line-height:1.7}
.pg-title{font-size:52px;line-height:1.32;letter-spacing:-.035em;font-weight:700}
.pg-tx{font-size:34px;line-height:1.5;letter-spacing:-.02em;font-weight:700}
.pg-no{position:absolute;right:72px;bottom:62px;font-size:20px;letter-spacing:.2em;color:#a39a8c}
/* film_contact */
.fc{background:#1B1A18;color:#EFE6D2}
.fc .ph{outline:2px solid #3a3733;outline-offset:6px}
.fc-top{position:absolute;top:30px;left:56px;right:56px;display:flex;justify-content:space-between;
 font-size:21px;letter-spacing:.24em;color:#CDBF9F}
.fc-cap{position:absolute;left:56px;right:56px}
.fc-kick{font-size:20px;letter-spacing:.26em;color:#a8997a;margin-bottom:18px}
.fc-title{font-size:54px;line-height:1.3;letter-spacing:-.035em;font-weight:700}
.fc-tx{font-size:34px;line-height:1.5;letter-spacing:-.02em;font-weight:700}
/* handnote */
.hn-note{position:absolute;background:#FBF6EC;color:#2a251f;padding:44px 48px 40px;transform:rotate(-2.2deg);
 box-shadow:0 16px 38px rgba(0,0,0,.30)}
.hn-note:before{content:"";position:absolute;top:-18px;left:50%%;width:150px;height:38px;margin-left:-75px;
 background:rgba(236,214,170,.82);transform:rotate(3deg)}
.hn-kick{font-size:22px;font-weight:600;color:#8b7f6c;margin-bottom:12px}
.hn-title{font-size:82px;line-height:1.12}
.hn-tx{font-size:52px;line-height:1.18}
.hn-paper{background:#ECE5D9}
.hn-pola{position:absolute;background:#fff;padding:18px 18px 76px;box-shadow:0 12px 30px rgba(0,0,0,.18)}
.hn-info{background:#FBF6EC;color:#2a251f;padding:190px 86px}
"""


def _info_block(s: Slide, wordmark: str, handle: str, *, label_color: str, line: str, title_cls: str,
                title_size: int, accent: str | None = None) -> str:
    a, b = _mark_parts(wordmark)
    place = s.rows[0][1]
    rows = "".join(
        f'<tr style="border-top:1px solid {line}"><td class="k" style="color:{label_color}">{_e(k)}</td>'
        f'<td class="v">{_e(v)}</td></tr>' for k, v in s.rows[1:]
    )
    cta_color = accent or "inherit"
    cta = (f'<div style="position:absolute;bottom:150px;font-size:33px;font-weight:700;color:{cta_color};'
           f'letter-spacing:-.02em">{_e(s.cta)}</div>') if s.cta else ""
    hd = f'<div style="position:absolute;bottom:96px;font-size:23px;opacity:.55">{_e(handle)}</div>' if handle else ""
    kick = f'{_e(a)}{" · " + _e(b) if b else ""}'
    return (f'<div style="font-size:23px;font-weight:600;letter-spacing:.14em;color:{label_color};margin-bottom:34px">{kick}</div>'
            f'<div class="{title_cls}" style="font-size:{title_size}px;line-height:1.22;letter-spacing:-.035em;'
            f'font-weight:700;margin-bottom:56px">{_e(place)}</div>'
            f'<table class="rows" style="border-bottom:1px solid {line}">{rows}</table>{cta}{hd}')


def build_slide_html(style_id: str, s: Slide, idx: int, total: int, lum: float, *, W: int, H: int,
                     wordmark: str, handle: str, accent: str = "#F0562E") -> str:
    css = BASE_CSS % {"host": RENDER_HOST, "W": W, "H": H, "grain": _GRAIN_SVG}
    boxes = photo_boxes(style_id, s.kind, W, H)
    imgs = "".join(
        f'<img class="ph" src="{RENDER_HOST}img/{idx}_{pi}.jpg" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
        for pi, (x, y, w, h) in enumerate(boxes)
    )
    a, b = _mark_parts(wordmark)
    alpha = scrim_alpha(lum)
    no = f"{idx + 1:02d}"
    body = ""
    cls = "s"

    if style_id == "editorial_scrim":
        if s.kind == "info":
            cls += " ed-info"
            body = _info_block(s, wordmark, handle, label_color="rgba(239,233,223,.58)", line="rgba(239,233,223,.22)",
                               title_cls="serif", title_size=74)
        else:
            body = imgs
            has_text = s.kind == "cover" or s.text or s.label
            if has_text:
                k = alpha if s.kind == "cover" else alpha * 0.82
                body += (f'<div class="scrim" style="background:linear-gradient(to top,rgba(12,11,10,{k}) 0%,'
                         f'rgba(12,11,10,{k * .62:.3f}) 24%,rgba(12,11,10,0) 100%)"></div>')
            if s.kind == "cover":
                body += (f'<div class="ed-block">{_wordmark_html(wordmark, "ed-kicker")}<div class="ed-rule"></div>'
                         f'<div class="ed-title">{_br(s.title)}</div></div>')
            else:
                body += f'<div class="ed-mark">{_e(a)}</div>' if a else ""
                if s.text or s.label:
                    lb = f'<div class="lb">{_e(s.label)}</div>' if s.label else ""
                    body += f'<div class="ed-cap">{lb}<div class="tx">{_br(s.text)}</div></div>'

    elif style_id == "pill_curation":
        pill = f'<div class="pl-pill">{_e(a)}</div>' if a else ""
        if s.kind == "info":
            cls += " pl-info"
            body = pill + _info_block(s, wordmark, handle, label_color="#9a9389", line="rgba(0,0,0,.12)",
                                      title_cls="", title_size=72, accent=accent)
        else:
            body = imgs
            if s.kind == "cover" or s.text:
                body += (f'<div class="scrim" style="background:linear-gradient(to top,rgba(10,10,10,{alpha}) 0%,'
                         f'rgba(10,10,10,{alpha * .55:.3f}) 26%,rgba(10,10,10,0) 100%)"></div>')
            if s.kind == "cover":
                sub = f'<div class="pl-sub">{_e(b)}</div>' if b else ""
                body += pill + f'<div class="pl-block"><div class="pl-title">{_br(s.title)}</div>{sub}</div>'
            elif s.text or s.label:
                tag = f'<div class="pl-tag">{_e(s.label)}</div>' if s.label else ""
                tx = f'<div class="pl-tx">{_br(s.text)}</div>' if s.text else ""
                body += f'<div class="pl-block">{tag}{tx}</div>'

    elif style_id == "paper_gallery":
        cls += " pg"
        if s.kind == "info":
            body = ('<div style="position:absolute;inset:0;padding:190px 88px">'
                    + _info_block(s, wordmark, handle, label_color="#8a8174", line="rgba(36,33,29,.16)",
                                  title_cls="serif", title_size=72) + "</div>")
        else:
            cap_top = boxes[0][1] + boxes[0][3] + 44
            meta = f'{_e(a)}<br>{_e(b)}' if b else _e(a)
            if s.kind == "cover":
                body = imgs + (f'<div class="pg-cap" style="top:{cap_top}px"><div class="pg-meta">{meta}</div>'
                               f'<div class="pg-title serif">{_br(s.title)}</div></div>')
            else:
                lb = _e(s.label) if s.label else meta
                tx = f'<div class="pg-tx serif">{_br(s.text)}</div>' if s.text else ""
                body = imgs + f'<div class="pg-cap" style="top:{cap_top}px"><div class="pg-meta">{lb}</div>{tx}</div>'
            body += f'<div class="pg-no">{no} / {total:02d}</div>'

    elif style_id == "film_contact":
        cls += " fc"
        top = f'<div class="fc-top mono"><span>{_e(a)}</span><span>&#9656; {no}A</span></div>'
        if s.kind == "info":
            body = top + ('<div style="position:absolute;inset:0;padding:200px 80px">'
                          + _info_block(s, wordmark, handle, label_color="#a8997a", line="rgba(239,230,210,.18)",
                                        title_cls="serif", title_size=70) + "</div>")
        else:
            cap_top = boxes[-1][1] + boxes[-1][3] + 48
            if s.kind == "cover":
                kick = f'<div class="fc-kick mono">{_e(b or a)}</div>'
                body = top + imgs + f'<div class="fc-cap" style="top:{cap_top}px">{kick}<div class="fc-title serif">{_br(s.title)}</div></div>'
            else:
                kick = f'<div class="fc-kick mono">{_e(s.label)}</div>' if s.label else ""
                tx = f'<div class="fc-tx serif">{_br(s.text)}</div>' if s.text else ""
                body = top + imgs + (f'<div class="fc-cap" style="top:{cap_top}px">{kick}{tx}</div>' if (kick or tx) else "")

    elif style_id == "handnote":
        if s.kind == "info":
            cls += " hn-info"
            body = _info_block(s, wordmark, handle, label_color="#8b7f6c", line="rgba(42,37,31,.16)",
                               title_cls="hand", title_size=96)
        elif s.kind == "split":
            cls += " hn-paper"
            rots = (-3.0, 2.4)
            body = "".join(
                f'<div class="hn-pola" style="left:{x - 18}px;top:{y - 18}px;transform:rotate({rots[pi]}deg)">'
                f'<img src="{RENDER_HOST}img/{idx}_{pi}.jpg" style="display:block;width:{w}px;height:{h}px;object-fit:cover"></div>'
                for pi, (x, y, w, h) in enumerate(boxes)
            )
            if s.text or s.label:
                txt = _br(s.text) if s.text else _e(s.label)
                body += (f'<div class="hand" style="position:absolute;left:90px;bottom:120px;font-size:56px;'
                         f'color:#2a251f;transform:rotate(-1.5deg)">{txt}</div>')
        else:
            body = imgs
            if s.kind == "cover":
                body += (f'<div class="hn-note" style="left:64px;bottom:118px;max-width:640px">'
                         f'<div class="hn-kick">{_e(a)}{" · " + _e(b) if b else ""}</div>'
                         f'<div class="hn-title hand">{_br(s.title)}</div></div>')
            elif s.text or s.label:
                txt = _br(s.text) if s.text else _e(s.label)
                body += (f'<div class="hn-note" style="right:64px;bottom:110px;max-width:560px;padding:30px 36px 26px;'
                         f'transform:rotate(1.8deg)"><div class="hn-tx hand">{txt}</div></div>')
    else:
        raise ValueError(f"알 수 없는 style_id입니다: {style_id}")

    style_attr = f' style="--accent:{_e(accent)}"'
    return (f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><style>{css}</style></head>'
            f'<body><div class="{cls}"{style_attr}>{body}<div class="grain"></div></div></body></html>')


# ---------------------------------------------------------------- 렌더

def _font_assets() -> dict[str, bytes]:
    return {f"fonts/{p.name}": p.read_bytes() for p in FONT_DIR.glob("*.woff2")}


def _content_type(path: str) -> str:
    return "image/jpeg" if path.endswith(".jpg") else "font/woff2" if path.endswith(".woff2") else "application/octet-stream"


async def render_slides(style_id: str, slides: list[Slide], assets: dict[str, bytes], lum: list[float], *,
                        aspect: str, wordmark: str, handle: str = "") -> tuple[list[bytes], int]:
    """각 장을 JPEG 바이트로 렌더합니다. (jpeg 목록, 차단한 외부 요청 수)를 돌려줍니다."""
    from playwright.async_api import async_playwright

    W, H = ASPECTS[aspect]
    served = {**_font_assets(), **assets}
    blocked: list[str] = []

    async def route(r) -> None:
        url = r.request.url
        if url.startswith(RENDER_HOST) and url[len(RENDER_HOST):] in served:
            key = url[len(RENDER_HOST):]
            await r.fulfill(status=200, body=served[key], headers={"Content-Type": _content_type(key)})
        else:
            blocked.append(url[:120])
            await r.abort()

    out: list[bytes] = []
    async with async_playwright() as pw:
        kwargs: dict[str, Any] = {"headless": True}
        if config.BROWSER_CHANNEL:
            kwargs["channel"] = config.BROWSER_CHANNEL
        browser = await pw.chromium.launch(**kwargs)
        try:
            ctx = await browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=SCALE,
                                            java_script_enabled=True, service_workers="block")
            await ctx.route("**/*", route)
            page = await ctx.new_page()
            for i, s in enumerate(slides):
                doc = build_slide_html(style_id, s, i, len(slides), lum[i], W=W, H=H, wordmark=wordmark, handle=handle)
                await page.set_content(doc, wait_until="load")
                await page.evaluate("document.fonts.ready.then(() => true)")
                png = await page.screenshot(type="png")
                out.append(_png_to_jpeg(png, W, H))
        finally:
            await browser.close()
    if blocked:
        log.warning("인스타 렌더 중 외부 요청 %d건 차단: %s", len(blocked), blocked[:3])
    return out, len(blocked)


def _png_to_jpeg(png: bytes, W: int, H: int) -> bytes:
    with Image.open(io.BytesIO(png)) as im:
        im = im.convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)  # exif 미전달 → 메타데이터 없음
        return buf.getvalue()


# ---------------------------------------------------------------- 검토 시트

def build_grid_sync(jpegs: list[bytes], cols: int = 4, cell_w: int = 360) -> bytes:
    """전체 장을 한 장에 모은 검토용 preview_grid.jpg."""
    if not jpegs:
        raise ValueError("미리보기를 만들 장이 없습니다.")
    with Image.open(io.BytesIO(jpegs[0])) as first:
        ratio = first.height / first.width
    cell_h = int(cell_w * ratio)
    rows = (len(jpegs) + cols - 1) // cols
    gap = 8
    sheet = Image.new("RGB", (cols * cell_w + (cols + 1) * gap, rows * cell_h + (rows + 1) * gap), (24, 24, 24))
    draw = ImageDraw.Draw(sheet)
    font = load_font(22, bold=True)
    for i, data in enumerate(jpegs):
        with Image.open(io.BytesIO(data)) as im:
            tile = im.convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        x = gap + (i % cols) * (cell_w + gap)
        y = gap + (i // cols) * (cell_h + gap)
        sheet.paste(tile, (x, y))
        draw.rectangle((x, y, x + 44, y + 30), fill=(0, 0, 0))
        draw.text((x + 8, y + 3), f"{i + 1:02d}", fill=(255, 255, 255), font=font)
    buf = io.BytesIO()
    sheet.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


def build_candidate_sheet_sync(covers: list[tuple[str, str, bytes]], cell_w: int = 540) -> bytes:
    """(라벨, 설명, 표지 JPEG) 후보를 가로로 이어 붙인 비교 시트."""
    with Image.open(io.BytesIO(covers[0][2])) as first:
        ratio = first.height / first.width
    cell_h = int(cell_w * ratio)
    pad, head = 24, 92
    sheet = Image.new("RGB", (len(covers) * cell_w + (len(covers) + 1) * pad, cell_h + head + 2 * pad), (246, 244, 240))
    draw = ImageDraw.Draw(sheet)
    f1, f2 = load_font(30, bold=True), load_font(20, bold=False)
    for i, (label, desc, data) in enumerate(covers):
        x = pad + i * (cell_w + pad)
        draw.text((x, pad), label, fill=(20, 20, 20), font=f1)
        draw.text((x, pad + 44), desc[:34], fill=(110, 104, 96), font=f2)
        with Image.open(io.BytesIO(data)) as im:
            sheet.paste(im.convert("RGB").resize((cell_w, cell_h), Image.Resampling.LANCZOS), (x, pad + head))
    buf = io.BytesIO()
    sheet.save(buf, format="JPEG", quality=88)
    return buf.getvalue()
