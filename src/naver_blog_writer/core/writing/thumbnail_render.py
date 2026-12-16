"""썸네일 로컬 Pillow 미리보기 렌더러 (다중 사진 분할 · 컬러 이모지 · 벡터 데코 · 6안/10안 비교 시트).

- 모든 출력 JPEG는 EXIF 미전달로 GPS 정보를 완전히 제거하며 원자적으로 저장합니다.
- macOS Apple Color Emoji.ttc는 유효 고정 비트맵 스트라이크(64/48/96/40px)로 렌더 후 리사이즈하고,
  미지원 환경에서는 깔끔한 벡터 배지로 안전하게 폴백합니다.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps

from naver_blog_writer.common import net_guard
from naver_blog_writer.core.writing.thumbnail_styles import (
    ThumbnailStyle,
    norm_path_key,
    thumbnail_cache_dir,
)

log = logging.getLogger(__name__)

MAX_EXTRA_PHOTOS = 3

_MACOS_KR_GOTHIC = Path("/System/Library/Fonts/AppleSDGothicNeo.ttc")
_MACOS_KR_MYUNGJO = Path("/System/Library/Fonts/Supplemental/AppleMyungjo.ttf")
_MACOS_COLOR_EMOJI = Path("/System/Library/Fonts/Apple Color Emoji.ttc")
_FALLBACK_KR_FONTS = (
    Path("/Library/Fonts/Arial Unicode.ttf"),
    Path("/System/Library/Fonts/Supplemental/AppleGothic.ttf"),
)
_EMOJI_STRIKE_CANDIDATES = (64, 48, 96, 40)


def load_font(size: int, mood: str = "bold_gothic", bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """스타일 폰트 무드(고딕/명조/에디토리얼/손글씨 폴백)에 맞춰 macOS 한글 폰트를 로드합니다."""
    if mood == "myungjo" and _MACOS_KR_MYUNGJO.is_file():
        try:
            return ImageFont.truetype(str(_MACOS_KR_MYUNGJO), size=size)
        except Exception:
            pass
    if _MACOS_KR_GOTHIC.is_file():
        if mood == "handwriting":
            indices = (2, 1, 3, 0) if bold else (0, 1, 2)
        elif mood == "editorial_sans":
            indices = (4, 3, 2, 0) if bold else (1, 0, 2)
        else:
            indices = (6, 5, 4, 0) if bold else (2, 1, 0)
        for idx in indices:
            try:
                return ImageFont.truetype(str(_MACOS_KR_GOTHIC), size=size, index=idx)
            except Exception:
                continue
    for fp in _FALLBACK_KR_FONTS:
        if fp.is_file():
            try:
                return ImageFont.truetype(str(fp), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def open_rgb_transposed(path: Path) -> Image.Image:
    """EXIF 회전 보정 및 RGB 변환을 수행한 깨끗한 Image 복사본을 반환합니다."""
    with Image.open(path) as raw:
        im = ImageOps.exif_transpose(raw)
        if im.mode != "RGB":
            im = im.convert("RGB")
        return im.copy()


def cover_crop(im: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """비율을 유지하며 중앙 크롭 후 target_w × target_h로 리사이즈합니다."""
    w, h = im.size
    src_ratio = w / max(1, h)
    dst_ratio = target_w / max(1, target_h)
    if src_ratio > dst_ratio:
        new_w = int(h * dst_ratio)
        left = (w - new_w) // 2
        cropped = im.crop((left, 0, left + new_w, h))
    else:
        new_h = int(w / dst_ratio)
        top = (h - new_h) // 2
        cropped = im.crop((0, top, w, top + new_h))
    return cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)


def square_crop(im: Image.Image, size: int) -> Image.Image:
    im = ImageOps.exif_transpose(im)
    if im.mode != "RGB":
        im = im.convert("RGB")
    return cover_crop(im, size, size)


def _draw_polaroid_card(photo: Image.Image, card_w: int, card_h: int, angle: float) -> Image.Image:
    """흰색 폴라로이드 테두리 + 소프트 그림자를 가진 회전 RGBA 카드를 생성합니다."""
    pad = max(8, card_w // 18)
    bot_pad = max(24, card_h // 6)
    inner_w = max(20, card_w - pad * 2)
    inner_h = max(20, card_h - pad - bot_pad)
    card = Image.new("RGBA", (card_w, card_h), (255, 255, 255, 255))
    card.paste(cover_crop(photo, inner_w, inner_h).convert("RGBA"), (pad, pad))
    ImageDraw.Draw(card).rectangle([0, 0, card_w - 1, card_h - 1], outline=(218, 212, 204, 255), width=2)
    shadow = Image.new("RGBA", (card_w + 16, card_h + 16), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle([8, 10, card_w + 8, card_h + 10], fill=(24, 22, 20, 72))
    shadow.paste(card, (4, 4), card)
    return shadow.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)


def compose_split_base(images: list[Image.Image], size: int, layout_mode: str = "split_4") -> Image.Image:
    """대표 사진 + 폴더 내 보조 사진(총 2~4장)으로 텍스트 없는 분할/인셋/폴라로이드 배경을 합성합니다."""
    if not images:
        return Image.new("RGB", (size, size), (40, 42, 48))
    if len(images) == 1:
        return cover_crop(images[0], size, size)

    gap = max(4, size // 180)
    canvas = Image.new("RGB", (size, size), (255, 255, 255))

    if layout_mode == "split_2_lr":
        half_w = (size - gap) // 2
        canvas.paste(cover_crop(images[0], half_w, size), (0, 0))
        canvas.paste(cover_crop(images[1], size - half_w - gap, size), (half_w + gap, 0))
        return canvas

    if layout_mode == "split_2_tb":
        half_h = (size - gap) // 2
        canvas.paste(cover_crop(images[0], size, half_h), (0, 0))
        canvas.paste(cover_crop(images[1], size, size - half_h - gap), (0, half_h + gap))
        return canvas

    if layout_mode == "polaroid_stack":
        bg = Image.new("RGBA", (size, size), (246, 241, 232, 255))
        d_bg = ImageDraw.Draw(bg)
        # 은은한 다이어리 점선 격자감
        step = max(24, size // 18)
        for gx in range(step, size, step):
            for gy in range(step, size, step):
                d_bg.ellipse([gx - 1, gy - 1, gx + 1, gy + 1], fill=(214, 205, 192, 160))
        used = images[:3]
        if len(used) == 2:
            specs = [
                (used[0], int(size * 0.56), int(size * 0.62), -6.5, int(size * 0.04), int(size * 0.07)),
                (used[1], int(size * 0.54), int(size * 0.60), 5.5, int(size * 0.40), int(size * 0.12)),
            ]
        else:
            specs = [
                (used[1], int(size * 0.48), int(size * 0.54), -8.0, int(size * 0.03), int(size * 0.09)),
                (used[2], int(size * 0.48), int(size * 0.54), 7.5, int(size * 0.48), int(size * 0.11)),
                (used[0], int(size * 0.52), int(size * 0.58), -1.5, int(size * 0.24), int(size * 0.05)),
            ]
        for photo, cw, ch, ang, px, py in specs:
            card = _draw_polaroid_card(photo, cw, ch, ang)
            bg.paste(card, (px, py), card)
        return bg.convert("RGB")

    if layout_mode == "inset_circle":
        canvas.paste(cover_crop(images[0], size, size), (0, 0))
        diam = int(size * 0.34)
        border = max(5, size // 110)
        inset_sq = cover_crop(images[1], diam, diam)
        mask = Image.new("L", (diam, diam), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, diam - 1, diam - 1], fill=255)
        ox = size - diam - int(size * 0.055)
        oy = int(size * 0.055)
        d = ImageDraw.Draw(canvas)
        d.ellipse([ox - border, oy - border, ox + diam + border, oy + diam + border], fill=(255, 255, 255))
        canvas.paste(inset_sq, (ox, oy), mask)
        return canvas

    if layout_mode == "split_hero":
        top_h = int(size * 0.56)
        bot_h = size - top_h - gap
        canvas.paste(cover_crop(images[0], size, top_h), (0, 0))
        sub_imgs = images[1:4]
        k = len(sub_imgs)
        cell_w = (size - gap * (k - 1)) // k
        for i, sim in enumerate(sub_imgs):
            cx = i * (cell_w + gap)
            cw = (size - cx) if i == k - 1 else cell_w
            canvas.paste(cover_crop(sim, cw, bot_h), (cx, top_h + gap))
        return canvas

    # split_4 (2장: 좌우 2분할 / 3장: 상단 1 + 하단 2 / 4장+: 2×2 4분할)
    if len(images) == 2:
        half_w = (size - gap) // 2
        canvas.paste(cover_crop(images[0], half_w, size), (0, 0))
        canvas.paste(cover_crop(images[1], size - half_w - gap, size), (half_w + gap, 0))
        return canvas
    if len(images) == 3:
        top_h = (size - gap) // 2
        bot_h = size - top_h - gap
        half_w = (size - gap) // 2
        canvas.paste(cover_crop(images[0], size, top_h), (0, 0))
        canvas.paste(cover_crop(images[1], half_w, bot_h), (0, top_h + gap))
        canvas.paste(cover_crop(images[2], size - half_w - gap, bot_h), (half_w + gap, top_h + gap))
        return canvas

    half_w = (size - gap) // 2
    half_h = (size - gap) // 2
    coords = [
        (0, 0, half_w, half_h),
        (half_w + gap, 0, size - half_w - gap, half_h),
        (0, half_h + gap, half_w, size - half_h - gap),
        (half_w + gap, half_h + gap, size - half_w - gap, size - half_h - gap),
    ]
    for im, (x, y, w, h) in zip(images[:4], coords, strict=True):
        canvas.paste(cover_crop(im, w, h), (x, y))
    return canvas


def _apply_scrim(im: Image.Image, scrim_mode: str) -> Image.Image:
    if scrim_mode == "none":
        return im
    w, h = im.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    if scrim_mode == "bottom":
        y0 = int(h * 0.44)
        span = max(1, h - y0)
        for y in range(y0, h):
            alpha = int(205 * ((y - y0) / span) ** 1.15)
            od.line([(0, y), (w, y)], fill=(14, 15, 18, alpha))
    elif scrim_mode == "top":
        y1 = int(h * 0.44)
        span = max(1, y1)
        for y in range(0, y1):
            alpha = int(175 * ((y1 - y) / span) ** 1.15)
            od.line([(0, y), (w, y)], fill=(14, 15, 18, alpha))
    elif scrim_mode == "center_vignette":
        for y in range(h):
            dist = abs(y - h * 0.50) / (h * 0.50)
            alpha = int(max(0.0, (1.0 - dist * 1.1)) * 135)
            if alpha > 0:
                od.line([(0, y), (w, y)], fill=(12, 12, 16, alpha))
    else:
        return im
    return Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")


def _render_emoji_rgba(emoji_char: str, target_px: int) -> Image.Image | None:
    """macOS Apple Color Emoji.ttc 고정 스트라이크로 컬러 이모지를 RGBA로 렌더 후 리사이즈합니다."""
    if not emoji_char or not _MACOS_COLOR_EMOJI.is_file():
        return None
    for strike in _EMOJI_STRIKE_CANDIDATES:
        try:
            efont = ImageFont.truetype(str(_MACOS_COLOR_EMOJI), size=strike)
            canvas = Image.new("RGBA", (strike * 2, strike * 2), (0, 0, 0, 0))
            d = ImageDraw.Draw(canvas)
            d.text((strike // 4, strike // 4), emoji_char, font=efont, embedded_color=True)
            bbox = canvas.getbbox()
            if bbox:
                cropped = canvas.crop(bbox)
                return cropped.resize((target_px, target_px), Image.Resampling.LANCZOS)
        except Exception:
            continue
    return None


def _paste_emoji_sticker(tile: Image.Image, xy: tuple[int, int], emoji_char: str, target_px: int = 44) -> None:
    """원형 소프트 화이트 스티커 바탕 위에 컬러 이모지(실패 시 벡터 별 배지)를 붙입니다."""
    em = _render_emoji_rgba(emoji_char, target_px)
    x, y = xy
    pad = 6
    badge_d = target_px + pad * 2
    sticker = Image.new("RGBA", (badge_d + 6, badge_d + 6), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sticker)
    sd.ellipse([3, 4, badge_d + 3, badge_d + 4], fill=(0, 0, 0, 68))
    sd.ellipse([1, 1, badge_d + 1, badge_d + 1], fill=(255, 255, 255, 238), outline=(235, 232, 224, 255), width=2)
    if em is not None:
        sticker.paste(em, (1 + pad, 1 + pad), em)
    else:
        # 비-macOS / 폰트 미지원 폴백: 깔끔한 골드 포인트 원형 배지
        sd.ellipse([pad + 5, pad + 5, badge_d - pad - 3, badge_d - pad - 3], fill=(255, 198, 52, 255))
    tile.paste(sticker, (x, y), sticker)


def _draw_deco_overlay(tile: Image.Image, style: ThumbnailStyle, badge: str, size: int) -> None:
    """역동형 스타일의 테이프 · 원형 스탬프 · 화살표 · 별점 · 컬러 이모지 스티커를 그립니다."""
    deco = style.deco_mode
    f_badge = load_font(15, mood="bold_gothic", bold=True)

    if deco == "tape":
        # 상단 반투명 파스텔 마스킹테이프 2조각
        for tx, ty, ang in ((int(size * 0.14), 10, -10), (int(size * 0.62), 14, 9)):
            tape = Image.new("RGBA", (96, 26), (250, 224, 152, 185))
            ImageDraw.Draw(tape).rectangle([0, 0, 95, 25], outline=(230, 198, 120, 210), width=1)
            rot = tape.rotate(ang, resample=Image.Resampling.BICUBIC, expand=True)
            tile.paste(rot, (tx, ty), rot)

    elif deco == "stamp":
        # 우상단 회전 원형 추천 도장 스탬프
        diam = 92
        st_im = Image.new("RGBA", (diam, diam), (0, 0, 0, 0))
        sd = ImageDraw.Draw(st_im)
        sd.ellipse([2, 2, diam - 3, diam - 3], fill=(224, 58, 52, 225), outline=(255, 245, 220, 255), width=3)
        sd.ellipse([10, 10, diam - 11, diam - 11], outline=(255, 232, 168, 240), width=2)
        lbl = (badge[:4] if badge else "추천!")
        lb = sd.textbbox((0, 0), lbl, font=f_badge)
        lw, lh = lb[2] - lb[0], lb[3] - lb[1]
        sd.text(((diam - lw) // 2, (diam - lh) // 2 - 2), lbl, fill=(255, 252, 240, 255), font=f_badge)
        rot = st_im.rotate(12, resample=Image.Resampling.BICUBIC, expand=True)
        tile.paste(rot, (size - rot.size[0] - 14, 14), rot)

    elif deco == "star_rating":
        # 상단 좌측 골드 별점 알약 바
        pill = Image.new("RGBA", (134, 34), (0, 0, 0, 0))
        pd = ImageDraw.Draw(pill)
        pd.rounded_rectangle([0, 0, 133, 33], radius=16, fill=(20, 22, 28, 215), outline=(255, 212, 74, 240), width=2)
        for i in range(5):
            cx = 20 + i * 23
            cy = 17
            pd.polygon(
                [
                    (cx, cy - 8), (cx + 2, cy - 2), (cx + 8, cy - 2),
                    (cx + 3, cy + 2), (cx + 5, cy + 8), (cx, cy + 4),
                    (cx - 5, cy + 8), (cx - 3, cy + 2), (cx - 8, cy - 2), (cx - 2, cy - 2),
                ],
                fill=(255, 212, 74, 255),
            )
        tile.paste(pill, (20, 18), pill)

    elif deco == "arrow_callout":
        # 우상단 → 중앙을 가리키는 강조 화살표
        d = ImageDraw.Draw(tile)
        ax1, ay1 = size - 56, 36
        ax2, ay2 = size - 104, 88
        d.line([(ax1, ay1), (ax2, ay2)], fill=(255, 224, 72), width=5)
        d.polygon([(ax2, ay2), (ax2 + 16, ay2 - 4), (ax2 + 5, ay2 - 17)], fill=(255, 224, 72))

    # 컬러 이모지 스티커 (최대 2개, 레이아웃별 안전 여백에 배치)
    if style.emoji_accents:
        em_size = 38 if size >= 440 else 30
        positions = [
            (size - em_size - 24, size - em_size - 24)
            if deco in ("stamp", "arrow_callout")
            else (size - em_size - 22, 18),
            (20, 18) if deco != "star_rating" else (size - em_size - 22, size - em_size - 24),
        ]
        for em_char, pos in zip(style.emoji_accents[:2], positions, strict=False):
            _paste_emoji_sticker(tile, pos, em_char, target_px=em_size)


def _draw_text_with_effect(
    tile: Image.Image,
    pos: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int],
    *,
    outline: bool = False,
    italic: bool = False,
    shadow: bool = True,
) -> tuple[int, int]:
    d = ImageDraw.Draw(tile)
    bb = d.textbbox((0, 0), text, font=font)
    tw, th = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])

    if italic:
        pad = 24
        tmp = Image.new("RGBA", (tw + pad * 2 + 20, th + pad * 2), (0, 0, 0, 0))
        td = ImageDraw.Draw(tmp)
        tx, ty = pad - bb[0], pad - bb[1]
        if shadow:
            td.text((tx + 3, ty + 3), text, fill=(0, 0, 0, 175), font=font)
        td.text((tx, ty), text, fill=(*fill, 255), font=font)
        sheared = tmp.transform(
            tmp.size,
            Image.Transform.AFFINE,
            (1.0, 0.17, -int(th * 0.17), 0.0, 1.0, 0.0),
            resample=Image.Resampling.BICUBIC,
        )
        tile.paste(sheared, (pos[0] - pad + 4, pos[1] - pad), sheared)
        return tw, th

    x, y = pos
    if outline:
        for ox, oy in ((-2, -2), (2, -2), (-2, 2), (2, 2), (0, -2), (0, 2), (-2, 0), (2, 0)):
            d.text((x + ox, y + oy), text, fill=(18, 20, 24), font=font)
    elif shadow:
        d.text((x + 2, y + 2), text, fill=(0, 0, 0), font=font)
    d.text((x, y), text, fill=fill, font=font)
    return tw, th


def _draw_word_highlight_line(
    tile: Image.Image,
    x: int,
    y: int,
    line: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    *,
    centered: bool = False,
    canvas_w: int = 480,
) -> int:
    d = ImageDraw.Draw(tile)
    tokens = line.split(" ")
    target_idx = max(0, len(tokens) - 1) if len(tokens) <= 2 else 1
    total_w = d.textbbox((0, 0), line, font=font)[2]
    cx = max(24, (canvas_w - total_w) // 2) if centered else x
    max_h = 34
    for idx, tok in enumerate(tokens):
        piece = tok + (" " if idx < len(tokens) - 1 else "")
        bb = d.textbbox((0, 0), tok, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        max_h = max(max_h, th)
        if idx == target_idx:
            d.rounded_rectangle([cx - 5, y - 3, cx + tw + 6, y + th + 9], radius=4, fill=(255, 224, 72))
            d.text((cx, y), tok, fill=(22, 22, 26), font=font)
        else:
            d.text((cx + 2, y + 2), tok, fill=(0, 0, 0), font=font)
            d.text((cx, y), tok, fill=(255, 255, 255), font=font)
        cx += d.textbbox((0, 0), piece, font=font)[2]
    return max_h


def render_style_tile(
    base_sq: Image.Image,
    style: ThumbnailStyle,
    title_lines: list[str],
    subtitle: str,
    badge_text: str,
    extra_images: list[Image.Image] | None = None,
) -> Image.Image:
    """실제 대표사진(및 분할 시 보조 사진) 정방형 타일 위에 구조화 레시피 기반 시각 목업을 렌더링합니다."""
    size = base_sq.size[0]
    lines = title_lines[:2] or ["블로그 썸네일"]
    sub = (subtitle or "").strip()
    badge = (badge_text or "").strip()

    f_title = load_font(33 if style.font_mood != "italic_bold" else 36, mood=style.font_mood, bold=True)
    f_title_sm = load_font(28, mood=style.font_mood, bold=True)
    f_sub = load_font(17, mood="editorial_sans", bold=False)
    f_badge = load_font(15, mood="bold_gothic", bold=True)

    # 1) 배경 레이아웃 합성
    if style.needs_multi_photos and extra_images:
        tile = compose_split_base([base_sq, *extra_images], size, layout_mode=style.layout_mode)
    elif style.layout_mode == "bottom_white_bar":
        tile = Image.new("RGB", (size, size), (255, 255, 255))
        pic_h = int(size * 0.76)
        tile.paste(cover_crop(base_sq, size, pic_h), (0, 0))
    elif style.layout_mode == "top_frame":
        tile = Image.new("RGB", (size, size), (247, 243, 236))
        inner = cover_crop(base_sq, size - 52, int(size * 0.62))
        tile.paste(inner, (26, 26))
    elif style.layout_mode == "soft_veil":
        veil = Image.new("RGBA", (size, size), (250, 245, 238, 162))
        tile = Image.alpha_composite(base_sq.convert("RGBA"), veil).convert("RGB")
        ImageDraw.Draw(tile).rounded_rectangle([24, 24, size - 24, size - 24], radius=16, outline=style.accent_color, width=3)
    else:
        tile = base_sq.copy()

    # 2) 스크림 적용
    tile = _apply_scrim(tile, style.scrim_mode)
    d = ImageDraw.Draw(tile)

    # 3) 특수 프레임/악센트 전경
    left_x = 28
    if style.layout_mode == "side_ribbon":
        rib_w = 48
        d.rectangle([0, 0, rib_w, size], fill=style.accent_color)
        d.rectangle([rib_w, size - 138, size, size], fill=(20, 20, 26))
        v_txt = Image.new("RGBA", (size - 40, rib_w), (0, 0, 0, 0))
        vd = ImageDraw.Draw(v_txt)
        ribbon_label = f"{badge}  ·  BLOG.ZIP" if badge else "BLOG.ZIP"
        vd.text((16, 12), ribbon_label, fill=(255, 255, 255, 235), font=f_badge)
        rot = v_txt.rotate(90, expand=True)
        tile.paste(rot, (0, 20), rot)
        left_x = rib_w + 18

    if style.accent_mode in ("corner_note", "color_tag_and_note"):
        note = badge if (style.accent_mode == "corner_note" and badge) else (sub[:12] if sub else "")
        if note:
            nb = d.textbbox((0, 0), note, font=f_badge)
            nw = nb[2] - nb[0]
            _draw_text_with_effect(tile, (size - nw - 24, 20), note, f_badge, (255, 255, 255), outline=True)

    if style.accent_mode == "editorial_header":
        hdr = f"{badge}  ·  EDITORIAL" if badge else "EDITORIAL"
        hb = d.textbbox((0, 0), hdr, font=f_badge)
        hw = hb[2] - hb[0]
        _draw_text_with_effect(tile, ((size - hw) // 2, 18), hdr, f_badge, (245, 242, 236))

    if style.accent_mode == "postit_checklist":
        d.rounded_rectangle([22, 22, min(size - 22, 310), 124], radius=8, fill=style.accent_color, outline=(218, 210, 186), width=2)
        ty = 34
        for ln in lines:
            d.text((36, ty), ln[:14], fill=(42, 38, 34), font=f_title_sm)
            ty += 38
        check_rows = [
            (row_txt, row_font, row_col)
            for row_txt, row_font, row_col in (
                (badge, f_badge, (45, 50, 60)),
                (sub[:14], f_sub, (70, 75, 85)),
            )
            if row_txt
        ]
        if check_rows:
            box_h = 34 + len(check_rows) * 30
            y_top = size - 22 - box_h
            d.rounded_rectangle([22, y_top, 268, size - 22], radius=8, fill=(255, 255, 255), outline=(215, 215, 220), width=2)
            for i, (row_txt, row_font, row_col) in enumerate(check_rows):
                row_y = y_top + 16 + i * 30
                d.rounded_rectangle([34, row_y + 2, 48, row_y + 16], radius=3, outline=(72, 118, 92), width=2)
                d.line([(37, row_y + 9), (40, row_y + 13), (46, row_y + 5)], fill=(72, 118, 92), width=2)
                d.text((56, row_y), row_txt, fill=row_col, font=row_font)
        _draw_deco_overlay(tile, style, badge, size)
        return tile

    if style.accent_mode == "hashtag_bar":
        pills = [f"#{x}" for x in (badge, sub[:9]) if x]
        if pills:
            d.rectangle([0, size - 68, size, size], fill=(255, 255, 255))
            px = 22
            for pill in pills:
                pb = d.textbbox((0, 0), pill, font=f_badge)
                pw, ph = pb[2] - pb[0], pb[3] - pb[1]
                d.rounded_rectangle([px, size - 52, min(size - 18, px + pw + 22), size - 52 + ph + 12], radius=14, fill=(236, 242, 252))
                d.text((px + 11, size - 47), pill, fill=style.accent_color, font=f_badge)
                px += pw + 30

    if style.layout_mode in ("bottom_white_bar", "top_frame"):
        if style.layout_mode == "top_frame":
            if badge:
                bb = d.textbbox((0, 0), badge, font=f_badge)
                bw, bh = bb[2] - bb[0], bb[3] - bb[1]
                d.rounded_rectangle([40, 40, 40 + bw + 20, 40 + bh + 12], radius=10, fill=style.accent_color)
                d.text((50, 45), badge, fill=(255, 255, 255), font=f_badge)
            y = int(size * 0.62) + 42
        else:
            y = int(size * 0.76) + 14
        if sub:
            sb = d.textbbox((0, 0), sub, font=f_sub)
            d.text(((size - (sb[2] - sb[0])) // 2, y), sub, fill=(116, 112, 108), font=f_sub)
            y += 26
        for ln in lines:
            tb = d.textbbox((0, 0), ln, font=f_title_sm)
            d.text(((size - (tb[2] - tb[0])) // 2, y), ln, fill=(32, 30, 28), font=f_title_sm)
            y += 35
        _draw_deco_overlay(tile, style, badge, size)
        return tile

    if style.layout_mode == "side_ribbon":
        y = size - 124
        for idx, ln in enumerate(lines):
            col = (255, 255, 255) if (idx == 0 or style.emphasis_mode != "two_tone") else (255, 224, 112)
            _draw_text_with_effect(tile, (left_x, y), ln, f_title_sm, col, italic=(style.font_mood == "italic_bold"))
            y += 38
        if sub:
            d.text((left_x, size - 36), sub, fill=(212, 216, 224), font=f_sub)
        _draw_deco_overlay(tile, style, badge, size)
        return tile

    if style.layout_mode == "soft_veil":
        y = size // 2 - 58
        for ln in lines:
            bb = d.textbbox((0, 0), ln, font=f_title)
            d.text(((size - (bb[2] - bb[0])) // 2, y), ln, fill=(52, 38, 32), font=f_title)
            y += 44
        if sub:
            sb = d.textbbox((0, 0), sub, font=f_sub)
            sw, sh = sb[2] - sb[0], sb[3] - sb[1]
            px0 = max(36, (size - sw) // 2 - 18)
            px1 = min(size - 36, (size + sw) // 2 + 18)
            d.rounded_rectangle([px0, y + 10, px1, y + 10 + sh + 16], radius=16, fill=(255, 255, 255), outline=(210, 178, 160), width=1)
            d.text(((size - sw) // 2, y + 17), sub, fill=(92, 68, 56), font=f_sub)
        _draw_deco_overlay(tile, style, badge, size)
        return tile

    # 일반 풀블리드/분할 사진 위 위치별 컴포저
    pos = style.text_position
    if pos == "top_center":
        y = 54 if style.accent_mode != "sticker_bubble" else 76
    elif pos == "top_left":
        y = 48
    elif pos == "center":
        y = size // 2 - (44 if len(lines) == 2 else 22)
    elif pos == "mid_left":
        y = int(size * 0.50)
    elif pos == "diagonal":
        y = int(size * 0.44)
    elif pos == "bottom_center":
        y = size - (132 if len(lines) == 2 else 90)
    else:
        y = size - 168

    if style.accent_mode == "sticker_bubble" and badge:
        bb = d.textbbox((0, 0), badge, font=f_badge)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        bx = size - bw - 48
        by0, by1 = 22, 22 + bh + 16
        d.rounded_rectangle([bx, by0, bx + bw + 26, by1], radius=14, fill=(255, 255, 255), outline=(40, 42, 48), width=2)
        if style.deco_mode == "speech_tail":
            d.polygon([(bx + 18, by1 - 1), (bx + 10, by1 + 12), (bx + 32, by1 - 1)], fill=(255, 255, 255))
            d.line([(bx + 18, by1), (bx + 10, by1 + 12), (bx + 32, by1)], fill=(40, 42, 48), width=2)
        d.text((bx + 13, 28), badge, fill=(32, 34, 40), font=f_badge)
    elif style.accent_mode in ("color_tag", "color_tag_and_note") and badge:
        bb = d.textbbox((0, 0), badge, font=f_badge)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        d.rounded_rectangle([left_x, y - bh - 20, left_x + bw + 22, y - 6], radius=6, fill=style.accent_color)
        d.text((left_x + 11, y - bh - 15), badge, fill=(255, 255, 255), font=f_badge)
    elif style.accent_mode == "double_pill":
        tags = [x for x in (badge, sub[:8]) if x]
        px = left_x
        for tg in tags:
            pb = d.textbbox((0, 0), tg, font=f_badge)
            pw, ph = pb[2] - pb[0], pb[3] - pb[1]
            d.rounded_rectangle([px, y - ph - 20, min(size - 20, px + pw + 20), y - 6], radius=12, fill=(255, 255, 255))
            d.text((px + 10, y - ph - 15), tg, fill=(34, 36, 42), font=f_badge)
            px += pw + 28

    centered = pos in ("top_center", "center", "bottom_center")
    italic = style.font_mood == "italic_bold"
    use_outline = style.emphasis_mode == "outline"
    title_y = y

    for idx, ln in enumerate(lines):
        if pos == "diagonal":
            bb = d.textbbox((0, 0), ln, font=f_title)
            tw = bb[2] - bb[0]
            tx = left_x if idx == 0 else max(left_x + 20, size - tw - 28)
            col = style.accent_color if idx == 0 else (255, 255, 255)
            _draw_text_with_effect(tile, (tx, title_y), ln, f_title, col, outline=True)
            title_y += 50
            continue

        if style.emphasis_mode == "black_strip":
            bb = d.textbbox((0, 0), ln, font=f_title)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            bx0 = max(20, (size - tw - 24) // 2) if centered else left_x
            bx1 = min(size - 20, bx0 + tw + 24)
            d.rounded_rectangle([bx0, title_y - 4, bx1, title_y + th + 12], radius=4, fill=(18, 18, 22))
            col = (255, 255, 255) if idx == 0 else (255, 224, 72)
            d.text((bx0 + 12, title_y + 2), ln, fill=col, font=f_title)
            title_y += th + 22
            continue

        if style.emphasis_mode == "label_tape":
            bb = d.textbbox((0, 0), ln, font=f_title)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            bx0 = max(20, (size - tw - 24) // 2) if centered else left_x
            bx1 = min(size - 20, bx0 + tw + 24)
            d.rounded_rectangle([bx0, title_y - 4, bx1, title_y + th + 12], radius=6, fill=(255, 255, 255))
            d.text((bx0 + 12, title_y + 2), ln, fill=(24, 24, 28), font=f_title)
            title_y += th + 22
            continue

        if style.emphasis_mode == "word_highlight" and idx == len(lines) - 1:
            lh = _draw_word_highlight_line(tile, left_x, title_y, ln, f_title, centered=centered, canvas_w=size)
            title_y += lh + 18
            continue

        col = (255, 255, 255)
        if style.emphasis_mode == "two_tone" and idx == 1:
            col = style.accent_color
        bb = d.textbbox((0, 0), ln, font=f_title)
        tw = bb[2] - bb[0]
        tx = max(20, (size - tw) // 2) if centered else left_x
        _draw_text_with_effect(tile, (tx, title_y), ln, f_title, col, outline=use_outline, italic=italic)
        title_y += 46 if not italic else 48

    if style.emphasis_mode == "underline_rule":
        d.line([(left_x, min(size - 50, title_y + 4)), (left_x + 120, min(size - 50, title_y + 4))], fill=(240, 242, 246), width=2)
        title_y += 14

    if sub and style.accent_mode == "sub_color_badge":
        sb = d.textbbox((0, 0), sub, font=f_badge)
        sw, sh = sb[2] - sb[0], sb[3] - sb[1]
        bx0 = max(24, (size - sw - 26) // 2)
        d.rounded_rectangle([bx0, title_y + 6, bx0 + sw + 26, title_y + 6 + sh + 14], radius=6, fill=style.accent_color)
        d.text((bx0 + 13, title_y + 12), sub, fill=(255, 255, 255), font=f_badge)
    elif sub and style.accent_mode == "sticker_bubble":
        sb = d.textbbox((0, 0), sub, font=f_badge)
        sw, sh = sb[2] - sb[0], sb[3] - sb[1]
        bx0 = max(24, (size - sw - 24) // 2)
        d.rounded_rectangle([bx0, title_y + 4, bx0 + sw + 24, title_y + 4 + sh + 12], radius=12, fill=style.accent_color)
        d.text((bx0 + 12, title_y + 9), sub, fill=(255, 255, 255), font=f_badge)
    elif sub and style.accent_mode != "hashtag_bar" and pos != "diagonal":
        sb = d.textbbox((0, 0), sub, font=f_sub)
        sw = sb[2] - sb[0]
        sx = max(20, (size - sw) // 2) if centered else left_x
        sy = min(size - 34, title_y + 6)
        _draw_text_with_effect(tile, (sx, sy), sub, f_sub, (238, 240, 244), outline=use_outline)

    _draw_deco_overlay(tile, style, badge, size)
    return tile


def render_style_preview_sheet_sync(
    source_path: Path,
    styles: list[ThumbnailStyle],
    title_lines: list[str],
    subtitle: str = "",
    badge_text: str = "",
    extra_source_paths: list[Path] | None = None,
) -> Path:
    """실제 대표사진(및 다중 사진)에 후보 스타일(기본 반반 6안 또는 선호 17종 전체)을 입힌 비교 시트 JPEG를 원자 생성합니다."""
    tile_size = 480 if len(styles) <= 6 else 380
    pad = 22
    card_top = 56
    header_h = 84
    cols = 3 if len(styles) <= 6 else 4
    rows = (len(styles) + cols - 1) // cols

    sheet_w = pad + cols * (tile_size + pad)
    sheet_h = header_h + rows * (tile_size + card_top + pad) + pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (245, 247, 250))
    draw = ImageDraw.Draw(sheet)

    f_hdr = load_font(24, mood="bold_gothic", bold=True)
    f_hdr_sub = load_font(15, mood="editorial_sans", bold=False)
    f_card = load_font(18 if tile_size >= 440 else 15, mood="bold_gothic", bold=True)
    f_card_sub = load_font(13, mood="editorial_sans", bold=False)

    pref_cnt = sum(1 for s in styles if s.tier == "preferred")
    dyn_cnt = len(styles) - pref_cnt
    title_hdr = (
        f"썸네일 스타일 비교 {len(styles)}안 (선호 {pref_cnt}안 + 역동/조합 {dyn_cnt}안 · 번호로 1~3개 골라 주세요)"
        if dyn_cnt > 0
        else f"선호 썸네일 스타일 전체 비교 {len(styles)}종 (번호로 골라 주세요)"
    )
    draw.text((pad, 14), title_hdr, fill=(24, 26, 32), font=f_hdr)
    draw.text(
        (pad, 48),
        "배치·이모지·분할 구도 비교용입니다. 마음에 안 들면 '다시 추천해 줘'로 웹 인기 썸네일 예시 10개를 검색할 수 있어요.",
        fill=(92, 98, 112),
        font=f_hdr_sub,
    )

    base_raw = open_rgb_transposed(source_path)
    base_sq = cover_crop(base_raw, tile_size, tile_size)
    extra_imgs: list[Image.Image] = []
    extra_paths = list(extra_source_paths or [])
    for ep in extra_paths[:MAX_EXTRA_PHOTOS]:
        try:
            extra_imgs.append(open_rgb_transposed(ep))
        except Exception as e:
            log.warning("분할 미리보기 보조 이미지 로드 실패(%s): %s", ep, e)

    for idx, st in enumerate(styles):
        r, c = divmod(idx, cols)
        x = pad + c * (tile_size + pad)
        y = header_h + r * (tile_size + card_top + pad)

        tag_parts = []
        if st.tier == "dynamic":
            tag_parts.append("역동")
        elif st.tier == "remix":
            tag_parts.append("조합")
        elif idx == 0:
            tag_parts.append("추천")
        if st.needs_multi_photos and extra_imgs:
            cut_cnt = min(st.target_photo_count, 1 + len(extra_imgs))
            tag_parts.append(f"{cut_cnt}컷")
        prefix = f"{idx + 1}안 ({'·'.join(tag_parts)})" if tag_parts else f"{idx + 1}안"
        display_name = st.name.removeprefix("조합 · ").removeprefix("역동 · ")
        label = f"{prefix} · {display_name}"

        if st.needs_multi_photos and extra_imgs:
            pill_fill = (168, 72, 46)
        elif st.tier == "dynamic":
            pill_fill = (204, 64, 96)
        elif st.tier == "remix":
            pill_fill = (32, 126, 120)
        elif idx == 0:
            pill_fill = (35, 96, 210)
        else:
            pill_fill = (58, 64, 78)

        draw.rounded_rectangle([x, y, x + tile_size, y + card_top - 6], radius=10, fill=pill_fill)
        draw.text((x + 12, y + 7), label[:34], fill=(255, 255, 255), font=f_card)
        sub_note = (
            " + ".join(st.remix_sources[:3])
            if st.remix_sources
            else f"{st.style_id} · {st.archetype} · {st.deco_mode if st.deco_mode != 'none' else st.text_position}"
        )
        draw.text((x + 12, y + 31), sub_note[:44], fill=(228, 234, 244), font=f_card_sub)

        tile = render_style_tile(
            base_sq,
            st,
            title_lines,
            subtitle,
            badge_text,
            extra_images=extra_imgs if st.needs_multi_photos else None,
        )
        sheet.paste(tile, (x, y + card_top))
        draw.rectangle([x, y + card_top, x + tile_size - 1, y + card_top + tile_size - 1], outline=(210, 214, 222), width=2)

    buf = io.BytesIO()
    sheet.save(buf, format="JPEG", quality=88)
    jpg_bytes = buf.getvalue()

    stat = source_path.stat()
    key_payload = json.dumps(
        {
            "src": norm_path_key(source_path),
            "mtime": stat.st_mtime_ns,
            "extras": [norm_path_key(p) for p in extra_paths],
            "styles": [s.style_id for s in styles],
            "title_lines": title_lines,
            "subtitle": subtitle,
            "badge_text": badge_text,
        },
        ensure_ascii=False,
        sort_keys=True,
    ).encode("utf-8")
    digest = hashlib.sha256(key_payload).hexdigest()[:16]
    dest = thumbnail_cache_dir() / f"preview_{digest}.jpg"
    net_guard.atomic_write_bytes(dest, jpg_bytes)
    return dest


def render_reference_sheet_sync(
    items: list[dict[str, Any]],
    *,
    topic: str,
    dest_path: Path,
) -> Path:
    """외부 검색으로 수집한 썸네일 참고 예시(최대 10개)를 5×2 번호표 비교 시트로 원자 생성합니다."""
    if not items:
        raise ValueError("비교 시트를 만들 참고 이미지가 없습니다.")
    shown = items[:10]
    tile_size = 340
    pad = 18
    card_top = 44
    header_h = 78
    cols = 5 if len(shown) > 6 else 3
    rows = (len(shown) + cols - 1) // cols

    sheet_w = pad + cols * (tile_size + pad)
    sheet_h = header_h + rows * (tile_size + card_top + pad) + pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (245, 247, 250))
    draw = ImageDraw.Draw(sheet)

    f_hdr = load_font(22, mood="bold_gothic", bold=True)
    f_hdr_sub = load_font(14, mood="editorial_sans", bold=False)
    f_card = load_font(17, mood="bold_gothic", bold=True)

    draw.text((pad, 14), f"웹 썸네일 레퍼런스 {len(shown)}선 (주제: {topic} · 번호를 골라 주세요)", fill=(24, 26, 32), font=f_hdr)
    draw.text(
        (pad, 44),
        "마음에 드는 번호를 고르면 구글 드라이브 '썸네일 예시' 폴더에 저장하고, 내 사진·문구로 그 구도대로 Canva에 만듭니다.",
        fill=(92, 98, 112),
        font=f_hdr_sub,
    )

    for idx, item in enumerate(shown):
        r, c = divmod(idx, cols)
        x = pad + c * (tile_size + pad)
        y = header_h + r * (tile_size + card_top + pad)
        img_path = Path(item["cached_path"])
        im = open_rgb_transposed(img_path)
        tile = cover_crop(im, tile_size, tile_size)

        draw.rounded_rectangle([x, y, x + tile_size, y + card_top - 6], radius=8, fill=(42, 62, 108))
        title_hint = (item.get("title") or "썸네일 예시").strip()[:16]
        draw.text((x + 12, y + 9), f"{idx + 1}번 · {title_hint}", fill=(255, 255, 255), font=f_card)
        sheet.paste(tile, (x, y + card_top))
        draw.rectangle([x, y + card_top, x + tile_size - 1, y + card_top + tile_size - 1], outline=(206, 210, 220), width=2)

    buf = io.BytesIO()
    sheet.save(buf, format="JPEG", quality=88)
    net_guard.atomic_write_bytes(dest_path, buf.getvalue())
    return dest_path
