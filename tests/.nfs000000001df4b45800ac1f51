# -*- coding: utf-8 -*-
"""獬豸 Xiezhi 核心测试：内置自检 + 关键行为补充验证。"""
import json
import os
import tempfile

import pytest

from xiezhi_organizer import (
    build_layers,
    execute_task,
    load_registry,
    run_batch,
    selftest,
    sim_executor,
)


def test_builtin_selftest_all_green():
    r = selftest()
    assert r["ok"], r["failed"]


def test_layering_and_cycle():
    tasks = [
        {"task_id": "a", "capability": "text_generate"},
        {"task_id": "b", "capability": "image_generate", "deps": ["a"]},
        {"task_id": "c", "capability": "image_generate", "deps": ["a"]},
        {"task_id": "d", "capability": "video_generate", "deps": ["b", "c"]},
    ]
    layers, cyc = build_layers(tasks)
    assert len(layers) == 3 and not cyc
    _, cyc2 = build_layers([{"task_id": "x", "deps": ["y"]}, {"task_id": "y", "deps": ["x"]}])
    assert cyc2 == ["x", "y"]


def test_accept_fail_when_artifact_missing():
    """跑完不等于成功：执行器 OK 但产物缺失必须判 ACCEPT_FAIL。"""
    reg = load_registry()
    r = execute_task(
        {"task_id": "z", "capability": "text_generate", "verify_artifacts": True,
         "inputs": {"artifacts": ["/tmp/xiezhi-definitely-not-exist"]}},
        reg, sim_executor,
    )
    from xiezhi_organizer.core import _accept
    r = _accept({"task_id": "z", "verify_artifacts": True}, r)
    assert r["status"] == "ACCEPT_FAIL"


def test_accept_pass_when_artifact_exists():
    reg = load_registry()
    with tempfile.NamedTemporaryFile(delete=False) as f:
        path = f.name
    try:
        r = execute_task(
            {"task_id": "ok1", "capability": "text_generate", "verify_artifacts": True,
             "inputs": {"artifacts": [path]}},
            reg, sim_executor,
        )
        from xiezhi_organizer.core import _accept
        r = _accept({"task_id": "ok1", "verify_artifacts": True}, r)
        assert r["status"] == "OK"
    finally:
        os.unlink(path)


def test_auth_error_no_retry():
    reg = load_registry()
    r = execute_task({"task_id": "a1", "capability": "text_generate"}, reg,
                     lambda t, w: {"ok": False, "error_code": "E_AUTH", "worker": w["node"]})
    assert r["status"] == "SKIP_FATAL" and len(r["attempts"]) == 1


def test_quota_downgrade_chain():
    """E_QUOTA 沿成本链降级：min_quota → cached_first → free_channel。"""
    reg = load_registry()
    seq = {"n": 0}

    def always_quota(task, worker):
        seq["n"] += 1
        return {"ok": False, "error_code": "E_QUOTA", "worker": worker["node"]}

    r = execute_task({"task_id": "q", "capability": "text_generate", "max_retry": 2},
                     reg, always_quota)
    assert r["status"] == "SKIP_MAX_RETRY"
    policies = [a["cost_policy"] for a in r["attempts"]]
    assert policies == ["min_quota", "cached_first", "free_channel"]


def test_upstream_failure_skips_downstream():
    chain = [
        {"task_id": "u", "capability": "text_generate",
         "inputs": {"plan": "fail:E_INVALID_INPUT"}},
        {"task_id": "v", "capability": "image_generate", "deps": ["u"]},
    ]
    r = run_batch(chain)
    assert r["results"]["v"]["status"] == "SKIP_DEP"


def test_unregistered_capability():
    reg = load_registry()
    r = execute_task({"task_id": "n", "capability": "no_such_cap"}, reg, sim_executor)
    assert r["status"] == "NO_WORKER"
