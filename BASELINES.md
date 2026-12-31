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
