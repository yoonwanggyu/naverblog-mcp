"""L1 단위 테스트: 썸네일 스타일 추천·문구/경로 검증·GPS/EXIF 제거·Canva 공식 도메인 및 SSRF URL 차단.

외부 네트워크·브라우저·cloudflared 프로세스 없이 수 초 안에 순수 로직과 보안 불변식을 검증합니다.
"""

from __future__ import annotations

import io
import os
import sys
import tempfile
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


def _make_jpeg_with_gps_and_orientation(path: Path) -> None:
    """가로 120×세로 60 이미지에 GPS 좌표와 Orientation=6(90도 회전) EXIF를 심어 저장합니다."""
    im = Image.new("RGB", (120, 60), (220, 140, 80))
    exif = im.getexif()
    exif[274] = 6  # Orientation: Rotate 90 CW -> transpose 시 60x120
    # PIL Exif GPS IFD (0x8825)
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

        # 1. 주제별 7종 스타일 및 추천 로직
        styles = thumbnail.list_styles()
        check("스타일 목록 7종 정의 확인", len(styles) == 7, f"{len(styles)}종")
        topic_expectations = [
            ("맛집", False, "food_label_tape"),
            ("카페", False, "cafe_minimal_frame"),
            ("여행", False, "travel_editorial"),
            ("해외여행", False, "travel_editorial"),
            ("데이트", False, "date_collage_grid"),
            ("쇼핑", False, "magazine_poster"),
            ("결혼준비", False, "wedding_soft_veil"),
            ("취업준비", False, "wedding_soft_veil"),
            ("맛집", True, "date_collage_grid"),  # 모음집 우선
            ("알수없는주제", False, "food_label_tape"),
        ]
        ok_rec = all(
            thumbnail.recommend_style(topic, is_collection=is_col).style_id == expected
            for topic, is_col, expected in topic_expectations
        )
        check("주제·모음집별 추천 스타일 매핑 정확성", ok_rec)

        # resolve_style 명시 지정 및 오류 처리
        check(
            "resolve_style 명시 스타일 오버라이드",
            thumbnail.resolve_style("맛집", style_id="magazine_poster").style_id == "magazine_poster",
        )
        bad_style_blocked = False
        try:
            thumbnail.resolve_style("맛집", style_id="nonexistent_style")
        except ValueError:
            bad_style_blocked = True
        check("resolve_style 미존재 스타일 ValueError 차단", bad_style_blocked)

        # 2. 대표 사진 경로·문구 유효성 검사
        good_img = media_dir / "cover.jpg"
        _make_jpeg_with_gps_and_orientation(good_img)
        outside_img = outside_dir / "secret.jpg"
        Image.new("RGB", (40, 40), "red").save(outside_img)
        text_file = media_dir / "note.txt"
        text_file.write_text("not an image", encoding="utf-8")

        p, lines, sub, badge = thumbnail.validate_thumbnail_inputs(
            str(good_img),
            ["  성수동 파스타  ", "웨이팅 꿀팁"],
            subtitle="  주말 런치 후기  ",
            badge_text=" FOOD ",
        )
        check(
            "정상 이미지·문구 공백 정리 통과",
            p == good_img.resolve() and lines == ["성수동 파스타", "웨이팅 꿀팁"] and sub == "주말 런치 후기" and badge == "FOOD",
        )

        # 허용 폴더 밖 이미지 차단
        outside_blocked = False
        try:
            thumbnail.validate_thumbnail_inputs(str(outside_img), ["테스트"])
        except media.MediaAccessError:
            outside_blocked = True
        check("MEDIA_ROOTS 외부 대표 이미지 MediaAccessError 차단", outside_blocked)

        # 비이미지·빈 문구·3줄·글자수 초과 차단
        invalid_cases = [
            (str(text_file), ["테스트"], "", ""),
            (str(good_img), [], "", ""),
            (str(good_img), ["1줄", "2줄", "3줄"], "", ""),
            (str(good_img), ["가" * 25], "", ""),
            (str(good_img), ["정상"], "나" * 41, ""),
            (str(good_img), ["정상"], "", "다" * 19),
        ]
        all_rejected = True
        for sp, tl, sb, bg in invalid_cases:
            try:
                thumbnail.validate_thumbnail_inputs(sp, tl, sb, bg)
                all_rejected = False
            except ValueError:
                pass
        check("비이미지·빈 문구·줄수/글자수 초과 입력 차단", all_rejected)

        # 3. 제안서 및 Canva 프롬프트 생성 확인
        style = thumbnail.resolve_style("여행")
        prop = thumbnail.build_thumbnail_proposal(
            source_path=good_img,
            topic="여행",
            style=style,
            title_lines=["후쿠오카 2박3일", "커플 여행 코스"],
            subtitle="동선 낭비 없는 첫날",
            badge_text="FUKUOKA",
        )
        check(
            "1단계 제안서(needs_confirmation·STOP_AND_ASK_USER_CONFIRMATION·대안 6종)",
            prop["status"] == "needs_confirmation"
            and prop["action_required"] == "STOP_AND_ASK_USER_CONFIRMATION"
            and len(prop["alternative_styles"]) == 6
            and "FUKUOKA" in prop["message"],
        )
        prompt = thumbnail.build_canva_prompt(
            topic="여행",
            style=style,
            title_lines=["후쿠오카 2박3일", "커플 여행 코스"],
            subtitle="동선 낭비 없는 첫날",
            badge_text="FUKUOKA",
        )
        check(
            "Canva 1080x1080 프롬프트에 스타일·문구·안전 여백 포함",
            "1080x1080" in prompt and "후쿠오카 2박3일" in prompt and "FUKUOKA" in prompt and "60px" in prompt,
        )

        # 3-1. 추천 3종·전체 7종 시각 비교 시트 렌더링(GPS 없음·결정적 캐시 해시) 및 last_plan.json 영구 저장
        trio = thumbnail.recommend_style_candidates("맛집")
        all7 = thumbnail.recommend_style_candidates("맛집", show_all=True)
        check(
            "recommend_style_candidates: 기본 3종·show_all=True 7종(1순위 추천 우선)",
            len(trio) == 3
            and len({s.style_id for s in trio}) == 3
            and trio[0].style_id == "food_label_tape"
            and len(all7) == 7
            and all7[0].style_id == "food_label_tape",
        )
        sheet3_a = thumbnail.render_style_preview_sheet_sync(
            good_img, trio, ["성수동 파스타", "웨이팅 꿀팁"], subtitle="주말 런치", badge_text="FOOD"
        )
        sheet3_b = thumbnail.render_style_preview_sheet_sync(
            good_img, trio, ["성수동 파스타", "웨이팅 꿀팁"], subtitle="주말 런치", badge_text="FOOD"
        )
        sheet7 = thumbnail.render_style_preview_sheet_sync(
            good_img, all7, ["성수동 파스타"], subtitle="주말 런치", badge_text="FOOD"
        )
        with Image.open(sheet3_a) as im3, Image.open(sheet7) as im7:
            sz3, sz7 = im3.size, im7.size
        check(
            "시각 비교 시트 렌더링(3종·7종 JPEG·GPS 제거·동일 입력 결정적 경로 덮어쓰기)",
            sheet3_a.is_file()
            and sheet3_a == sheet3_b
            and sheet7.is_file()
            and sz3[0] > 1000
            and sz7[1] > sz3[1]
            and not media.has_gps(sheet3_a),
            f"3종={sz3}, 7종={sz7}",
        )
        thumbnail.save_last_plan_sync(good_img)
        check(
            "last_plan.json 원자 저장 및 글 폴더 복원",
            thumbnail.load_last_plan_folder_sync() == good_img.resolve().parent,
        )

        # 4. 일회용 업로드용 JPEG GPS 제거 + EXIF 회전 보정 확인
        check("원본 테스트 이미지에 GPS EXIF 존재 확인", media.has_gps(good_img))
        clean_bytes = thumbnail.prepare_tunnel_jpeg_bytes(good_img)
        clean_file = root / "clean_tunnel.jpg"
        clean_file.write_bytes(clean_bytes)
        with Image.open(io.BytesIO(clean_bytes)) as clean_im:
            w, h = clean_im.size
            fmt = clean_im.format
        check(
            "터널용 JPEG 변환 시 GPS 완전 제거 및 EXIF 회전 보정(120x60 → 60x120)",
            fmt == "JPEG" and (w, h) == (60, 120) and not media.has_gps(clean_file),
            f"format={fmt}, size={w}x{h}, has_gps={media.has_gps(clean_file)}",
        )

        # 5. Canva 내보내기 URL 화이트리스트 + SSRF 차단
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

        # Canva 도메인이 사설/루프백/메타데이터 IP로 리바인딩될 때 SSRF 차단
        ssrf_ips = ["127.0.0.1", "10.0.0.5", "172.16.0.1", "192.168.1.1", "169.254.169.254", "::1"]
        ssrf_blocked = True
        for ip in ssrf_ips:
            with patch.object(thumbnail, "_resolve_host_ips", return_value=[ip]):
                try:
                    thumbnail.validate_canva_export_url_sync("https://export-download.canva.com/a.png")
                    ssrf_blocked = False
                except ValueError:
                    pass
        check("Canva 도메인 사설·루프백·메타데이터 DNS 리바인딩 SSRF 차단", ssrf_blocked)

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
