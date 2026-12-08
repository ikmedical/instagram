"""환경변수 설정. 값은 GitHub Secrets/Variables 에서 들어온다 (youtube 저장소와 같은 이름)."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


@dataclass
class Config:
    # 드라이브: 카드뉴스를 올릴 상위 폴더 (아이케이메디컬 > 카드뉴스)
    drive_folder_id: str
    drive_service_account_json: str
    drive_refresh_token: str
    google_client_id: str
    google_client_secret: str
    # 카드뉴스 관리 시트 (릴스용 SHEET_ID 와 별개)
    cardnews_sheet_id: str
    pr_url: str
    # 알림: 검수 요청은 review_webhook_url (카드뉴스 검수 스페이스),
    # 게시 완료는 chat_webhook_url, 실패는 chat_error_webhook_url (릴스와 같은 웹훅)
    review_webhook_url: str
    # 검수 요청 때 태그할 사람 (Google Chat 사용자 ID, 쉼표 구분)
    review_mentions: str
    chat_webhook_url: str
    chat_error_webhook_url: str
    # 인스타그램
    ig_access_token: str
    ig_user_id: str
    ig_api_host: str
    ig_api_version: str
    # Buffer (있으면 Meta 앱 대신 Buffer 로 게시)
    buffer_api_key: str
    buffer_channel_id: str
    # 게시용 임시 이미지 호스팅 (GitHub 릴리스)
    github_token: str
    github_repo: str

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            drive_folder_id=_env("CARDNEWS_DRIVE_FOLDER_ID", "1TEk9yisel52WjYJ97gj05LWFbWx9MjTp"),
            drive_service_account_json=_env("DRIVE_SERVICE_ACCOUNT_JSON"),
            drive_refresh_token=_env("DRIVE_REFRESH_TOKEN"),
            google_client_id=_env("GOOGLE_CLIENT_ID"),
            google_client_secret=_env("GOOGLE_CLIENT_SECRET"),
            cardnews_sheet_id=_env("CARDNEWS_SHEET_ID", "1X_GBYHeapZnAm21rBiBFTwzvbexWKqRBgY0Wh3RMi9Y"),
            pr_url=_env("PR_URL"),
            review_webhook_url=_env("CARDNEWS_REVIEW_WEBHOOK_URL"),
            review_mentions=_env("CARDNEWS_REVIEW_MENTIONS", "104036595028923265474,107944620374447389267"),
            chat_webhook_url=_env("GOOGLE_CHAT_WEBHOOK_URL"),
            chat_error_webhook_url=_env("CHAT_ERROR_WEBHOOK_URL"),
            ig_access_token=_env("IG_ACCESS_TOKEN"),
            ig_user_id=_env("IG_USER_ID"),
            ig_api_host=_env("IG_API_HOST", "graph.facebook.com"),
            ig_api_version=_env("IG_API_VERSION", "v23.0"),
            buffer_api_key=_env("BUFFER_API_KEY"),
            buffer_channel_id=_env("BUFFER_CHANNEL_ID"),
            github_token=_env("GITHUB_TOKEN"),
            github_repo=_env("GITHUB_REPOSITORY"),
        )
