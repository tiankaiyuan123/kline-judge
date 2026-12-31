# K 线 Judge · 模块开发版

**运行两套原始方案** · [V40 和 Renxi 独立运行、跨机器合并、人工标注对照](BASELINES.md)

**Renxi 和 Judge 两侧从 [kline.v1 接口协议](contracts/README.md) 开始。** [字段样例](contracts/example.json) · [JSON Schema](contracts/kline.v1.schema.json) · [管线配置](examples/bridge/flow.json) · [Renxi 插件](examples/bridge/rubrics_side.py) · [Judge 插件](examples/bridge/judge_side.py)

[PDF](docs/flow/kline-flow.pdf) · [SVG](docs/flow/kline-flow.svg) · [交互图源码](docs/flow/kline-flow.html) · [下载 ZIP](https://github.com/tiankaiyuan123/kline-judge/archive/refs/heads/main.zip)

图中标注 V40 与 RL Rubrics 接入前的覆盖情况。解压后用浏览器打开 docs/flow/kline-flow.html，点击节点查看双方实现和源码。示例判定为模拟数据。

![K 线评测管线与双方模块覆盖情况](docs/flow/kline-flow.png)

## 通用 SDK 和兼容入口

**自定义管线从 [模块开发手册](MODULES.md) 开始。** 先看 [接口](kflow/api.py)，再复制 [插件示例](examples/team_plugin.py) 和 [依赖图](examples/team.json)。初始图可以同时交给多个模块，Agent 只申请缺少的操作。默认 fast 使用模块运行器，生产版 V40 和上游完整 RL 保留兼容入口。

[管线图、组件开关与输入输出](PIPELINE.md) · [示例清单](examples/rollouts.jsonl)

安装依赖后，在仓库根目录运行以下命令。默认只采集本地证据。可单独接入上游控件、切换至完整 V40、回算已有 RL 账本。

```bash
python pipeline.py examples/rollouts.jsonl --plan
python pipeline.py examples/rollouts.jsonl --out runs/demo
python pipeline.py examples/rollouts.jsonl --flow examples/team.json --plugin examples.team_plugin --out runs/team
```

## V40 兼容入口

输入一份 K 线网页和原题，输出八项 0/1 和逐项问题标签。由下游决定整题去留。深研报告接入时应单独提供目标图和对应要求。报告事实、完整轨迹与 Hint 泄漏仍需各自验收。

**批跑入口为 `p6/judge40.py`**，默认离线取证，加 `--live` 才调用 Gemini。详见 [两级八项判据](RUBRIC.md) 和 [离线验证范围](TEST.md)。

## V40 交互复查与选图

用 `judge40.py` 或 `probe40=True` 运行。V39 的独立入口保持原行为。新增检查不发模型请求，在线时复用交互专项的提示词和终审的图片位置。若页面存在 V39 已确认的破坏性重绘，跳过新增操作。未经授权请仅运行离线模式。

- 检查同根蜡烛的左、中、右悬停日期。出现一处可复现跳日时才扩查两端。证据在 `bar-横坐标-序号.jpg`，序号 0、1、2 对应左、中、右。
- 对同一组的范围或周期按钮执行 A→B→A，保存各步主图 PNG、图像摘要、按钮状态、日期跨度。范围切换与周期切换分别记录。
- 自动复判需要三图时，先考虑有裁切信号的宽度，再比较边缘变化。原始三图必须同宽，沿用原有摘要校验、图片数与字节限制。
- `probe40.rows/range/period` 分别记录跳日、时间范围、日周月周期。candidate 需要复核，observed 表示读到至少两个不同日期且未发现重复跳日，changed 表示像素变化并可返回，inconclusive 表示证据冲突，insufficient_history 表示历史不足，unavailable 表示缺少可用测量或未执行。逐项状态不能代替八项判分。
- `probe40.candidates` 只列线索。在线时在原交互请求长度许可的情况下附上复测读数。仍由现有模型和复判流程决定标签，未增加强制扣分。结果不单独作为去留条件。

## 继承 V39 的高分屏检查

每份能进入浏览器取证的产物都单独用 2 倍像素密度打开一次，检测鼠标移入后图表突然放大、被裁掉或画布越变越高。即使原题没要求悬停、模型判了通过，也会检查。只用 Playwright，不增加模型请求。升级时将入口切到 `judge40.py`，或给下方 Python 接口传 `probe40=True`。旧入口不自动升级。

1. 在 1280 × 900 的 Chromium 窗口设置 devicePixelRatio 为 2。定位主图，滚动到可视区，待两次测量稳定后记录初始状态。
2. 只移动鼠标，依次到图内横向 34%、76% 的位置，再移出。全程不点击、不滚轮缩放。每步保存视口截图和绘图坐标。截图按 CSS 尺寸保存，判断依据包括真实绘图坐标和画布高度。
3. 两个落点都出现大量柱形和日期越界，移出后仍未恢复，或画布随鼠标连续增高并撑长页面时，给「布局与操作稳定性」记 0，追加严重标签。保留原有各项和其他问题证据。具体门槛见 [判据](RUBRIC.md)。
4. 画布过高会提前停止移动以限制内存。已确认连续增高时，跳过后续单独的高分屏复位操作，记录 `skipped_runaway_canvas`。

离线取证后可直接查看 `results.jsonl` 的 `hover39`。只有 `verified=true` 表示本次确认了严重问题。`no_trigger` 表示未触发这两条规则，`unverified` 表示证据不足或取证异常。若 `clipBaselineReady=false`，说明初始图缺少可用于裁切比较的绘制信息，仍可检测画布增高。上述状态均不能单独代表整题通过。在线判分在合并模型结果时写入 `issues`，来源为 `hover39`。

## 给下游的标签

每题有八个检测项。无确认问题记 1，发现轻微或严重问题均记 0。整题和分项都可同时出现两档标签。V40 批次结果及 final 文件不输出 keep、decision 或 strictKeep。V37 交付包接口保持原样。

| 字段 | 下游读取方式 |
|---|---|
| labels | 八项检测结果，按字段名读取 0 或 1 |
| issues | 逐条读取 item、kind、severity、reason、source 和 evidence。多个来源可能描述同一现象，数组长度不能当作独立问题数 |
| severities | 本题所有已确认的影响等级，去重后可能同时包含 mild 和 severe |
| items[key].severities | 该项已知等级，详见 final 文件。items[key].findings 保留原始证据 |

等级由读数和操作是否受损决定。轻微指瑕疵可见，但数字能完整读出、操作不受影响。严重包括关键读数缺失或错误、明确要求未完成和操作失效。原题没要求且网页没提供缩放时，不产生该问题标签。

若只有测量记录或旧回执未给出影响等级，severity 为 null，代表没有定级依据。不能将它当成轻微、严重或无问题。当且仅当 issues 为空才没有确认问题。复判图片序号对应 automaticReview.receipt 所属请求，专项证据为帧名，复位检查附浏览器记录摘要。以下为同一题的两个示例标签。

```json
[
  {"item":"edge_clipping","kind":"cosmetic","severity":"mild","reason":"价签贴边，末位数字完整清晰","source":"review","evidence":[2]},
  {"item":"interaction","kind":"missing_hover","severity":"severe","reason":"原题要求悬停，左右两处均未显示行情","source":"hover","evidence":["priceLeft","priceRight"]}
]
```

## 接入步骤

在自己的私有工作目录解压。程序需要写截图、原题副本、模型输入和回执，每个运行进程使用独立工作副本。使用无敏感挂载的隔离环境执行产物脚本。交付包不带密钥、原批次数据或浏览器。

```bash
umask 077
# 从本版本的源代码根目录开始
sha256sum -c SHA256SUMS
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium
cd p6
python judge40.py --directory goal16/fixture --query-file goal16/fixture-query23.txt --run demo
```

离线示例返回 `collected` 表示取证完成。已有兼容 Chromium 可提前设置环境变量 `KLINE_CHROMIUM` 指向可执行文件。Linux、Python 3.12。可执行 `python -B -m unittest discover` 运行离线测试。

### 批量输入

准备 UTF-8 的 `tasks.jsonl`，每行一题。路径相对清单所在目录，id 必须唯一。每个目录只放一个 HTML 和它依赖的本地资源。上限 300 个文件、64 MB，禁止软链接。先把 CDN 依赖落到本地并验证引用。

```json
{"id":"K001","directory":"K001/files","query_file":"K001/query.txt"}
{"id":"K002","directory":"K002/files","query_file":"K002/query.txt"}
```

```bash
python judge40.py --manifest tasks.jsonl --run offline01 --pages 2 --browser-slots 4 --window 4
```

### 付费判分

只对允许送评的图表使用。设置 `KLINE_API_BASE` 为授权网关根地址和 `KLINE_CAP_USD` 为本批美元预算，在终端交互输入令牌。网关需支持 `/v1/chat/completions`、`/api/status` 和 `/api/log/token`，美元单位为 500000 配额。默认要求 HTTPS。仅在明确授权的环境可用 `KLINE_ALLOW_HTTP=1` 开启明文连接，令牌和图片均有暴露风险。

```bash
python judge40.py --manifest tasks.jsonl --run live01 --live \
  --pages 22 --workers 2 --browser-slots 44 --window 45 --api 100
```

上述并发为批量配置。小批可先设 2 题取证、4 个浏览器槽、4 题在途、8 个 API 请求。每次请求预留 1.60 美元，回执到达后按实耗更新，余额不足时排队，超时返回错误。请求预留依赖网关价格，生产建议另设服务端配额。使用独立令牌，避免同时运行的同模型账单混入。每批使用新的 run 名，限 1 至 64 位字母、数字、下划线或短横线。

接入现有调度器可在 p6 下调用 `current_kline.stream(entries, client=client, run=run, probe40=True, workers=2, pages=22, browser_slots=44, window=45, api=100)`。entries 每项为产物目录和原题文件的路径对。指定 `probe40=True` 会一并启用 V38 分级、复位检查和按需补测。按完成顺序返回输入下标、结果路径、时间记录和错误。使用随包 Gateway 时，传给 Gateway 的名称为下文的完整批次名，传给 stream 的为短名。自定义客户端需按 neon16 的格式落盘请求快照和模型回执。

## 判分流程

1. 收集原题中的时间、图表、交互要求和否定词，Gemini 提取明确要求。同时用 Playwright 渲染网页，保存初开、缩窄、切换区间、悬停、拖选、缩放等状态的截图和测量值。
2. Gemini 4 Neon 使用高推理、32K 输出上限，按视觉、交互、金融图表三路并行初判。每次最多 12 张图，具体输入见批次下 inputs。明确要求悬浮时单独检查响应、读数变化和浮窗边界。
3. 遇到取证不足或冲突，按 gate36 的条件触发 Agent 补测。最多两个专项，只有首个专项可追加动作，限制在预定义的浏览器操作内。
4. 初判只有一到两项失败时自动复判，对照原图核查。再合并悬浮检查和验收规则，对尚未发现问题的题补查仅原生提示且画面无反馈、两种宽度浮窗上下重复截字、反向滚轮无法恢复等问题。
5. 一到两项候选报警由终审给出影响、等级和图片序号。交互、遮挡或稳定性进入复判时，在图片限额内优先补同宽度空闲、左悬停和右悬停三张实测图。浮窗挡住走势须有双点证据。三项以上沿用多项直判，读取专项给出的等级，这一路径没有单独的双点终审。悬浮失效和有实证的复位失效分别输出，保留同题其他问题。
6. 取证期间先执行上述双倍像素密度悬停检查，再搜索复位和缩放线索，匹配时用 2 倍像素密度的浏览器做独立检查。按页面尝试放大按钮、框选模式、水平拖选、滚轮或预设区间。记录日期、柱数、刻度、滑块与按钮命中。两次真实点击都没恢复且双击可恢复时，核对画布遮挡或新出现的复位控件失灵。缺控件或证据不全不会由此规则扣分。按钮、图例和操作方式可能未被识别。

## 取结果

完整批次名为 `coverage21-v24-pipeline26-probe40-<run>`。在 p6 下查看。

| 路径 | 用途 |
|---|---|
| goal16/完整批次名/results.jsonl | 按 id 合并。仅 status 为 scored 才读取 labels、issues、severities。error 为失败，collected 仅取证 |
| 同目录 final-*.json | 每行的 file 指向本题详情，含 items、groups、checks、automaticReview 和 issues |
| 同目录 state40、probe40 | probe40.summary 对应完整采样、控制状态与用时，probe40.frames 为证据相对路径，跳过或无异常时可能没有截图 |
| 同目录 state39、hover39 | hover39.summary 指向测量摘要，hover39.frames 指向截图目录。依次为 before.jpg、entry.jpg、move.jpg、exit.jpg，实际文件以摘要的 frames 为准。timing.hover39_seconds 为此项用时 |
| 同目录 state38、reset38 | 单题复位摘要与浏览器现场。按 timing.state38 找摘要。selectedFrame 对应实际放大后的截图，reset1、reset2 为点击后，doubleclick 为双击后。未命中、无控件与确认恢复分开记录 |
| 同目录 inputs、measurements、timing | 模型实际输入、浏览器取证记录及打分阶段时间 |
| goal16/meter-完整批次名/cost.jsonl | 末行是累计美元 usd、预留 held 和已知 tokens，不能逐行加总 |

使用隔离的离线环境处理网页。V40 未做付费模型验收。

## 参考

V40 的同根蜡烛读数、控件往返验证和截图选择思路参考 [Liu-RX/kline-rl-rubrics](https://github.com/Liu-RX/kline-rl-rubrics)，在本项目的浏览器取证和八项判据上独立实现。
