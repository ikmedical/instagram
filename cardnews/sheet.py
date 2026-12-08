"""카드뉴스 관리 시트 (아이케이메디컬 > 카드뉴스 > 인스타 카드뉴스 관리, 탭 cardnews).

세트 하나가 한 행이고, set 칸(세트 폴더 이름)으로 찾아 고친다. 시트 기록이 실패해도 제작·게시는 계속한다.
"""
from __future__ import annotations

import logging

from googleapiclient.discovery import build

from uploader.retry import GOOGLE_API_RETRIES

log = logging.getLogger(__name__)

HEADERS = ["set", "created_at", "topic", "status", "drive_folder", "pr", "published_at", "instagram_url", "error"]


def _col(i: int) -> str:
    return chr(ord("A") + i)


class CardSheet:
    def __init__(self, creds, sheet_id: str, tab: str = "cardnews"):
        self.id = sheet_id
        self.tab = tab
        self.svc = build("sheets", "v4", credentials=creds, cache_discovery=False).spreadsheets()

    def _rows(self) -> list[list[str]]:
        return self.svc.values().get(spreadsheetId=self.id, range=f"{self.tab}!A:{_col(len(HEADERS) - 1)}").execute(num_retries=GOOGLE_API_RETRIES).get("values", [])

    def upsert(self, set_name: str, **fields) -> None:
        try:
            rows = self._rows()
            if not rows:
                self.svc.values().update(
                    spreadsheetId=self.id, range=f"{self.tab}!A1", valueInputOption="RAW", body={"values": [HEADERS]}
                ).execute(num_retries=GOOGLE_API_RETRIES)
                rows = [HEADERS]
            headers = rows[0]
            idx = next((i for i, r in enumerate(rows) if i and r and r[0] == set_name), None)
            row = list(rows[idx]) if idx is not None else [set_name]
            row += [""] * (len(headers) - len(row))
            for k, v in fields.items():
                if k in headers:
                    row[headers.index(k)] = "" if v is None else str(v)
            if idx is None:
                self.svc.values().append(
                    spreadsheetId=self.id, range=f"{self.tab}!A1", valueInputOption="RAW",
                    insertDataOption="INSERT_ROWS", body={"values": [row]},
                ).execute(num_retries=GOOGLE_API_RETRIES)
            else:
                self.svc.values().update(
                    spreadsheetId=self.id, range=f"{self.tab}!A{idx + 1}", valueInputOption="RAW", body={"values": [row]}
                ).execute(num_retries=GOOGLE_API_RETRIES)
        except Exception as e:  # 시트 문제로 게시를 멈추지 않는다
            log.warning("관리 시트 기록 실패 (%s): %s", set_name, e)
