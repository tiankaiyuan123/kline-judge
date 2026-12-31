# K 线评测入口与兼容模式

双方联调请先读 [kline.v1 接口协议](contracts/README.md)，使用 [双插件配置](examples/bridge/flow.json)。自由配置模式允许自定义 data。

团队开发和自定义图请先读 [模块开发手册](MODULES.md)。本页说明默认预设和兼容入口。--flow 与 --plugin 使用独立的节点配置，替代 fast 预设。

先用 `--plan` 查看实际启用的步骤。默认只在本地采集浏览器证据。在线 V40 和在线 RL 都要单独开启。

```mermaid
flowchart TD
    input["rollouts.jsonl"] --> check["校验 ID、工作区、开关"]
    check --> browser{"浏览器入口"}
    browser -->|fast| hover["高分屏悬停"]
    browser -->|v40| original["V40 全套取证"]
    original --> hover
    hover --> local["按开关检查跳日、控件、复位"]
    local --> controls{"控件实现"}
    controls -->|v40| own["时间窗口与周期"]
    controls -->|rubrics| external["窗口、周期与复权标题"]
    controls -->|off| evidence["浏览器证据"]
    own --> evidence
    external --> evidence
    evidence -->|V40 在线| review["三专项、按需补测、复判与八项标签"]
    check -->|ledger| ledger["原子账本回算"]
    check -->|live| live["独立 RL 规则生成与判分"]
    ledger --> reward["Reward 和根因"]
    live --> reward
    review --> merge["按原始 ID 汇总"]
    evidence --> merge
    reward --> merge
    merge --> results["results.json"]
```

图示为数据去向。具体执行顺序见 `plan.json`。启用账本回算时先处理账本，避免无效账本浪费浏览器时间。两个在线评测各走自己的取证和模型调用，互不读取对方分数。统一入口不合并两套分数。

## 一分钟上手

在 Python 3.12 环境按 README 安装依赖和 Chromium。使用隔离工作区，每次选新的输出目录。保留原来的 `p6/judge40.py` 命令。

```bash
python pipeline.py examples/rollouts.jsonl --plan
python pipeline.py examples/rollouts.jsonl --out runs/fast
python pipeline.py examples/rollouts.jsonl --no-rows --controls off --out runs/hover
python pipeline.py examples/rollouts.jsonl --engine v40 --no-reset --out runs/evidence
```

需要上游组件时，指定可信的 [kline-rl-rubrics](https://github.com/Liu-RX/kline-rl-rubrics) 源码目录。该目录将执行 Python 代码，禁止使用被测工作区充当组件。两个仓库独立安装，完整 RL 的依赖请放在上游自己的虚拟环境。下方固定本次验证版本。

```bash
git clone https://github.com/Liu-RX/kline-rl-rubrics.git ../rubrics
git -C ../rubrics checkout --detach def781c897edeeaca882d31e7a1200846b1decea
python pipeline.py examples/rollouts.jsonl --rubrics ../rubrics \
  --controls rubrics --reward ledger --policy B --out runs/combined
python pipeline.py examples/rollouts.jsonl --rubrics ../rubrics \
  --engine off --reward ledger --policy D --out runs/reprice
```

示例账本为合成输入。三个症状分属两个根因，B 方案按 S1、S2 各扣一次，输出 0.89。这个数只用于验证计分，不能解释为示例网页的实际质量。

## 可选组件

| 开关 | 默认与作用 |
|---|---|
| `--engine fast / v40 / off` | 默认 fast。v40 使用完整 V40 管线。off 只走 RL 分支。启用浏览器时保留高分屏异常检查及画布增长保护 |
| `--rows / --no-rows` | 默认检查同根蜡烛内日期跳变 |
| `--controls v40 / rubrics / off` | 默认 v40。rubrics 直接调用上游 impact_controls.check，复用本地受限浏览器框架，增加复权标题检查。两者互斥 |
| `--reset / --no-reset` | 双倍像素密度复位。fast 默认关，v40 默认开 |
| `--rank / --no-rank` | 只在 V40 在线复判中可用，默认优先使用风险更高的同宽三图 |
| `--live-v40` | 仅配合 v40。启用原三专项、补测、复判及标签输出，沿用原网关和预算校验 |
| `--reward off / ledger / live` | 默认 off。ledger 读取已有原子账本调用上游 reprice，live 调用上游 evaluate |
| `--policy A / B / C / D` | 只影响 RL，默认 B |
| `--judge neon / flash` | 只影响上游在线 RL，默认 neon |
| `--allow-network` | 任意在线功能都需显式指定。仅打开这个开关不会触发模型 |
| `--plan` | 只检查配置和清单，输出执行顺序与上游关键文件摘要，不启动浏览器或模型 |

浏览器开关只控制本地新增专项。V40 基础取证仍可包含相似动作。完整 RL 入口自行管理内部专项，不能用本地开关关掉上游内部取证。两边同时在线会各自调用模型并产生费用。V40 预算不约束上游。上游完整在线版需要 macOS Seatbelt，Linux 可运行上游控件探针和账本回算。未做在线联调。

## 输入和输出

每行一个对象，兼容上游 rollout 字段，示例见 [清单](examples/rollouts.jsonl)。路径相对清单，html 相对 workspace。id 在批内唯一。在线 RL 必须显式传 answer，允许空串。V40 每个工作区只允许一个 HTML。将清单、账本和运行目录放在工作区外。在线评测会发送交付内容，只使用已获准送评的独立工作区。

ledger 字段指向对应题目的已审原子结果文件，至少含 ledger、objective 和 confirmed。原账本如带 id，必须与清单相同。无 id 的历史账本由清单负责对应关系。仅回算可只提供 id 和 ledger。在线 RL 不会读取这里的历史账本。

- `plan.json` 记录开关、执行顺序和组件文件摘要。`switches.json` 含本机依赖路径，仅供运行使用。
- `results.json` 仅在整批成功后写入，顺序与输入一致。judge 为本地证据或 V40 结果，rl 为独立奖励。未启用的分支为 null。重复、缺失、错误的返回记录会中止汇总。
- `judge.status=collected` 仅表示取证完成。查看 interaction 的 candidates、errors、skip、samples 和 steps。上游控件证据在 interaction.rubrics，未命中时结合 coverage.controls 检查实际执行了哪些动作。未观察到问题不代表检查充分。
- `judge.status=scored` 才有正式八项标签。候选和上游控件提示本身不直接扣分。rl.reward 已在 0 到 1 之间。训练前单独检查 rl.unavailable、gate_failed 及原始报告。
- 运行目录含原题、工作区副本、截图及可能的模型回执，勿上传。完整 V40 将按 SHA256SUMS 校验和复制干净工作副本，不复用先前批次证据。

## 验证

```bash
RUBRICS_TEST_ROOT=../rubrics python -m unittest test_pipeline -v
(cd p6 && python -m unittest discover)
```

H20 已验证 fast 与 v40 两种离线入口、上游控件与原子回算组合、复权标题异常开关对照、历史 #95 交易日异常。在线接口仅模拟结果映射，未测新盲集或线上费用。
