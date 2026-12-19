#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""獬豸 Xiezhi 命令行入口。"""
import argparse
import json
import sys

from .core import load_registry, run_batch, selftest, http_executor, sim_executor


def main():
    ap = argparse.ArgumentParser(description="獬豸 Xiezhi 智能体派单验收运行时")
    ap.add_argument("--selftest", action="store_true", help="运行内置自检")
    ap.add_argument("--tasks", help="任务清单 JSON 文件（数组）")
    ap.add_argument("--registry", help="注册表 JSON 文件")
    ap.add_argument("--executor", choices=["sim", "http"], default="sim")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--probe", action="store_true", help="派单前 TCP 探活")
    ap.add_argument("--sleep-scale", type=float, default=0.0, help="退避实际等待比例，0=不等待")
    ap.add_argument("--report", help="报告输出路径")
    ap.add_argument("--serve", action="store_true", help="常驻 HTTP 服务（/health /run）")
    ap.add_argument("--port", type=int, default=18082)
    a = ap.parse_args()

    if a.selftest:
        out = selftest()
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out["ok"] else 1

    reg = load_registry(a.registry)
    if a.serve:
        from .core import serve
        return serve(a.port, reg) or 0

    tasks = []
    if a.tasks:
        with open(a.tasks, encoding="utf-8") as f:
            tasks = json.load(f)
    if not tasks:
        print(json.dumps({"ok": False, "err": "no_tasks"}, ensure_ascii=False))
        return 2

    rep = run_batch(tasks, reg, http_executor if a.executor == "http" else sim_executor,
                    max_workers=a.workers, sleep_scale=a.sleep_scale, do_probe=a.probe)
    text = json.dumps(rep, ensure_ascii=False, indent=1)
    if a.report:
        open(a.report, "w", encoding="utf-8").write(text + "\n")
    print(text)
    return 0 if not rep["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
