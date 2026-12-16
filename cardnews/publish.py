"""승인(main 병합)된 세트 중 아직 안 올린 것을 인스타그램 캐러셀로 게시한다.

사용법: python -m cardnews.publish [--dry-run]
게시하면 sets/<세트>/state.json 에 게시 시각과 링크를 남겨 다시 올리지 않는다.
"""
from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import chat, content
from .config import Config
from .google_drive import credentials
from .instagram import Instagram, InstagramError
from instagram.buffer import Buffer, BufferError
from .schedule import wait_seconds_until_slot
from .sheet import CardSheet
from .temp_host import GitHubTempHost

log = logging.getLogger("cardnews.publish")


def published_on_remote(cs: content.CardSet, run=subprocess.run) -> bool:
    """다른 게시 실행이 먼저 올렸는지 origin/main 의 state.json 으로 확인 (중복 게시 방지).

    확인이 안 되면(git 없음 등) False 로 두고 그대로 진행한다.
    """
    try:
        run(["git", "fetch", "-q", "origin", "main"], check=True, capture_output=True, timeout=60)
        rel = Path(cs.state_file).resolve().relative_to(content.ROOT).as_posix()
        r = run(["git", "show", f"origin/main:{rel}"], capture_output=True, text=True, timeout=30)
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    if r.returncode != 0:
        return False
    try:
        return bool(json.loads(r.stdout).get("published_at"))
    except ValueError:
        return False


def pending() -> list[content.CardSet]:
    return [cs for cs in content.all_sets() if not cs.state().get("published_at")]


def main(argv: list[str], sleep=time.sleep) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--at-slot", action="store_true", help="오늘 오전 8시(KST)까지 기다렸다가 게시")
    ap.add_argument("--max", type=int, default=1, help="한 번에 올릴 세트 수 (기본 1, 오래된 것부터)")
    args = ap.parse_args(argv)

    todo = pending()[: max(args.max, 1)]
    if not todo:
        log.info("게시할 세트가 없습니다.")
        return 0
    cfg = Config.from_env()
    if args.dry_run:
        for cs in todo:
            log.info("[dry-run] %s (%d장)\n%s", cs.topic, len(cs.images()), cs.caption)
        return 0

    buf = Buffer(cfg.buffer_api_key, cfg.buffer_channel_id) if cfg.buffer_api_key else None
    ig = None if buf else Instagram(cfg.ig_access_token, cfg.ig_user_id, cfg.ig_api_host, cfg.ig_api_version)
    host = GitHubTempHost(cfg.github_token, cfg.github_repo)
    host.cleanup_all()
    sheet = None
    if cfg.cardnews_sheet_id and (cfg.drive_service_account_json or cfg.drive_refresh_token):
        sheet = CardSheet(credentials(cfg), cfg.cardnews_sheet_id)
    if args.at_slot:
        left = wait_seconds_until_slot(datetime.now(timezone.utc))
        if left:
            log.info("게시 시각(오전 8시)까지 %d분 기다립니다.", left // 60)
            sleep(left)
    failed = 0
    for cs in todo:
        if published_on_remote(cs):
            log.info("이미 다른 실행에서 게시됨, 건너뜀: %s", cs.topic)
            continue
        assets: list[int] = []
        keep = False
        try:
            urls = []
            for img in cs.images():
                url, aid = host.upload(str(img))
                assets.append(aid)
                # Buffer 는 바뀌지 않는 주소가 필요해 다운로드 주소를 그대로, Meta 는 실제 파일 주소로
                urls.append(url if buf else (host.resolve(url) or url))
            if buf:
                post_id = buf.create_carousel(urls, cs.caption)
                media_id = "buffer:" + post_id
                link = buf.wait_until_sent(post_id, 1200, sleep=sleep)
                if link is None:
                    # 아직 게시 중. 다시 올리지 않도록 기록은 남기고, 이미지는 Buffer 가 가져갈 수 있게 둔다 (다음 실행 때 정리)
                    keep = True
                    link = ""
                    log.warning("Buffer 가 아직 게시 중입니다 (post %s)", post_id)
            else:
                media_id = ig.publish_carousel(urls, cs.caption)
                link = ig.permalink(media_id)
            now = datetime.now(timezone.utc)
            cs.save_state(published_at=now.isoformat(timespec="seconds"), media_id=media_id, permalink=link)
            if sheet:
                sheet.upsert(cs.slug, topic=cs.topic, status="게시 완료", instagram_url=link, error="",
                             published_at=now.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M"))
            log.info("게시 완료: %s %s", cs.topic, link)
            chat.send(cfg.chat_webhook_url, f"[인스타그램 게시 완료]\n주제: {cs.topic}\n{link or 'Buffer 에 넘겼습니다. 몇 분 뒤 인스타그램에서 확인해 주세요.'}")
        except (InstagramError, BufferError, OSError) as e:
            failed += 1
            log.error("게시 실패: %s: %s", cs.topic, e)
            if sheet:
                sheet.upsert(cs.slug, topic=cs.topic, status="게시 실패", error=str(e)[:300])
            chat.send(cfg.chat_error_webhook_url or cfg.chat_webhook_url, f"[인스타그램 게시 실패]\n주제: {cs.topic}\n원인: {e}")
        finally:
            if not keep:
                for aid in assets:
                    host.delete(aid)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
