import copy
import json
from pathlib import Path

import pytest

from cardnews import content
from cardnews.build import review_message
from cardnews.instagram import Instagram, InstagramError


SAMPLE = Path(__file__).parent / "fixtures" / "sample.json"


def test_all_sets_valid():
    # sets/ 의 모든 세트가 형식에 맞는지 (load 가 검증 실패 시 ValueError)
    for cs in content.all_sets():
        assert len(cs.data["slides"]) == content.SLIDE_COUNT


def _sample():
    return copy.deepcopy(json.loads(SAMPLE.read_text("utf-8")))


def test_sample_valid():
    assert content.validate(_sample()) == []


def test_validate_catches_wrong_count_and_order():
    d = _sample()
    d["slides"] = d["slides"][:5]
    assert any("6장" in e for e in content.validate(d))
    d = _sample()
    d["slides"][0], d["slides"][5] = d["slides"][5], d["slides"][0]
    errs = content.validate(d)
    assert any("cover" in e for e in errs) and any("cta" in e for e in errs)


def test_validate_long_title_line():
    d = _sample()
    d["slides"][1]["title"] = ["아주아주아주아주 긴 제목 줄"]
    assert any("9자" in e for e in content.validate(d))


def test_schedule_slots():
    from datetime import datetime
    from cardnews.schedule import KST, next_slot, slot_label, wait_seconds_until_slot
    mon = datetime(2026, 12, 14, 9, 47, tzinfo=KST)
    assert slot_label(next_slot(mon)) == "12/15(화) 오전 8시"
    assert slot_label(next_slot(datetime(2026, 12, 16, 9, 47, tzinfo=KST))) == "12/17(목) 오전 8시"
    assert slot_label(next_slot(datetime(2026, 12, 17, 9, 0, tzinfo=KST))) == "12/22(화) 오전 8시"
    assert wait_seconds_until_slot(datetime(2026, 12, 15, 7, 20, tzinfo=KST)) == 40 * 60
    assert wait_seconds_until_slot(datetime(2026, 12, 15, 8, 5, tzinfo=KST)) == 0
    # 예약 실행이 06:13 에 돌면 8시까지 기다린다 (바로 올리지 않음)
    assert wait_seconds_until_slot(datetime(2026, 12, 15, 6, 13, tzinfo=KST)) == 107 * 60


def test_review_message_mentions():
    msg = review_message("주제", "https://x", "c123, 456")
    assert msg.startswith("<users/c123> <users/456> [카드뉴스 검수 요청]")
    assert review_message("주제", "https://x").startswith("[카드뉴스")


def test_review_message_has_topic_and_link():
    msg = review_message("난청 신호", "https://drive.google.com/drive/folders/x")
    assert "난청 신호" in msg and "https://drive.google.com/drive/folders/x" in msg


class FakeIG(Instagram):
    def __init__(self):
        super().__init__("tok", "123")
        self.calls = []
        self.n = 0

    def _call(self, method, path, **params):
        self.calls.append((method, path, params))
        if method == "GET":
            return {"status_code": "FINISHED"}
        self.n += 1
        return {"id": str(self.n)}


def test_publish_carousel_flow():
    ig = FakeIG()
    media = ig.publish_carousel([f"https://x/{i}.jpg" for i in range(6)], "캡션", sleep=lambda s: None)
    posts = [c for c in ig.calls if c[0] == "POST"]
    assert len(posts) == 8  # 항목 6 + 캐러셀 1 + 게시 1
    assert all(p[2].get("is_carousel_item") == "true" for p in posts[:6])
    assert posts[6][2]["media_type"] == "CAROUSEL" and posts[6][2]["children"] == "1,2,3,4,5,6"
    assert posts[7][1].endswith("media_publish") and media == "8"


def test_publish_carousel_rejects_bad_count():
    with pytest.raises(InstagramError):
        FakeIG().publish_carousel(["https://x/1.jpg"], "c")


class FakeValues:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []
        self.retries = []

    def _exec(self, result=None):
        class R:
            def execute(_self, num_retries=0):
                self.retries.append(num_retries)
                return result or {}
        return R()

    def get(self, **kw):
        return self._exec({"values": [list(r) for r in self.rows]})

    def update(self, spreadsheetId, range, valueInputOption, body):
        self.calls.append(("update", range, body["values"][0]))
        return self._exec()

    def append(self, spreadsheetId, range, valueInputOption, insertDataOption, body):
        self.calls.append(("append", range, body["values"][0]))
        return self._exec()


def _sheet(rows):
    from cardnews.sheet import CardSheet
    s = CardSheet.__new__(CardSheet)
    s.id, s.tab = "sid", "cardnews"
    vals = FakeValues(rows)
    s.svc = type("S", (), {"values": lambda self: vals})()
    return s, vals


def test_sheet_upsert_appends_then_updates():
    from cardnews.sheet import HEADERS
    s, vals = _sheet([HEADERS])
    s.upsert("2026-12-03-x", topic="주제", status="검수 대기")
    kind, _, row = vals.calls[-1]
    assert kind == "append" and row[0] == "2026-12-03-x" and row[HEADERS.index("status")] == "검수 대기"
    s, vals = _sheet([HEADERS, row])
    s.upsert("2026-12-03-x", status="게시 완료", instagram_url="https://ig/p/1")
    kind, rng, row2 = vals.calls[-1]
    assert kind == "update" and rng == "cardnews!A2"
    assert row2[HEADERS.index("topic")] == "주제" and row2[HEADERS.index("status")] == "게시 완료"


def test_google_calls_retry_transient_errors():
    # 시트·드라이브 호출은 503 같은 일시 오류를 지수 백오프로 재시도해야 한다
    from cardnews.sheet import HEADERS
    from uploader.retry import GOOGLE_API_RETRIES
    s, vals = _sheet([HEADERS])
    s.upsert("2026-12-03-x", topic="주제")
    assert vals.retries and all(n == GOOGLE_API_RETRIES > 0 for n in vals.retries)


def test_numbered_folder_name():
    from cardnews.google_drive import numbered_name, strip_number
    existing = ["01.나이가 들면", "06.보청기 적응", "놓치기 쉬운 난청 초기 신호 4가지"]
    assert numbered_name("놓치기 쉬운 난청 초기 신호 4가지", existing) == "07.놓치기 쉬운 난청 초기 신호 4가지"
    assert numbered_name("보청기 적응", existing) == "06.보청기 적응"
    assert numbered_name("새 주제", []) == "01.새 주제"
    assert strip_number("12. 주제") == "주제"


def test_publish_via_buffer(monkeypatch, tmp_path):
    import cardnews.publish as pub

    monkeypatch.setattr(pub, "published_on_remote", lambda cs: False)

    class CS:
        slug, topic, caption = "s1", "주제", "캡션"
        state_file = tmp_path / "state.json"
        saved = {}

        def images(self):
            return [tmp_path / f"{i}.jpg" for i in range(6)]

        def save_state(self, **kw):
            CS.saved = kw

    class Host:
        deleted = []

        def __init__(self, *a):
            pass

        def cleanup_all(self):
            return 0

        def upload(self, path):
            return f"https://dl/{path.split('/')[-1]}", len(Host.deleted) + 1

        def resolve(self, url):
            raise AssertionError("Buffer 에는 다운로드 주소를 그대로 넘긴다")

        def delete(self, aid):
            Host.deleted.append(aid)

    class Buf:
        calls = []

        def __init__(self, key, ch):
            pass

        def create_carousel(self, urls, caption):
            Buf.calls.append((urls, caption))
            return "p9"

        def wait_until_sent(self, pid, timeout, sleep=None):
            return "https://instagram.com/p/z"

    sent = []
    monkeypatch.setenv("BUFFER_API_KEY", "k")
    monkeypatch.setenv("CARDNEWS_SHEET_ID", "")
    monkeypatch.setattr(pub, "pending", lambda: [CS()])
    monkeypatch.setattr(pub, "GitHubTempHost", Host)
    monkeypatch.setattr(pub, "Buffer", Buf)
    monkeypatch.setattr(pub, "Instagram", lambda *a: (_ for _ in ()).throw(AssertionError("Meta 사용 안 함")))
    monkeypatch.setattr(pub.chat, "send", lambda url, text: sent.append(text))
    assert pub.main([], sleep=lambda s: None) == 0
    assert len(Buf.calls[0][0]) == 6 and Buf.calls[0][0][0] == "https://dl/0.jpg"
    assert CS.saved["media_id"] == "buffer:p9" and CS.saved["permalink"] == "https://instagram.com/p/z"
    assert len(Host.deleted) == 6
    assert "https://instagram.com/p/z" in sent[-1]


def _pr(**kw):
    return {"number": 1, "draft": False, "labels": [], "created_at": "2026-12-08T00:00:00Z", **kw}


OK_CHECKS = [{"name": "review", "status": "completed", "conclusion": "success"}]


def test_auto_approve_decide():
    from datetime import datetime, timezone
    from cardnews.auto_approve import decide
    t = lambda h: datetime(2026, 12, 8, h, tzinfo=timezone.utc)
    c = "2026-12-08T00:00:00Z"
    assert decide(_pr(), c, [], [], OK_CHECKS, t(9))[0]
    assert not decide(_pr(), c, [], [], OK_CHECKS, t(5))[0]
    assert not decide(_pr(labels=[{"name": "검수 보류"}]), c, [], [], OK_CHECKS, t(9))[0]
    human = {"user": {"login": "kim", "type": "User"}, "created_at": "2026-12-08T01:00:00Z"}
    assert not decide(_pr(), c, [human], [], OK_CHECKS, t(9))[0]
    # 수정 커밋 이후엔 예전 댓글은 무시하고 8시간을 다시 센다
    assert decide(_pr(), "2026-12-08T02:00:00Z", [human], [], OK_CHECKS, t(9))[0]
    bot = {"user": {"login": "github-actions[bot]", "type": "Bot"}, "created_at": "2026-12-08T01:00:00Z"}
    assert decide(_pr(), c, [bot], [], OK_CHECKS, t(9))[0]
    assert not decide(_pr(), c, [], [], [{"status": "completed", "conclusion": "failure"}], t(9))[0]
    assert not decide(_pr(), c, [], [{"state": "CHANGES_REQUESTED", "user": None}], OK_CHECKS, t(9))[0]
    # 검수 요청 재전송(review 체크 재실행) 시점부터 다시 센다
    resent = [{"name": "review", "status": "completed", "conclusion": "success", "completed_at": "2026-12-08T05:00:00Z"}]
    assert not decide(_pr(), c, [], [], resent, t(10))[0]
    assert decide(_pr(), c, [], [], resent, t(11))[0]


def test_published_on_remote(tmp_path):
    import subprocess
    from cardnews import content
    from cardnews.publish import published_on_remote
    cs = content.CardSet.__new__(content.CardSet)
    cs.path = content.SETS / "x"

    def run(cmd, **kw):
        if cmd[1] == "fetch":
            return subprocess.CompletedProcess(cmd, 0)
        assert cmd[2].startswith("origin/main:sets/x/")
        return subprocess.CompletedProcess(cmd, 0, stdout='{"published_at": "2026-12-17T08:00:00+09:00"}')
    assert published_on_remote(cs, run=run)

    def missing(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 0 if cmd[1] == "fetch" else 128, stdout="")
    assert not published_on_remote(cs, run=missing)
