from fingerprint import compute_fingerprint, find_hallucinations


def test_chicken_flavor_powder_priority_over_broth(synonyms):
    text = "配料：小麦粉、鸡肉粉、鸡汤、食用盐"
    assert compute_fingerprint(text, synonyms)["chicken_flavor_type"] == "flavor_powder"


def test_chicken_broth_only(synonyms):
    text = "配料：小麦粉、鸡骨汤、鸡油、食用盐"
    assert compute_fingerprint(text, synonyms)["chicken_flavor_type"] == "broth"


def test_chicken_none_when_complete_text_has_no_chicken(synonyms):
    text = "配料：小麦粉、淀粉、棕榈油、辣椒油树脂、食用盐"
    fp = compute_fingerprint(text, synonyms)
    assert fp["chicken_flavor_type"] == "none"
    assert fp["capsicum_oleoresin"] is True
    assert fp["paprika_oleoresin"] is False


def test_chicken_unknown_with_placeholder_or_empty(synonyms):
    assert compute_fingerprint("配料：小麦粉、□、食用盐", synonyms)["chicken_flavor_type"] == "unknown"
    assert compute_fingerprint("", synonyms)["chicken_flavor_type"] == "unknown"
    empty_fp = compute_fingerprint("", synonyms)
    assert empty_fp["capsicum_oleoresin"] is None
    assert empty_fp["paprika_oleoresin"] is None


def test_oleoresin_aliases_and_case_insensitivity(synonyms):
    text = "oleoresin capsicum, paprika extract, E160c, 辣椒红"
    fp = compute_fingerprint(text, synonyms)
    assert fp["capsicum_oleoresin"] is True
    assert fp["paprika_oleoresin"] is True


def test_syrup_system_normalizes_and_dedupes(synonyms):
    # 果葡糖浆与 HFCS 属同一规范名，只出现一次；葡萄糖浆另计，按同义词表顺序输出
    text = "配料：HFCS、果葡糖浆、high fructose corn syrup、葡萄糖浆"
    assert compute_fingerprint(text, synonyms)["syrup_system"] == ["果葡糖浆", "葡萄糖浆"]


def test_umami_stack_normalizes_aliases(synonyms):
    text = "配料：E621、E635、yeast extract、呈味核苷酸二钠"
    assert compute_fingerprint(text, synonyms)["umami_stack"] == [
        "味精",
        "呈味核苷酸二钠",
        "酵母抽提物",
    ]


def test_find_hallucinations_detects_non_substring():
    ocr = "酱包：棕榈油、辣椒油树脂、鸡肉粉"
    sections = {"cake": ["小麦粉"], "sauce": ["辣椒油树脂", "牛肉粉"], "vegetable": []}
    assert find_hallucinations(sections, ocr) == ["cake:小麦粉", "sauce:牛肉粉"]
