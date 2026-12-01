"""공유 드라이브: 주제 이름 폴더를 만들고 슬라이드를 올린다."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from .config import Config

log = logging.getLogger(__name__)
SCOPES = ["https://www.googleapis.com/auth/drive", "https://www.googleapis.com/auth/spreadsheets"]
FOLDER_MIME = "application/vnd.google-apps.folder"


def credentials(cfg: Config):
    if cfg.drive_service_account_json:
        info = json.loads(cfg.drive_service_account_json)
        return service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
    if cfg.drive_refresh_token:
        if not (cfg.google_client_id and cfg.google_client_secret):
            raise SystemExit("GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET 가 필요합니다.")
        return Credentials(
            token=None,
            refresh_token=cfg.drive_refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=cfg.google_client_id,
            client_secret=cfg.google_client_secret,
            scopes=SCOPES,
        )
    raise SystemExit("DRIVE_SERVICE_ACCOUNT_JSON 또는 DRIVE_REFRESH_TOKEN 이 필요합니다.")


def _q(s: str) -> str:
    return s.replace("\\", "\\\\").replace("'", "\\'")


class Drive:
    def __init__(self, creds):
        self.svc = build("drive", "v3", credentials=creds, cache_discovery=False)

    def _find(self, parent: str, name: str, mime: str | None = None) -> dict | None:
        q = f"'{parent}' in parents and name = '{_q(name)}' and trashed = false"
        if mime:
            q += f" and mimeType = '{mime}'"
        files = self.svc.files().list(
            q=q, fields="files(id, name, webViewLink)", supportsAllDrives=True, includeItemsFromAllDrives=True
        ).execute().get("files", [])
        return files[0] if files else None

    def ensure_folder(self, parent: str, name: str) -> dict:
        """같은 이름 폴더가 있으면 그대로 쓴다 (다시 실행해도 폴더가 늘지 않게)."""
        found = self._find(parent, name, FOLDER_MIME)
        if found:
            return found
        return self.svc.files().create(
            body={"name": name, "mimeType": FOLDER_MIME, "parents": [parent]},
            fields="id, name, webViewLink",
            supportsAllDrives=True,
        ).execute()

    def upload(self, parent: str, path: Path, mime: str = "image/jpeg") -> dict:
        """같은 이름 파일이 있으면 내용만 바꾼다 (수정본 재업로드)."""
        media = MediaFileUpload(str(path), mimetype=mime, resumable=False)
        found = self._find(parent, path.name)
        if found:
            return self.svc.files().update(
                fileId=found["id"], media_body=media, fields="id, name", supportsAllDrives=True
            ).execute()
        return self.svc.files().create(
            body={"name": path.name, "parents": [parent]},
            media_body=media,
            fields="id, name",
            supportsAllDrives=True,
        ).execute()
