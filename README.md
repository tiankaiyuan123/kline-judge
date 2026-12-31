# K 线评测框架

用同一份任务清单运行两套独立方案，或在一张管线图中替换单个模块。双方共享输入输出协议、浏览器取证和测试工具。生产基线分别保留原有判定和计分逻辑。

**[第一次提 PR](CONTRIBUTING.md)** · [接口协议](contracts/README.md) · [两套基线与测试集](BASELINES.md) · [流程图](#流程图)

## 从哪里开始

- **Renxi** 进入 [modules/renxi](modules/renxi)。[插件](modules/renxi/plugin.py) 包含规则和奖励示例，[适配器](modules/renxi/adapter.py) 调用独立安装的 Rubrics 项目。[运行配置](configs/renxi.json) 可选计分策略和模型。
- **Tiankaiyuan** 进入 [modules/tiankaiyuan](modules/tiankaiyuan)。[插件](modules/tiankaiyuan/plugin.py) 包含取证、三路 Judge、Agent、Review 和 Report 示例，[适配器](modules/tiankaiyuan/adapter.py) 调用仓库内的 V40。[运行配置](configs/tiankaiyuan.json) 可切换交互探针和复核排序。
- **公共开发** 进入 [framework](framework) 查看 [接口](framework/interfaces.py)、[注册与依赖](framework/registry.py)、[调度](framework/runner.py)、[证据](framework/evidence.py) 和 [字段校验](framework/exchange.py)。可复用的探针放在 [modules/shared](modules/shared)，实验和指标放在 [benchmark](benchmark)。

## 先跑一次联调

在仓库根目录使用 Python 3.12。第一条只需标准库。浏览器样例使用真实截图和缩放操作，判据和结论为模拟数据，不调用付费模型。

```bash
python -m unittest test_framework test_exchange
python -m pip install -r requirements.txt
python -m playwright install chromium
python pipeline.py examples/rollouts.jsonl --flow examples/bridge/flow.json \
  --plugin modules.renxi.plugin --plugin modules.tiankaiyuan.plugin --out runs/bridge-01
```

查看 `runs/bridge-01/results.json`。样例的 `judge.exchange_status` 为 ok，`judge.exchange.rl.reward` 为 0.9。重复执行时使用新的输出目录。

## 分别运行原生基线

以下为离线命令。第二条需要在相邻目录安装[上游 Rubrics](https://github.com/Liu-RX/kline-rl-rubrics/tree/def781c897edeeaca882d31e7a1200846b1decea)。V40 采集证据，Renxi 复算已有账本。两个输出通过交付内容指纹匹配。

```bash
python baselines.py run examples/rollouts.jsonl --config configs/tiankaiyuan.json --out runs/tky
python baselines.py run examples/rollouts.jsonl --config configs/renxi.json --rubrics ../rubrics --out runs/rx
python baselines.py join runs/tky/v40.json runs/rx/renxi.json --out runs/paired
```

加 `--plan` 只做预检。配置文件不能开启网络或付费评测。完整在线评测、跨机器运行、测试集冻结和人工对照见 [实验手册](BASELINES.md)。Renxi 原生在线运行需要 macOS Seatbelt。

## 流程图

[PDF](docs/flow/kline-flow.pdf) · [SVG](docs/flow/kline-flow.svg) · [交互图源码](docs/flow/kline-flow.html) · [下载 ZIP](https://github.com/tiankaiyuan123/kline-judge/archive/refs/heads/main.zip)

图中标注两套原始方案接入前的能力。下载解压后用浏览器打开 `docs/flow/kline-flow.html`，点击节点查看双方实现和源码。

![K 线评测管线与双方模块覆盖情况](docs/flow/kline-flow.png)

## 进一步阅读

[模块开发手册](MODULES.md) · [通用管线与命令行](PIPELINE.md) · [V40 运行说明](V40.md) · [判据](RUBRIC.md) · [字段样例](contracts/example.json) · [JSON Schema](contracts/kline.v1.schema.json)

已有 `kflow` 导入、根目录命令和 `examples.bridge` 插件名继续兼容。原有 V40 实现保留在 `p6` 等目录，便于回归验证。
