"""세트 폴더(sets/<날짜>-<영문-슬러그>/content.json) 읽기와 검증."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

SLIDE_COUNT = 6
TYPES = {"cover", "content", "cta"}
ROOT = Path(__file__).resolve().parent.parent
SETS = ROOT / "sets"


@dataclass
class CardSet:
    path: Path
    data: dict

    @property
    def slug(self) -> str:
        return self.path.name

    @property
    def topic(self) -> str:
        return self.data["topic"]

    @property
    def caption(self) -> str:
        return self.data["caption"]

    @property
    def out_dir(self) -> Path:
        return self.path / "out"

    def images(self) -> list[Path]:
        return sorted(self.out_dir.glob("*.jpg"))

    @property
    def state_file(self) -> Path:
        return self.path / "state.json"

    def state(self) -> dict:
        if self.state_file.exists():
            return json.loads(self.state_file.read_text("utf-8"))
        return {}

    def save_state(self, **kv) -> None:
        st = self.state()
        st.update(kv)
        self.state_file.write_text(json.dumps(st, ensure_ascii=False, indent=2) + "\n", "utf-8")


def validate(data: dict) -> list[str]:
    errs: list[str] = []
    for key in ("topic", "brand", "slides", "caption"):
        if not data.get(key):
            errs.append(f"'{key}' 가 비어 있습니다")
    slides = data.get("slides") or []
    if len(slides) != SLIDE_COUNT:
        errs.append(f"슬라이드는 {SLIDE_COUNT}장이어야 합니다 (현재 {len(slides)}장)")
    for i, s in enumerate(slides, 1):
        t = s.get("type")
        if t not in TYPES:
            errs.append(f"{i}장: type 은 {sorted(TYPES)} 중 하나")
            continue
        if not s.get("title"):
            errs.append(f"{i}장: title 이 비어 있습니다")
        need = {"cover": "sub", "content": "bullets", "cta": "body"}[t]
        if not s.get(need):
            errs.append(f"{i}장: {need} 가 비어 있습니다")
        for line in s.get("title", []):
            if len(line.replace("*", "")) > 9:
                errs.append(f"{i}장: 제목 한 줄은 9자 이하 권장 ('{line}')")
    if slides:
        if slides[0].get("type") != "cover":
            errs.append("1장은 cover 여야 합니다")
        if slides[-1].get("type") != "cta":
            errs.append("마지막 장은 cta 여야 합니다")
    if len(data.get("caption", "")) > 2200:
        errs.append("캡션은 2,200자 이하")
    if data.get("caption", "").count("#") > 30:
        errs.append("해시태그는 30개 이하")
    return errs


def load(path: Path) -> CardSet:
    data = json.loads((path / "content.json").read_text("utf-8"))
    errs = validate(data)
    if errs:
        raise ValueError(f"{path.name}: " + " / ".join(errs))
    return CardSet(path, data)


def all_sets() -> list[CardSet]:
    if not SETS.exists():
        return []
    return [load(p) for p in sorted(SETS.iterdir()) if (p / "content.json").exists()]
