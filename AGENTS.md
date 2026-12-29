# AGENTS.md — noodle-labels 数据铁律与录入协议

> 本文件供后续所有 AI 会话自动继承。**任何与下列规则冲突的操作一律禁止。**

## 一、数据铁律（不可违反）

1. **真实配料数据只能来自用户发给你的图片或文本。** 逐字转录，看不清用 `□` 占位，保留括号嵌套，**严禁按常识推断或补全任何成分**。代码测试数据只用标注 `DEMO` 的虚构产品。
2. **`ocr_text` 只追加不修改。** 同产品配方改版 → `versions` 追加新条目，旧证据永久保留；不得改写、删除或覆盖任何已存在版本的 `ocr_text` 与证据图。
3. **`status` 一律 `unverified` 起步，只有用户明确说 "verified" 才可翻转，脚本禁止自动改。** 任何自动化脚本（含 `validate.py`、`build_site.py`、`sync_off.py`、CI）都不允许写入 `status`。
4. **每条数据必填 `source_url` 和证据图路径；图片只存裁剪的配料表区域。** 不得保存整包、整页商品截图或与配料表无关的区域。

违反上述任一条的输出视为无效，不得提交入库。

## 二、product.yaml schema

```yaml
id: string                    # 与目录名一致，例如 sampyo-hot-chicken-original
name: string                  # 产品全名
brand: string
manufacturer: string
market: CN | EXPORT
barcode: string | null        # 8~14 位数字字符串；不可见填 null，严禁猜
status: unverified | verified # 仅用户显式授权可改为 verified
versions:                     # 按 as_of 递增，改版只追加、不删改旧条目
  - as_of: "YYYY-MM-DD"       # 证据采集/配方生效日期
    evidence: "data/<id>/YYYY-MM-DD.webp"   # 裁剪的配料表区域图，相对仓库根
    source_url: "https://..."               # 商品页或可核验来源，必填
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
    ai_inferred: []           # 必须为空；非空即代表存在幻觉，validate 会拒绝
```

**子串校验**：`sections` 中每个提取成分必须是 `ocr_text` 的逐字子串；否则 `scripts/validate.py` 报 `ai_inferred` 违规并以非零码退出。

## 三、fingerprint（五件套，纯规则判定，不用 LLM 打分）

| 字段 | 取值 | 判定优先级 |
|---|---|---|
| `chicken_flavor_type` | `flavor_powder` / `broth` / `none` / `unknown` | 先判 `flavor_powder`（鸡肉粉/鸡粉等），再判 `broth`（鸡汤/鸡骨汤等）；均无命中且 `ocr_text` 含 `□` 或为空 → `unknown`；否则 → `none` |
| `capsicum_oleoresin` | `true` / `false` / `null` | 命中「辣椒油树脂 / capsicum oleoresin / oleoresin capsicum」→ `true`；空文本 → `null`；否则 `false` |
| `paprika_oleoresin` | `true` / `false` / `null` | 命中「辣椒红 / paprika extract / E160c」→ `true`；空文本 → `null`；否则 `false` |
| `syrup_system` | `list[str]` | 按 `data/synonyms.yaml` 顺序输出规范名（如「果葡糖浆」），去重 |
| `umami_stack` | `list[str]` | 按 `data/synonyms.yaml` 顺序输出规范名（如「味精」「呈味核苷酸二钠」「酵母抽提物」），去重 |

同义词表 `data/synonyms.yaml` 当前为草稿，**标注「待人工核对」**；所有别名按子串匹配（英文忽略大小写），不做语义推断。

## 四、录入协议（日常工作方式）

用户之后会发配料表图片 ＋ 一行 `录入：品牌 产品名 [来源URL]`。收到后直接执行：

1. **逐字转录 `ocr_text`**：看不清用 `□` 占位、保留括号嵌套；图中可见的条码 / 生产日期一并读出（条码填 `barcode`，生产日期写入提交说明或转录备注）。
2. **切分三段** `sections.{cake,sauce,vegetable}`，每段成分必须逐字出自 `ocr_text`；按 `data/synonyms.yaml` 计算 `fingerprint`；标出任何 `ai_inferred` 项（正常应为空）。
3. **输出完整 `product.yaml` ＋ 建议的证据文件名 `YYYY-MM-DD.webp`**。用户提供 YAML 与裁剪图后，运行 `python scripts/validate.py` 再提交。

### 翻转与改版

- 用户说 `XX verified` → 只输出将 `status` 翻转后的完整 `product.yaml`，**不改动任何其它字段**，由用户确认后写入。
- 用户说 `XX 换配方了` ＋ 新图 → 在 `versions` 追加新 `as_of` 条目，**旧版本原样保留**，输出完整 `product.yaml` 与建议证据文件名。

## 五、禁止事项

- 禁止凭常识推断、补全、纠正或翻译任何配料成分；
- 禁止修改已提交版本的 `ocr_text`、证据图或删除旧版本；
- 禁止脚本自动翻转 `status`；
- 禁止把 DEMO 虚构条目当成真实证据引用或同步到 Open Food Facts。
