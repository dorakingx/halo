# Part 7: publication (PP-PUB-01 = A, 2026-12-03); next: the participant's X post, then final_review.
for d in state["decisions"]:
    if d["id"] == "PP-PUB-01":
        d.update(status="decided", decision="そのまま公開して", decided="2026-12-03")
state["status"] = "awaiting_review"
state["headline"] = L(
    "Published: model, dataset and writeup are public on Hugging Face, and the code is on branch precisionpatch of the public fork dorakingx/halo (final_review still false). Next: your X post linking the writeup; with its URL I set finetune.post and final_review: true. Cutoff Dec 11 07:59 JST.",
    "公開済み：モデル・データ・writeup を Hugging Face で公開し、コードを公開 fork dorakingx/halo のブランチ precisionpatch に push（final_review はまだ false）。次は writeup へのリンク付きの X 投稿（ご本人）。その URL で finetune.post を埋め final_review: true にする。締切 12/11 07:59 JST。")
state["this_round"] = {
    "title": L("Publication", "公開"), "date": "2026-12-03",
    "done": [
        L("Writeup header finalised (no draft label; links to code, model and data); writeup URL written into the manifest.",
          "writeup の見出しを確定（下書き表記を外し、コード・モデル・データへのリンクを追加）。マニフェストに writeup の URL を記入。"),
        L("Made public: huggingface.co/doraking/precisionpatch-qwen3-4b-lora, huggingface.co/datasets/doraking/precisionpatch-data, huggingface.co/spaces/doraking/precisionpatch; each opens without signing in (HTTP 200 without a token).",
          "公開：huggingface.co/doraking/precisionpatch-qwen3-4b-lora、huggingface.co/datasets/doraking/precisionpatch-data、huggingface.co/spaces/doraking/precisionpatch。いずれもログインなしで開けることを確認（トークンなしで HTTP 200）。"),
        L("Pushed precisionpatch-final (commit 680d777b: 3 commits on competition@cd5d8f79, no local paths) to the public fork dorakingx/halo as branch precisionpatch; readable without signing in.",
          "precisionpatch-final（commit 680d777b：competition@cd5d8f79 の上の3コミット、ローカルパスなし）を公開 fork dorakingx/halo のブランチ precisionpatch として push。ログインなしで読めることを確認。"),
    ],
    "not_done": [
        L("X post: yours to publish. finetune.post and final_review: true wait for its URL.", "X 投稿：ご本人が行う。finetune.post と final_review: true はその URL 待ち。"),
        L("Trajectories: not submitted (trajectories: []) unless you choose B on PP-TRAJ-01.", "トラジェクトリ：PP-TRAJ-01 で B を選ばない限り提出しない（trajectories: []）。"),
        L("The private branch precisionpatch (with a local path) was not pushed anywhere public.", "ローカルパスを含む非公開ブランチ precisionpatch はどこにも公開していない。"),
    ],
}
state["next"] = {"proposal": L("Post on X with the writeup link, then paste the post URL here; I fill finetune.post, set final_review: true and push the final commit.",
                               "writeup のリンク付きで X に投稿し、その URL をここに貼ってください。finetune.post を埋め、final_review: true にして最終コミットを push します。"),
                 "needs_from_you": L("The X post URL (and PP-TRAJ-01 if you want trajectories).", "X 投稿の URL（トラジェクトリを出す場合は PP-TRAJ-01 も）。"),
                 "reply": L("sim-lab precisionpatch: X post is https://x.com/<you>/status/<number>", "sim-lab precisionpatch: X 投稿は https://x.com/<you>/status/<number>")}
state["log"].append({"date": "2026-12-03", "phase": "submission", "summary": L(
    "Published model, dataset, writeup Space; pushed branch precisionpatch to the public fork. final_review false until the X post.",
    "モデル・データ・writeup の Space を公開し、公開 fork にブランチ precisionpatch を push。X 投稿までは final_review は false。"),
    "human": "そのまま公開して"})
