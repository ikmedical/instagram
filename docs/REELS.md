# 숏츠 → 인스타그램 릴스 자동 게시

> youtube 저장소에서 옮겨 온 설명입니다. 시크릿·변수는 이 저장소(ikmedical/instagram)에 넣습니다.


**"숏츠 → 인스타그램 릴스 게시"** 작업(`.github/workflows/shorts-to-instagram.yml`, 코드 `instagram/`)이 유튜브에 올라간 숏츠를 **같은 영상으로, 하루에 1개씩 매일 오전 8시에** 인스타그램 릴스로 게시합니다.

```
[30분마다 GitHub Actions]
   └─ 오전 8시가 다가오면(40분 전부터) 시트 shorts 탭에서 오늘 유튜브에 공개되는 숏츠 1개 선택
   └─ 드라이브에서 영상 다운로드 → 인스타그램에 넘겨 처리
   └─ 오전 8시 정각에 게시 (캡션: 유튜브 제목 + IG_DESCRIPTION) → 시트 ig_* 칸에 기록 → Chat 알림
```

- **하루 1개, 오전 8시만**: 그날 이미 올린 게 있으면 재시도·수동 실행이라도 더 올리지 않습니다. 그날 유튜브에 공개되는 숏츠를 먼저 올리고, 없으면 유튜브 공개일이 가장 이른 것(밀린 것, 그다음 아직 유튜브 공개 전인 것)을 올립니다. 유튜브 공개 전인 숏츠도 인스타에 먼저 올라갑니다(Variables `IG_BEFORE_YOUTUBE=false` 로 끌 수 있음).
- 인스타그램 API 에는 예약 게시 기능이 없어서, 이 작업이 8시까지 기다렸다가 직접 게시합니다. GitHub 예약 실행은 늦게 시작할 때가 있어 30분마다 확인하고 미리 준비해 둡니다. 실행이 늦으면 몇십 분 늦게 게시될 수 있고, 11시(8시 + 3시간)까지 못 올리면 그날은 건너뛰고 다음 날 8시에 올립니다.
- 인스타 연동 **전에 이미 공개된 숏츠**(처음 실행한 날보다 전에 공개된 것)는 올리지 않고 시트에 `ig_status=skip` 으로 표시합니다. 그래도 올리려면 그 행의 `ig_status` 를 `failed`, `ig_attempts` 를 `0` 으로 바꾸면 다음 실행에서 올립니다.
- 영상은 Meta 서버로 **직접 업로드**합니다. 혹시 직접 업로드가 안 되면 이 저장소의 `instagram-temp` 릴리스(Releases)에 무작위 이름으로 잠깐 올려 공개 URL 로 넘기고, 인스타그램이 가져가면(보통 1~3분) **바로 삭제**합니다. 이 릴리스가 생기면 지우지 마세요.

## 0) Buffer 로 게시 (권장, 2026-12-04 부터)

Meta 개발자 앱이 막혀서(`API access blocked`) Buffer 를 거쳐 올립니다. `BUFFER_API_KEY` Secret 이 있으면 Meta 앱 대신 Buffer 를 씁니다. 1)~2) 는 필요 없습니다.

1. [Buffer](https://publish.buffer.com) 에 로그인 → **Channels** 에서 Instagram(@phonak_seocho, 비즈니스 계정) 연결
2. 프로필 아이콘 → **Settings → API** (<https://publish.buffer.com/settings/api>) → Personal Access → **+ New Key** → 만료 기간은 **1년** → 생성된 키 복사 (한 번만 보임)
3. 이 저장소 Settings → Secrets and variables → Actions → Secrets 에 `BUFFER_API_KEY` 로 저장
4. (선택) Buffer 에 인스타 채널이 여러 개면 Variables 에 `BUFFER_CHANNEL_ID`

동작: 8시 정각에 영상을 `instagram-temp` 릴리스에 잠깐 올려 공개 URL 을 만들고, Buffer 에 '지금 게시'로 넘깁니다. Buffer 가 인스타에 올리면(보통 몇 분) 임시 파일을 지우고 시트 ig_* 칸과 Chat 에 기록합니다. 20분 안에 확인이 안 되면 시트를 `uploading`(ig_media_id=`buffer:<id>`)으로 두고 다음 실행에서 결과만 확인합니다. 같은 날 두 번 올리지 않습니다.

카드뉴스 게시(`cardnews-publish.yml`)도 같은 `BUFFER_API_KEY` 로 Buffer 를 거쳐 올립니다.

**API 키는 최대 1년 뒤 만료**됩니다. 만료되면 실패 알림이 오니 2)~3) 을 다시 하면 됩니다.

## 1) 인스타그램 토큰 발급 (Meta 앱, 통합 로그인) — Buffer 를 쓰면 필요 없음

새로 만든 Meta 앱은 **"API setup with Unified login"(통합 로그인)** 만 쓸 수 있습니다. 이 방식의 토큰은 비즈니스 포트폴리오의 **시스템 사용자 액세스 토큰**이라 **만료되지 않습니다.** (페이스북 페이지는 필요 없습니다)

준비물: 인스타그램 **프로페셔널(비즈니스/크리에이터) 계정**, **비즈니스 포트폴리오**, Meta 개발자 앱 (Instagram 사용 사례)

**① 앱 구성 만들기**
1. [Meta for Developers](https://developers.facebook.com/apps/) → 내 앱 → **Instagram API** 사용 사례 → **API setup with Unified login**
2. **"새로운 구성 만들기"** → 권한은 `instagram_basic`, `instagram_content_publish` 만 있으면 됩니다. (`ads_*`, 메시지·댓글 권한은 필요 없음) → 비즈니스 자산으로 **Instagram 계정** 선택 → 저장

**② 시스템 사용자 토큰 만들기**
1. [비즈니스 설정](https://business.facebook.com/settings) → **계정 → Instagram 계정** 에 올릴 인스타 계정이 있는지 확인 (없으면 추가). **계정 → 앱** 에 위 앱도 연결되어 있어야 합니다.
2. **사용자 → 시스템 사용자** → 추가 (이름 예: `youtube-uploader`, 역할: 관리자)
3. 그 시스템 사용자 → **자산 할당** → Instagram 계정(콘텐츠 관리 권한 켜기)과 앱(앱 관리 권한) 할당
4. **새 토큰 생성** → 앱 선택 → 만료: **안 함(Never)** → 권한 `instagram_basic`, `instagram_content_publish` 체크 → 생성 → 토큰 복사
   - (①의 구성 화면에서 토큰을 바로 만들 수 있으면 그걸 써도 됩니다. 어느 쪽이든 "시스템 사용자 액세스 토큰"이면 됩니다.)

**③ GitHub 에 저장**
GitHub 저장소 → Settings → Secrets and variables → Actions → **New repository secret**
- `IG_ACCESS_TOKEN` : 방금 복사한 토큰
- `IG_USER_ID` : 인스타그램 계정 ID (선택, 아래 참고)
- ⚠️ 토큰은 채팅·메일·시트에 붙여 넣지 말고 여기에만 넣으세요.

**인스타그램 계정 ID(`IG_USER_ID`) 찾기**
- 비워 두면 작업이 토큰으로 자동으로 찾습니다. 3) 테스트(dry run)를 돌리면 로그에 `인스타그램 계정: @아이디 (IG_USER_ID = 1784...)` 처럼 나옵니다.
- 자동으로 못 찾거나 계정이 여러 개면, 그 숫자를 `IG_USER_ID` 에 넣으세요. 비즈니스 설정 → 계정 → Instagram 계정 → 계정을 누르면 나오는 **ID** 도 확인용으로 볼 수 있습니다. (보통 `1784` 로 시작하는 17자리 숫자)

드라이브·시트는 유튜브 작업에 넣은 Secret 을 그대로 씁니다. 추가로 넣을 것은 `IG_ACCESS_TOKEN` (+ 선택 `IG_USER_ID`, `IG_CHAT_WEBHOOK_URL`, `IG_CHAT_ERROR_WEBHOOK_URL`) 입니다.

## 1-1) 인스타 전용 Chat 알림 (선택)

인스타 알림을 다른 Google Chat 스페이스로 받으려면, 그 스페이스에서 웹훅을 만들고(위 6. Google Chat 웹훅과 같은 방법) Secret **`IG_CHAT_WEBHOOK_URL`** 에 넣으세요. 비워 두면 유튜브와 같은 `GOOGLE_CHAT_WEBHOOK_URL` 로 보냅니다.
태그할 사람도 다르게 하려면 Variable **`IG_CHAT_MENTIONS`** 에 넣으세요(형식은 `CHAT_MENTIONS` 와 같음). 비우면 `CHAT_MENTIONS` 를 씁니다.

성공과 실패를 나누려면:
- 성공 알림(게시 완료: 제목·링크, 안내) → **`IG_CHAT_WEBHOOK_URL`**
- 실패·조치 필요 알림(게시 실패, 토큰 만료·연장 실패 등, 태그가 붙는 알림) → Secret **`IG_CHAT_ERROR_WEBHOOK_URL`**
- `IG_CHAT_ERROR_WEBHOOK_URL` 을 비우면 실패 알림도 `IG_CHAT_WEBHOOK_URL` 로 갑니다.

알림 모양: 모든 인스타 알림 앞에 `[서초포낙]` 이 붙습니다(Variable `IG_CHAT_LABEL` 로 변경). 게시 성공 알림은 **제목과 릴스 링크만** 보냅니다.

## 2) 토큰 연장 — 통합 로그인이면 필요 없음

시스템 사용자 토큰은 만료되지 않아 따로 할 일이 없습니다. 토큰이 취소되거나 권한이 빠지면 게시 실패 알림(태그 포함)으로 알려 드리니, 그때 ②대로 새 토큰을 만들어 `IG_ACCESS_TOKEN` 을 바꿔 넣으면 됩니다.

<details><summary>예전 방식(Instagram 로그인, 60일 토큰)을 쓰는 경우</summary>

Variable `IG_API_HOST` 를 `graph.instagram.com` 으로 설정하면 Instagram 로그인 방식으로 동작합니다. 이 토큰은 60일 뒤 만료되므로 **"인스타그램 토큰 자동 연장"** 작업(`instagram-token-refresh.yml`)이 매주 월요일 낮 12시(한국)에 연장합니다. 연장 때 토큰 값이 바뀌면 Secret 을 새 값으로 저장하기 위해 `GH_PAT` Secret 이 필요합니다. (GitHub → Settings → Developer settings → Fine-grained tokens → 이 저장소만, 권한 **Secrets: Read and write**)
통합 로그인(기본)에서는 이 작업이 실행돼도 아무것도 하지 않습니다.
</details>

## 3) 테스트

**실제로 하나 올려 보기**: Actions → "숏츠 → 인스타그램 릴스 게시" → Run workflow → `test_post` 에 숏츠 **파일 이름**(시트 shorts 탭의 file_name, 확장자는 빼도 됨)을 넣고 실행하면 그 숏츠를 **지금 바로** 게시합니다. (시각·하루 1개 규칙과 시작일을 무시. 이미 인스타에 올라간 숏츠는 거부)

**자동 게시 시작일**: Variable `IG_START_DATE` (기본 `2026-12-04`). 이 날 08:00 부터 자동 게시하고, 그 전에 유튜브에 공개된 숏츠는 자동으로 올리지 않습니다(ig_status=skip).

Actions → **"숏츠 → 인스타그램 릴스 게시"** → Run workflow → `dry_run` 체크 → 로그에서 게시 예정 숏츠와 **캡션**을 확인합니다. (dry run 에서는 시트에 아무것도 기록하지 않습니다)

## 캡션 / 옵션 (Variables, 모두 선택)

| 이름 | 기본값 | 설명 |
|---|---|---|
| `IG_DESCRIPTION` | (빈 값) | 제목 아래 빈 줄 다음에 붙일 문구·해시태그. 비우면 캡션은 **유튜브 제목만** |
| `IG_CAPTION_TEMPLATE` | `{title}` + 빈 줄 + `{description}` | 캡션 형식을 바꾸고 싶을 때만. `{title}` 유튜브 제목, `{description}` 위 `IG_DESCRIPTION`, `{stem}` 파일 이름, `{youtube_url}` 유튜브 링크 |
| `IG_SHARE_TO_FEED` | `true` | 릴스를 프로필 피드에도 표시 |
| `IG_THUMB_OFFSET_MS` | (빈 값) | 커버로 쓸 장면 위치(밀리초). 예: `1500` |
| `IG_MAX_WAIT_MINUTES` | `40` | 게시 시각 몇 분 전부터 미리 준비하고 기다릴지 |
| `IG_PUBLISH_TIME` | `08:00` | 매일 게시 시각 (하루 1개) |
| `IG_PUBLISH_WINDOW_HOURS` | `3` | 게시 시각이 지나도 이 시간 안이면 게시, 넘으면 다음 날로 |
| `IG_MAX_ATTEMPTS` | `3` | 실패 시 최대 시도 횟수 |
| `IG_USER_ID` | (자동) | 인스타그램 계정 ID. Secret 으로 넣어도 됨 |
| `IG_UPLOAD_MODE` | `auto` | `auto`: 직접 업로드, 안 되면 임시 공개 URL / `resumable`: 직접 업로드만 / `url`: 임시 공개 URL 만 |
| `IG_API_HOST` | `graph.facebook.com` | 예전 Instagram 로그인 토큰을 쓸 때만 `graph.instagram.com` |

- 캡션은 최대 2,200자, 해시태그 30개까지입니다. (인스타그램 제한)
- 릴스 영상 조건: MP4/MOV, 3초~15분, 300MB 이하, 세로 9:16 권장.
- 인스타그램 API 게시 한도는 계정당 24시간에 50~100개라 하루 1개는 문제없습니다.

## 시트 ig_* 칸

`shorts` 탭 오른쪽에 자동으로 칸이 추가됩니다.

| 칸 | 내용 |
|---|---|
| `ig_status` | 비어 있음(대기) / `uploading` / `success` / `failed` / `skip` |
| `ig_attempts` | 시도 횟수 |
| `ig_started_at`, `ig_published_at` | 시작·게시 시각 |
| `ig_media_id`, `ig_url` | 인스타그램 게시물 ID·링크 |
| `ig_error` | 실패 이유 |

- 어떤 숏츠를 인스타에 올리지 않으려면 `ig_status` 에 `skip` 을 적으세요.
- 실패한 것을 다시 올리려면 `ig_attempts` 를 `0` 으로 바꾸세요. (`ig_status=failed` 는 그대로 두면 됩니다)
