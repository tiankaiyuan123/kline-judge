# K 线评测联调协议 · kline.v1

[联调配置](../examples/bridge/flow.json) · [Python 接口](../kflow/api.py) · [字段样例](example.json) · [JSON Schema](kline.v1.schema.json) · [运行时校验](../kflow/exchange.py) · [验收测试](../test_exchange.py)

`api: 1` 约定插件调用方式，`profile: "kline.v1"` 开启本协议的字段与跨节点校验。双方保持节点 `id` 和直接依赖 `needs` 一致，修改 `use` 选择实现。省略 profile 进入自由配置模式。[流程图](../docs/flow/kline-flow.png) 的并列分支可以分别开发，Runner 当前按拓扑顺序执行。

## 两边分别改哪里

- **Renxi** 从 [rubrics_side.py](../examples/bridge/rubrics_side.py) 开始。将题目拆解、原子判据映射到 `rules`，将复核结论映射到 `reward`。用任务 ID、revision、规则 ID 关联原始权重和账本。参考 [上游计分说明](https://github.com/Liu-RX/kline-rl-rubrics/blob/def781c897edeeaca882d31e7a1200846b1decea/REWARD.md)。
- **Judge 侧** 从 [judge_side.py](../examples/bridge/judge_side.py) 开始。实现页面定位与取证、三个 Judge、补测、复核和汇总。`judge(ctx)` 可按角色拆成三个函数，分别替换配置里的 `fixture.judge`。Runner 和 Evidence Store 由 SDK 提供。
- **双方各自验收** 时保留对方示例插件，先单独替换一个节点，再联合运行。示例使用真实截图和动作，判据、判定和分数为模拟数据。生产 V40 和完整 RL 仍走[兼容入口](../PIPELINE.md)。

## 跑通示例

在仓库根目录运行。第一条只需 Python 标准库。完整联调需要 Chromium 和新的输出目录。

```bash
python -m unittest test_exchange -v
python -m pip install -r requirements.txt
python -m playwright install chromium
python pipeline.py examples/rollouts.jsonl --flow examples/bridge/flow.json \
  --plugin examples.bridge.rubrics_side --plugin examples.bridge.judge_side --plan
python pipeline.py examples/rollouts.jsonl --flow examples/bridge/flow.json \
  --plugin examples.bridge.rubrics_side --plugin examples.bridge.judge_side --out runs/bridge-01
KFLOW_BROWSER_TEST=1 python -m unittest test_exchange -v
```

检查 `results.json` 首条记录的 `judge.exchange_status` 为 ok，`judge.exchange.labels.interaction` 为 0，`judge.exchange.rl.reward` 为 0.9，来自一个模拟 S1 根因。`case-0/flow.json` 保存模块结果、帧索引、工具请求和耗时。顶层 `rl` 由 CLI 独立账本或在线入口生成，与图内 reward 分开。

复制示例到自己可导入的 Python 包。例如 Renxi 保留两个函数，修改注册入口，再逐个替换函数体。

```python
API_VERSION = 1

def register(registry):
    registry.add("rx.rules", "rules", rules)
    registry.add("rx.reward", "reward", reward)
```

复制配置，将 `fixture.atoms` 和 `fixture.score` 改为 `rx.rules` 和 `rx.reward`，用 `--plugin rx_bridge` 替换 `--plugin examples.bridge.rubrics_side`。外部包目录可由 PYTHONPATH 提供。Judge 侧同样替换 `fixture.capture`、`fixture.judge`、`fixture.agent`、`fixture.review`、`fixture.report`。在线实现声明 `online=True` 并显式加 `--allow-network`。仅加载可信插件，网络开关无法隔离任意 Python 代码。

## 调用与错误处理

普通节点 `fn(ctx) -> Result`，浏览器节点 `fn(ctx, session) -> Result`，Agent `fn(ctx) -> Request | Result`。`ctx.task` 为任务，`ctx.node` 为节点 ID，`ctx.options` 为选项，`ctx.inputs[id]` 为直接依赖的 Result 副本。先检查 status 再读 data。

- 成功返回 `Result(data)`。外层为 `{status,reason,data,findings}`，本协议固定 `findings=[]`，裁决只走 checks 和 decisions。
- 单条缺证返回 unknown。整个模块不可用时返回 `Result({}, "unavailable", "原因")`，下游须显式处理。异常、字段错误或非法引用记为 error，依赖节点会 skipped，必需节点错误使任务失败。unavailable 本身不会让进程失败。
- 以下字段全部必填，可空项显式传 null，不接受未知字段。ID 按原字符串匹配。模型用 `registry.model(name, provider, online=True)` 注册，节点配置 model。`ctx.ask(prompt, tuple(frame_ids))` 每轮最多一次，最多 12 张图。`provider(ModelRequest) -> dict` 接收 task_id、node、prompt、images，后者为有序的 (FrameRef, bytes) 对。model_header 只描述元数据。调用模块负责将模型的 JSON 对象转换为端口数据。

## 1　Task → Runner

[JSONL](../examples/rollouts.jsonl) 每行一个任务。id 全批唯一，query 为非空题目，answer 缺省为空字符串。workspace 相对清单解析，html 是工作区内相对 HTML 路径。工作区不接受符号链接。Runner 将 workspace 转为 Path，按任务分配独立输出。清单和输出放在工作区外。ledger 只用于兼容入口。

## 2　Rubric 与 Playwright → Evidence Store

- `rules` 类型 rules，无依赖。输出 `{revision,rules:[{id,role,item,requirement,gate}]}`。revision 标识冻结版本，至少一条，id 唯一。role 为 visual、interaction 或 finance。item 为下文八项之一或 null。requirement 写清判据，金融项列明基准、区间和精度。gate 为布尔值，表示失败触发奖励归零。
- `evidence` 类型 probe，无依赖。使用 `session.page`、`session.frame`、`session.plot` 操作页面，`session.screenshot("initial")` 返回帧 ID。输出 `{frames:[id,...],observations:[{key,text,frames}]}`，列出全部截图，至少一张。observations 可为空。
- Evidence Store 由 Runner 索引。FrameRef 为 `{id,path,sha256,width,dpr}`。id 如 `evidence/initial.jpg`，path 相对单任务目录，width 为 CSS 宽度，dpr 为 1 或 2。跨节点只传 ID。`ctx.frames` 是依赖链可见的帧，`ctx.image(id)` 校验路径和 SHA-256 后读取字节。引用列表内不能重复。不可用探针的图片不供下游判定。

## 3　三路 Judge → Agent

`visual`、`interaction`、`finance` 类型均为 judge，读取 rules 和 evidence。各自输出 `{checks:[{rule_id,outcome,reason,frames}]}`。只处理本角色的规则，每条恰好一次，无规则返回空数组。outcome 为 pass、fail 或 unknown。pass 和 fail 至少引用一张可见帧，unknown 可无帧并说明缺什么。

`agent` 读取 rules、evidence 和三个 Judge。缺证时返回 `Request("zoom", "核对缩放前后范围")`。Runner 调用白名单内的 lazy probe，将结果加入 `ctx.inputs["zoom"]` 再调同一函数。每个工具最多请求一次，budget 为 0 至 4。结束返回 `{observations:[{rule_id,text,frames}]}`。不补测时返回空数组，Agent 不直接改分。

工具无 needs，输出 `{action,frames,observations:[{key,text,frames}]}`。内置 `exchange.action` 支持 op 为 hover、zoom、drag，pane 为 price、volume，x 和 y 为 0.02 到 0.98 的相对坐标，配置宽度固定 1280。每次使用独立浏览器上下文，连续操作应在同一探针内完成。禁用补测时清空 tools、设 budget 为 0，换成直接返回空 observations 的 Agent。

## 4　Review → Reward → Report

`review` 读取 rules、evidence、三个 Judge 和 agent。输出 `{decisions:[{rule_id,outcome,reason,frames,root,severity,level}]}`。覆盖所有规则各一次，保留最终证据和理由。fail 必填根因 ID root，同一任务的相同根因共用 ID。映射到 V40 项的失败须指定 severity 为 mild 或 severe，未映射可为 null。RL 的 level 为 S0、S1、S2 或 null。两种等级独立判定。pass 或 unknown 的 root、severity、level 都为 null。

`reward` 读取 rules 和 review。输出 `{policy,reward,gate_failed,counts:{S0,S1,S2}}`。任一 unknown 或失败未给 level 时返回 unavailable。按 root 合并，取组内最重等级，S0 最重。门槛失败归零。分值为 0 到 1，B 按 `max(0,100-20*S0-10*S1-S2)/100` 校验。A、C、D 需上游完整账本，由原生适配器计算，Runner 仅检查范围、门槛和计数。关闭奖励时删除 reward 节点并从 report.needs 移除 reward。

`report` 读取 rules、review 和已启用的 reward。直接返回 `Result(make_report(ctx))`。输出 `{id,labels,unresolved,rl}`。unresolved 按规则顺序列出 unknown 的 ID，rl 为奖励对象或 null。labels 固定包含以下键。

```text
candle_text_overlap  axis_text_overlap  element_overlay  edge_clipping
interaction          candle_render      content_axis     usability
```

同项任一失败为 0，至少一条且全部通过为 1，其余为 null。item 为 null 的规则仍参加复核和奖励。

## 单独验收一个实现

[example.json](example.json) 是合成样例数组，帧元数据用于测试字段，实际图片由浏览器联调生成。每项为 `{port,data}`。其他语言可用 Draft 2020-12 逐项校验。Python 可直接校验模块返回值。

```python
import json
from pathlib import Path
from kflow.exchange import validate_port

for row in json.loads(Path("contracts/example.json").read_text(encoding="utf-8")):
    validate_port(row["port"], row["data"])
```

单端口校验检查结构。规则覆盖、证据归属、根因去重和报告一致性还需通过 Runner 联调。修改字段、枚举或依赖时同步更新校验器、Schema、样例和测试，破坏兼容的变更另开 profile。
