# `tools/youtube/` — 유튜브 요령 갱신

`/sync-youtube`에서 쓰는 도구입니다. 핵심 로직은 `youtube/`에 있습니다.

## 파일
- `manage_youtube_channels.py`: 채널 조회, 추가, 삭제
- `fetch_youtube_updates.py`: 새 영상 수집
- `youtube_sync_status.py`: 백그라운드 수집 상태 확인
- `discuss_youtube_strategy.py`: 수집한 내용을 Gemini와 토의
- `save_youtube_guide_updates.py`: 고른 항목을 가이드에 저장

규칙: `.claude/rules/youtube.md`
