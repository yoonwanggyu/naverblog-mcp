---
paths:
  - "src/naver_blog_writer/core/writing/**"
  - "src/naver_blog_writer/tools/writing/**"
  - "src/naver_blog_writer/tools/blog/write_post.py"
  - "src/naver_blog_writer/prompts/write.py"
  - "style/**"
---

# 글쓰기 규칙

제목, 본문, 사진 배치의 기준과 판단 우선순위는 `style/default.md`(0절, 2절, 4~6절)와 `core/writing/writing_rules.py`가 원본이다. 여기에는 다시 적지 않고, 코드를 고칠 때 깨뜨리면 안 되는 것만 적는다.

- **함께 고칠 것**: 판단 우선순위나 작성 규칙을 바꾸면 `style/default.md`, `writing_rules.py`, `server.py`의 `INSTRUCTIONS`, `prompts/write.py`를 함께 고친다.
- **집필 주체**: 토의는 Claude와 Gemini가 함께 하고(최대 2회차), 1·2차 원고는 항상 Gemini 4 Neon이 쓴다. Claude는 2차 원고의 치명 항목만 `critical_edits` 사유와 함께 고친다.
- **토의 입력**: `editorial_council.py`의 토의에는 사진을 보내지 않는다. `writing_packet.py`는 경로와 URL이 들어오는 것을 막는다.
- **협찬 표기는 코드가 강제한다**: 협찬 글(`Packet.is_sponsored=True` 또는 협찬 접두사)에 `sponsored` 블록이 없거나 제목에 `'내돈내산'`이 있으면 저장을 거부한다. `READ_OTHER_BLOGS=false`라 `sponsor_reviews`를 부르지 않을 때는 지침으로 보완한다.
- **제목은 두 가지다**: 협찬(`sponsored_keywords`)은 검색 키워드만으로, 비협찬(`organic_hook`)은 키워드 뒤에 사용자가 답한 실제 경험을 붙인다. 두 방식을 한 규칙으로 합치지 않는다.
- **키워드 검색 결과**는 끝나는 대로 키워드 목록, 결과 표, AI 브리핑 분석을 사용자에게 보고한다.
- **블록 종류**: 주관 평가는 `fill`, 사진은 `image`, `strip`(2~3장), `slide`(4장 이상)만 있다. 콜라주는 만들지 않는다.
