"""PP-DESIGN-01 learning pilot on Modal: one Halo LoRA SFT (seed 0, 1x H100) and the dev comparison
Base vs SFT (k=8, sampling seeds 0-2) plus a few-shot Base control, all with the competition eval command.

Caps from configs/protocol_lock.json: one job <= 45 min, total <= 2 GPU-hours, credits only.
Run from the repository root (needs `pip install modal` and `modal setup`; no HF token: the model is public):

    modal run simulation/infra/modal_pilot.py --run-id pilot-sft-001
"""
import json
import pathlib
import subprocess
import threading
import time

import modal

REPO = pathlib.Path(__file__).resolve().parents[2]
HALO_IMAGE = "public.ecr.aws/whitecircle/halo:hopper-1.3.0"
GPU = "H100"
JOB_TIMEOUT_S = 45 * 60

app = modal.App("precisionpatch-pilot")
image = (
    modal.Image.from_registry(HALO_IMAGE)
    .entrypoint([])
    .env({
        "PYTHONPATH": "/workspace",
        "CUDA_DEVICE_MAX_CONNECTIONS": "1",
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        "HF_HOME": "/mnt/halo/hf",
        "HF_DATASETS_CACHE": "/mnt/halo/hf/datasets",
        "TMPDIR": "/mnt/halo/tmp",
        "HALO_DATA_ROOT": "/mnt/halo",
        "PP_NUMERIC_BACKEND": "mpmath",  # the Halo image has mpmath, not python-flint
        "PP_CACHE_DIR": "/mnt/halo/pp-cohorts",
    })
    .add_local_dir(REPO / "simulation", "/workspace/simulation",
                   ignore=[".venv", "data/external", "runs", "**/__pycache__", ".pytest_cache"])
)
volume = modal.Volume.from_name("precisionpatch-runs", create_if_missing=True, version=2)


def _peak_vram(stop: threading.Event, out: dict):
    peak = 0
    while not stop.is_set():
        try:
            used = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                  capture_output=True, text=True).stdout.split()
            peak = max([peak] + [int(u) for u in used])
        except Exception:
            pass
        stop.wait(5)
    out["peak_vram_mib"] = peak


def _run(cmd: list[str], cwd: str = "/workspace") -> dict:
    has_gpu = subprocess.run(["which", "nvidia-smi"], capture_output=True).returncode == 0
    for d in ("hf/datasets", "tmp", "checkpoints", "pp-cohorts"):
        pathlib.Path("/mnt/halo", d).mkdir(parents=True, exist_ok=True)
    stop, vram = threading.Event(), {}
    th = threading.Thread(target=_peak_vram, args=(stop, vram), daemon=True)
    if has_gpu:
        th.start()
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=JOB_TIMEOUT_S)
        rc, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        rc, out, err = "timeout", (e.stdout or b"").decode(errors="replace"), (e.stderr or b"").decode(errors="replace")
    stop.set()
    if has_gpu:
        th.join()
    gpu = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], capture_output=True,
                         text=True).stdout.strip() if has_gpu else "cpu"
    volume.commit()
    return {"cmd": cmd, "returncode": rc, "wall_s": round(time.time() - t0, 1), "gpu": gpu,
            "stdout_tail": out[-6000:], "stderr_tail": err[-6000:], **vram}


@app.function(image=image, volumes={"/mnt/halo": volume}, timeout=JOB_TIMEOUT_S + 300, cpu=8.0)
def prepare_cohorts(split: str) -> dict:
    """CPU-only: build and cache the deterministic eval cohorts so GPU time goes to generation only."""
    code = ("import sys, pathlib, json; sys.path.insert(0, 'simulation/src'); sys.path.insert(0, 'simulation/scripts');"
            "from eval_model import load_cohorts; from precisionpatch.task import Task;"
            "pool = json.load(open('simulation/data/pool_v1_proposal.json'));"
            f"ts = [Task.from_json(t) for t in pool['tasks'] if t['provenance']['split_proposal'] == '{split}' and t['provenance'].get('headroom_eligible')];"
            "c = load_cohorts(ts, 256, 4096, pathlib.Path('/mnt/halo/pp-cohorts'), 8);"
            "print(json.dumps({k: [len(v.probe), len(v.audit)] for k, v in c.items()}))")
    r = _run(["python", "-c", code])
    r.pop("peak_vram_mib", None)
    return r


@app.function(image=image, gpu=GPU, volumes={"/mnt/halo": volume}, timeout=JOB_TIMEOUT_S + 300)
def sft(config: str) -> dict:
    return _run(["python", "scripts/training/sft.py", config])


@app.function(image=image, gpu=GPU, volumes={"/mnt/halo": volume}, timeout=JOB_TIMEOUT_S + 300, cpu=8.0)
def evaluate(adapter: str, seed: int, style: str, out_name: str) -> dict:
    out = f"/mnt/halo/eval/{out_name}.json"
    cmd = ["python", "simulation/scripts/eval_model.py", "--split", "dev", "--k", "8", "--sampling-seed", str(seed),
           "--prompt-style", style, "--out", out]
    if adapter:
        cmd += ["--adapter", adapter]
    res = _run(cmd)
    p = pathlib.Path(out)
    res["summary"] = json.loads(p.read_text()) if p.exists() else None
    return res


@app.local_entrypoint()
def main(run_id: str = "pilot-sft-001", config: str = "simulation/configs/sft_qwen3_4b_lora_teacher_v1.yaml",
         skip_sft: bool = False, base_only: bool = False):
    """Full pilot by default; --base-only runs the CPU cohort job and ONE Base dev eval (k=8, seed 0)."""
    run_dir = REPO / "simulation" / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    started = time.time()
    adapter = "/mnt/halo/checkpoints/pp-sft-teacher_v1-seed0"
    log = {"run_id": run_id, "config": config, "gpu_type": GPU, "image": HALO_IMAGE, "jobs": []}
    r = prepare_cohorts.remote("dev")
    log["jobs"].append({"job": "cohorts-dev(cpu)", **r})
    (run_dir / "log.json").write_text(json.dumps(log, indent=1))
    if r["returncode"] != 0:
        raise SystemExit(f"cohort job failed; see {run_dir}/log.json")
    if base_only:
        r = evaluate.remote("", 0, "zero", f"{run_id}-base-zero-s0")
        log["jobs"].append({"job": "base-zero-s0", **{k: v for k, v in r.items() if k != "summary"}})
        if r.get("summary"):
            (run_dir / "base-zero-s0.json").write_text(json.dumps(r["summary"], indent=1))
        log["wall_s"] = round(time.time() - started, 1)
        (run_dir / "log.json").write_text(json.dumps(log, indent=1))
        print(json.dumps({"run_id": run_id, "base_summary": {k: v for k, v in (r.get("summary") or {}).items() if k != "tasks"}}))
        return
    if not skip_sft:
        r = sft.remote(config)
        log["jobs"].append({"job": "sft", **r})
        (run_dir / "log.json").write_text(json.dumps(log, indent=1))
        if r["returncode"] != 0:
            raise SystemExit(f"SFT failed ({r['returncode']}); see {run_dir}/log.json")
    calls = [("base-zero-s0", "", 0, "zero"), ("base-zero-s1", "", 1, "zero"), ("base-zero-s2", "", 2, "zero"),
             ("base-fewshot-s0", "", 0, "fewshot"),
             ("sft-zero-s0", adapter, 0, "zero"), ("sft-zero-s1", adapter, 1, "zero"), ("sft-zero-s2", adapter, 2, "zero")]
    for name, ad, seed, style in calls:
        r = evaluate.remote(ad, seed, style, f"{run_id}-{name}")
        log["jobs"].append({"job": name, **{k: v for k, v in r.items() if k != "summary"}})
        if r.get("summary"):
            (run_dir / f"{name}.json").write_text(json.dumps(r["summary"], indent=1))
        (run_dir / "log.json").write_text(json.dumps(log, indent=1))
    log["gpu_hours"] = round(sum(j["wall_s"] for j in log["jobs"] if j.get("gpu", "cpu") != "cpu") / 3600, 3)
    log["wall_s"] = round(time.time() - started, 1)
    (run_dir / "log.json").write_text(json.dumps(log, indent=1))
    print(json.dumps({"run_id": run_id, "gpu_hours": log["gpu_hours"]}))
