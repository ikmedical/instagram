"""검수용: 렌더된 슬라이드를 드라이브 주제 폴더에 올리고 구글챗으로 검수 요청을 보낸다.

사용법: python -m cardnews.build sets/<세트> [sets/<세트> ...]
(먼저 node render/render.js sets/<세트> 로 out/*.jpg 를 만들어 둔다)
"""
from __future__ import annotations

import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import chat, content
from uploader.chat import parse_mentions

from .config import Config
from .schedule import next_slot, slot_label
from .google_drive import Drive, credentials
from .sheet import CardSheet

log = logging.getLogger("cardnews.build")


def review_message(topic: str, folder_url: str, mentions: str = "", now: datetime | None = None) -> str:
    tags = " ".join(parse_mentions(mentions))
    head = f"{tags} " if tags else ""
    slot = slot_label(next_slot(now or datetime.now(timezone.utc)))
    return (f"{head}[카드뉴스 검수 요청]\n주제: {topic}\n폴더: {folder_url}\n"
            f"의견이 없으면 {slot}에 인스타그램에 게시됩니다.")


def main(argv: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    cfg = Config.from_env()
    creds = credentials(cfg)
    drive = Drive(creds)
    sheet = CardSheet(creds, cfg.cardnews_sheet_id) if cfg.cardnews_sheet_id else None
    for arg in argv:
        cs = content.load(Path(arg))
        imgs = cs.images()
        if len(imgs) != content.SLIDE_COUNT:
            raise SystemExit(f"{cs.slug}: 렌더된 이미지가 {len(imgs)}장입니다. render 를 먼저 실행하세요.")
        folder = drive.ensure_folder(cfg.drive_folder_id, cs.topic)
        for img in imgs:
            drive.upload(folder["id"], img)
        url = folder.get("webViewLink") or f"https://drive.google.com/drive/folders/{folder['id']}"
        log.info("%s → %s", cs.topic, url)
        if sheet:
            sheet.upsert(cs.slug, created_at=datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M"),
                         topic=cs.topic, status="검수 대기", drive_folder=url, pr=cfg.pr_url, error="")
        # 검수 요청은 검수 스페이스로만. 비어 있으면 릴스 스페이스로 잘못 보내지 않고 로그만 남긴다
        chat.send(cfg.review_webhook_url, review_message(cs.topic, url, cfg.review_mentions))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
