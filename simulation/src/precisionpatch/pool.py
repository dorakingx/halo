"""Public task pool: eligibility, de-duplication, provenance groups, headroom, and the group-level split.

Grouping rule (spec v0.2): two tasks share a group if their bodies are equal up to commutativity of + and *, variable
renaming and constant values (canonical skeleton), or if their names share a source-function stem (", A"/", B"
variants), transitively. Groups, never single tasks, are assigned to train / dev / test.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
from collections import defaultdict

from .expr import Body, Const, If, Op, Var, read_sexprs
from .task import Task, fpcore_to_task


def skeleton(e: Body, names: dict | None = None, abstract_consts: bool = True) -> str:
    names = {} if names is None else names
    if isinstance(e, Var):
        if e.name not in names:
            names[e.name] = f"v{len(names)}"
        return names[e.name]
    if isinstance(e, Const):
        return "K" if abstract_consts else e.cid
    if isinstance(e, Op):
        return "(" + e.op + " " + " ".join(skeleton(a, names, abstract_consts) for a in e.args) + ")"
    if isinstance(e, If):
        g = e.guard
        if g.var not in names:
            names[g.var] = f"v{len(names)}"
        gk = "K" if abstract_consts else g.cid
        return (f"(if ({g.cmp} {names[g.var]} {gk}) " + skeleton(e.then, names, abstract_consts) + " "
                + skeleton(e.els, names, abstract_consts) + ")")
    raise TypeError(e)


def canonical_skeleton(t: Task) -> str:
    """Skeleton up to commutativity of + and * and up to renaming of variables (min over permutations), constants
    abstracted. Used for grouping, so near-duplicates such as x/(x+y) and x/(y+x) share a group."""
    import itertools
    from .expr import Var as V

    def canon_sk(e, ren):
        if isinstance(e, Var):
            return ren[e.name]
        if isinstance(e, Const):
            return "K"
        if isinstance(e, Op):
            args = [canon_sk(a, ren) for a in e.args]
            if e.op in ("+", "*"):
                args.sort()
            return "(" + e.op + " " + " ".join(args) + ")"
        if isinstance(e, If):
            return (f"(if ({e.guard.cmp} {ren[e.guard.var]} K) " + canon_sk(e.then, ren) + " "
                    + canon_sk(e.els, ren) + ")")
        raise TypeError(e)

    vs = list(t.vars)
    return min(canon_sk(t.body, {v: f"v{i}" for i, v in enumerate(perm)}) for perm in itertools.permutations(vs))


def name_stem(name: str) -> str:
    """Source-function stem: drops a trailing ', A' / ', B' style variant suffix (Herbie's Haskell benchmarks)."""
    import re
    return re.sub(r",\s*[A-Za-z]$", "", name.strip()).lower()


def exact_key(t: Task) -> str:
    """Identity of the semantic spec up to variable renaming: skeleton + constant values + domain."""
    names: dict = {}
    sk = skeleton(t.body, names, abstract_consts=False)
    consts = {c.cid: f"{c.exact.numerator}/{c.exact.denominator}" for c in t.table.consts}
    for cid, val in consts.items():
        sk = sk.replace(f" {cid})", f" {val})").replace(f" {cid} ", f" {val} ")
    dom = {names.get(v, v): [str(lo), str(hi)] for v, (lo, hi) in t.domain.items()}
    return hashlib.sha256(json.dumps([sk, dom], sort_keys=True).encode()).hexdigest()[:16]


def load_sources(sources: list[tuple[str, str, str]]) -> tuple[list[Task], list[dict]]:
    """sources: (label, root dir, commit). Every FPCore form is logged with its eligibility status."""
    tasks: list[Task] = []
    log: list[dict] = []
    for label, root, commit in sources:
        rootp = pathlib.Path(root)
        for f in sorted(rootp.rglob("*.fpcore")):
            rel = f"{label}/{f.relative_to(rootp)}"
            try:
                forms = read_sexprs(f.read_text())
            except Exception as e:
                log.append({"file": rel, "index": -1, "name": "", "status": "parse_error", "detail": str(e)[:80]})
                continue
            for i, form in enumerate(forms):
                if not (isinstance(form, list) and form and form[0] == "FPCore"):
                    continue
                try:
                    t, status, name = fpcore_to_task(form, rel, i, commit)
                except Exception as e:
                    t, status, name = None, "parse_error", f"#{i}"
                log.append({"file": rel, "index": i, "name": name, "status": status})
                if t is not None:
                    t.provenance["source"] = label
                    tasks.append(t)
    return tasks, log


def dedupe_and_group(tasks: list[Task]) -> tuple[list[Task], dict[str, list[str]], list[dict]]:
    """Merge exact duplicates (keeping every source in provenance) and assign group IDs by skeleton."""
    by_key: dict[str, Task] = {}
    dup_log = []
    for t in tasks:
        k = exact_key(t)
        if k in by_key:
            keep = by_key[k]
            keep.provenance.setdefault("also_in", []).append(
                {"file": t.provenance["file"], "name": t.name, "source": t.provenance["source"]})
            dup_log.append({"kept": keep.task_id, "dropped": t.task_id, "name": t.name})
        else:
            by_key[k] = t
    uniq = list(by_key.values())
    # union-find over skeleton and source_problem_id
    parent = {t.task_id: t.task_id for t in uniq}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    first: dict[str, str] = {}
    for t in uniq:
        for key in ("sk:" + canonical_skeleton(t), "name:" + name_stem(t.name)):
            if key in first:
                union(first[key], t.task_id)
            else:
                first[key] = t.task_id
    groups: dict[str, list[str]] = defaultdict(list)
    for t in uniq:
        root = find(t.task_id)
        gid = "g-" + hashlib.sha256(root.encode()).hexdigest()[:8]
        t.provenance["root_expression_id"] = gid
        groups[gid].append(t.task_id)
    return uniq, dict(groups), dup_log


def assign_split(group_ids: list[str], seed: str, fractions: dict[str, float]) -> dict[str, str]:
    """Deterministic group-level split by hashing (seed, group id) into [0, 1)."""
    out = {}
    names = list(fractions)
    for g in group_ids:
        h = int(hashlib.sha256(f"{seed}:{g}".encode()).hexdigest(), 16) / 2 ** 256
        acc = 0.0
        for n in names:
            acc += fractions[n]
            if h < acc:
                out[g] = n
                break
        else:
            out[g] = names[-1]
    return out


def assign_split_counts(group_ids: list[str], seed: str, counts: dict[str, int]) -> dict[str, str]:
    """Deterministic group split with exact sizes: order groups by sha256(seed:group) and fill the splits in the
    order given (e.g. test, dev, then the rest to the last split)."""
    order = sorted(group_ids, key=lambda g: hashlib.sha256(f"{seed}:{g}".encode()).hexdigest())
    out, i = {}, 0
    names = list(counts)
    for n in names[:-1]:
        for g in order[i:i + counts[n]]:
            out[g] = n
        i += counts[n]
    for g in order[i:]:
        out[g] = names[-1]
    return out
