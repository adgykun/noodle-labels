## 本次收录 / 变更

- 产品 ID：
- 变更类型：新增产品 / 追加版本 / 修订非转录字段

## Checklist（逐项确认后再提交）

- [ ] 已运行 `python scripts/check_duplicate.py`，无重复原图/条码；重复项已按同款追加版本处理，未重复建库
- [ ] **用户发来的全部原图已原样上传**（原始字节、尺寸不变，未裁剪、未压缩、未筛选），放在 `data/<id>/` 下，按 `YYYY-MM-DD-01-front.jpg`、`-02-product.jpg`、`-03-ingredients.jpg` 命名
- [ ] `evidence` 指向配料表原图，`originals` 列出全部原图；`ingredient_crop` 如有仅为辅助裁剪图，未替代原图
- [ ] `source_url` 有链接则填、无则 `null`（不编造、不追问来源）
- [ ] `ocr_text` 已**对图逐字核对**，看不清处用 `□` 占位，保留括号嵌套，未做任何常识补全
- [ ] 图中可见的条码 / 生产日期已一并读出并记录（条码填入 `barcode`，生产日期写入转录备注或提交说明）
- [ ] `sections.{cake,sauce,vegetable}` 的每个成分都是 `ocr_text` 的逐字子串
- [ ] `fingerprint` 由 `scripts/fingerprint.py` 按 `data/synonyms.yaml` 计算得出，与重算一致
- [ ] `ai_inferred` 为空；`status` 保持 `unverified`（只有仓库所有者明确说 verified 才可翻转）
- [ ] 配方改版采用 `versions` 追加新条目，**未修改**任何旧版本的 `ocr_text`
- [ ] 已本地运行 `pytest -q` 与 `python scripts/validate.py` 且全绿
