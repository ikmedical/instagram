# 인스타그램 자동화 (카드뉴스 + 릴스)

월·수에 Claude 가 주제를 정해 6장짜리 카드뉴스를 만들어 검수를 요청하고, 의견이 없으면 화·목 오전 8시에 인스타그램에 캐러셀로 게시한다.

```
Claude (월·수 오전 예약 작업)
  └─ sets/<날짜>-<슬러그>/content.json 추가 PR
       └─ [카드뉴스 검수] 렌더 1080×1350 JPEG 6장 → 드라이브 "카드뉴스/<주제>" 업로드 → 구글챗 "주제 + 폴더 링크"
            └─ 검수 승인 = PR 병합 (의견 없으면 화·목 07:20 자동 승인)
                 └─ [카드뉴스 게시] 화·목 오전 8시 Buffer 로 캐러셀 게시 → state.json 기록 → 구글챗 "게시 완료 + 링크"
```

| 경로 | 내용 |
|---|---|
| `render/render.js` | content.json → 슬라이드 JPEG (Playwright). 디자인·아이콘·폰트(Pretendard) |
| `cardnews/` | 드라이브 업로드, 구글챗 알림, 인스타그램 캐러셀 게시 |
| `instagram/`, `uploader/` | 숏츠 → 인스타 릴스 게시와 토큰 연장 (youtube 저장소에서 이관, 시트·드라이브 공용) |
| `sets/` | 세트별 content.json 과 게시 기록 state.json |
| `CLAUDE.md` | 문구 작성 규칙 (톤, 형식, 금지 사항) |

로컬 미리보기: `npm ci && node render/render.js sets/2026-12-01-hearing-loss-signs` → `sets/…/out/*.jpg`

처음 설정은 [docs/SETUP.md](docs/SETUP.md), 릴스 게시 설명은 [docs/REELS.md](docs/REELS.md).
