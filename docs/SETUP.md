# 처음 설정

토큰은 새로 발급받지 않습니다. **youtube 저장소에 이미 넣어 둔 값을 이 저장소에 똑같이 넣으면 됩니다.**

## 1. 저장소를 공개로

인스타그램은 공개 URL 에서 이미지를 가져가므로, 게시 중 잠깐 이미지를 올려 두는 GitHub 릴리스가 로그인 없이 열려야 합니다.
Settings → General → 맨 아래 Danger Zone → Change visibility → Public

## 2. Secrets (Settings → Secrets and variables → Actions → New repository secret)

| 이름 | 값 |
|---|---|
| `IG_ACCESS_TOKEN` | youtube 저장소와 같은 값 |
| `IG_USER_ID` | youtube 저장소와 같은 값 (Variables 에 있으면 Variables 에) |
| `DRIVE_SERVICE_ACCOUNT_JSON` 또는 `DRIVE_REFRESH_TOKEN` | youtube 저장소에서 쓰는 쪽과 같은 값 |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | `DRIVE_REFRESH_TOKEN` 을 쓰는 경우에만 |
| `CARDNEWS_REVIEW_WEBHOOK_URL` | 카드뉴스 **검수 요청**을 받을 구글챗 스페이스 웹훅 |
| `IG_CHAT_WEBHOOK_URL`, `IG_CHAT_ERROR_WEBHOOK_URL` | 인스타 릴스 알림과 같은 웹훅 (게시 완료 / 실패) |

youtube 저장소에서 `IG_API_HOST` 변수를 쓰고 있다면 Variables 에도 같은 값을 넣어 주세요.
드라이브 계정(서비스 계정이면 그 이메일)은 아이케이메디컬 공유 드라이브의 **콘텐츠 관리자** 이상이어야 합니다.
올릴 폴더는 기본값이 `아이케이메디컬 > 카드뉴스` 이고, 바꾸려면 Variables 에 `CARDNEWS_DRIVE_FOLDER_ID` 를 넣습니다.
카드뉴스 기록은 같은 폴더의 [인스타 카드뉴스 관리](https://docs.google.com/spreadsheets/d/1X_GBYHeapZnAm21rBiBFTwzvbexWKqRBgY0Wh3RMi9Y) 시트 `cardnews` 탭에 남습니다 (세트·주제·상태·드라이브 폴더·PR·게시 링크). 바꾸려면 Variables 에 `CARDNEWS_SHEET_ID`. 릴스는 youtube 작업과 같은 기존 시트(`SHEET_ID`)를 계속 씁니다.

## 3. 릴스 게시와 토큰 연장

인스타 릴스(숏츠) 게시(`shorts-to-instagram.yml`)와 60일 토큰 연장(`instagram-token-refresh.yml`)도 이 저장소에서 돌아갑니다.
코드는 youtube 저장소의 `instagram/` 과 드라이브·시트·알림 공용 모듈(`uploader/` 일부)을 그대로 옮겨 왔고, 시트와 드라이브 폴더는 youtube 작업과 같은 것을 씁니다.
토큰 연장 작업은 새 토큰을 이 저장소의 `IG_ACCESS_TOKEN` 에 저장하므로, `GH_PAT` 에 이 저장소의 Secrets 쓰기 권한이 있어야 합니다.

**옮기는 순서** (두 저장소가 동시에 릴스를 올리지 않도록)
1. youtube 저장소의 *instagram 저장소로 시크릿·변수 복사* 작업 실행
2. 이 저장소의 PR 병합 → 여기서 릴스 작업 시작
3. 바로 이어서 youtube 저장소의 인스타 작업 제거 PR 병합 (한국 시간 08:00 게시 시각 근처는 피하기)

## 4. 시험

1. Actions → **카드뉴스 검수** → Run workflow → `sets/2026-12-01-hearing-loss-signs` : 드라이브 폴더와 구글챗 알림 확인
2. Actions → **카드뉴스 인스타그램 게시** → Run workflow → dry_run 체크 : 게시 대상과 캡션 확인
