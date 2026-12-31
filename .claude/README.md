# `.claude/` — Claude Code 작업 환경

Claude Code가 이 저장소에서 **코드를 고칠 때** 쓰는 설정입니다. 블로그 글을 쓰는 MCP 서버(`src/`)의 동작에는 영향을 주지 않습니다. `CLAUDE.md`가 Claude에게 하는 설명과 부탁이라면, 이 폴더는 강제 장치(권한, hook)와 필요할 때만 읽는 절차(skill)를 둡니다.

## 파일 목록
- `settings.json`: 이 프로젝트에서 쓰지 않는 플러그인 4개 끄기, 비밀 파일 접근 거부 규칙, hook 4개 등록
- `hooks/guard_secrets.py` (도구 실행 전): `.env`와 네이버 로그인 프로필 접근 차단
- `hooks/check_python.py` (파일 수정 후): 고친 파이썬 파일의 `ruff` 오류와 `src/`의 `print()`를 Claude에게 알림
- `hooks/check_review.py` (커밋 전): 리뷰받지 않은 변경이 있으면 사용자에게 진행할지 물음
- `hooks/review_agent.py` (리뷰어 호출 전·시작·종료 후): 정해진 요청 문장만 리뷰어에게 보내게 하고, 실행한 리뷰어에게 메시지로 말을 덧붙이는 것도 막고, 답변 형식을 확인해 리뷰 결과를 기록
- `agents/reviewer.md`: 리뷰어의 모델, 도구, 점검 기준, 답변 형식
- `rules/*.md`: 폴더별 규칙. 머리말의 `paths`에 맞는 파일을 읽거나 고칠 때 자동으로 읽힘
- `skills/integrity/SKILL.md`: `/integrity`, 무결성 테스트 실행 절차와 완료 보고 기준
- `skills/peer-review/SKILL.md`: `/peer-review`, 코드·계획 리뷰 절차 (작업 에이전트가 읽음)
- `skills/peer-review/scripts/peer_review.py`: 리뷰 요청 만들기(`prepare`), 결과 보기(`show`), Gemini 의견 듣기(`gemini`). `src/naver_blog_writer/`를 고치는 중에도 동작하도록 그 패키지를 import하지 않음
- `skills/peer-review/scripts/review_record.py`: 리뷰 요청(`.git/peer_review/`)과 리뷰받은 파일의 지문(`.git/peer_review_record.json`)을 저장하고 비교 (hook 2개가 사용, 표준 라이브러리만)

## 규칙
- 규약 원본은 `CLAUDE.md`(항상 지킬 규칙), `rules/`(폴더별 규칙), `skills/integrity/`(테스트), `skills/peer-review/`(리뷰 절차), `agents/reviewer.md`(리뷰 기준)입니다. 같은 규칙을 두 곳에 복사하지 않습니다.
- 하위 폴더에는 `README.md`를 두지 않습니다. 폴더 형식을 Claude Code가 정하므로 이 파일 하나로 설명합니다.
- hook을 바꾸면 `tests/system/mcp_contract_test.py`의 "구조 3" 검사를 함께 확인합니다.
- 개인 설정은 `settings.local.json`에 두고 커밋하지 않습니다.
- `.env`를 고쳐야 할 때는 사용자가 직접 편집합니다. hook은 실수 방지용이며, 변수로 경로를 조합하는 우회까지 막지는 못합니다.
