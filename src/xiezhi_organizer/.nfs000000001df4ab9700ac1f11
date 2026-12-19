#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""獬豸 Xiezhi MCP 服务 — 把派单验收能力以 MCP 工具形式开放。

安装：pip install "xiezhi-organizer[mcp]"
运行：python -m xiezhi_organizer.mcp_server
或：  xiezhi-mcp

提供三个工具：
  - xiezhi_run        批量派单（分层并行 + 自愈 + 产物验收）
  - xiezhi_selftest   运行内置自检
  - xiezhi_validate   校验一份任务清单的分层/成环/选点可行性（不执行）
"""
import argparse
import json
import sys

from .core import load_registry, run_batch, selftest, build_layers


def _main():
    ap = argparse.ArgumentParser(description="Xiezhi MCP server")
    ap.add_argument("--registry", help="注册表 JSON 文件路径")
    args = ap.parse_args()

    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError:
        print('xiezhi-organizer[mcp] 未安装 MCP 依赖。请执行: pip install "xiezhi-organizer[mcp]"',
              file=sys.stderr)
        return 2

    reg = load_registry(args.registry) if args.registry else None
    mcp = FastMCP("xiezhi-organizer")

    @mcp.tool()
    def xiezhi_run(tasks: list, max_workers: int = 4) -> str:
        """批量派单：依赖分层、层内并行、错误码自愈、产物验收。

        tasks: 任务数组，每项含 task_id、capability，可选 deps/inputs/
        verify_artifacts/artifacts/max_retry。执行器返回的 artifacts 路径
        在 verify_artifacts=true 时会被逐个校验真实存在，缺失即判
        ACCEPT_FAIL（跑完不等于成功）。
        """
        result = run_batch(tasks, reg=reg, max_workers=max(1, max_workers))
        return json.dumps(result, ensure_ascii=False)

    @mcp.tool()
    def xiezhi_selftest() -> str:
        """运行内置自检（分层/成环/并行/自愈/验收等 14 项）。"""
        return json.dumps(selftest(), ensure_ascii=False)

    @mcp.tool()
    def xiezhi_validate(tasks: list) -> str:
        """只校验任务清单：分层结果、成环任务、不执行。"""
        layers, cyclic = build_layers(tasks)
        return json.dumps(
            {
                "layers": [[t["task_id"] for t in layer] for layer in layers],
                "cyclic": cyclic,
                "total": len(tasks),
            },
            ensure_ascii=False,
        )

    mcp.run()
    return 0


if __name__ == "__main__":
    sys.exit(_main())
