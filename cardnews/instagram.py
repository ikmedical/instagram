"""Instagram Graph API 캐러셀(여러 장) 게시.

흐름: 이미지마다 캐러셀 항목 컨테이너 → CAROUSEL 컨테이너(캡션) → 처리 완료 대기 → media_publish
이미지는 공개 URL(image_url)로만 받으며 JPEG 여야 한다.
youtube 저장소 instagram/api.py 와 같은 토큰·계정 ID 를 쓴다.
"""
from __future__ import annotations

import logging
import time

import requests

log = logging.getLogger(__name__)


class InstagramError(RuntimeError):
    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code


class Instagram:
    def __init__(self, token: str, user_id: str, host: str = "graph.facebook.com", version: str = "v23.0",
                 session: requests.Session | None = None):
        if not token:
            raise SystemExit("IG_ACCESS_TOKEN 이 필요합니다.")
        self.token = token
        self.base = f"https://{host.replace('https://', '').strip('/')}/{version}"
        self.http = session or requests.Session()
        self._user_id = user_id or None

    def _call(self, method: str, path: str, **params) -> dict:
        params["access_token"] = self.token
        url = f"{self.base}/{path.lstrip('/')}"
        for attempt in range(3):
            try:
                r = (self.http.get(url, params=params, timeout=60) if method == "GET"
                     else self.http.post(url, data=params, timeout=120))
            except requests.RequestException as e:
                if attempt == 2:
                    raise InstagramError(f"네트워크 오류: {e}") from e
                time.sleep(5 * (attempt + 1))
                continue
            try:
                data = r.json()
            except ValueError:
                data = {}
            if r.status_code < 300 and "error" not in data:
                return data
            err = data.get("error") or {}
            msg = err.get("error_user_msg") or err.get("message") or r.text[:300]
            if (err.get("is_transient") or r.status_code >= 500) and attempt < 2:
                log.warning("Instagram 일시 오류, 재시도: %s", msg)
                time.sleep(10 * (attempt + 1))
                continue
            raise InstagramError(msg, err.get("code"))
        raise InstagramError("알 수 없는 오류")

    def user_id(self) -> str:
        """인스타그램 계정 ID. IG_USER_ID 가 없으면 릴스 작업(instagram.api)과 같은 방법으로 토큰에서 찾는다.

        시스템 사용자 토큰은 me/accounts 가 막혀 있을 수 있어(API access blocked),
        assigned_instagram_accounts 등 여러 경로를 시도하는 릴스 쪽 로직을 그대로 쓴다.
        """
        if not self._user_id:
            from instagram.api import Instagram as ReelsInstagram

            host = self.base.split("/")[2]
            version = self.base.rsplit("/", 1)[1]
            self._user_id = ReelsInstagram(self.token, version, host, session=self.http).user_id()
        return self._user_id

    def _wait(self, container_id: str, timeout_s: int = 300, interval_s: int = 5, sleep=time.sleep) -> None:
        waited = 0
        while True:
            data = self._call("GET", container_id, fields="status_code,status")
            code = data.get("status_code", "")
            if code in ("FINISHED", "PUBLISHED"):
                return
            if code in ("ERROR", "EXPIRED"):
                raise InstagramError(f"인스타그램 처리 실패 ({code}): {data.get('status', '')}")
            if waited >= timeout_s:
                raise InstagramError(f"인스타그램 처리가 {timeout_s}초 안에 끝나지 않음 (상태 {code or '?'})")
            sleep(interval_s)
            waited += interval_s

    def publish_carousel(self, image_urls: list[str], caption: str, sleep=time.sleep) -> str:
        if not 2 <= len(image_urls) <= 10:
            raise InstagramError("캐러셀은 2~10장이어야 합니다.")
        try:
            uid = self.user_id()
        except InstagramError as e:
            raise InstagramError(f"계정 ID 확인 단계: {e}", e.code) from e
        children = []
        for i, url in enumerate(image_urls, 1):
            try:
                cid = str(self._call("POST", f"{uid}/media", image_url=url, is_carousel_item="true")["id"])
            except InstagramError as e:
                raise InstagramError(f"{i}번째 이미지 등록 단계: {e} (code {e.code})", e.code) from e
            children.append(cid)
        for cid in children:
            self._wait(cid, sleep=sleep)
        parent = str(self._call(
            "POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(children), caption=caption
        )["id"])
        self._wait(parent, sleep=sleep)
        return str(self._call("POST", f"{uid}/media_publish", creation_id=parent)["id"])

    def permalink(self, media_id: str) -> str:
        try:
            return self._call("GET", media_id, fields="permalink").get("permalink", "")
        except InstagramError as e:
            log.warning("게시물 링크 조회 실패: %s", e)
            return ""
