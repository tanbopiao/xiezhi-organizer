"""獬豸 Xiezhi — 智能体派单验收运行时 / Agent dispatch with artifact acceptance.

核心信条：跑完 ≠ 成功。任务只有在其声明的产物文件真实落盘后才算通过。
A finished run is not a successful run — tasks pass only when their
declared artifact files actually exist.
"""
from .core import (
    VERSION,
    build_layers,
    execute_task,
    load_registry,
    run_batch,
    selftest,
    sim_executor,
    http_executor,
    pick_worker,
)

__version__ = VERSION
__all__ = [
    "VERSION",
    "build_layers",
    "execute_task",
    "load_registry",
    "run_batch",
    "selftest",
    "sim_executor",
    "http_executor",
    "pick_worker",
]
