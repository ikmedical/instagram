"""Buffer API 로 인스타그램 릴스를 게시한다 (Meta 개발자 앱 없이).

Buffer 는 Meta 승인을 받은 예약 게시 서비스다. 인스타 계정을 Buffer 에 한 번 연결해 두고,
Buffer 에서 만든 API 키(BUFFER_API_KEY)로 게시를 요청한다.

흐름: 영상을 이 저장소의 임시 릴리스에 올려 공개 URL 을 만든다 → Buffer 에 '지금 게시(shareNow)' 요청
→ Buffer 가 인스타그램에 올릴 때까지(sent) 기다린다 → 임시 파일 삭제.
문서: https://developers.buffer.com
"""
from __future__ import annotations

import json
import logging
import time

import requests

log = logging.getLogger(__name__)

ENDPOINT = "https://api.buffer.com"


class BufferError(RuntimeError):
    def __init__(self, message: str, auth: bool = False):
        super().__init__(message)
        self.auth = auth

    @property
    def token_problem(self) -> bool:
        return self.auth


class Buffer:
    def __init__(self, api_key: str, channel_id: str | None = None, session: requests.Session | None = None):
        self.http = session or requests.Session()
        self.http.headers.update({"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
        self._channel_id = channel_id or None
        self.channel_name: str | None = None

    # ---------- 공통 ----------
    def gql(self, query: str, variables: dict | None = None) -> dict:
        for attempt in range(4):
            try:
                r = self.http.post(ENDPOINT, json={"query": query, "variables": variables or {}}, timeout=60)
            except requests.RequestException as e:
                if attempt == 3:
                    raise BufferError(f"Buffer 네트워크 오류: {e}") from e
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code == 429:
                wait = int(r.headers.get("Retry-After") or 30)
                log.warning("Buffer 요청 한도 초과, %d초 후 재시도", wait)
                time.sleep(min(wait, 300))
                continue
            if r.status_code >= 500 and attempt < 3:
                time.sleep(10 * (attempt + 1))
                continue
            try:
                body = r.json()
            except ValueError:
                raise BufferError(f"Buffer 응답 오류 HTTP {r.status_code}: {r.text[:300]}", auth=r.status_code in (401, 403))
            errors = body.get("errors") or []
            if errors:
                e = errors[0]
                code = (e.get("extensions") or {}).get("code", "")
                raise BufferError(f"Buffer 오류 {code}: {e.get('message', '')}".strip(),
                                  auth=code in ("UNAUTHORIZED", "FORBIDDEN") or r.status_code in (401, 403))
            if r.status_code >= 300:
                raise BufferError(f"Buffer 응답 오류 HTTP {r.status_code}: {r.text[:300]}", auth=r.status_code in (401, 403))
            return body.get("data") or {}
        raise BufferError("Buffer 요청 실패 (재시도 초과)")

    # ---------- 채널 ----------
    def channel_id(self) -> str:
        """연결된 인스타그램 채널. BUFFER_CHANNEL_ID 가 없으면 하나뿐인 인스타 채널을 쓴다."""
        if self._channel_id:
            return self._channel_id
        orgs = self.gql("query { account { organizations { id name } } }").get("account", {}).get("organizations") or []
        found: list[dict] = []
        for org in orgs:
            data = self.gql("query { channels(input: { organizationId: %s }) { id name service } }" % json.dumps(org["id"]))
            found += [c for c in data.get("channels") or [] if (c.get("service") or "").lower() == "instagram"]
        if not found:
            raise BufferError("Buffer 에 연결된 인스타그램 채널이 없습니다. Buffer → Channels 에서 Instagram 을 연결해 주세요.")
        if len(found) > 1:
            names = ", ".join(f"{c.get('name')} = {c['id']}" for c in found)
            raise BufferError(f"Buffer 에 인스타그램 채널이 여러 개입니다. BUFFER_CHANNEL_ID 에 하나를 넣어 주세요: {names}")
        self._channel_id, self.channel_name = found[0]["id"], found[0].get("name")
        return self._channel_id

    # ---------- 게시 ----------
    def create_reel(self, video_url: str, caption: str, share_to_feed: bool = True,
                    thumb_offset_ms: int | None = None) -> str:
        video: dict = {"url": video_url}
        if thumb_offset_ms is not None:
            video["metadata"] = {"thumbnailOffset": thumb_offset_ms}
        return self._create([{"video": video}], caption, {"type": "reel", "shouldShareToFeed": share_to_feed})

    def create_carousel(self, image_urls: list[str], caption: str) -> str:
        """여러 장 이미지 게시물 (카드뉴스)"""
        if not 2 <= len(image_urls) <= 10:
            raise BufferError("캐러셀은 2~10장이어야 합니다.")
        return self._create([{"image": {"url": u}} for u in image_urls], caption,
                            {"type": "post", "shouldShareToFeed": True})

    def _create(self, assets: list[dict], caption: str, instagram: dict) -> str:
        variables = {
            "input": {
                "channelId": self.channel_id(),
                "text": caption,
                "schedulingType": "automatic",
                "mode": "shareNow",
                "assets": assets,
                "metadata": {"instagram": instagram},
            }
        }
        data = self.gql(
            """mutation($input: CreatePostInput!) {
              createPost(input: $input) {
                ... on PostActionSuccess { post { id status } }
                ... on MutationError { message }
              }
            }""",
            variables,
        )
        res = data.get("createPost") or {}
        post = res.get("post")
        if not post:
            raise BufferError(f"Buffer 게시 요청 실패: {res.get('message') or res}")
        log.info("Buffer 게시 요청 완료 (post %s, %s)", post["id"], post.get("status"))
        return str(post["id"])

    def post_status(self, post_id: str) -> tuple[str, str, str]:
        """(status, 인스타 링크, 오류 내용)"""
        q = "query { post(input: { id: %s }) { id status externalLink %s } }"
        try:
            data = self.gql(q % (json.dumps(post_id), "error { message }"))
        except BufferError as e:
            if e.auth:
                raise
            data = self.gql(q % (json.dumps(post_id), ""))  # error 필드 모양이 다를 때
        p = data.get("post") or {}
        err = p.get("error") or {}
        return (p.get("status") or "").lower(), p.get("externalLink") or "", (err.get("message") if isinstance(err, dict) else str(err)) or ""

    def wait_until_sent(self, post_id: str, timeout_s: int = 1200, interval_s: int = 20, sleep=time.sleep) -> str | None:
        """게시되면 인스타 링크(없으면 ''), 시간 안에 안 끝나면 None. 실패하면 BufferError."""
        waited = 0
        while True:
            status, link, err = self.post_status(post_id)
            if status == "sent":
                if not link and waited < 120:  # 링크는 조금 늦게 채워질 수 있음
                    sleep(interval_s)
                    waited += interval_s
                    status, link, err = self.post_status(post_id)
                return link
            if status == "error":
                raise BufferError(f"Buffer 가 인스타그램 게시에 실패했습니다: {err or '원인 미상 (Buffer 화면에서 확인)'}")
            if waited >= timeout_s:
                return None
            sleep(interval_s)
            waited += interval_s
