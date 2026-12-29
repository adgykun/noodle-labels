import shutil
from pathlib import Path

import yaml

from conftest import ROOT
from sync_off import collect_sync_items
from validate import validate_all, validate_product


def _clone(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "data", tmp_path / "data")
    return tmp_path


def _demo_path(root: Path) -> Path:
    return root / "data" / "demo-instant-noodle" / "product.yaml"


def test_demo_seed_passes_validation():
    assert validate_all(ROOT, check_history=False) == []


def test_substring_check_blocks_hallucination(tmp_path):
    root = _clone(tmp_path)
    p = _demo_path(root)
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    doc["versions"][0]["sections"]["sauce"].append("虚构牛肉提取物")
    p.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    errors = validate_all(root, check_history=False)
    assert any("ai_inferred" in e and "虚构牛肉提取物" in e for e in errors)


def test_ai_inferred_must_be_empty(tmp_path):
    root = _clone(tmp_path)
    p = _demo_path(root)
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    doc["versions"][0]["ai_inferred"].append("某种推断成分")
    p.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    errors = validate_all(root, check_history=False)
    assert any("ai_inferred 必须为空" in e for e in errors)


def test_fingerprint_recompute_mismatch(tmp_path):
    root = _clone(tmp_path)
    p = _demo_path(root)
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    doc["versions"][0]["fingerprint"]["chicken_flavor_type"] = "broth"
    p.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    errors = validate_all(root, check_history=False)
    assert any("chicken_flavor_type 与重算结果不一致" in e for e in errors)


def test_status_and_evidence_rules(tmp_path):
    root = _clone(tmp_path)
    p = _demo_path(root)
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    doc["status"] = "verified_by_script"
    doc["versions"][0]["evidence"] = "data/demo-instant-noodle/not-exists.webp"
    doc["versions"][0]["source_url"] = "not-a-url"
    p.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    errors = validate_all(root, check_history=False)
    assert any("status 必须是" in e for e in errors)
    assert any("evidence 文件不存在" in e for e in errors)
    assert any("source_url" in e for e in errors)


def test_empty_source_url_allowed(tmp_path):
    root = _clone(tmp_path)
    p = _demo_path(root)
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    doc["versions"][0]["source_url"] = None
    p.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    assert validate_all(root, check_history=False) == []


def test_ocr_text_append_only_against_head(synonyms):
    p = ROOT / "data" / "demo-instant-noodle" / "product.yaml"
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    head = {
        "2025-12-01": {"ocr_text": "更早的版本"},
        "2026-01-01": {"ocr_text": "旧的逐字转录"},
    }
    errors = validate_product(p, ROOT, synonyms, head)
    assert any("只追加不修改" in e for e in errors)
    assert any("删除了 HEAD 中已存在的版本" in e for e in errors)


def test_sync_off_dry_run_filters(tmp_path):
    root = _clone(tmp_path)
    assert collect_sync_items(root) == []

    # 构造一个符合同步条件的条目
    d = root / "data" / "sync-candidate"
    d.mkdir()
    (root / "data" / "demo-instant-noodle" / "demo-placeholder.webp").replace(
        d / "evidence.webp"
    )
    doc = yaml.safe_load((_demo_path(root)).read_text(encoding="utf-8"))
    doc["id"] = "sync-candidate"
    doc["brand"] = "候选品牌"
    doc["barcode"] = "8801234567890"
    doc["status"] = "verified"
    doc["versions"][0]["evidence"] = "data/sync-candidate/evidence.webp"
    (d / "product.yaml").write_text(
        yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    items = collect_sync_items(root)
    assert len(items) == 1
    assert items[0]["payload"]["code"] == "8801234567890"

    # ocr_text 含 □ 时拒绝同步
    doc["versions"][0]["ocr_text"] += "\n□"
    (d / "product.yaml").write_text(
        yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    assert collect_sync_items(root) == []


def test_originals_and_crop_must_exist(tmp_path):
    root = _clone(tmp_path)
    pid = "xinzhengcheng-tengjiao-fire-chicken"
    p = root / "data" / pid / "product.yaml"
    doc = yaml.safe_load(p.read_text(encoding="utf-8"))
    assert validate_all(root, check_history=False) == []

    doc["versions"][0]["originals"].append(f"data/{pid}/missing.jpg")
    doc["versions"][0]["ingredient_crop"] = f"data/{pid}/missing-crop.webp"
    p.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    errors = validate_all(root, check_history=False)
    assert any("originals 文件不存在" in e for e in errors)
    assert any("ingredient_crop 文件不存在" in e for e in errors)
