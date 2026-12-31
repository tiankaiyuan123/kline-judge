# 两套独立基线

[baselines.py](baselines.py) 调用两个独立子进程，共用[任务清单](examples/rollouts.jsonl)，保留各自原生输出。V40 走 components41 的完整链路，Renxi 走外部仓库的 evaluate 或 formal_reward.reprice。这里不加载示例插件。两边的标签与奖励含义不同，不相减、不折算准确率。

## 离线联调

按 [README](README.md) 安装本仓库依赖。另准备可信的 [Renxi 仓库](https://github.com/Liu-RX/kline-rl-rubrics/tree/def781c897edeeaca882d31e7a1200846b1decea)，下例使用相邻目录 rubrics。使用新输出目录。

```bash
python baselines.py run examples/rollouts.jsonl --rubrics ../rubrics --out runs/demo-pair --plan
python baselines.py run examples/rollouts.jsonl --rubrics ../rubrics --out runs/demo-pair
```

默认离线。V40 采集页面和交互证据，状态 collected，未判分时 labels 为空。Renxi 按 ledger 重新计分，状态 replayed。样例账本为合成数据，策略 B 得到 0.89。每条 ledger 都必须有一致的 id 和非空账本，调用者需保证历史账本确实对应本次交付。缺少账本时可先用 --only v40 取证。

## 两台机器分别在线评测

冻结同一份清单和工作区，每个工作区只保留本题的交付文件和唯一 HTML。显式填写 answer，无回答时填空字符串。完整在线评测会调用外部模型并产生费用，仅在有授权、凭据已就绪的环境执行。模型配置见 [V40 说明](README.md) 和 [Renxi 说明](https://github.com/Liu-RX/kline-rl-rubrics/blob/def781c897edeeaca882d31e7a1200846b1decea/docs/RL.md)。

```bash
# H20
python baselines.py run rollouts.jsonl --only v40 --live --allow-network --out runs/ours
# macOS，Renxi 的复算依赖 Seatbelt
python baselines.py run rollouts.jsonl --only renxi --live --allow-network --rubrics ../rubrics --judge neon --policy B --out runs/theirs
# 将两个运行产生的 v40.json 和 renxi.json 放到同一台机器后执行
python baselines.py join runs/ours/v40.json runs/theirs/renxi.json --out runs/paired
```

同一台机器具备双方环境时省略 --only 即可依次运行。--plan 仅检查参数、输入和执行计划，不检查在线凭据。

每侧保留 plan.json、results.json 和原始报告。合并使用任务 ID、题面、回答、HTML 相对路径和工作区所有文件名及内容计算的指纹，允许清单顺序、工作区根目录不同。模式不一致、重复、缺失或内容变化时拒绝合并。comparison.json 按 V40 顺序列出两侧结果和各自整批墙钟耗时。完整证据仍在原运行目录，产物可能含私有数据和路径，请勿提交。

## 测试集与人工对照

先约定题级问题定义，标注员只看原始交付。每题一行，清单格式见 [示例](examples/rollouts.jsonl)。交付目录只放该题材料，不放人工标签、其他任务、模型配置或评测结果。题目、回答、HTML 相对路径和工作区内容完全相同的重复交付会被拒绝。

下例将策略 B 的奖励严格低于 1 定义为检出问题。这个阈值仅示范用法，应在查看测试结果前选定。V40 的八项标签中任一项为 0 即检出问题。两种定义都以题为单位，同一题双方都报错也可能指向不同缺陷。

```bash
python benchmark.py freeze rollouts.jsonl --policy B --problem-below 1 --out frozen
```

保留 frozen/cohort.json 原件和冻结的输入。该文件记录任务指纹、策略和阈值，不复制网页，也不锁定文件权限。将 cohort.json 放到两端的 frozen 目录，人工标注文件仅留在汇总端。只在 frozen/human.jsonl 修改 problem，有问题填 true，无问题填 false，未确定保留 null。不要删除行或重写指纹。

```bash
# 分别在两端预检，确认后按上文在线运行，两条命令均保留 --cohort frozen
python baselines.py run rollouts.jsonl --cohort frozen --only v40 --live --plan --out runs/ours
python baselines.py run rollouts.jsonl --cohort frozen --only renxi --live --plan --rubrics ../rubrics --policy B --out runs/theirs

# 将两侧完成的结果交给汇总端
python benchmark.py score frozen runs/ours/v40.json runs/theirs/renxi.json --out runs/audit
```

正式执行时将 --plan 换为 --allow-network。预检和执行都只读 cohort.json。汇总端再次核对两份结果与冻结指纹，只接受 live 模式、完整的八项标签和匹配策略的奖励。机器间可使用不同的工作区根目录。

- metrics.json 给出每侧 TP、FP、FN、TN，准确率、精确率、召回率和 F1 均保留分子与分母，零分母记 null。误报、漏报和指标只计算已标注题目。双方使用同一批分母样本。
- cases.json 保留逐题人工判断、两侧问题判断、V40 失败项、Renxi 奖励和不可用专项。disagreements 含待标注的分歧题，方便优先复核。unavailable 表示 Renxi 部分专项不可用，保留已有正式分数并列出题号，不自动视为题目出错。
- 两侧耗时为各自整批墙钟时间，跨机器不能直接推断模型效率。离线采证和历史账本复算仍使用 join，不用于人工对照指标。
