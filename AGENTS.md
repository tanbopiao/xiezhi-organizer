# AGENTS.md — 给智能体的仓库说明

**xiezhi-organizer**：獬豸 Xiezhi 替你验收，而不是听执行器自报家门。任务只有在其声明的产物文件真实落盘后才算通过。

## 仓库结构

- `src/xiezhi_organizer/（核心运行时）`
- `examples/tasks_example.json（示例任务清单）`
- `skills/ seeds/ ledger/ evolution/`
- `tests/`
- `ARCHITECTURE.md ROADMAP.md`
- `pyproject.toml server.json`

## 常用命令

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

## 约定

- 修改代码后先跑自检再提交；自检命令见上。
- 只注入缺失项，已有内容只增不改不删。
- 公开仓不含凭据、内部标识与数据目录；push 前核对 `git status`。

## 给智能体的提示

- 本仓定位与用法以 README 为准；接入步骤见 `docs/agent-setup.md`；声称与对账见 `docs/EVIDENCE.md`。
