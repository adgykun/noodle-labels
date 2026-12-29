from conftest import ROOT
from build_site import build


def test_build_site_renders_all_sections_and_evidence(tmp_path):
    out = build(ROOT, tmp_path / "site")
    html = out.read_text(encoding="utf-8")
    assert "产品对比矩阵" in html
    assert "五件套指纹表" in html
    assert "原图与裁剪辅助图" in html
    assert "版本历史时间线" in html
    assert "DEMO" in html
    assert "demo-instant-noodle" in html
    assert "辣椒油树脂" in html
    assert (tmp_path / "site" / "evidence" / "demo-instant-noodle" / "demo-placeholder.webp").is_file()
    assert (tmp_path / "site" / "evidence" / "xinzhengcheng-tengjiao-fire-chicken" / "2026-11-20-01-front.jpg").is_file()
    assert (tmp_path / "site" / "evidence" / "xinzhengcheng-tengjiao-fire-chicken" / "2026-11-20-ingredients-crop.webp").is_file()
