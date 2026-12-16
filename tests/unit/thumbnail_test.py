"""L1 단위 테스트: 선호 17종 + 조합 12종 썸네일 카탈로그·6안(선호 4+조합 2·분할 1) 추천·로테이션/리롤·NFD 경로·GPS/EXIF 제거·SSRF 차단.

외부 네트워크·브라우저·cloudflared 프로세스 없이 수 초 안에 순수 로직과 보안 불변식을 검증합니다.
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
import unicodedata
from pathlib import Path
from unittest.mock import patch

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
os.environ["NBW_NO_DOTENV"] = "1"
sys.path.insert(0, str(REPO_ROOT / "src"))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))


def _make_jpeg_with_gps_and_orientation(path: Path, color: tuple[int, int, int] = (220, 140, 80)) -> None:
    """가로 120×세로 60 이미지에 GPS 좌표와 Orientation=6(90도 회전) EXIF를 심어 저장합니다."""
    im = Image.new("RGB", (120, 60), color)
    exif = im.getexif()
    exif[274] = 6  # Orientation: Rotate 90 CW -> transpose 시 60x120
    exif[0x8825] = {
        1: "N",
        2: (37.0, 33.0, 59.0),
        3: "E",
        4: (126.0, 58.0, 41.0),
    }
    im.save(path, format="JPEG", exif=exif.tobytes())


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="nbw_thumb_unit_") as tmp:
        root = Path(tmp)
        media_dir = root / "media"
        outside_dir = root / "outside"
        media_dir.mkdir()
        outside_dir.mkdir()
        os.environ["NBW_HOME"] = str(root / "home")
        os.environ["MEDIA_ROOTS"] = str(media_dir)

        from naver_blog_writer import config
        from naver_blog_writer.common import media
        from naver_blog_writer.core.writing import thumbnail

        config.HOME = root / "home"
        config.CACHE_DIR = config.HOME / "cache"
        config.MEDIA_ROOTS = [media_dir.resolve()]

        # 1. 선호 17종 + 조합 리믹스 12종 카탈로그 검증
        expected_favs = {
            "05", "09", "10", "13", "14", "17", "19", "20", "21",
            "22", "24", "25", "30", "31", "32", "36", "41",
        }
        pref_list = thumbnail.list_styles(include_remixes=False)
        all_list = thumbnail.list_styles(include_remixes=True)
        actual_favs = {s["ref_no"] for s in pref_list}
        check(
            "선호 17종 정확한 번호 매핑 + 역동 6종 + 조합 리믹스 12종(총 35종)",
            len(pref_list) == 17 and actual_favs == expected_favs and len(all_list) == 35,
            f"pref={len(pref_list)}, total={len(all_list)}",
        )

        # 번호/별칭/레거시 style_id 해석 및 미존재 차단
        alias_ok = (
            thumbnail.resolve_style("맛집", style_id="5").style_id == "ref_05"
            and thumbnail.resolve_style("맛집", style_id="05").style_id == "ref_05"
            and thumbnail.resolve_style("맛집", style_id="#31").style_id == "ref_31"
            and thumbnail.resolve_style("맛집", style_id="ref_41").style_id == "ref_41"
            and thumbnail.resolve_style("맛집", style_id="food_label_tape").style_id == "remix_label_tape_modern"
            and thumbnail.resolve_style("맛집", style_id="magazine_poster").style_id == "ref_05"
            and thumbnail.recommend_style("맛집", is_collection=True).style_id == "ref_41"
        )
        bad_style_blocked = False
        try:
            thumbnail.resolve_style("맛집", style_id="nonexistent_style")
        except ValueError:
            bad_style_blocked = True
        check("번호(#05/05/5)·레거시 별칭 해석 및 미존재 ValueError 차단", alias_ok and bad_style_blocked)

        # 2. 반반 6안 추천 구성 (선호 3 + 역동/조합 3 · 다중사진 2~3안 · 아키타입 분산 / 단일 사진 폴더 폴백)
        c6_multi, _ = thumbnail.recommend_style_candidates("맛집", allow_multi_photo=True)
        c6_single, _ = thumbnail.recommend_style_candidates("맛집", allow_multi_photo=False)
        c17_all, _ = thumbnail.recommend_style_candidates("맛집", show_all=True)
        multi_modes = [s.layout_mode for s in c6_multi if s.needs_multi_photos]
        single_archs_in_multi = [s.archetype for s in c6_multi if not s.needs_multi_photos]
        check(
            "반반 6안(선호 3 + 역동/조합 3 · 서로 다른 다중사진 2~3안 · 아키타입 분산)·단일사진 폴백(분할 0)·show_all(17종)",
            len(c6_multi) == 6
            and len({s.style_id for s in c6_multi}) == 6
            and sum(1 for s in c6_multi if s.tier == "preferred") == 3
            and sum(1 for s in c6_multi if s.tier in ("dynamic", "remix")) == 3
            and 2 <= len(multi_modes) <= 3
            and len(set(multi_modes)) == len(multi_modes)
            and len(set(single_archs_in_multi)) == len(single_archs_in_multi)
            and len(c6_single) == 6
            and sum(1 for s in c6_single if s.needs_multi_photos) == 0
            and len(c17_all) == 17,
            f"multi={[s.style_id for s in c6_multi]}, modes={multi_modes}",
        )

        # 2-1. recent_confirmed 후순위 정렬 및 연속 리롤 순환 초기화
        first_top = c6_multi[0].style_id
        c6_rotated, _ = thumbnail.recommend_style_candidates(
            "맛집",
            allow_multi_photo=True,
            recent_confirmed=[first_top],
        )
        check(
            "recent_confirmed 확정 스타일은 다음 글 추천에서 후순위로 밀림",
            c6_rotated[0].style_id != first_top and first_top not in [s.style_id for s in c6_rotated[:3]],
            f"prev_top={first_top}, new_top={c6_rotated[0].style_id}",
        )

        excl: set[str] = set()
        wrapped_seen = False
        reroll_all_valid = True
        prev_round: list[str] = []
        for r in range(6):
            cand, wrapped = thumbnail.recommend_style_candidates("맛집", allow_multi_photo=True, exclude_ids=excl)
            ids = [s.style_id for s in cand]
            m_cnt = sum(1 for s in cand if s.needs_multi_photos)
            if len(cand) != 6 or len(set(ids)) != 6 or not (2 <= m_cnt <= 3):
                reroll_all_valid = False
            if r == 1 and set(ids) & set(prev_round):
                reroll_all_valid = False  # 1→2라운드는 완전 비중복
            if wrapped:
                wrapped_seen = True
                excl = set(ids)
            else:
                excl.update(ids)
            prev_round = ids
        check("연속 리롤 6회: 1→2R 비중복·다중사진 2~3안 유지·풀 소진 시 순환 초기화(wrapped)", reroll_all_valid and wrapped_seen)

        # explicit style_ids
        c_exp, _ = thumbnail.recommend_style_candidates("카페", style_ids=["05", "19", "31"], allow_multi_photo=True)
        check(
            "명시 style_ids(['05','19','31']) 우선 배치 및 6안 보충",
            [s.style_id for s in c_exp[:3]] == ["ref_05", "ref_19", "ref_31"] and len(c_exp) == 6,
            str([s.style_id for s in c_exp]),
        )

        # 3. 대표 사진·문구·custom_design_note·보조 사진 경로 검증
        good_img = media_dir / unicodedata.normalize("NFD", "대표사진_강남.jpg")
        _make_jpeg_with_gps_and_orientation(good_img, (220, 140, 80))
        sib1 = media_dir / unicodedata.normalize("NFD", "강남_메뉴01.jpg")
        sib2 = media_dir / unicodedata.normalize("NFD", "강남_메뉴02.jpg")
        sib3 = media_dir / unicodedata.normalize("NFD", "강남_메뉴03.jpg")
        _make_jpeg_with_gps_and_orientation(sib1, (80, 160, 210))
        _make_jpeg_with_gps_and_orientation(sib2, (110, 190, 120))
        _make_jpeg_with_gps_and_orientation(sib3, (190, 110, 160))
        corrupt_sib = media_dir / "강남_깨진파일.jpg"
        corrupt_sib.write_bytes(b"not-a-valid-jpeg")
        canva_copy = media_dir / "canva_thumbnail_deadbeef.jpg"
        Image.new("RGB", (60, 60), "blue").save(canva_copy)
        thumb_sub = media_dir / "썸네일"
        thumb_sub.mkdir()
        Image.new("RGB", (60, 60), "green").save(thumb_sub / "old_thumb.jpg")

        outside_img = outside_dir / "secret.jpg"
        Image.new("RGB", (40, 40), "red").save(outside_img)
        text_file = media_dir / "note.txt"
        text_file.write_text("not an image", encoding="utf-8")

        # NFD 파일명을 NFC 문자열로 전달해 검증 및 보조 사진 중복 제외 확인
        nfc_good_str = unicodedata.normalize("NFC", str(good_img))
        p, lines, sub, badge, note = thumbnail.validate_thumbnail_inputs(
            nfc_good_str,
            ["  성수동 파스타  ", "웨이팅 꿀팁"],
            subtitle="  주말 런치 후기  ",
            badge_text=" FOOD ",
            custom_design_note="  명조 감성 유지  ",
        )
        check(
            "정상 이미지·문구·custom_design_note 공백 정리 통과",
            lines == ["성수동 파스타", "웨이팅 꿀팁"] and sub == "주말 런치 후기" and badge == "FOOD" and note == "명조 감성 유지",
        )

        # NFD 한글 파일명 대표사진 제외·깨진 이미지/canva_thumbnail_/썸네일/ 제외 검증
        collected = thumbnail.collect_sibling_photos_sync(p)
        collected_keys = {thumbnail._norm_path_key(x) for x in collected}
        check(
            "collect_sibling_photos_sync: NFD 대표사진 제외·깨진파일/canva_thumbnail/썸네일/ 제외",
            len(collected) == 3
            and thumbnail._norm_path_key(p) not in collected_keys
            and all("깨진파일" not in unicodedata.normalize("NFC", x.name) for x in collected)
            and all("canva_thumbnail_" not in x.name for x in collected),
            f"picked={[unicodedata.normalize('NFC', x.name) for x in collected]}",
        )

        # extra_source_paths 외부 경로 차단 & NFD/NFC 중복 제거
        extra_outside_blocked = False
        try:
            thumbnail.validate_extra_source_paths_sync(p, [str(outside_img)])
        except media.MediaAccessError:
            extra_outside_blocked = True
        dedup_extras = thumbnail.validate_extra_source_paths_sync(
            p,
            [nfc_good_str, str(sib1), unicodedata.normalize("NFC", str(sib1)), str(sib2)],
        )
        check(
            "validate_extra_source_paths_sync: 외부 경로 차단 + NFC/NFD 중복·대표사진 제외",
            extra_outside_blocked and len(dedup_extras) == 2,
            f"dedup_len={len(dedup_extras)}",
        )

        # 허용 폴더 밖 대표 이미지 차단 & 비이미지/빈 문구/글자수 초과 차단
        outside_blocked = False
        try:
            thumbnail.validate_thumbnail_inputs(str(outside_img), ["테스트"])
        except media.MediaAccessError:
            outside_blocked = True
        invalid_cases = [
            (str(text_file), ["테스트"], "", "", ""),
            (str(good_img), [], "", "", ""),
            (str(good_img), ["1줄", "2줄", "3줄"], "", "", ""),
            (str(good_img), ["가" * 25], "", "", ""),
            (str(good_img), ["정상"], "나" * 41, "", ""),
            (str(good_img), ["정상"], "", "다" * 19, ""),
            (str(good_img), ["정상"], "", "", "라" * 201),
        ]
        all_rejected = True
        for sp, tl, sb, bg, nt in invalid_cases:
            try:
                thumbnail.validate_thumbnail_inputs(sp, tl, sb, bg, nt)
                all_rejected = False
            except ValueError:
                pass
        check("MEDIA_ROOTS 외부 대표 이미지 및 비정상 문구/노트 입력 차단", outside_blocked and all_rejected)

        # 4. style_history.json 손상 복구 및 NFC 키 통일 검증
        hist_fp = thumbnail._style_history_file()
        hist_fp.write_text("{broken-json", encoding="utf-8")
        recovered = thumbnail.load_style_history_sync()
        thumbnail.record_shown_styles_sync(p, ["ref_05", "ref_31"], reset=True)
        # 같은 파일의 NFD Path로 조회해도 동일 NFC 키로 히트해야 함
        shown_back = thumbnail.get_shown_styles_for_source_sync(good_img)
        thumbnail.record_confirmed_style_sync("31")
        hist_after = thumbnail.load_style_history_sync()
        check(
            "style_history.json 손상 복구·NFC 키 통일·recent_confirmed 기록",
            recovered == {"shown_by_source": {}, "recent_confirmed": []}
            and shown_back == ["ref_05", "ref_31"]
            and hist_after["recent_confirmed"][0] == "ref_31",
            f"shown={shown_back}, recent={hist_after['recent_confirmed']}",
        )

        # 5. 제안서·Canva 프롬프트·6안/17종 시각 비교 시트 렌더링
        style = thumbnail.resolve_style("여행", style_id="ref_36")
        prop = thumbnail.build_thumbnail_proposal(
            source_path=p,
            topic="여행",
            style=style,
            title_lines=["후쿠오카 2박3일", "커플 여행 코스"],
            subtitle="동선 낭비 없는 첫날",
            badge_text="FUKUOKA",
            candidate_styles=c6_multi,
            split_source_paths=collected,
            custom_design_note="따뜻한 색감",
        )
        check(
            "1단계 제안서(needs_confirmation·6안·split_source_paths·reroll 안내)",
            prop["status"] == "needs_confirmation"
            and prop["action_required"] == "STOP_AND_ASK_USER_CONFIRMATION"
            and len(prop["candidate_styles"]) == 6
            and len(prop["split_source_paths"]) == 3
            and "reroll=True" in prop["message"],
        )
        prompt = thumbnail.build_canva_prompt(
            topic="여행",
            style=thumbnail.STYLE_BY_ID["ref_41"],
            title_lines=["을지로 먹방 4곳", "주말 데이트 코스"],
            subtitle="직접 다녀온 후기",
            badge_text="을지로",
            custom_design_note="글자는 굵게",
            split_photo_count=4,
        )
        check(
            "Canva 1080x1080 프롬프트에 스타일·분할 안내·custom_design_note·안전 여백 포함",
            "1080x1080" in prompt
            and "4장 사진" in prompt
            and "글자는 굵게" in prompt
            and "60px" in prompt,
        )

        sheet6_a = thumbnail.render_style_preview_sheet_sync(
            p, c6_multi, ["성수동 파스타", "웨이팅 꿀팁"], subtitle="주말 런치", badge_text="FOOD", extra_source_paths=collected
        )
        sheet6_b = thumbnail.render_style_preview_sheet_sync(
            p, c6_multi, ["성수동 파스타", "웨이팅 꿀팁"], subtitle="주말 런치", badge_text="FOOD", extra_source_paths=collected
        )
        sheet17 = thumbnail.render_style_preview_sheet_sync(
            p, c17_all, ["성수동 파스타"], subtitle="주말 런치", badge_text="FOOD", extra_source_paths=collected
        )
        with Image.open(sheet6_a) as im6, Image.open(sheet17) as im17:
            sz6, sz17 = im6.size, im17.size
        check(
            "시각 비교 시트 렌더링(6안 3x2 · 17종 전체 · GPS 제거 · 결정적 캐시)",
            sheet6_a.is_file()
            and sheet6_a == sheet6_b
            and sheet17.is_file()
            and sz6[0] > 1000
            and sz17[1] > sz6[1]
            and not media.has_gps(sheet6_a),
            f"6안={sz6}, 17종={sz17}",
        )

        # 5-1. badge_text="" 명시 시 style.recommended_topics[0]('국내여행') 폴백 뱃지를 그리지 않음 + 전체 29종 빈 뱃지/서브 안전 렌더링
        neutral_sq = Image.new("RGB", (480, 480), (40, 40, 40))
        ref13 = thumbnail.STYLE_BY_ID["ref_13"]
        ar, ag, ab = ref13.accent_color

        def _count_accent_px(img: Image.Image) -> int:
            pixels = getattr(img, "get_flattened_data", img.getdata)()
            return sum(
                1 for r, g, b in pixels
                if abs(r - ar) <= 12 and abs(g - ag) <= 12 and abs(b - ab) <= 12
            )

        tile_no_badge = thumbnail._render_style_tile(neutral_sq, ref13, ["노말키친 혜화"], subtitle="", badge_text="")
        tile_with_badge = thumbnail._render_style_tile(neutral_sq, ref13, ["노말키친 혜화"], subtitle="", badge_text="혜화 맛집")
        all_empty_ok = all(
            thumbnail._render_style_tile(
                neutral_sq,
                st,
                ["노말키친 혜화"],
                subtitle="",
                badge_text="",
                extra_images=[neutral_sq, neutral_sq] if st.needs_multi_photos else None,
            ).size == (480, 480)
            for st in thumbnail.ALL_STYLES
        )
        check(
            "badge_text='' 명시 시 기본 토픽('국내여행') 뱃지 미렌더링 + 35종 전체(이모지·2분할·폴라로이드 포함) 빈 뱃지/서브 무오류",
            _count_accent_px(tile_no_badge) == 0 and _count_accent_px(tile_with_badge) > 200 and all_empty_ok,
            f"no_badge_accent_px={_count_accent_px(tile_no_badge)}, with_badge_accent_px={_count_accent_px(tile_with_badge)}",
        )
        thumbnail.save_last_plan_sync(p)
        check(
            "last_plan.json 원자 저장 및 글 폴더 복원",
            thumbnail.load_last_plan_folder_sync() == p.resolve().parent,
        )

        # 6. 단일·분할(4분할/인셋) 터널용 JPEG GPS 제거 + EXIF 회전 보정 확인
        check("원본 대표·보조 이미지에 GPS EXIF 존재 확인", media.has_gps(p) and media.has_gps(sib1))
        clean_single = thumbnail.prepare_tunnel_jpeg_bytes(p)
        clean_file = root / "clean_tunnel.jpg"
        clean_file.write_bytes(clean_single)
        with Image.open(io.BytesIO(clean_single)) as clean_im:
            w, h, fmt = clean_im.size[0], clean_im.size[1], clean_im.format

        clean_split = thumbnail.prepare_tunnel_jpeg_bytes(p, extra_paths=collected, layout_mode="split_4")
        split_file = root / "clean_split.jpg"
        split_file.write_bytes(clean_split)
        with Image.open(io.BytesIO(clean_split)) as split_im:
            sw, sh, sfmt = split_im.size[0], split_im.size[1], split_im.format

        clean_inset = thumbnail.prepare_tunnel_jpeg_bytes(p, extra_paths=collected[:1], layout_mode="inset_circle")
        with Image.open(io.BytesIO(clean_inset)) as ins_im:
            iw, ih = ins_im.size

        check(
            "단일·분할(split_4)·인셋(inset_circle) 터널 JPEG: EXIF 회전 보정 및 GPS 완전 제거",
            fmt == "JPEG"
            and (w, h) == (60, 120)
            and not media.has_gps(clean_file)
            and sfmt == "JPEG"
            and sw == sh == 1600
            and not media.has_gps(split_file)
            and iw == ih == 1600,
            f"single={w}x{h}, split={sw}x{sh}, inset={iw}x{ih}",
        )

        # 7. Canva 내보내기 URL 화이트리스트 + SSRF 차단
        with patch.object(thumbnail, "_resolve_host_ips", return_value=["104.18.10.20"]):
            ok_urls = [
                "https://export-download.canva.com/DAFx123/thumb.png?token=abc",
                "https://media-public.canva-static.com/image/123.jpg",
                "https://canva.com/export/test.png",
            ]
            allowed_ok = all(thumbnail.validate_canva_export_url_sync(u) == u for u in ok_urls)
        check("Canva 공식 HTTPS 도메인(공인 IP) 허용", allowed_ok)

        bad_urls = [
            "",
            "http://export-download.canva.com/a.png",
            "file:///etc/passwd",
            "https://canva.com.evil.com/a.png",
            "https://evilcanva.com/a.png",
            "https://user:pass@export-download.canva.com/a.png",
            "https://localhost/a.png",
            "https://127.0.0.1/a.png",
            "https://169.254.169.254/latest/meta-data/",
            "https://export-download.canva.com/a.png\r\nX-Injected: 1",
        ]
        bad_rejected = True
        with patch.object(thumbnail, "_resolve_host_ips", return_value=["104.18.10.20"]):
            for u in bad_urls:
                try:
                    thumbnail.validate_canva_export_url_sync(u)
                    bad_rejected = False
                except ValueError:
                    pass
        check("비HTTPS·타 도메인·스푸핑·자격증명·CRLF·로컬 URL 전면 차단", bad_rejected)

        ssrf_ips = [
            "127.0.0.1",
            "10.0.0.5",
            "172.16.0.1",
            "192.168.1.1",
            "169.254.169.254",
            "100.64.0.1",
            "::1",
            "64:ff9b::7f00:1",
            "64:ff9b::a9fe:a9fe",
            "64:ff9b::a00:1",
            "64:ff9b::6440:1",
            "64:ff9b:1::6812:a14",
            "::ffff:127.0.0.1",
            "::ffff:169.254.169.254",
        ]
        ssrf_blocked = True
        for ip in ssrf_ips:
            with patch.object(thumbnail, "_resolve_host_ips", return_value=[ip]):
                try:
                    thumbnail.validate_canva_export_url_sync("https://export-download.canva.com/a.png")
                    ssrf_blocked = False
                except ValueError:
                    pass
        check("Canva 도메인 사설·루프백·메타데이터·CGNAT·NAT64 사설 DNS 리바인딩 SSRF 차단", ssrf_blocked)

        with patch.object(thumbnail, "_resolve_host_ips", return_value=["64:ff9b::6812:a14", "104.18.10.20"]):
            nat64_ok = (
                thumbnail.validate_canva_export_url_sync("https://export-download.canva.com/a.png")
                == "https://export-download.canva.com/a.png"
            )
        with patch.object(thumbnail, "_resolve_host_ips", return_value=["::ffff:104.18.10.20"]):
            v4mapped_ok = (
                thumbnail.validate_canva_export_url_sync("https://export-download.canva.com/a.png")
                == "https://export-download.canva.com/a.png"
            )
        check("Canva 도메인 NAT64(64:ff9b::/96)·IPv4-mapped 공인 IPv4 합성 주소 허용", nat64_ok and v4mapped_ok)

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
