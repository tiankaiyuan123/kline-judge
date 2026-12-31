# 第一次接入和提 PR

先运行 [README 的双插件示例](README.md#先跑一次联调)，确认环境可用。双方都可以改公共框架，涉及接口时请在 PR 中写明对另一侧的影响。

## 选一项改动

- 接入新判据或计分，在 [Renxi 插件](modules/renxi/plugin.py) 注册函数。原生 evaluate 的参数转换、账本复算和导出适配在同目录 adapter.py。
- 接入新探针、判定或补测，在 [Tiankaiyuan 插件](modules/tiankaiyuan/plugin.py) 注册函数。原生 V40 入口在同目录 adapter.py。
- 修改公共接口或调度，先读 [kline.v1](contracts/README.md) 和 [注册器](framework/registry.py)。通用工具放到 [shared](modules/shared)。变更必填字段、枚举或依赖图需要考虑旧 profile 的兼容性。

## 用自己的实现替换一个节点

例如先由 Renxi 接入动态判据。保留 fixture.* 作为稳定的离线样例。在 modules/renxi/plugin.py 中新增函数，再在已有 register 函数内追加注册。下面用一条固定规则说明返回格式，真实插件可把本地生成的判据转换为相同结构。

```python
def task_rules(ctx):
    rule = dict(id="I1", role="interaction", item="interaction",
                requirement="缩放后可见日期范围有变化", gate=False)
    return Result(dict(revision="rx-1", rules=[rule]))

# 在已有 register(registry) 内追加
# registry.add("rx.rules", "rules", task_rules)
```

复制 [flow.json](examples/bridge/flow.json) 到 configs/rx-flow.json，将 rules 节点的 use 从 fixture.atoms 改成 rx.rules，保留节点 id 和 needs。若函数需要调用远端，注册时声明 online=True，并在运行时单独授权。只加载信任的插件。

```bash
python pipeline.py examples/rollouts.jsonl --flow configs/rx-flow.json \
  --plugin modules.renxi.plugin --plugin modules.tiankaiyuan.plugin --out runs/rx-01
```

检查 case-0/flow.json 中的 modules.rules、interaction 和 review。示例的其他节点仍使用模拟判定。替换插件只影响选中它的图，独立原生基线继续走各自的 adapter.py。

## 提交前

1. 从最新 main 建分支。优先提交自己的模块、精简示例和相应测试。默认忽略 JSON，发布配置时仅显式添加已检查的单个文件。
2. 先跑下面的单测。浏览器测试需要 Chromium，外部计分测试还要设置 RUBRICS_TEST_ROOT 指向可信上游目录。
3. 暂存拟提交文件后更新清单。原生 V40 运行前会检查文件摘要，修改文档也需要刷新。不要添加真实题目、人工标签、截图缓存、机器路径或凭据。
4. 向 main 提 PR，写清改动、运行命令、通过的测试和未验证项。比较效果时附上样本数、缺证数量及误报漏报，标注离线、模拟或在线。

```bash
python -m unittest test_framework test_kflow test_pipeline test_exchange test_baselines test_benchmark
KFLOW_BROWSER_TEST=1 RUBRICS_TEST_ROOT=../rubrics python -m unittest test_kflow test_exchange test_pipeline
python update_manifest.py
git add SHA256SUMS
git diff --cached --check
```
