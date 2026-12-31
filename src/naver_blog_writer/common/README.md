# `common/` — 함께 쓰는 유틸

두 기능 이상이 쓰는 코드를 모아 중복을 막는 폴더입니다. 위쪽 폴더(`core/`, `youtube/`, `tools/`, `prompts/`)를 import하지 않습니다.

## 파일
- `agy_acp.py`: Gemini(`agy acp`) 호출. 글쓰기, 토의, 유튜브 압축이 함께 씀
- `media.py`: 사진·영상 경로 허용 검사(`check_allowed`), 촬영 시각, 카메라 컷 분류, 축소와 GPS 제거
- `folders.py`: Google Drive 사진 폴더 찾기와 확인 질문
- `dates.py`: 폴더 이름과 입력에서 날짜 읽기
- `notes.py`: 웹 리서치 노트 저장, 불러오기, 30일 만료
- `telemetry.py`: 토큰 사용량 기록과 요약
- `net_guard.py`: 외부 주소 안전 검사와 안전한 다운로드

규칙: `.claude/rules/src.md`
