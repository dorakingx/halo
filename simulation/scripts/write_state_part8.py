# Part 8: final submission marked (final_review: true) after the participant's X post (2026-12-03).
state["status"] = "awaiting_review"
for ph in state["phases"]:
    if ph["id"] == "paper":
        ph.update(status="awaiting_review", summary=L("Final submission pushed (final_review: true); PP-TRAJ-01 still open.", "最終提出を push 済み（final_review: true）。PP-TRAJ-01 は未決。"))
state["headline"] = L(
    "Final submission is in: X post linked in finetune.post, final_review: true, pushed to branch precisionpatch of the public fork dorakingx/halo. Remaining: PP-TRAJ-01 (trajectories, optional); push nothing after the cutoff (Dec 11 07:59 JST).",
    "最終提出完了：X 投稿を finetune.post に記入し final_review: true にして、公開 fork dorakingx/halo のブランチ precisionpatch に push。残りは PP-TRAJ-01（トラジェクトリ、任意）。締切（12/11 07:59 JST）以降は何も push しない。")
state["this_round"]["done"].append(L("X post by the participant (https://x.com/dorakingxyz/status/2128414171436028183) written into finetune.post; final_review: true; manifest keys still match the template; final commit pushed to the public fork.",
                                     "ご本人の X 投稿（https://x.com/dorakingxyz/status/2128414171436028183）を finetune.post に記入。final_review: true。マニフェストのキーはテンプレートと一致。最終コミットを公開 fork に push。"))
state["this_round"]["not_done"] = [
    L("Trajectories: not submitted (trajectories: []) unless you choose B on PP-TRAJ-01.", "トラジェクトリ：PP-TRAJ-01 で B を選ばない限り提出しない（trajectories: []）。"),
    L("The private branch precisionpatch (with a local path) was not pushed anywhere public; you may delete it.", "ローカルパスを含む非公開ブランチ precisionpatch はどこにも公開していない。削除して構わない。"),
]
state["next"] = {"proposal": L("Nothing else is required. Keep the Space and the repositories online until results are out (Dec 18).",
                               "必須の作業は残っていない。結果発表（12/18）まで Space とリポジトリを公開のまま保つ。"),
                 "needs_from_you": L("Only PP-TRAJ-01 if you want trajectories judged.", "トラジェクトリを審査に出したい場合のみ PP-TRAJ-01。"),
                 "reply": L("sim-lab precisionpatch: PP-TRAJ-01 — A", "sim-lab precisionpatch: PP-TRAJ-01 は A")}
state["log"].append({"date": "2026-12-03", "phase": "submission", "summary": L(
    "Final submission: finetune.post set, final_review: true, pushed to the public fork.",
    "最終提出：finetune.post を記入、final_review: true、公開 fork に push。"),
    "human": "https://x.com/dorakingxyz/status/2128414171436028183"})
