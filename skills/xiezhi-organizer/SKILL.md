---
name: xiezhi-organizer
description: 智能体批量派单与产物验收。当需要给多个智能体任务做依赖编排、失败自愈，或执行器报成功但需要核实产物真实存在（跑完不算数）时使用。支持分层并行、错误码重试降级、产物落盘校验。
---

# 獬豸 Xiezhi — 智能体派单验收

核心信条：**跑完 ≠ 成功**。任务只有在其声明的产物文件真实落盘后才算通过。

## 何时使用

- 批量派发智能体任务，任务间有依赖关系，需要自动分层并行；
- 执行器可能谎报成功，需要产物验收闸兜底；
- 失败任务需要按错误码区分对待：有的立刻跳过（如鉴权失败），有的退避重试（如超时），有的换便宜节点（如配额用尽）。

## 使用方式

### MCP 工具（推荐）

接入 MCP 服务后可用三个工具：

1. `xiezhi_run(tasks, max_workers=4)` — 批量派单，返回逐任务状态与尝试明细；
2. `xiezhi_selftest()` — 运行 14 项内置自检；
3. `xiezhi_validate(tasks)` — 只校验分层与成环，不执行。

### 命令行

```bash
xiezhi-organizer --selftest                          # 自检
xiezhi-organizer --tasks tasks.json --report r.json  # 批跑
xiezhi-organizer --serve --port 18082                # HTTP 服务
```

### Python

```python
from xiezhi_organizer import run_batch, load_registry
report = run_batch(tasks, reg=load_registry(), max_workers=4)
```

## 任务字段速查

| 字段 | 说明 |
| --- | --- |
| `task_id` | 唯一标识（必填） |
| `capability` | 能力名，对应注册表 workers 键（必填） |
| `deps` | 上游任务 id 数组；上游失败则本任务 SKIP_DEP |
| `verify_artifacts` | true 时逐个校验产物文件存在，缺失判 ACCEPT_FAIL |
| `max_retry` | 最大重试次数，默认 2 |
| `cost_policy` | 成本策略，配额/限流错误沿链降级 |

## 任务状态含义

- `OK`：执行成功且验收通过
- `ACCEPT_FAIL`：执行器报成功但产物缺失——不要采信
- `SKIP_FATAL`：不可重试错误，立即跳过
- `SKIP_MAX_RETRY`：重试达上限
- `SKIP_DEP`：上游失败连锁跳过
- `SKIP_CYCLE`：依赖成环
- `NO_WORKER`：无可用节点

## 注意事项

- 引擎不持有任何凭据；认证由执行器侧持有，注册表只描述节点与策略。
- 默认只派同源可信节点（`trust: "same"`），放宽信任需显式声明。
- 核心零第三方依赖；MCP 形态需 `pip install "xiezhi-organizer[mcp]"`。
