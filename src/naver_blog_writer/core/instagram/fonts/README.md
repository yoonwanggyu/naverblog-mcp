# `core/instagram/fonts/` — 인스타 렌더 번들 폰트

`render.py`가 가상 호스트(`https://nbw-render.invalid/fonts/...`)로 메모리에서 제공하는 웹폰트입니다. 외부 폰트 CDN 요청 없이 같은 결과가 나오도록 레포에 포함합니다.

## 파일 목록
- `Pretendard-Regular.woff2`, `Pretendard-SemiBold.woff2`, `Pretendard-Bold.woff2`: 본문·제목 산세리프
- `LICENSE-Pretendard.txt`: SIL Open Font License 1.1 원문(재배포 시 함께 유지)

## 규칙
- 명조(나눔명조·AppleMyungjo)와 손글씨(나눔손글씨 펜)는 macOS 시스템 폰트를 `local()`로 쓰므로 여기 두지 않습니다.
- 새 폰트는 재배포 가능한 라이선스(OFL 등)만 추가하고 라이선스 파일을 같이 둡니다. `.woff2`만 자동 제공됩니다.
