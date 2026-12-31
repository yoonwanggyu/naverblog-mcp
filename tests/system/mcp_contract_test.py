"""L3 시스템 무결성 테스트: MCP 도구 계약·지침·구조·보안 불변식 자동 검증.

단위/Mock 테스트가 통과해도 LLM(Claude Desktop)이 도구 설명을 오해하거나
문서·지침·폴더 구조가 어긋나면 실환경에서 실패합니다. 이 테스트는 그 계약을 검증합니다.

    uv run python tests/system/mcp_contract_test.py
"""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC = REPO_ROOT / "src" / "naver_blog_writer"
os.environ["NBW_NO_DOTENV"] = "1"
sys.path.insert(0, str(REPO_ROOT / "src"))

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail else ""))


def _run_hook(name: str, tool_input: dict, root: Path = REPO_ROOT, cwd: Path | None = None) -> tuple[int, str]:
    """Claude Code처럼 stdin JSON을 넘겨 hook을 실제 프로세스로 실행합니다."""
    done = subprocess.run(
        [sys.executable, str(REPO_ROOT / ".claude" / "hooks" / name)],
        input=json.dumps({"tool_input": tool_input, "cwd": str(cwd or root)}),
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(root)},
        capture_output=True,
        text=True,
        timeout=30,
    )
    return done.returncode, done.stderr + done.stdout


def main() -> int:
    from naver_blog_writer import prompts as prompts_pkg
    from naver_blog_writer import server
    from naver_blog_writer import tools as tools_pkg
    from naver_blog_writer.core.analysis import sponsor_banner
    from naver_blog_writer.core.editor import browser, selectors
    from naver_blog_writer.core.writing import editorial_council, thumbnail, writing_packet, writing_rules
    from naver_blog_writer.prompts import write as write_prompt
    from naver_blog_writer.tools.blog import (
        discover_thumbnail_refs,
        fetch_sponsor_banner,
        import_canva_thumbnail,
        my_post_links,
        plan_thumbnail,
        search_keywords,
        search_keywords_status,
        write_post,
    )
    from naver_blog_writer.tools.writing import discuss_post_plan, prepare_writing_packet

    # 1. MCP 배너 계약 무결성: LLM이 banner_ref를 '로컬 파일 업로드'로 오해하지 않도록 명시되어야 함
    banner_ref_desc = (write_post.Block.model_fields["banner_ref"].description or "")
    write_post_doc = write_post.write_post.__doc__ or ""
    fetch_banner_doc = fetch_sponsor_banner.fetch_sponsor_banner.__doc__ or ""
    instructions = server.INSTRUCTIONS
    prompt_text = write_prompt.write()

    check(
        "계약 1: write_post Block.banner_ref 설명에 클립보드 붙여넣기·외부 추적 URL 유지 명시",
        ("클립보드" in banner_ref_desc or "clipboard_paste" in banner_ref_desc)
        and ("추적" in banner_ref_desc or "원본" in banner_ref_desc)
        and ("파일" in banner_ref_desc or "업로드" in banner_ref_desc),
        banner_ref_desc[:120],
    )
    check(
        "계약 2: write_post docstring에 banner_ref(외부 URL 유지 붙여넣기) vs path(로컬 업로드) 구분 명시",
        ("banner_ref" in write_post_doc)
        and ("클립보드" in write_post_doc or "clipboard_paste" in write_post_doc)
        and ("추적" in write_post_doc or "원본" in write_post_doc),
        "write_post.__doc__ 점검",
    )
    check(
        "계약 3: fetch_sponsor_banner docstring에 외부 추적 URL 유지 붙여넣기 동작 명시",
        ("클립보드" in fetch_banner_doc or "clipboard_paste" in fetch_banner_doc)
        and ("추적" in fetch_banner_doc or "원본" in fetch_banner_doc),
        "fetch_sponsor_banner.__doc__ 점검",
    )
    check(
        "계약 4: server.INSTRUCTIONS에 banner_ref 외부 URL 유지 및 타 브라우저 우회 금지 명시",
        ("다른 브라우저" in instructions)
        and ("클립보드" in instructions or "원본" in instructions)
        and ("추적" in instructions or "img src" in instructions),
        "server.INSTRUCTIONS 점검",
    )
    check(
        "계약 5: /write 프롬프트에 banner_ref 외부 추적 URL 유지 명시",
        ("banner_ref" in prompt_text)
        and ("클립보드" in prompt_text or "추적" in prompt_text or "원본" in prompt_text),
        "prompts/write.py 점검",
    )
    check(
        "계약 5-1: 미사용 초대권(voucher_unused · STOP_AND_WAIT_FOR_USER_ACTION) 2단계 확인 계약 동기화",
        ("voucher_unused" in fetch_banner_doc and "STOP_AND_WAIT_FOR_USER_ACTION" in fetch_banner_doc)
        and ("voucher_unused" in instructions and "STOP_AND_WAIT_FOR_USER_ACTION" in instructions)
        and ("voucher_unused" in prompt_text and "STOP_AND_WAIT_FOR_USER_ACTION" in prompt_text),
        "fetch_sponsor_banner.__doc__ · INSTRUCTIONS · /write 동기화 점검",
    )

    # 2. 전체 40개 MCP 도구 & 4개 프롬프트 등록·규약 일치
    tool_files = sorted(p for p in (SRC / "tools").rglob("*.py") if p.name != "__init__.py")
    reg_names = [m.__name__.split(".")[-1] for m in tools_pkg.TOOLS]
    check(
        "계약 6: 40개 도구 파일·함수명·ANNOTATIONS·TOOLS 등록 1:1 일치",
        len(tool_files) == 40
        and len(reg_names) == 40
        and set(reg_names) == {p.stem for p in tool_files}
        and all(hasattr(m, "ANNOTATIONS") and callable(getattr(m, m.__name__.split(".")[-1], None)) for m in tools_pkg.TOOLS),
        f"files={len(tool_files)}, reg={len(reg_names)}",
    )
    check(
        "계약 7: 슬래시 프롬프트 4종 등록 일치",
        len(prompts_pkg.PROMPTS) == 4,
        str([m.__name__ for m in prompts_pkg.PROMPTS]),
    )

    # 2-1. Canva MCP 대표 썸네일 계약 무결성
    plan_thumb_doc = plan_thumbnail.plan_thumbnail.__doc__ or ""
    discover_ref_doc = discover_thumbnail_refs.discover_thumbnail_refs.__doc__ or ""
    import_thumb_doc = import_canva_thumbnail.import_canva_thumbnail.__doc__ or ""
    default_style_md = (REPO_ROOT / "style" / "default.md").read_text(encoding="utf-8")
    check(
        "계약 8: plan_thumbnail docstring에 반반 6안·복수 선택·개별 에셋·discover_thumbnail_refs·split_source_paths·최종 검토 명시",
        ("user_confirmed=False" in plan_thumb_doc)
        and ("STOP_AND_ASK_USER_CONFIRMATION" in plan_thumb_doc)
        and ("비교 시트" in plan_thumb_doc and "미리보기" in plan_thumb_doc)
        and ("6안" in plan_thumb_doc and "reroll=True" in plan_thumb_doc and "discover_thumbnail_refs" in plan_thumb_doc)
        and ("split_source_paths" in plan_thumb_doc and "extra_source_paths" in plan_thumb_doc and "upload_assets" in plan_thumb_doc)
        and ("로그인" in plan_thumb_doc and "커넥터" in plan_thumb_doc)
        and ("캔바 완료" in plan_thumb_doc and "user_approved_final=True" in plan_thumb_doc),
        "plan_thumbnail.__doc__ 점검",
    )
    check(
        "계약 8-1: discover_thumbnail_refs docstring에 SERP 10개·'썸네일 예시' 저장·512px 분석·reference_image_path·READ_OTHER_BLOGS 명시",
        ("10개" in discover_ref_doc and "썸네일 예시" in discover_ref_doc and "512px" in discover_ref_doc
         and "reference_image_path" in discover_ref_doc and "READ_OTHER_BLOGS=false" in discover_ref_doc),
        "discover_thumbnail_refs.__doc__ 점검",
    )
    check(
        "계약 9: import_canva_thumbnail docstring에 최종 검토 게이트(user_approved_final)·썸네일/ 저장·SSRF 차단 명시",
        ("user_approved_final=False" in import_thumb_doc)
        and ("STOP_AND_WAIT_FOR_CANVA_REVIEW" in import_thumb_doc)
        and ("썸네일/" in import_thumb_doc)
        and ("canva.com" in import_thumb_doc)
        and ("SSRF" in import_thumb_doc)
        and ("write_post" in import_thumb_doc and "image" in import_thumb_doc),
        "import_canva_thumbnail.__doc__ 점검",
    )
    check(
        "계약 10: server.INSTRUCTIONS·/write·style/default.md에 반반 6안·discover_thumbnail_refs·개별 에셋·최종 검토·썸네일/ 저장 동기화",
        ("plan_thumbnail" in instructions and "discover_thumbnail_refs" in instructions and "import_canva_thumbnail" in instructions
         and "Canva MCP" in instructions and "Artifacts" in instructions and "user_approved_final=true" in instructions
         and "썸네일/" in instructions and "썸네일 예시" in instructions and "6안" in instructions and "reroll=true" in instructions
         and "extra_source_paths" in instructions)
        and ("plan_thumbnail" in prompt_text and "discover_thumbnail_refs" in prompt_text and "import_canva_thumbnail" in prompt_text
             and "user_approved_final=true" in prompt_text and "썸네일/" in prompt_text and "썸네일 예시" in prompt_text
             and "6안" in prompt_text and "reroll=true" in prompt_text and "extra_source_paths" in prompt_text)
        and ("plan_thumbnail" in default_style_md and "discover_thumbnail_refs" in default_style_md
             and "import_canva_thumbnail" in default_style_md and "user_approved_final=true" in default_style_md
             and "썸네일/" in default_style_md and "6안" in default_style_md and "reroll=true" in default_style_md),
        "INSTRUCTIONS · /write · default.md 동기화 점검",
    )

    # 2-2. 하단 같은 카테고리 내 글 추천 링크 계약 무결성
    mpl_doc = my_post_links.my_post_links.__doc__ or ""
    link_block_desc = write_post.Block.model_fields["type"].description or ""
    copy_rules = writing_rules.COPY_RULES
    check(
        "계약 11: my_post_links·write_post·INSTRUCTIONS·/write·COPY_RULES·default.md에 같은 카테고리 1개·0건 생략·하단 순서 동기화",
        ("같은 카테고리" in mpl_doc and "0건" in mpl_doc and "intro_text" in mpl_doc and "요청했을 때만" not in mpl_doc)
        and ("같은 카테고리" in link_block_desc and "사용자가 요청할 때만" not in link_block_desc)
        and ("같은 카테고리" in instructions and "intro_text" in instructions)
        and ("같은 카테고리" in prompt_text and "intro_text" in prompt_text)
        and ("같은 카테고리" in copy_rules and "intro_text" in copy_rules)
        and ("같은 카테고리" in default_style_md and "‼️☝️잠깐!☝️‼️" in default_style_md),
        "하단 추천 링크 6개 계약 지점 동기화 점검",
    )

    # 2-3. 네이버 키워드·AI 브리핑 사전 검색 및 초안/추천문구 고도화 계약 무결성
    sk_doc = search_keywords.search_keywords.__doc__ or ""
    sk_st_doc = search_keywords_status.search_keywords_status.__doc__ or ""
    priorities_txt = writing_rules.PRIORITIES
    check(
        "계약 12: search_keywords(10~15개·AI 브리핑·블로그 탭 10개·휴식·차단 중단)·0절 최우선순위·캡션 금지·fill 3역할 동기화",
        ("10개" in sk_doc and "15개" in sk_doc and "AI 브리핑" in sk_doc and "search_keywords_status" in sk_doc and "READ_OTHER_BLOGS=false" in sk_doc)
        and ("wait_seconds" in sk_st_doc and "search_id" in sk_st_doc)
        and ("search_keywords" in instructions and "search_keywords_status" in instructions)
        and ("search_keywords" in prompt_text and "search_keywords_status" in prompt_text)
        and ("search_keywords" in priorities_txt and "search_keywords" in copy_rules)
        and ("search_keywords" in default_style_md and "사진 캡션" in default_style_md and "AI 인용·키워드 결합 완결형" in default_style_md),
        "search_keywords · INSTRUCTIONS · /write · writing_rules · default.md 동기화 점검",
    )
    disc_doc = discuss_post_plan.discuss_post_plan.__doc__ or ""
    prep_doc = prepare_writing_packet.prepare_writing_packet.__doc__ or ""
    check(
        "계약 12-1: search_keywords 보고·비협찬 실경험 되묻기·협찬(is_sponsored) 순수 키워드 조합 이원화 스키마·지침 동기화",
        ("is_sponsored" in editorial_council.DiscussionProposal.model_fields)
        and ("is_sponsored" in writing_packet.Brief.model_fields)
        and ("is_sponsored=True" in disc_doc and "is_sponsored=True" in prep_doc)
        and ("report_markdown" in sk_doc and "report_markdown" in sk_st_doc and "되물" in sk_doc)
        and ("report_markdown" in instructions and "되물" in instructions and "is_sponsored=True" in instructions)
        and ("report_markdown" in prompt_text and "되물" in prompt_text and "is_sponsored=True" in prompt_text)
        and ("sponsored_keywords" in copy_rules and "organic_hook" in copy_rules)
        and ("sponsored_keywords" in default_style_md and "organic_hook" in default_style_md),
        "is_sponsored 스키마 · tools/writing · search_keywords · INSTRUCTIONS · /write · writing_rules · default.md 동기화 점검",
    )

    # 3. 보안·절대 규칙 불변식 검증
    check(
        "불변식 1: 발행 버튼 이중 차단 셀렉터·가드 스크립트 유지",
        len(selectors.PUBLISH_BLOCKLIST) >= 3
        and "publish_btn" in " ".join(selectors.PUBLISH_BLOCKLIST)
        and "seOnePublishBtn" in " ".join(selectors.PUBLISH_BLOCKLIST)
        and "__nbwGuard" in browser.publish_guard_js(),
    )
    check(
        "불변식 2: 소셜 세션 쿠키 영구화에서 네이버·소셜 제공자 도메인 차단 유지",
        {"naver.com", "kakao.com", "google.com", "apple.com"}.issubset(browser._NEVER_PROMOTE_DOMAINS),
    )
    external_rules = (REPO_ROOT / ".claude" / "rules" / "external-content.md").read_text(encoding="utf-8")
    check(
        "불변식 2-1: Canva 썸네일 공식 도메인 화이트리스트·일회용 터널 TTL/GET 제한 및 rules 수치 일치",
        "canva.com" in thumbnail.ALLOWED_CANVA_BASE_DOMAINS
        and all("*" not in d for d in thumbnail.ALLOWED_CANVA_BASE_DOMAINS)
        and 10 <= thumbnail.TUNNEL_TTL_SEC <= 180
        and 1 <= thumbnail.TUNNEL_MAX_GETS <= 6
        and f"{thumbnail.TUNNEL_TTL_SEC}초/경로별 최대 {thumbnail.TUNNEL_MAX_GETS}회 GET" in external_rules,
        f"domains={sorted(thumbnail.ALLOWED_CANVA_BASE_DOMAINS)}, ttl={thumbnail.TUNNEL_TTL_SEC}, gets={thumbnail.TUNNEL_MAX_GETS}",
    )
    nat64_allow = ("222.239.248.179", "64:ff9b::deef:f8b3", "::ffff:222.239.248.179", "2606:4700:4700::1111")
    nat64_deny = (
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "100.64.0.1",
        "64:ff9b::7f00:1",
        "64:ff9b::a9fe:a9fe",
        "64:ff9b::a00:1",
        "64:ff9b::6440:1",
        "64:ff9b:1::deef:f8b3",
        "::ffff:127.0.0.1",
        "::ffff:169.254.169.254",
        "::1",
    )
    check(
        "불변식 2-2: sponsor_banner·thumbnail SSRF IP 가드의 NAT64/IPv4-mapped 공인 허용 및 사설·메타데이터·CGNAT 차단 일치",
        all(not sponsor_banner._is_forbidden_ip(ip) and not thumbnail._is_forbidden_ip(ip) for ip in nat64_allow)
        and all(sponsor_banner._is_forbidden_ip(ip) and thumbnail._is_forbidden_ip(ip) for ip in nat64_deny),
    )

    # print() 금지 및 계층 분리 AST 검증
    print_violations: list[str] = []
    layer_violations: list[str] = []
    for py in sorted(SRC.rglob("*.py")):
        rel = py.relative_to(SRC)
        top_pkg = rel.parts[0] if len(rel.parts) > 1 else ""
        tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print":
                if str(rel) != "login_cli.py":
                    print_violations.append(f"{rel}:{node.lineno}")
            if isinstance(node, ast.Import):
                for a in node.names:
                    if top_pkg in ("common", "youtube", "core") and (a.name == "mcp" or a.name.startswith("mcp.")):
                        layer_violations.append(f"{rel}:{node.lineno}->{a.name}")
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if top_pkg in ("common", "youtube", "core") and (mod == "mcp" or mod.startswith("mcp.")):
                    layer_violations.append(f"{rel}:{node.lineno}->{mod}")
                if top_pkg == "common" and (set(mod.split(".")) & {"core", "youtube", "tools", "prompts", "mcp"}):
                    layer_violations.append(f"{rel}:{node.lineno}->{mod}")
    check("불변식 3: src/ 내 print() 금지(login_cli.py 제외)", not print_violations, str(print_violations))
    check("불변식 4: common/·core/·youtube/ 계층 및 mcp 격리 유지", not layer_violations, str(layer_violations))

    # 4. 문서·폴더 README.md 커버리지 및 테스트 문서 연결 검증
    skip_dirs = {".git", ".venv", "__pycache__", ".ruff_cache", ".pytest_cache"}
    missing_readmes: list[str] = []
    for dirpath, dirnames, _filenames in os.walk(REPO_ROOT):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        p = Path(dirpath)
        if p == REPO_ROOT / ".claude":
            dirnames[:] = []  # 하위 폴더 형식은 Claude Code가 정하므로 .claude/README.md 하나로 설명한다.
        if not (p / "README.md").is_file():
            missing_readmes.append(str(p.relative_to(REPO_ROOT)))
    check("구조 1: 전체 저장소 모든 폴더에 README.md 존재", not missing_readmes, str(missing_readmes))

    claude_md = (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    check(
        "구조 2: CLAUDE.md에 /integrity 절차 및 latest_report.md 연결",
        ".claude/skills/integrity/SKILL.md" in claude_md
        and "latest_report.md" in claude_md
        and (REPO_ROOT / ".claude" / "skills" / "integrity" / "SKILL.md").is_file(),
    )
    sys.path.insert(0, str(REPO_ROOT / "tests"))
    import run_integrity

    mismatched: dict[str, list[str]] = {}
    for layer in ("unit", "integration", "system"):
        folder = REPO_ROOT / "tests" / layer
        on_disk = {p.name for p in folder.glob("*.py") if p.name != "__init__.py"}
        in_runner = {Path(s.rel_path).name for s in run_integrity.SUITES if s.layer == layer}
        in_readme = set(re.findall(r"^- `(\w+\.py)`", (folder / "README.md").read_text(encoding="utf-8"), re.M))
        if diff := (on_disk ^ in_runner) | (on_disk ^ in_readme):
            mismatched[layer] = sorted(diff)
    check("구조 2-1: 테스트 파일·실행 목록·폴더 README 목록이 서로 일치", not mismatched, str(mismatched or ""))

    stale: dict[str, list[str]] = {}
    for folder in sorted({p.parent for p in SRC.rglob("*.py")}):
        on_disk = {p.name for p in folder.glob("*.py") if p.name != "__init__.py"}
        in_readme = set(re.findall(r"^- `(\w+\.py)`", (folder / "README.md").read_text(encoding="utf-8"), re.M))
        if diff := on_disk ^ in_readme:
            stale[str(folder.relative_to(SRC))] = sorted(diff)
    check("구조 2-2: src 폴더 README의 파일 목록이 실제 파일과 일치", not stale, str(stale or ""))

    # 5. Claude Code 작업 환경(.claude/) 검증
    dead_paths: list[str] = []
    for rule in sorted((REPO_ROOT / ".claude" / "rules").glob("*.md")):
        globs = re.findall(r'^  - "(.+)"$', rule.read_text(encoding="utf-8").split("\n---", 1)[0], re.M)
        for g in globs or ["paths 없음"]:
            # git에 올리지 않는 생성 파일은 새로 클론한 저장소에 없으므로 .gitignore에 있으면 통과시킨다.
            ignored = subprocess.run(["git", "check-ignore", "-q", g], cwd=REPO_ROOT, check=False).returncode == 0
            if not ignored and not any(REPO_ROOT.glob(g)):
                dead_paths.append(f"{rule.name}: {g}")
    check("구조 2-3: .claude/rules의 paths가 모두 실제 파일이나 생성 파일을 가리킴", not dead_paths, str(dead_paths or ""))
    claude_dir = REPO_ROOT / ".claude"
    hook_settings = json.loads((claude_dir / "settings.json").read_text(encoding="utf-8"))["hooks"]
    commands = [h["command"] for groups in hook_settings.values() for g in groups for h in g["hooks"]]
    hook_names = sorted(p.name for p in (claude_dir / "hooks").glob("*.py"))
    check(
        "구조 3: .claude hook 스크립트가 settings.json에 모두 등록됨",
        bool(hook_names) and all(any(f"/.claude/hooks/{n}" in c for c in commands) for n in hook_names),
        str(hook_names),
    )
    blocked = [
        {"command": "cat .env"},
        {"command": "A=`cat .env`"},
        {"command": "echo A=1 >> .env"},
        {"command": "python3 -c \"open('.env')\""},
        {"command": "ls ~/.naver-blog-writer/browser-profile"},
        {"file_path": str(REPO_ROOT / ".env")},
    ]
    allowed = [
        {"command": "git status"},
        {"command": "cat .env.example"},
        {"command": r"grep -n '\.env' CLAUDE.md"},
        {"file_path": str(REPO_ROOT / "CLAUDE.md")},
    ]
    wrong = [i for i in blocked if _run_hook("guard_secrets.py", i)[0] != 2]
    wrong += [i for i in allowed if _run_hook("guard_secrets.py", i)[0] != 0]
    check("구조 3-1: 비밀 파일 hook이 .env·로그인 프로필은 막고 일반 작업은 통과", not wrong, str(wrong or ""))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        (root / "src").mkdir()
        bad, good, cli = (root / "src" / n for n in ("bad.py", "good.py", "login_cli.py"))
        bad.write_text('import os\n\nprint("x")\n', encoding="utf-8")
        good.write_text("x = 1\n", encoding="utf-8")
        cli.write_text('print("x")\n', encoding="utf-8")
        codes = [_run_hook("check_python.py", {"file_path": str(f)}, root) for f in (bad, good, cli)]
    check(
        "구조 3-2: 파이썬 검사 hook이 src print()·미사용 import(ruff)를 지적하고 정상 파일·login_cli.py는 통과",
        [c for c, _ in codes] == [2, 0, 0] and "src/bad.py:3 print()" in codes[0][1] and "F401" in codes[0][1],
        str([c for c, _ in codes]),
    )
    sys.path.insert(0, str(claude_dir / "skills" / "peer-review" / "scripts"))
    import review_record

    with tempfile.TemporaryDirectory() as tmp:
        root, other = Path(tmp).resolve() / "repo", Path(tmp).resolve() / "other"
        for repo in (root, other):
            repo.mkdir()
            (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
            (repo / "README.md").write_text("v1\n", encoding="utf-8")
            for git_args in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "i"]):
                subprocess.run(["git", *git_args], cwd=repo, check=True)

        def asks(command: str = "git commit -m x", cwd: Path | None = None) -> bool:
            code, out = _run_hook("check_review.py", {"command": command}, root, cwd)
            assert code == 0, out
            return bool(out) and json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "ask"

        def review(verdict: str) -> None:
            review_record.save(root, review_record.changed_files(root), verdict)

        got: dict[str, bool] = {"변경 없음": not asks()}
        (root / "app.py").write_text("x = 2\n", encoding="utf-8")
        got["리뷰 전 커밋은 물음"] = asks()
        commits = ["git add -A && git commit -m x", f'git -C "{root}" commit -m x', "git -c a.b=c --no-pager commit", "cd . ; git commit",
                   'git -c user.name="A B" commit -m x', "git --git-dir .git commit -m x", 'GIT_AUTHOR_DATE="a b" git commit -m x',
                   "if true; then git commit -m x; fi", "{ git commit -m x; }", "env X=1 git commit", "/usr/bin/git commit", "git \\\n commit -m x"]
        got["커밋 명령 변형"] = all(asks(c) for c in commits)
        got["커밋이 아닌 명령"] = not any(asks(c) for c in ('echo "git commit"', "git commit-tree HEAD", "git log --grep commit", "git status"))
        got["다른 저장소"] = not asks(cwd=other)
        review("REVISE")
        got["수정 요구로 끝난 리뷰는 물음"] = asks()
        review("APPROVE")
        got["승인 뒤 통과"] = not asks()
        subprocess.run(["git", "add", "app.py"], cwd=root, check=True)
        (root / "app.py").write_text("x = 3\n", encoding="utf-8")
        review("APPROVE")
        got["스테이징한 내용이 리뷰한 파일과 다르면 물음"] = asks() and not asks("git add -A && git commit -m x") and not asks("git commit -am x")
        got["다른 파일만 add하면 스테이징한 내용을 계속 확인"] = asks("git add README.md && git commit -m x")
        subprocess.run(["git", "reset", "-q"], cwd=root, check=True)
        (root / "README.md").write_text("v2\n", encoding="utf-8")
        got["README 변경은 통과"] = not asks()
        (root / "new.py").write_text("y = 1\n", encoding="utf-8")
        got["리뷰 뒤 새 파일은 물음"] = asks()
        (root / "new.py").unlink()
        (root / "app.py").unlink()
        got["리뷰 뒤 삭제는 물음"] = asks()
        review("REVISE")
        (root / "app.py").write_text("x = 1\n", encoding="utf-8")
        got["예전 REVISE가 남아도 README만 바뀌면 통과"] = not asks()
    check("구조 3-4: 커밋 전 hook이 리뷰받지 않은 변경만 물음", all(got.values()), str([k for k, ok in got.items() if not ok]))
    head = (claude_dir / "agents" / "reviewer.md").read_text(encoding="utf-8").split("\n---", 1)[0].splitlines()
    review_events = {e for e, groups in hook_settings.items() for g in groups for h in g["hooks"] if "review_agent.py" in h["command"]}
    check(
        "구조 3-5: 리뷰어는 읽기 전용 Opus 5.6 medium이고 호출 전·종료 후 hook이 연결됨",
        {"name: reviewer", "tools: Read, Grep, Glob", "model: claude-opus-5-6", "effort: medium"} <= set(head)
        and review_events == {"PreToolUse", "SubagentStart", "SubagentStop"},
        str(head),
    )
    headers = list(claude_dir.glob("skills/*/SKILL.md"))
    bad_headers = [
        str(p.relative_to(REPO_ROOT))
        for p in headers
        if not (t := p.read_text(encoding="utf-8")).startswith("---\nname: ") or "\ndescription: " not in t.split("\n---", 1)[0]
    ]
    check("구조 3-3: skill에 name·description 존재", len(headers) >= 2 and not bad_headers, str(bad_headers or ""))

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
