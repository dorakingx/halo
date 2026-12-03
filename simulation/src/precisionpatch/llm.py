"""LLM candidate generator: prompt, output parsing, and a transformers backend.

The prompt shows the protected program (guards fixed, constants by ID), each branch's input box, the probe error
of the original, and the output contract. The model answers with JSON only; the parser accepts nothing else.
Base and SFT use exactly this prompt, decoding config and parser.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass

from .baselines import Cost, _frac_lit
from .expr import CANDIDATE_FORBIDDEN_OPS, OPS, branches, to_sexpr
from .task import Task
from .verify import ErrStats, branch_box

PROMPT_VERSION = "pp-prompt-0.1"

SYSTEM = (
    "You improve the floating-point accuracy of small numerical programs evaluated in IEEE-754 binary64 "
    "(double precision, round-to-nearest-even). You must keep the exact real-number meaning of every branch on "
    "its input box. You may only replace branch bodies. Guards, branch IDs and the constant table are fixed."
)

CONTRACT = (
    "Output contract:\n"
    "- Answer with one JSON object and nothing else: {\"edits\": {\"<branch id>\": \"<FPCore expression>\"}}.\n"
    "- To keep the program unchanged, answer {\"edits\": {}}.\n"
    "- Expressions use prefix FPCore syntax, e.g. (/ x (+ (sqrt (+ x c0)) c0)).\n"
    "- Allowed operators: " + ", ".join(sorted(o for o in OPS if o != "neg" and o not in CANDIDATE_FORBIDDEN_OPS)) + " (and (- a) for negation).\n"
    "- Use only the listed variables, the constant IDs (c0, c1, ...) and integer literals from -16 to 16. "
    "No other numbers, no if, no let.\n"
    "- The new body must equal the old one as a real-valued function wherever the old one is defined on the "
    "branch's input box, and must be defined there."
)


def build_prompt(task: Task, orig_probe: dict[str, ErrStats] | None = None) -> list[dict]:
    lines = [f"Variables: {', '.join(task.vars)}"]
    if task.table.consts:
        lines.append("Constants (ID = exact value; the program uses the binary64 rounding of each):")
        for c in task.table.consts:
            lines.append(f"  {c.cid} = {c.text} ({c.kind})")
    lines.append("Program (guards are fixed):")
    lines.append("  " + to_sexpr(task.body, task.table))
    lines.append("Branches:")
    for bid, conds, body in branches(task.body):
        box = branch_box(task, bid)
        dom = ", ".join(f"{_short(box[v][0])} <= {v} <= {_short(box[v][1])}" for v in task.vars)
        err = ""
        if orig_probe and bid in orig_probe:
            s = orig_probe[bid]
            err = f"; current error on sample inputs: mean {s.mean_b:.2f} bits, p95 {s.p95_b:.2f} bits"
        lines.append(f"  {bid}: {to_sexpr(body, task.table)}   [input box: {dom}{err}]")
    lines.append("")
    lines.append(CONTRACT)
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "\n".join(lines)}]


def _short(q) -> str:
    f = float(q)
    if abs(f) >= 1e15 or (0 < abs(f) < 1e-4):
        return f"{f:.6g}"
    s = _frac_lit(q)
    return s if len(s) < 24 else f"{f:.17g}"


_JSON = re.compile(r"\{.*\}", re.S)


def parse_answer(text: str) -> tuple[dict[str, str] | None, str]:
    """Strict: the whole answer (after stripping whitespace / one code fence) must be one JSON object with an
    'edits' mapping of branch IDs to strings."""
    s = text.strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\n?", "", s)
        s = re.sub(r"\n?```$", "", s).strip()
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        return None, "not_json"
    if not isinstance(obj, dict) or set(obj) != {"edits"} or not isinstance(obj["edits"], dict):
        return None, "bad_schema"
    edits = obj["edits"]
    if not all(isinstance(k, str) and isinstance(v, str) for k, v in edits.items()):
        return None, "bad_schema"
    return edits, "ok"


@dataclass
class DecodeConfig:
    n: int = 1
    temperature: float = 0.0  # 0 -> greedy
    top_p: float = 1.0
    max_new_tokens: int = 384
    seed: int = 0


class HFGenerator:
    """transformers backend (CPU/MPS/CUDA). Used for the local pilot; GPU runs use the same prompt and parser."""

    def __init__(self, model_id: str, revision: str, device: str | None = None, dtype: str = "bfloat16",
                 template_kwargs: dict | None = None):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu")
        self.tok = AutoTokenizer.from_pretrained(model_id, revision=revision)
        self.model = AutoModelForCausalLM.from_pretrained(model_id, revision=revision,
                                                          dtype=getattr(torch, dtype)).to(self.device)
        self.model.eval()
        self.model_id, self.revision, self.dtype = model_id, revision, dtype
        # e.g. {"enable_thinking": False} for hybrid Qwen3 checkpoints; Instruct-2507 has no thinking mode
        self.template_kwargs = template_kwargs or {}

    def generate(self, messages: list[dict], cfg: DecodeConfig) -> tuple[list[str], Cost]:
        torch = self.torch
        cost = Cost()
        t0 = time.perf_counter()
        prompt = self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                              **self.template_kwargs)
        ids = self.tok(prompt, return_tensors="pt").to(self.device)
        cost.tokens_in = int(ids["input_ids"].shape[1]) * cfg.n
        torch.manual_seed(cfg.seed)
        kw = dict(max_new_tokens=cfg.max_new_tokens, num_return_sequences=cfg.n,
                  pad_token_id=self.tok.eos_token_id)
        if cfg.temperature > 0:
            kw.update(do_sample=True, temperature=cfg.temperature, top_p=cfg.top_p)
        else:
            kw.update(do_sample=False)
        with torch.no_grad():
            out = self.model.generate(**ids, **kw)
        texts = []
        for row in out:
            gen = row[ids["input_ids"].shape[1]:]
            cost.tokens_out += int((gen != self.tok.pad_token_id).sum())
            texts.append(self.tok.decode(gen, skip_special_tokens=True))
        if self.device == "mps":
            torch.mps.synchronize()
        cost.wall_s = time.perf_counter() - t0
        cost.notes["device"] = self.device
        return texts, cost
