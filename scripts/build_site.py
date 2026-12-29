#!/usr/bin/env python3
"""用 Jinja2 渲染静态站到 site/：产品对比矩阵、五件套指纹表、证据缩略图、版本历史时间线。

用法：
    python scripts/build_site.py
    python scripts/build_site.py --root /path/to/repo --out /path/to/site
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate import _load_yaml  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "templates" / "index.html.j2"


def _bool_label(value: Any) -> str:
    if value is True:
        return "是"
    if value is False:
        return "否"
    return "未知"


def _load_products(root: Path, out_dir: Path) -> list[dict[str, Any]]:
    products: list[dict[str, Any]] = []
    for path in sorted((root / "data").glob("*/product.yaml")):
        doc = _load_yaml(path)
        if not isinstance(doc, dict):
            continue
        pid = str(doc.get("id", path.parent.name))
        versions: list[dict[str, Any]] = []
        for v in sorted(doc.get("versions", []), key=lambda x: str(x.get("as_of", "")), reverse=True):
            evidence = str(v.get("evidence", ""))

            def _publish(ref: str) -> str:
                if not ref:
                    return ""
                p = (root / ref).resolve()
                if not p.is_file():
                    return ""
                rel_dst = Path("evidence") / pid / p.name
                dst = out_dir / rel_dst
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dst)
                return rel_dst.as_posix()

            thumb = _publish(evidence)
            originals = [
                {"src": src, "name": Path(str(ref)).name}
                for ref in (v.get("originals") or [])
                if (src := _publish(str(ref)))
            ]
            crop = _publish(str(v.get("ingredient_crop") or ""))
            fp = v.get("fingerprint") or {}
            versions.append(
                {
                    "as_of": str(v.get("as_of", "")),
                    "evidence": evidence,
                    "thumb": thumb,
                    "originals": originals,
                    "crop": crop,
                    "source_url": str(v.get("source_url") or ""),
                    "ocr_text": str(v.get("ocr_text", "")).strip(),
                    "sections": v.get("sections") or {},
                    "ai_inferred": v.get("ai_inferred") or [],
                    "chicken": str(fp.get("chicken_flavor_type", "unknown")),
                    "capsicum": _bool_label(fp.get("capsicum_oleoresin")),
                    "paprika": _bool_label(fp.get("paprika_oleoresin")),
                    "syrup": "、".join(fp.get("syrup_system") or []) or "—",
                    "umami": "、".join(fp.get("umami_stack") or []) or "—",
                }
            )
        is_demo = pid.startswith("demo-") or str(doc.get("brand", "")).startswith("DEMO")
        products.append(
            {
                "id": pid,
                "name": str(doc.get("name", "")),
                "brand": str(doc.get("brand", "")),
                "manufacturer": str(doc.get("manufacturer", "")),
                "market": str(doc.get("market", "")),
                "barcode": doc.get("barcode"),
                "status": str(doc.get("status", "unverified")),
                "is_demo": is_demo,
                "versions": versions,
                "latest": versions[0] if versions else None,
            }
        )
    return products


def build(root: Path = ROOT, out_dir: Path | None = None) -> Path:
    from jinja2 import Environment, FileSystemLoader, select_autoescape

    out = out_dir or (root / "site")
    out.mkdir(parents=True, exist_ok=True)
    products = _load_products(root, out)
    synonyms = _load_yaml(root / "data" / "synonyms.yaml") or {}
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE.parent)),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    html = env.get_template(TEMPLATE.name).render(
        products=products,
        synonyms=synonyms,
        product_count=len(products),
        version_count=sum(len(p["versions"]) for p in products),
        evidence_count=sum(len(v["originals"]) or (1 if v["thumb"] else 0) for p in products for v in p["versions"]),
    )
    (out / "index.html").write_text(html, encoding="utf-8")
    return out / "index.html"


def main() -> None:
    ap = argparse.ArgumentParser(description="渲染 noodle-labels 静态站")
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    index = build(args.root, args.out)
    print(f"OK: 已生成 {index}")


if __name__ == "__main__":
    main()
