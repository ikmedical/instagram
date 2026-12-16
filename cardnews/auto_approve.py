"""검수 요청(월·수) 후 별도 의견이 없으면 화·목 아침에 자동 승인(= PR 병합)하고 게시를 시작한다.

화·목 06:13·06:43·07:13(KST)에 실행된다 (GitHub 예약 지연 대비). 병합 후 게시 워크플로를 --at-slot 으로 실행해 오전 8시에 Buffer 로 올린다.
마지막 검수 요청 뒤 최소 CARDNEWS_AUTO_APPROVE_HOURS(기본 6)시간은 지나야 한다 (수정본을 검토할 시간).

대상: main 으로 가는 열린 PR 중 브랜치가 cardnews/ 로 시작하는 것.
보류 조건 (하나라도 있으면 병합하지 않음):
  - "검수 보류" 라벨, 초안(draft)
  - 마지막 커밋(=마지막 검수 요청) 이후 사람이 남긴 PR 댓글·리뷰, 또는 변경 요청 리뷰
  - 체크(테스트·검수 업로드)가 성공하지 않음, 병합 충돌
기준 시각은 마지막 커밋, PR 생성, 마지막 검수 요청(review 체크 완료) 중 가장 늦은 때. 수정 커밋이 올라오면 검수 요청이 다시 가므로 8시간도 다시 센다.
병합하면 cardnews-publish.yml 을 실행한다 (GITHUB_TOKEN 으로 병합하면 push 이벤트로는 워크플로가 돌지 않음).
"""
from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timedelta, timezone

import requests

log = logging.getLogger("cardnews.auto_approve")
HOLD_LABEL = "검수 보류"
WAIT = timedelta(hours=float(os.environ.get("CARDNEWS_AUTO_APPROVE_HOURS") or 6))


def _t(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _human(user: dict | None) -> bool:
    return bool(user) and user.get("type") != "Bot" and not user.get("login", "").endswith("[bot]")


def decide(pr: dict, commit_date: str, comments: list[dict], reviews: list[dict], checks: list[dict],
           now: datetime) -> tuple[bool, str]:
    """(병합할지, 이유)"""
    if pr.get("draft"):
        return False, "초안"
    if any(l.get("name") == HOLD_LABEL for l in pr.get("labels", [])):
        return False, f"'{HOLD_LABEL}' 라벨"
    # 검수 요청을 다시 보내면(검수 워크플로 재실행) 그때부터 다시 센다
    sent = [_t(c["completed_at"]) for c in checks if c.get("name") == "review" and c.get("completed_at")]
    since = max([_t(commit_date), _t(pr["created_at"]), *sent])
    if any(r.get("state") == "CHANGES_REQUESTED" for r in reviews):
        return False, "변경 요청 리뷰"
    for c in comments + reviews:
        at = c.get("created_at") or c.get("submitted_at")
        if at and _human(c.get("user")) and _t(at) > since:
            return False, "검수 요청 이후 의견 있음"
    if not checks or any(c.get("status") != "completed" or c.get("conclusion") not in ("success", "skipped", "neutral")
                         for c in checks):
        return False, "체크 미완료 또는 실패"
    left = since + WAIT - now
    if left > timedelta(0):
        return False, f"대기 중 ({int(left.total_seconds() // 60)}분 남음)"
    return True, "검수 요청 후 의견 없음"


class GH:
    def __init__(self, token: str, repo: str):
        self.repo = repo
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})

    def __call__(self, method: str, path: str, **kw):
        r = self.s.request(method, f"https://api.github.com/repos/{self.repo}/{path}", timeout=30, **kw)
        if r.status_code >= 300:
            raise RuntimeError(f"{method} {path}: {r.status_code} {r.text[:300]}")
        return r.json() if r.content else {}


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    gh = GH(os.environ["GITHUB_TOKEN"], os.environ["GITHUB_REPOSITORY"])
    dry = os.environ.get("DRY_RUN", "").lower() in ("1", "true")
    now = datetime.now(timezone.utc)
    merged = 0
    for pr in gh("GET", "pulls", params={"state": "open", "base": "main", "per_page": 100}):
        if not pr["head"]["ref"].startswith("cardnews/"):
            continue
        n, sha = pr["number"], pr["head"]["sha"]
        commit = gh("GET", f"commits/{sha}")["commit"]["committer"]["date"]
        comments = gh("GET", f"issues/{n}/comments", params={"per_page": 100})
        comments += gh("GET", f"pulls/{n}/comments", params={"per_page": 100})
        reviews = gh("GET", f"pulls/{n}/reviews", params={"per_page": 100})
        checks = [c for c in gh("GET", f"commits/{sha}/check-runs", params={"per_page": 100})["check_runs"]
                  if c["name"] != os.environ.get("SELF_JOB", "auto-approve")]
        ok, why = decide(pr, commit, comments, reviews, checks, now)
        log.info("#%s %s: %s", n, pr["title"], why)
        if ok and not dry:
            gh("PUT", f"pulls/{n}/merge", json={"sha": sha, "merge_method": "merge",
                                                 "commit_title": f"{pr['title']} (#{n}) - 자동 승인"})
            merged += 1
    log.info("%d개 병합", merged)
    busy = [r for st in ("queued", "in_progress", "waiting", "pending")
            for r in gh("GET", "actions/workflows/cardnews-publish.yml/runs", params={"status": st, "per_page": 5}).get("workflow_runs", [])]
    if busy:
        log.info("게시 워크플로가 이미 대기·실행 중이라 다시 실행하지 않음 (run %s)", busy[0].get("id"))
    elif not dry and os.environ.get("DISPATCH_PUBLISH", "true").lower() == "true":
        # 직접 승인(병합)된 세트도 여기서 게시된다. 게시할 세트가 없으면 게시 워크플로가 바로 끝난다
        gh("POST", "actions/workflows/cardnews-publish.yml/dispatches",
           json={"ref": "main", "inputs": {"at_slot": "true"}})
        log.info("게시 워크플로 실행 (오전 8시 게시)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
