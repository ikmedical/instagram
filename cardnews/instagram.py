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
        if not self._user_id:
            if "graph.instagram.com" in self.base:
                me = self._call("GET", "me", fields="user_id")
                self._user_id = str(me.get("user_id") or me["id"])
            else:
                pages = self._call("GET", "me/accounts", fields="instagram_business_account").get("data", [])
                ids = [p["instagram_business_account"]["id"] for p in pages if p.get("instagram_business_account")]
                if len(ids) != 1:
                    raise InstagramError("인스타그램 계정 ID 를 정하지 못했습니다. IG_USER_ID 를 설정해 주세요.")
                self._user_id = str(ids[0])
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
        uid = self.user_id()
        children = []
        for url in image_urls:
            cid = str(self._call("POST", f"{uid}/media", image_url=url, is_carousel_item="true")["id"])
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
