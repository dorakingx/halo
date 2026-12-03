"""Small helpers shared by scripts and tests."""
from __future__ import annotations

from .expr import read_sexprs
from .task import Task, fpcore_to_task


def task_from_fpcore(text: str, source: str = "inline", index: int = 0) -> Task:
    form = read_sexprs(text)[0]
    t, reason, name = fpcore_to_task(form, source, index, "inline")
    if t is None:
        raise ValueError(f"FPCore not eligible: {reason}")
    return t
