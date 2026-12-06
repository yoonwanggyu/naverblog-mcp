# `tools/youtube/` — 유튜브 블로그 전략 동기화 MCP 도구 (5개)

`/sync-youtube` 워크플로에서 등록된 유튜브 채널의 블로그 운영·수익화 영상을 수집·토의·선별해 `style/youtube_guide.md`(부록 C)와 `style/youtube_issues.md`를 갱신하는 MCP 도구 폴더입니다.

## 파일 목록 (파일 1개 = 도구 1개)
- `manage_youtube_channels.py`: 수집 대상 유튜브 채널 조회·추가·삭제(`NBW_HOME/youtube/channels.json`)
- `fetch_youtube_updates.py`: 미처리 신규 영상 수집(10편 이하 `direct` 모드 / 11편 이상 백그라운드 Map-Reduce 잡 자동 전환)
- `youtube_sync_status.py`: 백그라운드 유튜브 Map-Reduce 수집·압축 잡(`ytsync_...`) 진행 상태 및 결과 조회
- `discuss_youtube_strategy.py`: 수집된 유튜브 요약 항목을 두고 Claude ↔ Gemini 수익화 전문가 토의(최대 3라운드)
- `save_youtube_guide_updates.py`: 최종 선별 항목을 검증·원자적 저장하고 `style/youtube_guide.md`(최대 20개)·`style/youtube_issues.md`(최대 12개) 렌더링

## 이 폴더만의 규칙
- `tools/youtube/` 내부에서 유튜브 도메인 로직을 import할 때는 자신과 이름이 겹치지 않도록 반드시 절대 import(`from naver_blog_writer.youtube import ...`)를 사용합니다.
- 글쓰기 도중에는 이 폴더의 도구를 자동 호출하지 않고 `/sync-youtube` 예약·수동 명령에서만 실행합니다.
- 도구 추가·변경 시 `tools/__init__.py`와 상위 [`tools/README.md`](../README.md)를 함께 갱신합니다.
