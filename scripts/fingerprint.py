#!/usr/bin/env python3
"""noodle-labels 五件套指纹规则引擎（纯规则，不调用 LLM）。

五项：
  chicken_flavor_type: flavor_powder | broth | none | unknown
  capsicum_oleoresin:  true | false | null
  paprika_oleoresin:   true | false | null
  syrup_system:        list[str]（规范名，按同义词表顺序去重）
  umami_stack:         list[str]（规范名，按同义词表顺序去重）

判定优先级与边界（与 AGENTS.md 一致）：
  - chicken_flavor_type：先判 flavor_powder，再判 broth；均无命中且 ocr_text 含 □ 或为空 → unknown；
    否则 → none。
  - capsicum_oleoresin / paprika_oleoresin：ocr_text 为空 → null；命中别名 → true；否则 → false。
  - 所有匹配均为别名子串命中，不做语义补全。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SYNONYMS = ROOT / "data" / "synonyms.yaml"
CHICKEN_TYPES = ("flavor_powder", "broth", "none", "unknown")
FINGERPRINT_KEYS = (
    "chicken_flavor_type",
    "capsicum_oleoresin",
    "paprika_oleoresin",
    "syrup_system",
    "umami_stack",
)


def load_synonyms(path: Path | str = DEFAULT_SYNONYMS) -> dict[str, Any]:
    import yaml

    p = Path(path)
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"同义词表必须是 YAML 映射: {p}")
    return data


def _hit_any(text: str, aliases: Any) -> str | None:
    """返回第一个命中的别名字符串（英文忽略大小写），无命中返回 None。"""
    if not text or not isinstance(aliases, (list, tuple)):
        return None
    low = text.lower()
    for alias in aliases:
        a = str(alias).strip()
        if a and (a in text or a.lower() in low):
            return a
    return None


def _match_normalized(text: str, groups: dict[str, Any]) -> list[str]:
    """按「最长别名优先、不重叠」贪心匹配，返回规范名（按同义词表顺序去重）。

    避免 high fructose corn syrup 命中的同时，把其中的 corn syrup 误判为玉米糖浆。
    """
    low = (text or "").lower()
    pairs: list[tuple[str, str]] = []
    for canonical, aliases in (groups or {}).items():
        for alias in aliases or []:
            a = str(alias).strip()
            if a:
                pairs.append((a, str(canonical)))
    covered: list[tuple[int, int]] = []
    matched: set[str] = set()
    for alias, canonical in sorted(pairs, key=lambda kv: -len(kv[0])):
        needle = alias.lower()
        pos = 0
        while True:
            i = low.find(needle, pos)
            if i < 0:
                break
            j = i + len(needle)
            if not any(not (j <= s or i >= e) for s, e in covered):
                covered.append((i, j))
                matched.add(canonical)
            pos = i + 1
    order = list(dict.fromkeys(str(k) for k in (groups or {}).keys()))
    return [k for k in order if k in matched]


def compute_fingerprint(ocr_text: str, synonyms: dict[str, Any]) -> dict[str, Any]:
    """仅根据 ocr_text 与同义词表计算指纹，不读其它字段、不做推断。"""
    text = ocr_text or ""
    has_text = bool(text.strip())
    chicken_cfg = synonyms.get("chicken_flavor_type") or {}

    if _hit_any(text, chicken_cfg.get("flavor_powder", [])):
        chicken = "flavor_powder"
    elif _hit_any(text, chicken_cfg.get("broth", [])):
        chicken = "broth"
    elif not has_text or "□" in text:
        chicken = "unknown"
    else:
        chicken = "none"

    capsicum_hit = _hit_any(text, synonyms.get("capsicum_oleoresin", []))
    paprika_hit = _hit_any(text, synonyms.get("paprika_oleoresin", []))
    capsicum: bool | None = True if capsicum_hit else (None if not has_text else False)
    paprika: bool | None = True if paprika_hit else (None if not has_text else False)

    syrup_system = _match_normalized(text, synonyms.get("syrup_system"))
    umami_stack = _match_normalized(text, synonyms.get("umami_stack"))

    return {
        "chicken_flavor_type": chicken,
        "capsicum_oleoresin": capsicum,
        "paprika_oleoresin": paprika,
        "syrup_system": syrup_system,
        "umami_stack": umami_stack,
    }


def find_hallucinations(sections: dict[str, Any], ocr_text: str) -> list[str]:
    """返回 sections 中不是 ocr_text 逐字子串的成分（ai_inferred 违规项）。"""
    text = ocr_text or ""
    found: list[str] = []
    for part, items in (sections or {}).items():
        if not isinstance(items, list):
            continue
        for item in items:
            s = str(item)
            if s not in text:
                found.append(f"{part}:{s}")
    return found


def main() -> None:
    ap = argparse.ArgumentParser(description="计算 ocr_text 的五件套指纹")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--text", help="直接传入配料表文本")
    src.add_argument("--text-file", type=Path, help="从文件读取配料表文本")
    ap.add_argument("--synonyms", type=Path, default=DEFAULT_SYNONYMS)
    args = ap.parse_args()

    if args.text is not None:
        text = args.text
    elif args.text_file is not None:
        text = args.text_file.read_text(encoding="utf-8")
    else:
        ap.error("需要 --text 或 --text-file")

    synonyms = load_synonyms(args.synonyms)
    print(json.dumps(compute_fingerprint(text, synonyms), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
