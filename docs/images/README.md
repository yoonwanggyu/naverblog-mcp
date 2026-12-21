# `docs/images/` — README 다이어그램 이미지 (6개)

루트 [`README.md`](../../README.md)에 표시되는 시스템 아키텍처 및 워크플로 다이어그램 PNG 파일을 보관하는 폴더입니다.

## 파일 목록
- `claude-gemini-architecture.png`: Claude Desktop ↔ 로컬 MCP 서버(도구 39개·발행 차단) ↔ Canva MCP(120초 터널) ↔ Gemini 4 Neon(토의·집필) ↔ Instagram 로컬 스테이징(`_insta_ready/`) 전체 시스템 아키텍처
- `blog-request-workflow.png`: 자료·키워드 10~15개 수집, 전략 토의(제목 이원화), 1·2차 원고 집필, 안전 임시저장, Canva 썸네일 3단계, 선택 `/insta` 연계 흐름도
- `youtube-sync-workflow.png`: `/sync-youtube` 유튜브 채널 수집·Map-Reduce 압축·토의·가이드 갱신 흐름도
- `instagram-post-workflow.png`: `/insta` Google Drive 사진 준비·디자인 5종 로테이션 3안 선택·블로그 사실 기반 캡션/해시태그 5개·격리 로컬 렌더·`_insta_ready/` 저장 및 수동 업로드 흐름도
- `agent-orchestration-architecture.png`: AI 에이전트 오케스트레이션 설계(실사용 런타임 결정론적 도구 39개 중 33개·컨텍스트 격리·Single Writer·코드 계약 검증 및 개발 단계 Driver+Clean-Context 리뷰어) 다이어그램
- `integrity-testing-workflow.png`: V-모델 4계층 무결성 테스트(단위·통합·시스템/무결성·인수 및 Failure-First 픽스처 승격) 흐름도
