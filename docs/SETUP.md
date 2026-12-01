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
| `CARDNEWS_CHAT_WEBHOOK_URL` | 카드뉴스 알림을 받을 구글챗 스페이스 웹훅 |

youtube 저장소에서 `IG_API_HOST` 변수를 쓰고 있다면 Variables 에도 같은 값을 넣어 주세요.
드라이브 계정(서비스 계정이면 그 이메일)은 아이케이메디컬 공유 드라이브의 **콘텐츠 관리자** 이상이어야 합니다.
올릴 폴더는 기본값이 `아이케이메디컬 > 카드뉴스` 이고, 바꾸려면 Variables 에 `CARDNEWS_DRIVE_FOLDER_ID` 를 넣습니다.

## 3. 토큰 연장 (60일 토큰을 쓰는 경우)

youtube 저장소의 `instagram-token-refresh` 작업이 새 토큰을 youtube 저장소에만 저장합니다.
이 저장소에도 저장되도록 youtube 저장소에 고침이 들어가며, `GH_PAT` 토큰의 접근 저장소에 `ikmedical/instagram` 을 추가해야 합니다
(GitHub → Settings → Developer settings → Fine-grained tokens → 해당 토큰 → Repository access 에 instagram 추가, Secrets: Read and write).
만료 없는 시스템 사용자 토큰이면 이 단계는 필요 없습니다.

## 4. 시험

1. Actions → **카드뉴스 검수** → Run workflow → `sets/2026-12-01-hearing-loss-signs` : 드라이브 폴더와 구글챗 알림 확인
2. Actions → **카드뉴스 인스타그램 게시** → Run workflow → dry_run 체크 : 게시 대상과 캡션 확인
