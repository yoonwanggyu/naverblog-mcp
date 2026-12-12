# `docs/images/` — README 다이어그램 이미지 (5개)

루트 [`README.md`](../../README.md)에 표시되는 시스템 아키텍처 및 워크플로 다이어그램 PNG 파일을 보관하는 폴더입니다.

## 파일 목록
- `claude-gemini-architecture.png`: Claude Desktop ↔ 로컬 MCP 서버 ↔ Gemini(집필·토의) ↔ Canva MCP(대표 썸네일 제작·편집) ↔ Chrome(SmartEditor ONE) 전체 아키텍처
- `blog-request-workflow.png`: 블로그 글 요청부터 자료 수집(네이버 키워드 10~15개 사전 검색 포함)·(대표사진 지정 시 Canva MCP 썸네일 3단계 확인/제작/`썸네일/` 저장)·0절 최우선 토의·캡션 탈피 및 `fill` 3줄 고도화 집필·임시저장까지의 전체 흐름도
- `youtube-sync-workflow.png`: `/sync-youtube` 유튜브 채널 수집·Map-Reduce 압축·토의·가이드 갱신 흐름도
- `agent-orchestration-architecture.png`: AI 에이전트 오케스트레이션 설계(실사용 런타임 Manager+결정론적 도구 30개·컨텍스트 격리·Single Writer·코드 계약 검증 및 개발 단계 Driver+Clean-Context Reviewer) 다이어그램
- `integrity-testing-workflow.png`: V-모델 4계층 무결성 테스트(단위·통합·시스템/무결성·인수 및 Failure-First 픽스처 승격) 흐름도
