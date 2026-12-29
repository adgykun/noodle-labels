#!/usr/bin/env python3
"""noodle-labels 数据校验器：schema + 子串校验（拦幻觉）+ 指纹重算一致性 + 版本史保护。

用法：
    python scripts/validate.py                 # 校验 data/*/product.yaml
    python scripts/validate.py --no-check-history
    python scripts/validate.py --root /path/to/repo

退出码：0 全部通过；1 存在错误。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fingerprint import (  # noqa: E402
    CHICKEN_TYPES,
    DEFAULT_SYNONYMS,
    FINGERPRINT_KEYS,
    compute_fingerprint,
    find_hallucinations,
    load_synonyms,
)

ROOT = Path(__file__).resolve().parent.parent
TOP_REQUIRED = ("id", "name", "brand", "manufacturer", "market", "barcode", "status", "versions")
VERSION_REQUIRED = ("as_of", "evidence", "source_url", "ocr_text", "sections", "fingerprint", "ai_inferred")
SECTION_KEYS = ("cake", "sauce", "vegetable")
ALLOWED_STATUS = ("unverified", "verified")
ALLOWED_MARKET = ("CN", "EXPORT")
ALLOWED_IMAGE_EXT = {".webp", ".png", ".jpg", ".jpeg"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BARCODE_RE = re.compile(r"^\d{8,14}$")


def _load_yaml(path: Path) -> Any:
    import yaml

    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _head_versions(root: Path) -> dict[str, dict[str, dict[str, Any]]]:
    """从 git HEAD 读取已提交的 (id -> as_of -> version)，用于保护 ocr_text 只追加不修改。"""
    try:
        files = subprocess.check_output(
            ["git", "-C", str(root), "ls-tree", "-r", "--name-only", "HEAD", "data/"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).splitlines()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return {}
    result: dict[str, dict[str, dict[str, Any]]] = {}
    for rel in files:
        if not rel.endswith("product.yaml"):
            continue
        try:
            raw = subprocess.check_output(
                ["git", "-C", str(root), "show", f"HEAD:{rel}"],
                text=True,
                stderr=subprocess.DEVNULL,
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
        import yaml

        doc = yaml.safe_load(raw)
        if not isinstance(doc, dict) or not isinstance(doc.get("versions"), list):
            continue
        pid = str(doc.get("id", ""))
        by_date = {str(v.get("as_of")): v for v in doc["versions"] if isinstance(v, dict)}
        result[pid] = by_date
    return result


def _check_image_ref(errors: list[str], root: Path, tag: str, field: str, ref: Any) -> None:
    s = str(ref or "")
    if not s:
        errors.append(f"{tag}: {field} 不能为空")
        return
    p = (root / s).resolve()
    try:
        rel = p.relative_to(root.resolve()).as_posix()
    except ValueError:
        rel = ""
    if not rel or not rel.startswith("data/"):
        errors.append(f"{tag}: {field} 必须位于 data/ 内且为相对路径: {s}")
    elif p.suffix.lower() not in ALLOWED_IMAGE_EXT:
        errors.append(f"{tag}: {field} 仅允许 webp/png/jpg/jpeg: {s}")
    elif not p.is_file():
        errors.append(f"{tag}: {field} 文件不存在: {s}")


def validate_product(
    path: Path,
    root: Path,
    synonyms: dict[str, Any],
    head_by_date: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
    """校验单个 product.yaml，返回错误列表（空列表表示通过）。"""
    errors: list[str] = []
    rel = path.relative_to(root).as_posix()

    try:
        doc = _load_yaml(path)
    except Exception as exc:  # noqa: BLE001
        return [f"{rel}: YAML 解析失败: {exc}"]

    if not isinstance(doc, dict):
        return [f"{rel}: 顶层必须是 YAML 映射"]

    for key in TOP_REQUIRED:
        if key not in doc:
            errors.append(f"{rel}: 缺少顶层字段 {key}")

    pid = str(doc.get("id", ""))
    if pid and pid != path.parent.name:
        errors.append(f"{rel}: id({pid}) 与目录名({path.parent.name}) 不一致")

    if "market" in doc and doc["market"] not in ALLOWED_MARKET:
        errors.append(f"{rel}: market 必须是 CN 或 EXPORT，实际为 {doc['market']!r}")

    if "barcode" in doc and doc["barcode"] is not None:
        if not isinstance(doc["barcode"], str) or not BARCODE_RE.match(doc["barcode"]):
            errors.append(f"{rel}: barcode 必须是 8~14 位数字字符串或 null")

    if "status" in doc and doc["status"] not in ALLOWED_STATUS:
        errors.append(f"{rel}: status 必须是 unverified 或 verified，实际为 {doc['status']!r}")

    versions = doc.get("versions")
    if not isinstance(versions, list) or not versions:
        errors.append(f"{rel}: versions 必须是非空列表")
        return errors

    seen_dates: set[str] = set()
    prev_date = ""
    for idx, v in enumerate(versions):
        tag = f"{rel} versions[{idx}]"
        if not isinstance(v, dict):
            errors.append(f"{tag}: 必须是映射")
            continue
        for key in VERSION_REQUIRED:
            if key not in v:
                errors.append(f"{tag}: 缺少字段 {key}")

        as_of = str(v.get("as_of", ""))
        if not DATE_RE.match(as_of):
            errors.append(f"{tag}: as_of 必须是 YYYY-MM-DD")
        if as_of in seen_dates:
            errors.append(f"{tag}: as_of={as_of} 重复")
        seen_dates.add(as_of)
        if prev_date and as_of < prev_date:
            errors.append(f"{tag}: as_of 必须按时间递增（{as_of} < {prev_date}）")
        prev_date = as_of

        evidence = str(v.get("evidence", ""))
        if not evidence:
            errors.append(f"{tag}: 缺少证据图路径 evidence")
        else:
            ev_path = (root / evidence).resolve()
            try:
                ev_rel = ev_path.relative_to(root.resolve()).as_posix()
            except ValueError:
                ev_rel = ""
            if not ev_rel or not ev_rel.startswith("data/"):
                errors.append(f"{tag}: evidence 必须位于 data/ 内且为相对路径: {evidence}")
            elif ev_path.suffix.lower() not in ALLOWED_IMAGE_EXT:
                errors.append(f"{tag}: evidence 仅允许 webp/png/jpg/jpeg: {evidence}")
            elif not ev_path.is_file():
                errors.append(f"{tag}: evidence 文件不存在: {evidence}")

        # 用户原图（原样保存）与辅助裁剪图
        originals = v.get("originals")
        if originals is not None:
            if not isinstance(originals, list) or not originals:
                errors.append(f"{tag}: originals 必须是非空图片路径列表")
            else:
                for ref in originals:
                    _check_image_ref(errors, root, tag, "originals", ref)
        if v.get("ingredient_crop") is not None:
            _check_image_ref(errors, root, tag, "ingredient_crop", v["ingredient_crop"])

        source_url = v.get("source_url")
        if source_url is not None and source_url != "":
            if not isinstance(source_url, str) or not source_url.startswith(("http://", "https://")):
                errors.append(f"{tag}: source_url 必须为空或完整的 http(s) 链接")

        ocr_text = v.get("ocr_text")
        if not isinstance(ocr_text, str) or not ocr_text.strip():
            errors.append(f"{tag}: ocr_text 必须是非空字符串")
            continue

        sections = v.get("sections")
        if not isinstance(sections, dict):
            errors.append(f"{tag}: sections 必须是映射")
        else:
            for sk in SECTION_KEYS:
                if sk not in sections:
                    errors.append(f"{tag}: sections 缺少 {sk}")
                elif not isinstance(sections[sk], list) or not all(
                    isinstance(x, str) for x in sections[sk]
                ):
                    errors.append(f"{tag}: sections.{sk} 必须是字符串列表")
            # 子串校验：每个提取成分必须逐字出现在 ocr_text 中，否则报 ai_inferred
            hallucinations = find_hallucinations(sections, ocr_text)
            if hallucinations:
                errors.append(
                    f"{tag}: ai_inferred 违规（提取成分不是 ocr_text 子串）: {', '.join(hallucinations)}"
                )

        ai_inferred = v.get("ai_inferred")
        if not isinstance(ai_inferred, list):
            errors.append(f"{tag}: ai_inferred 必须是列表")
        elif ai_inferred:
            errors.append(f"{tag}: ai_inferred 必须为空（禁止 AI 推断成分入库）: {ai_inferred}")

        # 指纹重算一致性
        expected_fp = compute_fingerprint(ocr_text, synonyms)
        fp = v.get("fingerprint")
        if not isinstance(fp, dict):
            errors.append(f"{tag}: fingerprint 必须是映射")
        else:
            for fk in FINGERPRINT_KEYS:
                if fk not in fp:
                    errors.append(f"{tag}: fingerprint 缺少 {fk}")
            if isinstance(fp.get("chicken_flavor_type"), str) and fp["chicken_flavor_type"] not in CHICKEN_TYPES:
                errors.append(f"{tag}: fingerprint.chicken_flavor_type 非法")
            for fk in FINGERPRINT_KEYS:
                if fk in fp and fp[fk] != expected_fp[fk]:
                    errors.append(
                        f"{tag}: fingerprint.{fk} 与重算结果不一致 "
                        f"(文件={fp[fk]!r}, 重算={expected_fp[fk]!r})"
                    )

        # 版本史保护：同 as_of 的 ocr_text 不得改写
        if head_by_date and as_of in head_by_date:
            head_ocr = head_by_date[as_of].get("ocr_text")
            if head_ocr != ocr_text:
                errors.append(f"{tag}: ocr_text 与 HEAD 中同 as_of({as_of}) 不一致（只追加不修改）")

    if head_by_date:
        missing = sorted(set(head_by_date) - seen_dates)
        if missing:
            errors.append(f"{rel}: 删除了 HEAD 中已存在的版本: {', '.join(missing)}")

    return errors


def validate_all(root: Path = ROOT, check_history: bool = True) -> list[str]:
    synonyms = load_synonyms(root / "data" / "synonyms.yaml")
    head = _head_versions(root) if check_history else {}
    files = sorted((root / "data").glob("*/product.yaml"))
    if not files:
        return ["data/ 下未找到任何 product.yaml"]
    errors: list[str] = []
    for path in files:
        pid = path.parent.name
        errors.extend(validate_product(path, root, synonyms, head.get(pid)))
    return errors


def main() -> None:
    ap = argparse.ArgumentParser(description="校验 noodle-labels 数据目录")
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--no-check-history", action="store_true")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    args = ap.parse_args()

    errors = validate_all(args.root, check_history=not args.no_check_history)
    if args.json:
        print(json.dumps({"ok": not errors, "errors": errors}, ensure_ascii=False, indent=2))
    elif errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
    else:
        print("OK: 全部 product.yaml 通过校验")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
