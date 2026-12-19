# `style/` — 블로그 글쓰기 스타일 가이드 · 유튜브 전략 · 인스타 가이드 파일 (5개)

글쓰기 시 `core/writing/style.py`가 조립해 사용하는 기본 규약, 개인 고정 규칙, 유튜브 동기화 결과 마크다운을 보관하는 폴더입니다.

## 파일 목록
- [`default.md`](./default.md): 최소 기본 글쓰기 가이드(0절 판단 우선순위, 2절 절대 규칙, `fill`·사진 배치·카메라 컷·장소·마무리 상자·협찬 규약)
- [`style_guide.md`](./style_guide.md): 사용자가 직접 관리하는 11절 개인 고정 규칙 틀(`STYLE_GUIDE_PATH`로 지정, 주석만 있으면 미부착)
- [`youtube_guide.md`](./youtube_guide.md): `/sync-youtube`로 자동 갱신되는 부록 C 유튜브 글 작성 요령(최대 20개, 글쓰기 컨텍스트에 자동 주입, `.gitignore` 제외)
- [`instagram_style.md`](./instagram_style.md): `/insta` 인스타 캐러셀·캡션 가이드(4:5 기본·디자인 5종 로테이션·글자 장 30~50%·캡션 톤·해시태그 정확히 5개 역할표·협찬 표기·성장 루틴). 블로그 글쓰기 컨텍스트에는 주입하지 않음
- [`youtube_issues.md`](./youtube_issues.md): `/sync-youtube`로 자동 갱신되는 최근 네이버 블로그 이슈·알고리즘 요약(최대 12개, 열람·보고 전용으로 글쓰기 컨텍스트 미주입, `.gitignore` 제외)

## 동기화 규칙
- `default.md` 0절 우선순위나 작성 규칙을 바꾸면 `core/writing/writing_rules.py`, `server.py` `INSTRUCTIONS`, `prompts/write.py`를 함께 동기화합니다.
- 테스트 실행 시에는 `YOUTUBE_GUIDE_DIR=<임시폴더>`로 격리해 이 폴더의 실제 `youtube_guide.md`/`youtube_issues.md`를 덮어쓰지 않습니다.
