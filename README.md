# noodle-labels —— 中国大陆市售火鸡面配料证据库

专注**火鸡面**品类：收集**中国大陆市售**（含国产与进口）商品页 / 包装上的**配料表证据图 ＋ 逐字转录 ＋ 结构化数据**，用于与三养等配方的指纹比对。

**git 仓库即数据库**：图片是证据，YAML 是数据，commit 是版本史。

核心卖点是「与三养配方的指纹比对」：用五项纯规则特征（`chicken_flavor_type`、`capsicum_oleoresin`、`paprika_oleoresin`、`syrup_system`、`umami_stack`）描述每款产品的鸡味与辣味体系，**不用 LLM 打分**，结果可重算、可复核。

## 上传要求（给 AI / 贡献者，必读，最高优先级）

> 项目所有者明确要求，以后任何 AI 会话处理录入时一律照此执行。详细约定见 [AGENTS.md](AGENTS.md)。
>
> **2026-12-30 补充（名称校正 + 搜索优先工作流）**：录入前助手必须**联网搜索校正产品名称/品牌**，确认正确写法后再录；工作流改为**助手先批量搜「名称+口味」→ 用户找图片 → 助手录入**，候选清单见 [`pending-candidates.md`](pending-candidates.md)。详见 AGENTS.md。

1. **原图全部原样上传**：用户发来的商品图、包装正面、宣传图、配料表背面等**每一张都按原始字节保存并上传**，禁止裁剪、压缩、筛选或只留裁剪图。命名 `data/<id>/YYYY-MM-DD-01-front.jpg`、`-02-product.jpg`、`-03-ingredients.jpg`…；`evidence` 指向配料表原图，`originals` 列出全部原图。
2. **转录与裁剪是助手侧加工**：逐字转录 `ocr_text`、裁剪配料表区域由助手额外完成；裁剪图只作为 `ingredient_crop` 辅助核对图，**不能替代原图**。
3. **全流程由助手完成**：**先跑 `check_duplicate.py` 去重** → 保存原图 → 逐字转录（含可见条码/生产日期）→ 切 `sections`、算 `fingerprint` → 写 `product.yaml` → 跑 `validate.py` + `build_site.py` → commit/push 并确认 Pages，不要求用户手动放文件或跑脚本。
4. **不追问来源链接**：`source_url` 有就填、没有就写 `null`，不编造、不为来源反复追问；`status` 默认 `unverified`，用户明确说 verified 才翻转。
5. **怎么方便怎么来、结构规整即可**：早期提示词不是项目所有者写的，不视为硬性铁律；仅保留防错底线（不按常识推断成分、旧版本不删改、脚本不自动改 `status`、DEMO 不作真实证据）。

## 目录结构

```
data/
  synonyms.yaml                # 同义词表（草稿，标注「待人工核对」）
  <product-id>/
    product.yaml               # 单品完整数据（含 versions[]）
    YYYY-MM-DD-01-front.jpg    # 用户原图，原样保存上传
    YYYY-MM-DD-02-product.jpg
    YYYY-MM-DD-03-ingredients.jpg
    YYYY-MM-DD-ingredients-crop.webp  # 助手裁剪的配料表辅助图
scripts/
  fingerprint.py               # 五件套指纹规则引擎
  validate.py                  # schema + 子串校验 + 指纹重算一致性 + 版本史保护
  check_duplicate.py           # 录入前去重：原图 SHA-256 / 条码 / 产品名 / 配料表相似度
  build_site.py                # Jinja2 渲染静态站到 site/
  sync_off.py                  # Open Food Facts 官方 SDK 同步（默认 dry-run）
templates/index.html.j2        # 静态站模板
tests/                         # pytest 用例（含子串校验拦幻觉、指纹规则）
site/                          # 生成的静态站（由 Pages 工作流自动构建）
AGENTS.md                      # 数据约定＋schema＋全自动录入流程（供后续 AI 会话继承）
```

## 快速开始

```bash
pip install -r requirements.txt
pytest -q                          # 跑全部单元测试
python scripts/check_duplicate.py  # 查看已收录库存；带图片参数则做录入前去重检查
python scripts/validate.py         # 校验全部 product.yaml
python scripts/build_site.py       # 生成 site/index.html 与证据缩略图
python scripts/fingerprint.py --text "配料：小麦粉、鸡肉粉、辣椒油树脂、果葡糖浆、味精"
python scripts/sync_off.py         # 同步预演，默认 dry-run，不写入
```

CI（`.github/workflows/ci.yml`）在 PR 与 main 推送时跑 `pytest` ＋ `validate.py` ＋ 站点构建冒烟测试；Pages（`.github/workflows/pages.yml`）在 main 推送时先校验再部署 `site/`。

## 去重与防遗漏

上传量大时，录入前先跑 `scripts/check_duplicate.py`，四层检测避免重复上传和「忘记已录过」：

| 检测 | 依据 | 处理方式 |
|---|---|---|
| `DUPLICATE_IMAGE` | 原图 SHA-256 字节完全一致 | 直接跳过，不重复上传 |
| `DUPLICATE_BARCODE` | 条码与已收录产品相同 | 同款换配方 → 在已有产品 `versions` 追加新条目 |
| `SIMILAR_NAME` | 产品名相似度 ≥ 0.85 | 核对是否同一款 |
| `SIMILAR_OCR` | 配料表相似度 ≥ 0.88（低于阈值时也会打印最接近分数） | 核对后决定新建或追加版本 |

```bash
python scripts/check_duplicate.py                                  # 已收录库存清单
python scripts/check_duplicate.py a.jpg b.jpg --name "产品名"       # 录入前检查
python scripts/check_duplicate.py --barcode 6970070879209 --ocr ocr.txt
python scripts/check_duplicate.py --strict a.jpg                   # 发现重复时退出码 2
```

## 录入流程

详见 `AGENTS.md`（所有 AI 会话自动继承）。日常只需发商品图与配料表图片，助手会一次完成**原图原样保存上传**、逐字转录、裁剪辅助图、写 `product.yaml`、跑校验与构建、提交推送并确认 Pages 上线，**无需用户动手或补来源链接**。

数据约定：

1. 真实配料数据**只来自用户提供的图片或文本**，逐字转录，看不清用 `□` 占位，不按常识推断或补全；代码测试数据只用标注 `DEMO` 的虚构产品。
2. `ocr_text` **只追加不修改**；配方改版在 `versions` 追加新条目，旧证据永久保留。
3. `status` 默认 `unverified`，用户明确说 `verified` 时才翻转，脚本禁止自动改。
4. 用户发来的**原图全部原样保存并上传**，不裁剪不压缩；裁剪配料表区域只是助手额外生成的辅助核对图。`source_url` 有则填、无则 `null`，不编造。

`sections` 中每个提取成分都必须是 `ocr_text` 的逐字子串，否则 `validate.py` 报 `ai_inferred` 并拒绝入库；指纹重算不一致同样报错。

## DEMO 种子数据

`data/demo-fire-chicken/` 是**虚构品牌、虚构产品、占位图**，仅供代码测试与 CI 冒烟，`status: unverified`、`barcode: null`，不可作为真实配料证据引用，也会被 `sync_off.py` 自动跳过。

## 同步到 Open Food Facts

`scripts/sync_off.py` 使用 [openfoodfacts 官方 Python SDK](https://github.com/openfoodfacts/openfoodfacts-python)，仅筛选 **有 barcode 且 status=verified、ocr_text 无 `□`** 条目的最新版本，默认 `dry-run` 只打印拟提交 payload。

实际推送需同时满足：

```bash
export OFF_USERNAME=... OFF_PASSWORD=...
python scripts/sync_off.py --push --confirm-sync
```

**许可提醒**：`data/` 目录采用 **ODbL-1.0**，向 Open Food Facts 推送即按 ODbL 发布数据；推送前请确认你有权发布对应来源的配料表数据，并遵守 Open Food Facts 的 REUSE / 署名要求。

## 图片政策

- **原样保存用户提供的全部原图**（商品正面、宣传页、配料表背面等），不裁剪、不压缩；另附裁剪配料表区域作辅助核对，不外传其它内容；
- 每条证据在 `product.yaml` 中注明 `as_of` 采集日期，有商品页来源时填 `source_url`；
- **权利人联系即删**：如品牌方或图片权利人提出异议，直接删除对应证据图与条目。

## 免责声明

> 本仓库由个人在业余时间整理。整理时间较为仓促，整理者的资料收集与归纳水平也有限，因此收录的资料**信息不全、图片模糊**等情况在所难免，数据中**难免存在错误与疏漏**。所有内容**仅供个人参考与学习比对之用**，不构成营养、过敏原或食用建议；更可信、更权威的数据，请到**各品牌官方网站及官方旗舰店**查验，并**以实物包装标注为最终依据**。

几点补充说明：

- 配料表可能因**批次、产地、配方改版**而变化；同一产品在不同时期、不同渠道可能存在不同版本，与本仓库记录不一致时，请以你手上的实物包装为准。
- `ocr_text` 为**逐字转录**：看不清的字符以 `□` 占位，不做推测补全；`□` 不代表该处无内容。
- 每条数据均附**原图与裁剪辅助图**，欢迎对照核验；发现错误请提 Issue，会尽快核实修正。

## 双许可

| 范围 | 许可 |
|---|---|
| 代码（`scripts/`、`templates/`、CI 配置、测试） | **MIT** |
| 数据（`data/` 目录：YAML 与证据图） | **ODbL-1.0** |

`data/synonyms.yaml` 为初始化草稿，所有别名与分类均标注「待人工核对」，请在对图核验后再用于正式结论。
