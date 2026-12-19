#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""xiezhi_organizer.core — 獬豸 Xiezhi：智能体派单验收运行时

Xiezhi (獬豸) — the mythical beast that distinguishes right from wrong.
A single-file, zero-dependency runtime for agent task dispatch:
layered parallel execution + error-code self-healing + artifact acceptance.

Philosophy: a finished run is not a successful run. Tasks only pass when
their declared artifact files actually exist on disk.

能力：
  1. 注册表驱动选节点：capability → trust=same → cost_policy → 心跳探测
  2. 依赖分层：自建 DAG 分层，层内并发、层间串行，上游失败则下游 SKIP_DEP
  3. 错误码自愈：不可重试直接 SKIP_FATAL；可重试退避重派；配额/限流沿成本链降级
  4. 产物验收：执行器返回 artifacts，按 verify_artifacts 校验文件真实存在
  5. 两种执行器：内置模拟器（自测/演练）、HTTP 执行器（真派单）
  6. 三种入口：--selftest 自检 / --tasks 批跑 / --serve 常驻 HTTP

红线：零第三方依赖；凭据不写入注册表、不回显；只读注册表，不自行改 converge。

"""
import argparse
import json
import os
import socket
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

VERSION = "0.1.0"
DID = "did:xiezhi:local"
ORGANIZER_NODE = "xiezhi-organizer"

DEFAULT_REGISTRY = {
    "registry": "A2A-WORKER-REGISTRY-LITE",
    "version": VERSION,
    "did": DID,
        "probe_note": "无 endpoint 或 expected_down=true 视为未接入，可派单但标 expected_unverified，不告警。",
    "cost_policy_order": ["min_quota", "cached_first", "free_channel"],
    "retry": {"base": 3, "max_backoff": 120, "default_max_retry": 2},
    "error_policy": {
        "E_TIMEOUT": {"retryable": True, "downgrade": False},
        "E_QUOTA": {"retryable": True, "downgrade": True},
        "E_RATE_LIMIT": {"retryable": True, "downgrade": True},
        "E_RENDER_FAIL": {"retryable": True, "downgrade": False},
        "E_QUALITY_REJECT": {"retryable": True, "downgrade": False},
        "E_INVALID_INPUT": {"retryable": False, "downgrade": False},
        "E_AUTH": {"retryable": False, "downgrade": False},
        "E_SCHEMA_MISMATCH": {"retryable": False, "downgrade": False},
    },
    "workers": {
        "text_generate": [
            {"node": "worker-text-01", "role": "text", "trust": "same", "cost_rank": 0,
             "endpoint": "", "expected_down": True, "mode": "on_demand"},
            {"node": "worker-text-ext", "role": "text", "trust": "external", "cost_rank": 1,
             "endpoint": ""},
        ],
        "image_generate": [
            {"node": "worker-img-01", "role": "image_generator", "trust": "same", "cost_rank": 0,
             "endpoint": "", "expected_down": True, "mode": "on_demand"},
        ],
        "video_generate": [
            {"node": "worker-video-01", "role": "video_generator", "trust": "same", "cost_rank": 0,
             "endpoint": "", "expected_down": True, "mode": "on_demand"},
        ],
        "cloud_report": [
            {"node": "cloud-truth-gateway", "role": "report", "trust": "same", "cost_rank": 0,
             "endpoint": "", "expected_down": True,
             "note": "云端上报由签名客户端承担，此处仅占位，不派真实 HTTP。"},
        ],
    },
}


# ---------------------------------------------------------------- 注册表与选点
def load_registry(path=None):
    if path:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return json.loads(json.dumps(DEFAULT_REGISTRY))


def probe_worker(worker, timeout=2.0):
    """TCP 连通性探活。返回 (alive, detail)。"""
    ep = worker.get("endpoint", "")
    if not ep:
        return False, "no_endpoint"
    host = ep.replace("http://", "").replace("https://", "").split(":")[0]
    try:
        port = int(ep.split(":")[-1].split("/")[0])
    except (ValueError, IndexError):
        return False, "bad_endpoint"
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True, f"{ep} ok"
    except OSError as e:
        return False, f"{ep} down ({e})"


def pick_worker(reg, capability, cost_policy="min_quota", trust_only_same=True, do_probe=True):
    """三段式选点：能力 → 信任 → 成本 → 探活。返回 (worker|None, warn|None)。"""
    pool = list(reg.get("workers", {}).get(capability, []))
    if not pool:
        return None, f"capability 未注册: {capability}"
    if trust_only_same:
        pool = [w for w in pool if w.get("trust") == "same"]
    if not pool:
        return None, "无同源可信节点"
    if cost_policy == "free_channel":
        pool.sort(key=lambda w: w.get("cost_rank", 99))
    if not do_probe:
        return pool[0], None
    alive = [w for w in pool if probe_worker(w)[0]]
    if alive:
        return alive[0], None
    first = pool[0]
    if not first.get("endpoint") or first.get("expected_down"):
        return first, "expected_unverified"
    return None, "no_alive_worker"


# ---------------------------------------------------------------- 派单契约
def build_dispatch(task, worker, cost_policy):
    return {
        "proto_ver": "1.0",
        "msg_id": str(uuid.uuid4()),
        "type": "task.dispatch",
        "ts": int(time.time() * 1000),
        "from": {"node": ORGANIZER_NODE, "did": DID},
        "to": {"node": worker["node"], "role": worker.get("role", "")},
        "correlation_id": task.get("correlation_id", "batch-" + str(uuid.uuid4())[:8]),
        "payload": {
            "task_id": task.get("task_id"),
            "task_name": task.get("task_name", task.get("capability")),
            "priority": task.get("priority", "P1"),
            "deps": task.get("deps", []),
            "timeout_ms": task.get("timeout_ms", 300000),
            "max_retry": task.get("max_retry", 2),
            "cost_policy": cost_policy,
            "spec": {
                "capability": task.get("capability"),
                "inputs": task.get("inputs", {}),
                "acceptance": task.get("acceptance", []),
                "output_schema": task.get("output_schema", {}),
            },
            "audit": {"trace": True, "log_to": "memory_pool"},
        },
    }


# ---------------------------------------------------------------- 依赖分层
def build_layers(tasks):
    """Kahn 分层。返回 (layers, cyclic_ids)。层内任务互不依赖。"""
    by_id = {t["task_id"]: t for t in tasks}
    indeg, children = {}, {tid: [] for tid in by_id}
    for t in tasks:
        deps = [d for d in t.get("deps", []) if d in by_id]
        indeg[t["task_id"]] = len(deps)
        for d in deps:
            children[d].append(t["task_id"])
    layers, ready = [], [tid for tid, n in indeg.items() if n == 0]
    seen = set()
    while ready:
        layers.append([by_id[tid] for tid in ready])
        seen.update(ready)
        nxt = []
        for tid in ready:
            for c in children[tid]:
                indeg[c] -= 1
                if indeg[c] == 0:
                    nxt.append(c)
        ready = nxt
    cyclic = [tid for tid in by_id if tid not in seen]
    return layers, cyclic


# ---------------------------------------------------------------- 执行器
def sim_executor(task, worker):
    """模拟执行器：按 inputs.plan 返回成功或指定错误码，用于自测与演练。"""
    plan = task.get("inputs", {}).get("plan", "ok")
    latency = float(task.get("inputs", {}).get("latency", 0.02))
    time.sleep(latency)
    if plan.startswith("fail:"):
        return {"ok": False, "error_code": plan.split(":", 1)[1],
                "worker": worker["node"]}
    arts = task.get("inputs", {}).get("artifacts", [])
    return {"ok": True, "artifacts": arts, "worker": worker["node"]}


def http_executor(task, worker):
    """HTTP 执行器：把派单消息 POST 到 worker.endpoint，按返回体判成败。"""
    import urllib.request
    ep = worker.get("endpoint", "")
    if not ep:
        return {"ok": False, "error_code": "E_NO_ENDPOINT", "worker": worker["node"]}
    msg = build_dispatch(task, worker, task.get("cost_policy", "min_quota"))
    req = urllib.request.Request(ep, data=json.dumps(msg).encode(), method="POST",
                                headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=task.get("timeout_ms", 300000) / 1000) as r:
            body = json.loads(r.read().decode() or "{}")
        if body.get("ok", True):
            return {"ok": True, "artifacts": body.get("artifacts", []), "worker": worker["node"]}
        return {"ok": False, "error_code": body.get("error_code", "E_UNKNOWN"),
                "worker": worker["node"]}
    except Exception as e:
        return {"ok": False, "error_code": "E_TIMEOUT" if "timed out" in str(e) else "E_RENDER_FAIL",
                "message": str(e)[:120], "worker": worker["node"]}


# ---------------------------------------------------------------- 自愈执行
def _downgrade(reg, cost_policy):
    order = reg.get("cost_policy_order", ["min_quota", "cached_first", "free_channel"])
    i = order.index(cost_policy) if cost_policy in order else 0
    return order[min(i + 1, len(order) - 1)]


def execute_task(task, reg, executor, sleep_scale=0.0, do_probe=False):
    """单任务：选点→执行→失败按错误码表重试/降级/跳过。返回结果 dict。"""
    cap = task.get("capability")
    cost = task.get("cost_policy", "min_quota")
    max_retry = task.get("max_retry", reg.get("retry", {}).get("default_max_retry", 2))
    base = reg.get("retry", {}).get("base", 3)
    cap_backoff = reg.get("retry", {}).get("max_backoff", 120)
    attempts, tried = [], 0

    while True:
        worker, warn = pick_worker(reg, cap, cost, do_probe=do_probe)
        if worker is None:
            return {"task_id": task["task_id"], "status": "NO_WORKER", "reason": warn,
                    "attempts": attempts, "cost_policy": cost}
        res = executor(task, worker)
        attempts.append({"try": len(attempts) + 1, "worker": worker["node"],
                         "ok": res.get("ok"), "error_code": res.get("error_code"),
                         "cost_policy": cost, "warn": warn})
        if res.get("ok"):
            return {"task_id": task["task_id"], "status": "OK", "worker": worker["node"],
                    "artifacts": res.get("artifacts", []), "attempts": attempts,
                    "cost_policy": cost, "warn": warn}

        code = res.get("error_code", "E_UNKNOWN")
        pol = reg.get("error_policy", {}).get(code, {"retryable": True, "downgrade": False})
        if not pol.get("retryable"):
            return {"task_id": task["task_id"], "status": "SKIP_FATAL",
                    "reason": f"{code} 不可重试", "attempts": attempts, "cost_policy": cost}
        if tried >= max_retry:
            return {"task_id": task["task_id"], "status": "SKIP_MAX_RETRY",
                    "reason": f"达最大重试 {max_retry} 次，快速跳过",
                    "attempts": attempts, "cost_policy": cost}
        tried += 1
        wait = min(base * (2 ** (tried - 1)), cap_backoff)
        if pol.get("downgrade"):
            cost = _downgrade(reg, cost)
        if sleep_scale:
            time.sleep(wait * sleep_scale)


def _accept(task, result):
    """产物验收：verify_artifacts=true 时逐个校验文件存在。"""
    if result.get("status") != "OK" or not task.get("verify_artifacts"):
        return result
    missing = [p for p in result.get("artifacts", []) if not os.path.exists(p)]
    if missing:
        result["status"] = "ACCEPT_FAIL"
        result["reason"] = "产物缺失: " + ", ".join(missing[:3])
    return result


# ---------------------------------------------------------------- 批跑主流程
def run_batch(tasks, reg=None, executor=None, max_workers=4, sleep_scale=0.0, do_probe=False):
    reg = reg or load_registry()
    executor = executor or sim_executor
    layers, cyclic = build_layers(tasks)
    results, failed = {}, set()
    started = time.time()

    for idx, layer in enumerate(layers, 1):
        runnable, skipped = [], []
        for t in layer:
            blocked = [d for d in t.get("deps", []) if d in failed]
            if blocked:
                r = {"task_id": t["task_id"], "status": "SKIP_DEP",
                     "reason": "上游失败: " + ",".join(blocked)}
                results[t["task_id"]] = r
                failed.add(t["task_id"])
                skipped.append(t["task_id"])
            else:
                runnable.append(t)
        if runnable:
            with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
                futs = {pool.submit(execute_task, t, reg, executor, sleep_scale, do_probe): t
                        for t in runnable}
                for fut, t in futs.items():
                    r = _accept(t, fut.result())
                    r["layer"] = idx
                    results[t["task_id"]] = r
                    if r["status"] != "OK":
                        failed.add(t["task_id"])
        for tid in skipped:
            results[tid]["layer"] = idx

    for tid in cyclic:
        results[tid] = {"task_id": tid, "status": "SKIP_CYCLE", "reason": "依赖成环"}

    ok = sum(1 for r in results.values() if r["status"] == "OK")
    return {
        "run_id": str(uuid.uuid4()),
        "version": VERSION, "node": ORGANIZER_NODE, "did": DID,         "layers": len(layers),
        "tasks_total": len(tasks), "ok": ok,
        "failed": {k: v["status"] for k, v in results.items() if v["status"] != "OK"},
        "cyclic": cyclic,
        "elapsed_sec": round(time.time() - started, 3),
        "results": results,
    }


# ---------------------------------------------------------------- 自检
def selftest():
    checks = []

    def ck(name, cond, extra=""):
        checks.append({"check": name, "pass": bool(cond), "extra": extra})

    # 1 分层正确
    tasks = [
        {"task_id": "a", "capability": "text_generate"},
        {"task_id": "b", "capability": "image_generate", "deps": ["a"]},
        {"task_id": "c", "capability": "image_generate", "deps": ["a"]},
        {"task_id": "d", "capability": "video_generate", "deps": ["b", "c"]},
    ]
    layers, cyc = build_layers(tasks)
    ck("分层=3层", len(layers) == 3, str([len(x) for x in layers]))
    ck("第2层2任务", len(layers[1]) == 2)
    ck("无环", not cyc)

    # 2 成环识别
    _, cyc2 = build_layers([{"task_id": "x", "deps": ["y"]}, {"task_id": "y", "deps": ["x"]}])
    ck("成环被识别", cyc2 == ["x", "y"], str(cyc2))

    # 3 并行加速：4 个 0.3s 任务，串行 ≥1.2s，并行应 <0.9s
    par = [{"task_id": f"p{i}", "capability": "text_generate",
            "inputs": {"latency": 0.3}} for i in range(4)]
    r = run_batch(par, max_workers=4)
    ck("并行4任务全部OK", r["ok"] == 4)
    ck("并行耗时<0.9s", r["elapsed_sec"] < 0.9, f"{r['elapsed_sec']}s")

    # 4 配额错误 → 降级 + 重试后成功
    reg = load_registry()
    seq = {"n": 0}

    def flaky(task, worker):
        seq["n"] += 1
        if seq["n"] == 1:
            return {"ok": False, "error_code": "E_QUOTA", "worker": worker["node"]}
        return {"ok": True, "artifacts": [], "worker": worker["node"]}

    rq = execute_task({"task_id": "q", "capability": "text_generate"}, reg, flaky)
    ck("配额错误重试成功", rq["status"] == "OK", str(rq["attempts"]))
    ck("配额错误已降级", rq["cost_policy"] != "min_quota", rq["cost_policy"])

    # 5 鉴权错误 → 立即 SKIP_FATAL，不重试
    r5 = execute_task({"task_id": "a1", "capability": "text_generate"}, reg,
                      lambda t, w: {"ok": False, "error_code": "E_AUTH", "worker": w["node"]})
    ck("E_AUTH 直接跳过", r5["status"] == "SKIP_FATAL" and len(r5["attempts"]) == 1)

    # 6 达上限 → SKIP_MAX_RETRY
    r6 = execute_task({"task_id": "m", "capability": "text_generate", "max_retry": 1}, reg,
                      lambda t, w: {"ok": False, "error_code": "E_TIMEOUT", "worker": w["node"]})
    ck("达上限跳过", r6["status"] == "SKIP_MAX_RETRY" and len(r6["attempts"]) == 2,
       str(len(r6["attempts"])))

    # 7 上游失败 → 下游 SKIP_DEP
    chain = [{"task_id": "u", "capability": "text_generate",
              "inputs": {"plan": "fail:E_INVALID_INPUT"}},
             {"task_id": "v", "capability": "image_generate", "deps": ["u"]}]
    r7 = run_batch(chain)
    ck("上游失败下游SKIP_DEP", r7["results"]["v"]["status"] == "SKIP_DEP")

    # 8 产物验收：不存在即 ACCEPT_FAIL
    r8 = execute_task({"task_id": "z", "capability": "text_generate", "verify_artifacts": True,
                       "inputs": {"artifacts": ["/tmp/definitely-not-exist-xyz"]}}, reg, sim_executor)
    r8 = _accept({"task_id": "z", "verify_artifacts": True}, r8)
    ck("产物缺失判失败", r8["status"] == "ACCEPT_FAIL")

    # 9 未注册能力
    r9 = execute_task({"task_id": "n", "capability": "no_such_cap"}, reg, sim_executor)
    ck("未注册能力 NO_WORKER", r9["status"] == "NO_WORKER")

    # 10 expected_down 不告警但标记
    w, warn = pick_worker(reg, "image_generate")
    ck("expected_down 标 expected_unverified", w is not None and warn == "expected_unverified", str(warn))

    failed = [c for c in checks if not c["pass"]]
    return {"ok": not failed, "total": len(checks), "failed": failed, "checks": checks}


# ---------------------------------------------------------------- HTTP 入口
def serve(port=18082, registry=None):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    reg = registry or load_registry()

    class H(BaseHTTPRequestHandler):
        def _send(self, code, obj):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/health":
                self._send(200, {"ok": True, "version": VERSION, "node": ORGANIZER_NODE,
                                 "did": DID})
            else:
                self._send(404, {"ok": False, "err": "not_found"})

        def do_POST(self):
            if self.path != "/run":
                return self._send(404, {"ok": False, "err": "not_found"})
            try:
                n = int(self.headers.get("Content-Length", 0))
                req = json.loads(self.rfile.read(n).decode() or "{}")
                tasks = req.get("tasks", [])
                if not tasks:
                    return self._send(400, {"ok": False, "err": "empty_tasks"})
                self._send(200, run_batch(tasks, reg,
                                          max_workers=int(req.get("max_workers", 4))))
            except Exception as e:
                self._send(500, {"ok": False, "err": f"{type(e).__name__}: {str(e)[:120]}"})

        def log_message(self, *a):
            pass

    print(json.dumps({"ok": True, "listen": f"0.0.0.0:{port}", "routes": ["/health", "/run"]},
                     ensure_ascii=False))
    HTTPServer(("0.0.0.0", port), H).serve_forever()


# ---------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(description="獬豸 Xiezhi 智能体派单验收运行时")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--tasks", help="任务清单 JSON 文件（数组）")
    ap.add_argument("--registry", help="注册表 JSON 文件")
    ap.add_argument("--executor", choices=["sim", "http"], default="sim")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--probe", action="store_true", help="派单前 TCP 探活")
    ap.add_argument("--sleep-scale", type=float, default=0.0, help="退避实际等待比例，0=不等待")
    ap.add_argument("--report", help="报告输出路径")
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--port", type=int, default=18082)
    a = ap.parse_args()

    if a.selftest:
        out = selftest()
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out["ok"] else 1

    reg = load_registry(a.registry)
    if a.serve:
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
