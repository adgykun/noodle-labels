import shutil
from pathlib import Path

from conftest import ROOT
from check_duplicate import check, load_index


def _clone(tmp_path: Path) -> Path:
    shutil.copytree(ROOT / "data", tmp_path / "data")
    return tmp_path


def test_index_covers_all_originals():
    items = load_index(ROOT)
    by_id = {x["id"]: x for x in items}
    assert "xinzhengcheng-tengjiao-fire-chicken" in by_id
    assert len(by_id["xinzhengcheng-tengjiao-fire-chicken"]["images"]) == 4  # 3 原图 + 1 裁剪辅助图
    assert "xinzhengcheng-majiang-duoduo-fire-chicken" in by_id
    assert len(by_id["xinzhengcheng-majiang-duoduo-fire-chicken"]["images"]) == 4


def test_duplicate_image_barcode_name_and_ocr(tmp_path):
    root = _clone(tmp_path)
    rel = "data/xinzhengcheng-tengjiao-fire-chicken/2026-11-20-01-front.jpg"
    img = root / rel
    import yaml

    doc = yaml.safe_load((img.parent / "product.yaml").read_text(encoding="utf-8"))
    findings = check(
        [img],
        barcode="6970070879209",
        name=str(doc["name"]),
        ocr_text=str(doc["versions"][0]["ocr_text"]),
        root=root,
    )
    assert any("[DUPLICATE_IMAGE]" in f and "2026-11-20-01-front.jpg" in f for f in findings)
    assert any("[DUPLICATE_BARCODE]" in f for f in findings)
    assert any("[SIMILAR_NAME]" in f for f in findings)
    assert any("[SIMILAR_OCR]" in f for f in findings)


def test_distinct_product_not_flagged(tmp_path):
    root = _clone(tmp_path)
    img = tmp_path / "brand-new-unseen.jpg"
    img.write_bytes(b"not-in-repo-bytes")
    assert check([img], name="完全不相关的测试产品名", root=root) == []
    # 空条码不应误报
    assert check([], barcode="", root=root) == []
