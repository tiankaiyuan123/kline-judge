# K 线评测模块开发手册 · API 1

双方联调请先读 [kline.v1 接口协议](contracts/README.md)，使用 [双插件配置](examples/bridge/flow.json)。自由配置模式允许自定义 data。

要接入一项检查，先确定它需要什么输入。要动页面就写 Probe，要选补测动作就写 Agent，要根据证据给结论就写 Judge。把实现和配置放在团队自己的目录，主流程按注册名加载。

[接口定义](framework/interfaces.py) · [注册与依赖校验](framework/registry.py) · [运行器](framework/runner.py) · [内置适配器](modules/shared/builtins.py) · [完整外部插件](examples/team_plugin.py) · [可运行配置](examples/team.json) · [合同测试](test_kflow.py)

## 先跑一遍

在项目根目录、已安装 Playwright 等依赖的 Python 环境执行。第一次用新输出目录。

```bash
python pipeline.py examples/rollouts.jsonl --flow examples/team.json \
  --plugin examples.team_plugin --plan

python pipeline.py examples/rollouts.jsonl --flow examples/team.json \
  --plugin examples.team_plugin --out runs/team-01
```

示例用本地规则决定是否补测，不需要凭据。把题面中的“缩放”删掉后，两个 Agent 都不再请求 zoom_tool。查看 case-0/flow.json 中的 unused_tools 和 browser.contexts。未修改的示例预期只有一个 Chromium 进程入口和两个隔离页面上下文，复核端收到四张图。示例模型只验证图片传递，没有金融评分能力。

## 1. 实际执行图

```mermaid
flowchart LR
    I["原题、HTML、最终回复"] --> R["rules · 解析要求"]
    I --> C["chart · Playwright 初始图"]
    C --> L["layout · 视口检查"]
    C --> A["interactive · Agent"]
    C --> B["second_opinion · Agent"]
    R --> A
    R --> B
    A -.申请.-> T["zoom_tool · 隔离补测"]
    B -.复用.-> T
    T -.操作前、后、移出.-> E["证据索引"]
    C --> E
    E --> V["review · 模型适配器"]
    L --> V
    A --> V
    B --> V
    V --> O["report · 写入结果和轨迹"]
```

运行器按依赖顺序执行。图上分支表示可独立换实现，并不保证并行。Agent 请求工具后，运行器将工具结果加入 inputs，再调用同一个 Agent。节点缓存只在单题内生效。相同节点 ID 只执行一次，两个参数相同但 ID 不同的节点仍然分别执行。

## 2. 模块分工与接口

| 边界 | 开发者实现 | 可以读取 | 产出与职责 |
|---|---|---|---|
| 输入 | pipeline.load_manifest | JSONL，每题一个 workspace | Task，检查 ID、入口、文件范围。ID 只用作数据键 |
| 题面规则 rules | fn(ctx) | 原题、最终回复、显式上游 | Result.data，写明要检查的条件与适用范围 |
| 浏览器 | kflow.browser.Browser | 只读任务目录，指定宽度和 DPR | 创建 Chromium、离线上下文、主图定位、页面关闭。框架统一维护 |
| 操作与截图 probe | fn(ctx, session) | Page、Frame、主图 Locator | 指标、真实截图、动作记录。探针不直接给整题结论 |
| 证据服务 | session.screenshot / ctx.image | 当前操作状态，或声明依赖提供的图 | FrameRef，包含证据 ID、相对路径、SHA-256、视口宽度和 DPR |
| 调度 agent | fn(ctx) | 规则、取证、之前申请的工具输出 | Request 或 Result。仅申请预先批准的动作，说明原因 |
| 模型适配器 | fn(ModelRequest) | 任务 ID、节点 ID、提示词、选中的图片字节 | JSON 对象。适配器负责鉴权、费用、超时和响应解析 |
| 专项判分 judge | fn(ctx) | 已声明的规则和证据 | Result.findings。每个问题给分项、轻重、原因和证据 ID |
| 复核 review | fn(ctx) | 各专项的初判和可见图 | 单独的复核记录，保留原判。复核若需操作，前接 Agent |
| 计分 reward | fn(ctx) | 已确认的判定或账本 | Result.data.reward 为 0 到 1 的数，注明策略、根因与门槛 |
| 汇总 report | fn(ctx) | 显式输入 | 覆盖、缺证、争议等。输出在对应节点下，不覆盖其他人结果 |

Model 是供多个节点选用的服务。Agent、Judge 可以纯规则运行，也可各自选择模型。页面和模型不交叉传引用，模型收到经过摘要核对的图片字节。

## 3. 加一个自己的模块

例子给页面标识主图尺寸。新建可导入文件 my_probe.py。

```python
from framework import Context, Result, Session

API_VERSION = 1

def measure(ctx: Context, session: Session) -> Result:
    box = session.plot.bounding_box()
    if box is None:
        return Result({}, "unavailable", "plot missing")
    key = session.screenshot("before")
    return Result({"rect": box, "frame": key})

def register(registry):
    registry.add("myteam.measure", "probe", measure, version="1")
```

新建 my_flow.json。把同一个 plot 节点连给多个下游即可共享该截图。调整节点实现时保留 ID 和输出字段。

```json
{
  "api": 1,
  "nodes": [
    {"id":"plot","use":"myteam.measure","width":1100,"dpr":1},
    {"id":"summary","use":"report.coverage","needs":["plot"]}
  ]
}
```

```bash
python pipeline.py examples/rollouts.jsonl --plugin my_probe \
  --flow my_flow.json --out runs/measure-01
```

插件通过 Python 导入路径加载，可以多次传 --plugin。插件须为受信任的团队代码。不要从被测 HTML、任务清单或模型回复构造导入路径。运行 --plan 也会导入插件并调用 register 和配置校验函数，导入阶段不要发请求、打开浏览器或读凭据。

## 4. 接口契约与版本

- Task 包含 id、query、answer、workspace 和 html。html 相对 workspace。执行器为每题建立新的 case-N 目录，输入工作区不能写入运行结果。
- Context.task 是当前题，node 是配置 ID，options 是当前节点参数。inputs 只含直接依赖及本 Agent 已申请的工具结果。frames 含这些输入可追溯的截图。用 ctx.inputs["chart"].data 取数据，用 ctx.image(key) 读取校验后的图片。
- Result(data, status, reason, findings) 中 data 必须能严格序列化为 JSON。成功用 ok，缺证用 unavailable 且给 reason。跳过和异常由框架记录为 skipped、error。缺证不会变成通过。各下游必须检查上游状态。
- Finding(item, severity, reason, frames) 的 severity 取 mild 或 severe，frames 为非空 ID 元组。只有成功的 judge 和 review 能返回 Finding。不可引用其他分支未提供的图。证据 ID 例如 chart/overview.jpg。
- 若需要特定上游，在 register 中传 inputs={"chart":"probe","rules":"rules"}，同时在配置声明 needs。编译阶段拒绝缺失节点、禁用依赖、类型不符、循环、重复 ID 和无效预算。data 内的业务字段由生产者维护，接入者应给出字段说明和样例测试。
- API_VERSION 对应图顶层 api，当前为 1。每个组件另有 version。修改已有业务字段含义或单位时新增注册名，在同一组冻结样本上对照后切换 use，保留旧实现和旧结果。
- 定制参数时传 validate=校验函数。参数不合法直接抛 ValueError。无 validate 的模块不接收非空 options。

## 5. Playwright 和截图

每道题第一次真正需要页面时启动 Chromium，各操作节点使用新的离线 Context。图表在 sandbox iframe 中，session.frame 操作 DOM，session.page 操作鼠标和截图，session.plot 是主图。默认视口 1280 × 900，width 可配 360 至 1920，dpr 取 1 或 2。旧探针对坐标有约束，计划编译时会检查。

优先让需要同一画面的模块依赖同一个 Probe。多步交互需要保留鼠标和选区时，在一个 Probe 内完成“操作前 → 操作后 → 移出或恢复”，不能假设后一个节点仍保留选区。session.screenshot("after") 保存视口图并返回 ID。session.snap("after") 同时记录几何数据和截图。固定名称不要重复。自定义探针的图片直接放在 session.folder 下，框架登记 JPG、PNG、WebP。不要启动第二套浏览器或绕开离线资源策略。

| 注册名 | 用途 | 关键输出 |
|---|---|---|
| snapshot | 初始图 | frame、rect |
| hover.dpr2 | 1280 宽、DPR 2，异常重绘 | status、verified、states、frames |
| hover.dates | 蜡烛内部日期 | rows、samples、bodies |
| controls.v40 | 范围和周期往返操作 | range、period、steps |
| controls.rubrics | 上游控件与复权标题 | rubrics.findings、coverage、evidence，需显式传 --rubrics |
| zoom.reset | DPR 2 复位 | verified、status、states |
| browser.action | 按需 hover、drag、zoom | tool、steps、selected，以及前后截图 |
| judge.dpr2 | 读取一个 hover.dpr2 输出 | 带真实截图的重绘问题 |
| report.coverage | 记录输入覆盖 | by_source、images |

自定义图要继承高分屏保护时，显式添加 hover.dpr2 并将它列为后续页面节点的依赖。默认 fast 图已这样配置。检出画布连续增长或持续裁切后，后续页面操作会跳过，已取证的判分和汇总仍可执行。

## 6. Agent、模型和审核

工具是 lazy=true 的 probe 节点。Agent 配置的 tools 列出允许请求的 ID，budget 默认 1、范围 0 至 4。请求 Request("zoom_tool","核对放大后走势是否仍可见") 后，下轮从 ctx.inputs["zoom_tool"] 读取结果。已有结果禁止重复请求。另一个 Agent 请求相同节点时可复用，仍占用它自己的一次申请。browser.action 的 options 限制为 op、pane、x、y，pane 取 price 或 volume，相对坐标在 0.02 至 0.98 内。

用 registry.model("team.vision", provider, online=True) 注册模型，再在需要的节点加 model 字段。节点调用 ctx.ask(prompt, (key1,key2))，框架每个决策回合最多允许一次调用，最多 12 张图。ModelRequest.images 的每一项是 (FrameRef, bytes)。适配器返回 dict，节点自行验证业务响应。模型输出不能作为可执行代码。在线模型必须显式授权 --allow-network，密钥只由供应方适配器在运行时读取，不能放在图配置、Result 或异常消息里。这个开关是调度检查，插件自身属于受信任的 Python 代码，不是安全沙箱。

同一问题的候选、确认、复核和扣分分别保留。像素变化只表明画面变化。未命中、未测和明确通过必须区分。自定义图的 findings 是分项证据，不自动等同 V40 八项成绩，也不自动变成上游 Reward。

## 7. 运行记录和验收

| 文件 | 作用 |
|---|---|
| plan.json | 模块版本、依赖、开关、网络需求、可用工具、顺序 |
| case-N/节点名/result.json | 模块自己的输出 |
| case-N/节点名/receipt.json | 页面加载、资源拦截、探测位置及证据记录 |
| case-N/trace.jsonl | 调用顺序、耗时、模型引用、工具申请与缓存命中 |
| case-N/flow.json | 结果、截图摘要、失败节点和未用工具 |
| results.json | 全批成功后按原 ID 汇总。自定义图的完整结果从 judge.artifacts 下的 flow.json 读取 |

required 默认为 true。模块异常会跳过依赖它的节点，保留无关分支记录。必需模块失败时不发布完整批次。可选模块发生错误时检查其状态，依赖该模块的必需节点也可能因失败而被跳过。时间字段是墙钟耗时，Agent 含等待工具的时间，不要和工具耗时相加。

```bash
python -m unittest test_kflow
KFLOW_BROWSER_TEST=1 RUBRICS_TEST_ROOT=../rubrics python -m unittest test_kflow test_pipeline
(cd p6 && python -m unittest discover)
```

团队提交时包含新组件、最小图、正常和异常用例、缺证用例。涉及模型的模块至少配一份离线替身测试。只提交必要文件，禁止提交运行目录、原始交付、日志、凭据和截图。仓库默认忽略 JSON，新增配置要按文件名显式添加。完整 V40 的工作副本按 SHA256SUMS 复制，暂存目标文件后运行 python update_manifest.py并复核文件范围。

## 8. 两条原管线的迁移边界

默认 fast 和 --flow 已使用公共运行器。完整 --engine v40 与 --reward live 仍保留各自内部浏览器、模型和复判流程，不共享此次的截图缓存。上游 ledger 仍走独立账本适配器。以下是逐模块替换时的对照，先保留双方原判并验证同题差异。

| 公共边界 | 本仓库已有实现 | 上游对应实现 | 当前进度 |
|---|---|---|---|
| 页面与截图 | target26、hover39、state38 | chart_runtime、row_probe | 新图使用同一浏览器服务，上游完整浏览器未迁移 |
| 控件与交互 | probe40、explore34 | impact_controls、row_marker | 两种控件可替换，已有三种 Agent 工具，整格干预未迁移 |
| 规则与任务 | intent16 | kline/generation | 已有 rules 接口与示例，生产规则仍在原流程 |
| Agent 与模型 | agent34、pipeline36 | kline/agent | 具备工具白名单、证据、预算和模型接口。原线上 Agent 尚未迁移 |
| 判分与复核 | severity38、risk40 | experiments/qc/state_review | 已接高分屏判据和复核示例，其余专项走旧入口 |
| Reward 与报告 | check_metrics | kline/scoring | 独立账本回算可用，图内可注册自定义计分，未统一两边判分口径 |
