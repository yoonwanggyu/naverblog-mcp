# `youtube/` — 유튜브 블로그 전략 수집·분석 (2개)

등록된 유튜브 채널의 영상을 수집·압축해 **`style/youtube_guide.md`(글 작성 요령, 부록 C)**와 **`style/youtube_issues.md`(최근 블로그 이슈)**로 정리하는 전용 폴더입니다.

## 파일 목록
- `guide.py`: 채널 관리(`channels.json`), `/videos` 탭 최신순 수집(신규 1년 백필 → 완료 시 3개월 증분), `yt-dlp` 자막 파싱, 중복 교체·오래된 순 삭제, 마크다운 결정론 렌더링
- `sync_job.py`: 미처리 영상 11편 이상일 때 실행되는 백그라운드 Map-Reduce 수집·Gemini 배치 압축 엔진 및 `digests.json`(7일 TTL 스테이징 캐시) 관리

## 분리 규칙
- 유튜브 수집·파싱·렌더링 등 **유튜브 도메인 로직**만 여기에 둡니다.
- `mcp`는 import하지 않습니다(유튜브 MCP 도구는 `tools/youtube/`에 위치).
- `tools/`에서 이 폴더를 참조할 때는 `tools/youtube/`와 혼동되지 않게 `from naver_blog_writer.youtube import ...` 절대 경로를 씁니다.
- 새 파일을 추가·이동하면 이 `README.md`도 함께 갱신합니다.
