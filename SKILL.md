---
name: xiezhi-organizer
description: 智能体派单验收运行时：依赖分层并行＋错误码自愈＋产物验收（跑完≠成功，产物真实落盘才算通过），CLI/HTTP/MCP 三形态，485 行核心零第三方依赖。需要批量派单并验收产物时使用。
---

# xiezhi-organizer

獬豸 Xiezhi 替你验收，而不是听执行器自报家门。任务只有在其声明的产物文件真实落盘后才算通过。

## 何时使用

- 需要批量派单且互不依赖的任务并行执行
- 需要产物验收闸：执行器报成功但产物缺失时判 ACCEPT_FAIL，下游不接盘
- 需要错误码驱动的自愈：不可重试立即跳过、可重试按策略降级

## 最小用法

```bash
pip install xiezhi-organizer
xiezhi-organizer --selftest                                  # 内置自检 14 项
xiezhi-organizer --tasks examples/tasks_example.json --report report.json
xiezhi-organizer --serve --port 18082                        # 常驻 HTTP 服务
pip install "xiezhi-organizer[mcp]" && xiezhi-mcp            # MCP 接入
```

## 自检

```bash
xiezhi-organizer --selftest
```
