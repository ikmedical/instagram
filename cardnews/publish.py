"""승인(main 병합)된 세트 중 아직 안 올린 것을 인스타그램 캐러셀로 게시한다.

사용법: python -m cardnews.publish [--dry-run]
게시하면 sets/<세트>/state.json 에 게시 시각과 링크를 남겨 다시 올리지 않는다.
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from . import chat, content
from .config import Config
from .google_drive import credentials
from .instagram import Instagram, InstagramError
from .sheet import CardSheet
from .temp_host import GitHubTempHost

log = logging.getLogger("cardnews.publish")


def pending() -> list[content.CardSet]:
    return [cs for cs in content.all_sets() if not cs.state().get("published_at")]


def main(argv: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    todo = pending()
    if not todo:
        log.info("게시할 세트가 없습니다.")
        return 0
    cfg = Config.from_env()
    if args.dry_run:
        for cs in todo:
            log.info("[dry-run] %s (%d장)\n%s", cs.topic, len(cs.images()), cs.caption)
        return 0

    ig = Instagram(cfg.ig_access_token, cfg.ig_user_id, cfg.ig_api_host, cfg.ig_api_version)
    host = GitHubTempHost(cfg.github_token, cfg.github_repo)
    host.cleanup_all()
    sheet = None
    if cfg.cardnews_sheet_id and (cfg.drive_service_account_json or cfg.drive_refresh_token):
        sheet = CardSheet(credentials(cfg), cfg.cardnews_sheet_id)
    failed = 0
    for cs in todo:
        assets: list[int] = []
        try:
            urls = []
            for img in cs.images():
                url, aid = host.upload(str(img))
                assets.append(aid)
                urls.append(host.resolve(url) or url)
            media_id = ig.publish_carousel(urls, cs.caption)
            link = ig.permalink(media_id)
            now = datetime.now(timezone.utc)
            cs.save_state(published_at=now.isoformat(timespec="seconds"), media_id=media_id, permalink=link)
            if sheet:
                sheet.upsert(cs.slug, topic=cs.topic, status="게시 완료", instagram_url=link, error="",
                             published_at=now.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M"))
            log.info("게시 완료: %s %s", cs.topic, link)
            chat.send(cfg.chat_webhook_url, f"[인스타그램 게시 완료]\n주제: {cs.topic}\n{link}")
        except (InstagramError, OSError) as e:
            failed += 1
            log.error("게시 실패: %s: %s", cs.topic, e)
            if sheet:
                sheet.upsert(cs.slug, topic=cs.topic, status="게시 실패", error=str(e)[:300])
            chat.send(cfg.chat_error_webhook_url or cfg.chat_webhook_url, f"[인스타그램 게시 실패]\n주제: {cs.topic}\n원인: {e}")
        finally:
            for aid in assets:
                host.delete(aid)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
