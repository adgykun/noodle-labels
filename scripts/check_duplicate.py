#!/usr/bin/env python3
"""录入前去重检查：原图 SHA-256 / 条码 / 产品名 / 配料表相似度。

用途：上传量大时避免「同一张图传两次」「忘记已经录过某款产品」。
纯标准库 + PyYAML，不联网、不修改仓库。

用法：
    python scripts/check_duplicate.py                          # 仅查看已收录库存摘要
    python scripts/check_duplicate.py a.jpg b.jpg              # 检查待录入原图
    python scripts/check_duplicate.py --barcode 6970070879209 --name "麻酱多多火鸡面" a.jpg
    python scripts/check_duplicate.py --ocr ocr.txt            # 检查转录文本是否与已有版本重复
    python scripts/check_duplicate.py --strict a.jpg           # 有重复时退出码为 2

退出码：0 无阻断；2 使用 --strict 且发现重复；1 参数/文件错误。
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
IMAGE_EXT = {".webp", ".png", ".jpg", ".jpeg"}
NAME_THRESHOLD = 0.85
OCR_THRESHOLD = 0.88


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _norm(text: str) -> str:
    return re.sub(r"[\s\u3000()（）\[\]【】、，,。.;；:：·\-—_]+", "", (text or "").lower())


def _ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def load_index(root: Path = ROOT) -> list[dict[str, Any]]:
    """扫描 data/*/product.yaml 与所有图片，返回库存索引。"""
    import yaml

    items: list[dict[str, Any]] = []
    for p in sorted((root / "data").glob("*/product.yaml")):
        doc = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        images: dict[str, str] = {}
        for v in doc.get("versions") or []:
            refs = [v.get("evidence"), v.get("ingredient_crop")]
            refs += list(v.get("originals") or [])
            for ref in refs:
                if not ref:
                    continue
                img = (root / str(ref)).resolve()
                if img.is_file() and img.suffix.lower() in IMAGE_EXT:
                    images[sha256_file(img)] = str(ref)
        items.append(
            {
                "id": str(doc.get("id", p.parent.name)),
                "name": str(doc.get("name", "")),
                "brand": str(doc.get("brand", "")),
                "barcode": str(doc.get("barcode") or ""),
                "status": str(doc.get("status", "unverified")),
                "versions": [
                    {
                        "as_of": str(v.get("as_of", "")),
                        "ocr_text": str(v.get("ocr_text", "")),
                        "fingerprint": v.get("fingerprint") or {},
                    }
                    for v in (doc.get("versions") or [])
                ],
                "images": images,
            }
        )
    return items


def print_inventory(items: list[dict[str, Any]]) -> None:
    img_count = sum(len(x["images"]) for x in items)
    print(f"已收录 {len(items)} 个产品、{img_count} 张图（含原图与辅助裁剪图）")
    for x in items:
        dates = ", ".join(v["as_of"] for v in x["versions"])
        print(f"  - {x['id']} | {x['name']} | 条码 {x['barcode'] or '—'} | 版本 {dates} | {x['status']}")


def check(
    images: list[Path],
    barcode: str = "",
    name: str = "",
    ocr_text: str = "",
    root: Path = ROOT,
) -> list[str]:
    """返回发现的问题列表（空列表表示未发现重复）。"""
    items = load_index(root)
    findings: list[str] = []
    name_n = _norm(name)
    ocr_n = _norm(ocr_text)

    for img in images:
        if not img.is_file():
            print(f"WARN: 文件不存在，跳过: {img}", file=sys.stderr)
            continue
        digest = sha256_file(img)
        for item in items:
            if digest in item["images"]:
                findings.append(
                    f"[DUPLICATE_IMAGE] {img.name} 与已收录原图字节完全一致："
                    f"{item['id']} / {item['images'][digest]} → 直接跳过，不要重复上传"
                )

    if barcode:
        for item in items:
            if item["barcode"] and item["barcode"] == barcode:
                findings.append(
                    f"[DUPLICATE_BARCODE] 条码 {barcode} 已属于 {item['id']}（{item['name']}）"
                    f" → 若为换配方，请在该产品 versions 追加新条目，勿新建产品"
                )

    if name_n:
        for item in items:
            r = _ratio(name_n, _norm(item["name"]))
            if r >= NAME_THRESHOLD:
                findings.append(
                    f"[SIMILAR_NAME] 「{name}」与 {item['id']}（{item['name']}）相似度 {r:.2f}"
                    f" → 请核对是否同一款，避免重复建库"
                )

    if ocr_n:
        best = (0.0, "", "")
        for item in items:
            for v in item["versions"]:
                r = _ratio(ocr_n, _norm(v["ocr_text"]))
                if r > best[0]:
                    best = (r, item["id"], v["as_of"])
        if best[0] >= OCR_THRESHOLD:
            findings.append(
                f"[SIMILAR_OCR] 配料表与 {best[1]} ({best[2]}) 相似度 {best[0]:.2f}"
                f" → 可能是同款或换配方，请核对后再决定新建还是追加版本"
            )
        elif best[0] > 0.5:
            print(f"INFO: 最接近的已有配料表为 {best[1]} ({best[2]})，相似度 {best[0]:.2f}（低于阈值）")

    return findings


def main() -> None:
    ap = argparse.ArgumentParser(description="noodle-labels 录入前去重检查")
    ap.add_argument("images", nargs="*", type=Path, help="待录入的原图路径")
    ap.add_argument("--barcode", default="", help="待录入条码（可选）")
    ap.add_argument("--name", default="", help="待录入产品名（可选）")
    ap.add_argument("--ocr", type=Path, default=None, help="待录入 ocr_text 文件路径（可选）")
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--strict", action="store_true", help="发现重复时退出码为 2")
    args = ap.parse_args()

    items = load_index(args.root)
    if not args.images and not args.barcode and not args.name and not args.ocr:
        print_inventory(items)
        return

    ocr_text = args.ocr.read_text(encoding="utf-8") if args.ocr else ""
    findings = check(args.images, args.barcode, args.name, ocr_text, args.root)
    if findings:
        print(f"发现 {len(findings)} 条重复/疑似重复：")
        for f in findings:
            print("  " + f)
        sys.exit(2 if args.strict else 0)
    print(f"OK: 未发现重复（已比对 {len(items)} 个产品、"
          f"{sum(len(x['images']) for x in items)} 张图）")


if __name__ == "__main__":
    main()
