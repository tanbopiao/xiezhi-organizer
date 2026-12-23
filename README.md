<!-- mcp-name: io.github.tanbopiao/xiezhi-organizer -->
# 獬豸 Xiezhi — 智能体派单验收运行时

> **跑完 ≠ 成功。** 任务只有在其声明的产物文件真实落盘后才算通过。

獬豸，传说中能辨曲直的神兽。这个运行时干的就是这件事：**替你验收，而不是听执行器自报家门。**

单文件、零第三方依赖的智能体派单运行时：依赖分层并行 + 错误码自愈 + 产物验收。485 行核心代码，复制即用，也可以 pip 安装或以 MCP 服务形式接入。

## 它解决什么问题

智能体批量派单最常见的三种翻车：

1. **执行器说 OK，产物根本不存在** —— 上游谎报军功，下游拿着空引用继续跑；
2. **一个任务失败，整批卡死或盲目重试** —— 不知道哪些错误值得重试、哪些该立刻跳过；
3. **所有任务串行排队** —— 明明互不依赖，却一个一个等。

Xiezhi 的答案：

- **产物验收闸**：`verify_artifacts: true` 时，执行器返回的每个产物路径都会被逐个校验真实存在，缺失即判 `ACCEPT_FAIL`，下游不接盘；
- **错误码自愈**：错误码表驱动——不可重试（如 `E_AUTH`）直接跳过不浪费额度；可重试的按指数退避重派；配额/限流类错误沿成本链自动降级（`min_quota → cached_first → free_channel`）；
- **依赖分层**：Kahn 算法分层，层内线程池并行、层间串行，上游失败下游自动 `SKIP_DEP`，成环任务识别为 `SKIP_CYCLE`。

## 快速开始

```bash
pip install xiezhi-organizer
```

内置自检（14 项，覆盖分层/成环/并行/自愈/验收）：

```bash
xiezhi-organizer --selftest
```

批跑一份任务清单：

```bash
xiezhi-organizer --tasks examples/tasks_example.json --report report.json
```

常驻 HTTP 服务：

```bash
xiezhi-organizer --serve --port 18082
# GET  /health  → 存活探针
# POST /run     → {"tasks": [...], "max_workers": 4}
```

### Python 调用

```python
from xiezhi_organizer import run_batch, load_registry

tasks = [
    {"task_id": "draft", "capability": "text_generate"},
    {"task_id": "render", "capability": "image_generate",
     "deps": ["draft"], "verify_artifacts": True},
]
report = run_batch(tasks, reg=load_registry(), max_workers=4)
print(report["ok"], report["failed"])
```

### MCP 接入

```bash
pip install "xiezhi-organizer[mcp]"
xiezhi-mcp
```

提供三个工具：`xiezhi_run`（批量派单）、`xiezhi_selftest`（自检）、`xiezhi_validate`（只校验分层不执行）。

## Agent 一键接入

```bash
pip install xiezhi-organizer
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)

## 任务字段

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `task_id` | 是 | 任务唯一标识 |
| `capability` | 是 | 能力名，对应注册表 `workers` 键 |
| `deps` | 否 | 上游任务 id 数组，上游失败则本任务 `SKIP_DEP` |
| `inputs` | 否 | 传给执行器的输入；模拟执行器用 `plan` 控制剧本 |
| `verify_artifacts` | 否 | `true` 时对返回产物逐个校验文件存在 |
| `artifacts` | 否 | 产物路径数组（由执行器返回或任务声明） |
| `max_retry` | 否 | 最大重试次数，默认取注册表（2） |
| `cost_policy` | 否 | 成本策略，默认 `min_quota`，降级沿注册表顺序 |
| `timeout_ms` | 否 | 单次执行超时，默认 300000 |

## 任务状态

| 状态 | 含义 |
| --- | --- |
| `OK` | 执行成功（且产物验收通过） |
| `ACCEPT_FAIL` | 执行器报成功，但产物文件缺失——**跑完不算数** |
| `SKIP_FATAL` | 不可重试错误（如 `E_AUTH`），立即跳过 |
| `SKIP_MAX_RETRY` | 达到最大重试次数，快速跳过 |
| `SKIP_DEP` | 上游任务失败，连锁跳过 |
| `SKIP_CYCLE` | 依赖成环 |
| `NO_WORKER` | 该能力无可用节点 |

## 注册表

注册表描述能力池与错误策略，通过 `--registry` 或 `load_registry(path)` 注入。核心结构：

```json
{
  "cost_policy_order": ["min_quota", "cached_first", "free_channel"],
  "error_policy": {
    "E_TIMEOUT":    {"retryable": true,  "downgrade": false},
    "E_QUOTA":      {"retryable": true,  "downgrade": true},
    "E_AUTH":       {"retryable": false, "downgrade": false}
  },
  "workers": {
    "text_generate": [
      {"node": "worker-text-01", "trust": "same", "cost_rank": 0, "endpoint": ""}
    ]
  }
}
```

选点顺序：能力 → 信任（默认只派同源可信节点）→ 成本 → 探活。**凭据不写入注册表**，由执行器侧自行持有。

## 设计边界

- 不替代决策层：真值判定、账本、裁决归你的上层系统，本模块只做「分层并行 + 派单 + 自愈 + 验收」；
- 零第三方依赖：核心只用标准库；MCP 封装是可选 extra；
- 引擎不持有任何凭据，适配器注入。

## English

**Xiezhi** — an agent dispatch runtime with artifact acceptance. Named after the mythical beast that distinguishes right from wrong.

Core belief: **a finished run is not a successful run.** Tasks pass only when their declared artifact files actually exist on disk.

- **Artifact acceptance gate**: with `verify_artifacts: true`, every artifact path returned by the executor is checked for existence; missing files yield `ACCEPT_FAIL` and downstream tasks are not dispatched against phantom outputs.
- **Error-code self-healing**: non-retryable errors (e.g. `E_AUTH`) skip immediately; retryable ones back off exponentially; quota/rate-limit errors downgrade along the cost chain (`min_quota → cached_first → free_channel`).
- **Dependency layering**: Kahn-style layering — parallel within a layer, serial across layers; upstream failure cascades as `SKIP_DEP`; cycles are detected as `SKIP_CYCLE`.

Single-file core (~500 lines), zero third-party dependencies, standard library only. Install via `pip install xiezhi-organizer`, or run as an MCP server with `pip install "xiezhi-organizer[mcp]"` and `xiezhi-mcp`. See the Chinese sections above for the full task-field and registry reference — the API is language-neutral JSON throughout.

## License

Apache-2.0. See [LICENSE](LICENSE).
