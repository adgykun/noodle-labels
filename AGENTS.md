# AGENTS.md — 火鸡面数据约定与录入流程

> 本仓库专注**中国大陆市售**（含国产与进口）的**火鸡面**品类的配料证据归档。供后续所有 AI 会话自动继承；目标是数据真实、结构规整、可复核，**录入全程由助手完成，用户无需动手**。

## 名称校正与「搜索优先」工作流（2026-12-30 新增，最高优先级）

> 项目所有者 2026-12-30 补充要求，与下方旧流程冲突时**以此为准**。

1. **录入前必须联网搜索校正产品名称/品牌**：写 `brand`/`name` 之前，助手先对产品名、品牌做**联网搜索**核对官方正确写法，确认后再录入；名称拿不准就标 `待核对`，**不臆造、不按拼音或常识硬猜**。
   - 实例：本仓库曾把品牌「芯蒸呈（XIN ZHENG CHENG）」误写为「芯蒸星」；按拼音与联网核对纠正为**芯蒸呈**。
2. **工作流改为「先定名称、再找图片」**（不再默认「用户先发图 → 助手盲录」）：
   - **① 助手**：先**批量搜索**一批火鸡面产品的**名称与口味**，维护在仓库根目录 `pending-candidates.md`「未录入候选清单」。
   - **② 用户**：按清单去**找对应产品的配料表图片**并提供给助手。
   - **③ 助手**：拿到图片 + 已核实名称后，再按「四、录入流程」入库。
   - 目的：先把名称/品牌核准，再让用户花力气找图，避免名字错了白录。

## 上传要求（最高优先级，所有 AI 会话必须先读）

以下为项目所有者 2026-12-29 明确要求，与早期提示词冲突时**以此为准**：

1. **原图全部原样上传**：用户发来的商品图、包装正面、宣传图、配料表背面等每一张，都按原始字节保存并上传，不裁剪、不压缩、不筛选、不用裁剪图取代原图。命名 `data/<id>/YYYY-MM-DD-01-front.jpg`、`-02-product.jpg`、`-03-ingredients.jpg`…；`evidence` 指向配料表原图，`originals` 列出全部原图。
2. **提取文字与裁剪图片是助手侧工作**：逐字转录 `ocr_text`、裁剪配料表区域由助手额外产出，裁剪图写进 `ingredient_crop` 仅作辅助核对，不能替代原图。
3. **助手一次做完，用户不动手**：**先跑去重检查** → 原图保存 → 转录 → 切段算指纹 → 写 YAML → 校验与构建 → 提交推送 → 确认 CI/Pages。不要让用户手动放文件、跑脚本或补来源链接。
   - 防重复/防遗漏：`python scripts/check_duplicate.py <待录入原图...> --name "产品名" [--barcode 条码] [--ocr ocr.txt]`；不带参数运行可列出全部已收录产品与原图数。`DUPLICATE_IMAGE` 表示原图字节已存在直接跳过；`DUPLICATE_BARCODE` / `SIMILAR_NAME` / `SIMILAR_OCR` 表示可能是同款，核对后若为换配方就在该产品 `versions` 追加新条目，不重复建库。
4. **不把早期提示词当硬性铁律**：怎么方便怎么来、结构规整即可；`source_url` 有则填、无则 `null`，不编造、不追问。仅保留下方防错底线（不推断成分、旧版本不删改、脚本不改 `status`、DEMO 非真实证据）。

## 一、数据约定

1. **真实配料只来自用户提供的图片或文本**：逐字转录，看不清用 `□` 占位，保留括号嵌套，不按常识推断或补全任何成分；代码测试数据只用标注 `DEMO` 的虚构产品。
2. **`versions` 只追加不修改**：配方改版追加新 `as_of` 条目，旧版本的 `ocr_text` 与证据图永久保留。
3. **`status` 默认 `unverified`**：用户明确说 `verified` 时才翻转，脚本禁止自动改。
4. **用户发来的商品图与配料表原图全部原样保存并上传**，不裁剪、不压缩、不替换；`evidence` 指向配料表原图，`originals` 列出全部原图，`ingredient_crop` 是助手额外裁剪的配料表辅助图。`source_url` 有链接就填，没有就留 `null`，不编造、不追问。

## 二、product.yaml schema

```yaml
id: string                    # 与目录名一致，例如 xinzhengcheng-tengjiao-fire-chicken
name: string                  # 产品全名
brand: string
manufacturer: string
market: CN | EXPORT
barcode: string | null        # 8~14 位数字字符串；不可见填 null，不猜
status: unverified | verified # 仅用户显式授权可改为 verified
versions:                     # 按 as_of 递增，改版只追加
  - as_of: "YYYY-MM-DD"       # 生产日期或证据采集日期
    evidence: "data/<id>/YYYY-MM-DD-03-ingredients.jpg"  # 主证据：配料表原图
    originals: [string]           # 用户发来的全部原图路径，原样保存
    ingredient_crop: "data/<id>/YYYY-MM-DD-ingredients-crop.webp"  # 助手裁剪的辅助图，可选
    source_url: "https://..." | null        # 可选
    ocr_text: |               # 逐字转录，看不清用 □，保留括号嵌套
      ...
    sections:
      cake: [string]          # 面饼配料，逐字取自 ocr_text
      sauce: [string]         # 酱包/调味包配料，逐字取自 ocr_text
      vegetable: [string]     # 菜包/脱水蔬菜配料，逐字取自 ocr_text
    fingerprint:              # 由 scripts/fingerprint.py 纯规则计算
      chicken_flavor_type: flavor_powder | broth | none | unknown
      capsicum_oleoresin: true | false | null
      paprika_oleoresin: true | false | null
      syrup_system: [string]
      umami_stack: [string]
    ai_inferred: []           # 正常为空；非空即幻觉，validate 会拒绝
```

`sections` 中每个成分必须是 `ocr_text` 的逐字子串，指纹必须与重算结果一致，均由 `scripts/validate.py` 自动检查。

## 三、fingerprint（五件套，纯规则判定）

| 字段 | 取值 | 判定优先级 |
|---|---|---|
| `chicken_flavor_type` | `flavor_powder` / `broth` / `none` / `unknown` | 先判 `flavor_powder`（鸡肉粉/鸡粉等），再判 `broth`（鸡汤/鸡骨汤等）；均无命中且 `ocr_text` 含 `□` 或为空 → `unknown`；否则 `none` |
| `capsicum_oleoresin` | `true` / `false` / `null` | 命中「辣椒油树脂 / capsicum oleoresin / oleoresin capsicum」→ `true`；空文本 → `null`；否则 `false` |
| `paprika_oleoresin` | `true` / `false` / `null` | 命中「辣椒红 / paprika extract / E160c」→ `true`；空文本 → `null`；否则 `false` |
| `syrup_system` | `list[str]` | 按 `data/synonyms.yaml` 顺序输出规范名，去重 |
| `umami_stack` | `list[str]` | 按 `data/synonyms.yaml` 顺序输出规范名，去重 |

同义词表 `data/synonyms.yaml` 为草稿，标注「待人工核对」；别名按子串匹配（英文忽略大小写），不做语义推断。

## 四、录入流程（助手全自动）

> **前置（见「名称校正与搜索优先工作流」）**：录入前先用**联网搜索**校正 `brand`/`name`，并确认该产品已在 `pending-candidates.md` 候选中核实。

用户发来配料表图片（可附一句产品名或来源 URL）后，助手一次做完：

0. **录入前跑 `python scripts/check_duplicate.py <原图...> --name "产品名"`**：查原图 SHA-256、条码、产品名与配料表相似度；重复图跳过、同款走追加版本，避免上传量大时重复或遗忘。
1. **原样保存并上传全部原图**：按 `YYYY-MM-DD-01-front.jpg`、`-02-product.jpg`、`-03-ingredients.jpg` 等命名放进 `data/<id>/`，保持原始字节与尺寸不变；
2. **逐字转录 `ocr_text` ＋ 裁剪辅助图**：看不清用 `□` 占位、保留括号嵌套，图中可见条码和生产日期一并读出；另截一份配料表区域作为 `ingredient_crop` 供核对，不替代原图；
3. **切分三段 `sections`**、按 `data/synonyms.yaml` 计算 `fingerprint`、确认 `ai_inferred: []`；
4. **写 `product.yaml`**：`evidence` 指向配料表原图，`originals` 列出全部原图，`ingredient_crop` 指向裁剪辅助图；`source_url` 有则填、无则 `null`，`status: unverified`；
5. **跑 `python scripts/validate.py` 与 `python scripts/build_site.py`**，通过后 `git commit && git push`；
6. **确认 CI 与 Pages 成功**，把线上链接与指纹结果回复用户。

用户说 `XX verified` → 直接翻转 `status` 并推送；说 `XX 换配方了` ＋ 新图 → 追加新 `as_of` 版本，旧版本原样保留，一并推送。全程不要求用户手动放文件、跑脚本或补来源链接。
