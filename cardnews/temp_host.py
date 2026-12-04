"""카드 이미지를 잠깐 공개 URL 로 올려 두는 곳 (이 저장소의 GitHub Release 첨부파일).

인스타그램 캐러셀 API 는 공개 image_url 만 받으므로, 이미지를 이 저장소의
`cardnews-temp` 릴리스에 첨부해 URL 을 넘기고, 게시가 끝나면 바로 지운다.
릴리스 첨부파일은 공개 저장소에서만 로그인 없이 받을 수 있으므로 이 저장소는 공개여야 한다.
youtube 저장소의 instagram/temp_host.py 를 이미지용으로 고친 것.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
import os
import secrets

import requests

log = logging.getLogger(__name__)

API = "https://api.github.com"
TAG = "cardnews-temp"


class GitHubTempHost:
    def __init__(self, token: str, repo: str, session: requests.Session | None = None):
        if not token or not repo:
            raise SystemExit("GITHUB_TOKEN / GITHUB_REPOSITORY 가 필요합니다 (GitHub Actions 에서 실행).")
        self.repo = repo
        self.http = session or requests.Session()
        self.http.headers.update({
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        self._release: dict | None = None

    def _release_info(self) -> dict:
        if self._release is None:
            r = self.http.get(f"{API}/repos/{self.repo}/releases/tags/{TAG}", timeout=30)
            if r.status_code == 404:
                r = self.http.post(
                    f"{API}/repos/{self.repo}/releases",
                    json={
                        "tag_name": TAG,
                        "name": "카드뉴스 임시 업로드 (자동 관리, 지우지 마세요)",
                        "body": "인스타그램 게시 중에만 이미지가 몇 분간 첨부되고 자동으로 삭제됩니다.",
                        "prerelease": True,
                    },
                    timeout=30,
                )
            r.raise_for_status()
            self._release = r.json()
        return self._release

    def upload(self, path: str, ext: str = ".jpg") -> tuple[str, int]:
        """(공개 URL, asset id)"""
        rel = self._release_info()
        name = f"card-{secrets.token_hex(12)}{ext.lower() or '.jpg'}"
        upload_url = rel["upload_url"].split("{", 1)[0]
        ctype = "image/jpeg"
        with open(path, "rb") as fh:
            r = self.http.post(
                upload_url,
                params={"name": name},
                data=fh,
                headers={"Content-Type": ctype, "Content-Length": str(os.path.getsize(path))},
                timeout=300,
            )
        r.raise_for_status()
        asset = r.json()
        log.info("임시 공개 URL 준비: %s", asset["browser_download_url"])
        return asset["browser_download_url"], int(asset["id"])

    def resolve(self, url: str) -> str | None:
        """다운로드 주소가 넘겨주는 실제 파일 주소 (몇 분간 유효)"""
        try:
            r = requests.get(url, allow_redirects=False, stream=True, timeout=30)
            r.close()
            return r.headers.get("Location") if 300 <= r.status_code < 400 else url
        except requests.RequestException as e:
            log.warning("주소 확인 실패: %s", e)
            return None

    def delete(self, asset_id: int) -> None:
        try:
            r = self.http.delete(f"{API}/repos/{self.repo}/releases/assets/{asset_id}", timeout=30)
            if r.status_code not in (204, 404):
                log.warning("임시 파일 삭제 실패 %s: %s", r.status_code, r.text[:200])
        except requests.RequestException as e:
            log.warning("임시 파일 삭제 실패: %s", e)

    def cleanup_all(self) -> int:
        """이전 실행이 중간에 죽어 남은 임시 파일 정리"""
        try:
            rel = self._release_info()
        except requests.RequestException as e:
            log.warning("임시 릴리스 조회 실패: %s", e)
            return 0
        # 다른 작업(릴스·카드뉴스)이 지금 Buffer 로 넘기는 중인 파일은 건드리지 않도록 오래된 것만 지운다
        cutoff = datetime.now(timezone.utc) - timedelta(hours=2)
        n = 0
        for a in rel.get("assets", []):
            try:
                created = datetime.fromisoformat(str(a.get("created_at", "")).replace("Z", "+00:00"))
            except ValueError:
                created = None
            if created and created > cutoff:
                continue
            self.delete(int(a["id"]))
            n += 1
        return n
