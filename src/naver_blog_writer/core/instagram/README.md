# `core/instagram/` — 인스타 게시물 만들기

사용자가 고른 사진으로 캐러셀 이미지와 캡션을 만들어 같은 폴더의 `_insta_ready/`에 저장합니다. 업로드는 하지 않습니다.

## 파일
- `styles.py`: 디자인 5종과 돌려 쓰는 순서
- `caption.py`: 캡션 검사, 해시태그 5개, `caption.txt` 만들기
- `render.py`: 슬라이드 배치와 이미지 렌더
- `staging.py`: 인스타 폴더 찾기, 디자인 이력, `_insta_ready` 저장

## 하위 폴더
- [`fonts/`](./fonts/README.md): 렌더에 쓰는 글꼴

규칙: `.claude/rules/instagram.md`
