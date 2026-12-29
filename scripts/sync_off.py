#!/usr/bin/env python3
"""把「有条码且 verified」的条目同步到 Open Food Facts（官方 SDK）。

安全边界：
  - 默认 dry-run，只打印拟提交内容，绝不联网写入。
  - 只有显式传入 --push --confirm-sync 才会调用 api.product.update()。
  - 需要环境变量 OFF_USERNAME / OFF_PASSWORD（Open Food Facts 账号凭据）。
  - ocr_text 含 □ 占位符的条目拒绝同步（未完整核对）。
  - 只同步最新 as_of 版本；DEMO 条目与 barcode=null 会自动跳过。

许可：data/ 目录采用 ODbL-1.0，同步至 Open Food Facts 即按 ODbL 发布数据，
推送前请确认你有权发布该来源的配料表数据（详见 README.md）。

用法：
    python scripts/sync_off.py                       # dry-run
    OFF_USERNAME=xxx OFF_PASSWORD=yyy \\
      python scripts/sync_off.py --push --confirm-sync
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate import _load_yaml  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
USER_AGENT = "noodle-labels/1.0 (https://github.com/adgykun/noodle-labels)"


def collect_sync_items(root: Path = ROOT) -> list[dict[str, Any]]:
    """返回符合「有条码 + verified + 无 □」条件的最新版本条目。"""
    items: list[dict[str, Any]] = []
    skipped: list[str] = []
    for path in sorted((root / "data").glob("*/product.yaml")):
        doc = _load_yaml(path)
        if not isinstance(doc, dict):
            continue
        pid = str(doc.get("id", path.parent.name))
        barcode = doc.get("barcode")
        status = doc.get("status")
        if str(doc.get("brand", "")).startswith("DEMO") or pid.startswith("demo-"):
            skipped.append(f"{pid}: DEMO 虚构条目")
            continue
        if not barcode:
            skipped.append(f"{pid}: barcode 为 null")
            continue
        if status != "verified":
            skipped.append(f"{pid}: status={status}（仅同步 verified）")
            continue
        versions = doc.get("versions") or []
        if not versions:
            skipped.append(f"{pid}: 无版本")
            continue
        latest = max(versions, key=lambda v: str(v.get("as_of", "")))
        ocr_text = str(latest.get("ocr_text", "")).strip()
        if "□" in ocr_text:
            skipped.append(f"{pid}: ocr_text 含 □ 占位符，拒绝同步")
            continue
        payload = {
            "code": str(barcode),
            "product_name": str(doc.get("name", "")),
            "brands": str(doc.get("brand", "")),
            "manufacturer": str(doc.get("manufacturer", "")),
            "ingredients_text": ocr_text,
        }
        items.append(
            {
                "id": pid,
                "as_of": str(latest.get("as_of", "")),
                "source_url": str(latest.get("source_url", "")),
                "evidence": str(latest.get("evidence", "")),
                "payload": payload,
            }
        )
    return items


def main() -> None:
    ap = argparse.ArgumentParser(description="同步 verified 且有条码的条目到 Open Food Facts")
    ap.add_argument("--push", action="store_true", help="实际写入（默认仅 dry-run）")
    ap.add_argument("--confirm-sync", action="store_true", help="与 --push 同时使用以确认发布")
    ap.add_argument("--root", type=Path, default=ROOT)
    args = ap.parse_args()

    items = collect_sync_items(args.root)
    if not items:
        print("没有符合同步条件的条目（需 barcode 非空、status=verified、ocr_text 无 □）")
        return

    if args.push and not args.confirm_sync:
        ap.error("实际推送必须同时传入 --push 与 --confirm-sync")

    if not args.push:
        print("=== DRY-RUN（未写入 Open Food Facts）===")
        for item in items:
            print(f"\n[{item['id']}] as_of={item['as_of']}")
            print(f"  source_url: {item['source_url']}")
            print(f"  evidence:   {item['evidence']}")
            print("  payload:    " + json.dumps(item["payload"], ensure_ascii=False))
        print("\n确认无误后设置 OFF_USERNAME / OFF_PASSWORD 并加 --push --confirm-sync 推送。")
        return

    username = os.environ.get("OFF_USERNAME")
    password = os.environ.get("OFF_PASSWORD")
    if not username or not password:
        ap.error("推送需要环境变量 OFF_USERNAME 与 OFF_PASSWORD")

    try:
        import openfoodfacts
    except ImportError as exc:
        ap.error(f"缺少官方 SDK: pip install openfoodfacts ({exc})")

    api = openfoodfacts.API(user_agent=USER_AGENT, username=username, password=password)
    for item in items:
        print(f"推送 {item['id']} ({item['payload']['code']}) ...")
        result = api.product.update(item["payload"])
        print("  -> " + json.dumps(result, ensure_ascii=False)[:400])


if __name__ == "__main__":
    main()
