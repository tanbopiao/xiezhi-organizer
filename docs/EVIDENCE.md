# EVIDENCE · 声称即对账

## 声称即对账表

| 产品声称 | 证据类型 | 如何复现 | 预期结果 |
| --- | --- | --- | --- |
| 产物验收闸：verify_artifacts: true 时逐个校验产物路径真实存在，缺失判 ACCEPT_FAIL | 功能实测 | xiezhi-organizer --tasks examples/tasks_example.json --report report.json 后查看报告 | 产物缺失的任务状态为 ACCEPT_FAIL，下游连锁跳过 |
| 错误码自愈：错误码表驱动，不可重试（E_AUTH）立即 SKIP_FATAL，可重试按策略降级 | 功能实测 | 构造含 E_AUTH/E_TIMEOUT 的任务重跑 | 状态与注册表策略一致 |
| 依赖分层并行：互不依赖的任务并行，成环判 SKIP_CYCLE | 功能实测 | xiezhi-organizer --selftest（覆盖分层/成环/并行/自愈/验收） | 14 项自检全过 |
| 三种接入形态：CLI / HTTP（/health、/run）/ MCP 三工具 | MCP 实测 | xiezhi-mcp 接入客户端后列工具 | xiezhi_run/xiezhi_selftest/xiezhi_validate 可见 |

> 性能与规模数字以本机重跑为准；本表不承诺跨机一致的具体数值。

## 一键复现

```bash
pip install xiezhi-organizer
xiezhi-organizer --selftest
```

## 回链

维护者站点与成果总册：[huodouai.com](https://huodouai.com)