# Part 6: submission package prepared privately (PP-SUB-01 = A, 2026-12-03); decisions PP-PUB-01 and PP-TRAJ-01.
rep = {k: json.loads((ROOT / f"runs/sub-repro-001/{k}-s0.json").read_text()) for k in ("sft", "base")}
rep_min = {k: v["seconds"]["total"] / 60 for k, v in rep.items()}
for d in state["decisions"]:
    if d["id"] == "PP-SUB-01":
        d.update(status="decided", decision="A：提出準備", decided="2026-12-03")
for ph in state["phases"]:
    if ph["id"] == "main":
        ph.update(status="approved", gate_date="2026-12-03", summary=L("PP-SUB-01 = A.", "PP-SUB-01 = A。"))
    if ph["id"] == "paper":
        ph.update(status="awaiting_review", gate_date="",
                  summary=L("Submission package ready in private; publication awaits PP-PUB-01.", "提出物は非公開で準備済み。公開は PP-PUB-01 待ち。"))
state["current_phase"] = "paper"
state["status"] = "awaiting_review"
state["headline"] = L(
    f"Submission package is ready and private: adapter, dataset, writeup Space, manifest and a one-commit branch. The manifest's eval command, rerun from a clean export of that branch on 1x H200, gives {rep['sft']['effective_rate_k']:.3f} for the adapter and {rep['base']['effective_rate_k']:.3f} for the base model, as reported. Decide PP-PUB-01 (what to make public).",
    f"提出物を非公開で準備済み：アダプタ・データ・writeup の Space・マニフェスト・1コミットのブランチ。マニフェストの評価コマンドを、そのブランチのクリーンな書き出しから 1x H200 で再実行し、アダプタ {rep['sft']['effective_rate_k']:.3f}、Base {rep['base']['effective_rate_k']:.3f} と報告どおり再現。PP-PUB-01（何を公開するか）をご判断ください。")
state["this_round"] = {
    "title": L("Submission package (private)", "提出物の準備（非公開）"), "date": "2026-12-03",
    "done": [
        L("Hugging Face, all private: model doraking/precisionpatch-qwen3-4b-lora (SFT training seed 0, card with per-seed rates), dataset doraking/precisionpatch-data (teacher_v1, pool v1, few-shot file, card), static Space doraking/precisionpatch with the writeup and the main figure.",
          "Hugging Face（すべて非公開）：モデル doraking/precisionpatch-qwen3-4b-lora（SFT 学習 seed 0、seed 別の率を載せたカード）、データ doraking/precisionpatch-data（teacher_v1・プール v1・few-shot ファイル・カード）、writeup と主図を載せた静的 Space doraking/precisionpatch。"),
        L("competition/submission.yaml filled (keys and types checked against the template; final_review false, writeup and X post left empty until published) and competition/SUBMISSION.md in step with it.",
          "competition/submission.yaml を記入（キーと型をテンプレートと照合。final_review は false、writeup と X 投稿は公開まで空欄）。competition/SUBMISSION.md も同じ内容に。"),
        L("Headline in the manifest: the released adapter (training seed 0, the recipe seed fixed at design time) scores 0.130; points list every training seed (0.130, 0.105, 0.105), the pre-registered 3-seed mean 0.113 with its interval, k=1, and the comparisons where SFT loses (rule search 0.167).",
          "マニフェストの見出し：公開するアダプタ（学習 seed 0、設計時に固定したレシピの seed）は 0.130。points には全学習 seed（0.130・0.105・0.105）、事前登録の3 seed 平均 0.113 と区間、k=1、SFT が負ける比較（規則探索 0.167）も載せた。"),
        L("eval_model.py now also takes the adapter repo as --model (it loads the base model and revision the adapter records), so one command scores the base model and ours.",
          "eval_model.py はアダプタのリポジトリも --model に受け付ける（アダプタが記録する Base とリビジョンを読み込む）。1つのコマンドで Base と本モデルを採点できる。"),
        L("Branch precisionpatch-final: one commit on top of competition@cd5d8f79 holding exactly the final tree (no local paths, no file over 10 MB, no links), pushed to the private copy only; it goes to the public fork as branch precisionpatch.",
          "ブランチ precisionpatch-final：competition@cd5d8f79 の上に最終ツリーだけを載せた1コミット（ローカルパスなし・10 MB 超のファイルなし・リンクなし）。非公開コピーにのみ push。公開 fork へはブランチ名 precisionpatch で送る。"),
        L(f"Reproduction (run sub-repro-001): the manifest's eval command from a clean export of that branch in the public Halo image, 1x H200: adapter {rep['sft']['effective_rate_k']:.3f} in {rep_min['sft']:.1f} min, base {rep['base']['effective_rate_k']:.3f} in {rep_min['base']:.1f} min (sampling seed 0).",
          f"再現（run sub-repro-001）：そのブランチのクリーンな書き出しから、公開 Halo イメージ・1x H200 でマニフェストの評価コマンドを実行：アダプタ {rep['sft']['effective_rate_k']:.3f}（{rep_min['sft']:.1f} 分）、Base {rep['base']['effective_rate_k']:.3f}（{rep_min['base']:.1f} 分）、sampling seed 0。"),
    ],
    "not_done": [
        L("Nothing is public: no visibility change, no push to the public fork dorakingx/halo, no X post. final_review stays false.",
          "何も公開していない：公開設定の変更、公開 fork dorakingx/halo への push、X 投稿はいずれも未実施。final_review は false のまま。"),
        L("The private branch precisionpatch has a commit with a local path in a run record (fixed in precisionpatch-final); it must never be pushed to the public fork. You may delete it from the private copy.",
          "非公開のブランチ precisionpatch には run 記録にローカルパスを含むコミットがある（precisionpatch-final で修正済み）。公開 fork には絶対に送らない。非公開コピーから削除しても構わない。"),
        L("Trajectories (agent session logs) not prepared: they would publish conversation content and need your decision (PP-TRAJ-01).",
          "トラジェクトリ（エージェントのセッションログ）は未準備：会話内容の公開になるため、ご判断が必要（PP-TRAJ-01）。"),
    ],
}
state["decisions"].append({
    "id": "PP-PUB-01", "status": "open",
    "title": L("Publish the submission", "提出物の公開"),
    "context": L(
        "Cutoff: Dec 11 07:59 JST. Judged is the last commit on the branch SUBMISSION.md names (precisionpatch) in the public fork dorakingx/halo. Before the cutoff the model, the dataset and the writeup must be public and you post on X with a link to the writeup. "
        "Everything is ready in private; making repositories public and pushing to the public fork cannot really be taken back (copies may be cached).",
        "締切：12/11 07:59 JST。審査対象は公開 fork dorakingx/halo の、SUBMISSION.md が指定するブランチ（precisionpatch）の最後のコミット。締切までにモデル・データ・writeup を公開し、writeup へのリンク付きで X に投稿する必要がある。"
        "すべて非公開で準備済み。リポジトリの公開と公開 fork への push は実質的に取り消せない（複製が残りうる）。"),
    "options": [
        {"label": "A", "text": L("Publish now: make doraking/precisionpatch-qwen3-4b-lora, doraking/precisionpatch-data and the Space doraking/precisionpatch public, push branch precisionpatch-final to dorakingx/halo as precisionpatch. Then you post on X; with its URL I fill writeup and finetune.post, set final_review: true and push that last commit.",
                                 "今すぐ公開：doraking/precisionpatch-qwen3-4b-lora、doraking/precisionpatch-data、Space doraking/precisionpatch を公開し、ブランチ precisionpatch-final を dorakingx/halo の precisionpatch として push。その後あなたが X に投稿し、その URL で writeup と finetune.post を埋め、final_review: true にして最後のコミットを push。"),
         "tradeoff": L("Done days before the cutoff; later fixes are still possible by pushing again.", "締切の数日前に完了。後から修正を push することもできる。")},
        {"label": "B", "text": L("Review first: you read the writeup Space, the model and dataset cards and the manifest (all private, links in the chat), then reply with A or with changes.",
                                 "先に確認：writeup の Space、モデルとデータのカード、マニフェスト（いずれも非公開、リンクはチャット）を読んでから、A か修正点を返信。"),
         "tradeoff": L("Safer wording; costs a round trip.", "文面をより確かにできる。やり取りが1往復増える。")},
    ],
    "recommendation": "B", "confidence": "medium",
    "rationale": L("Everything published goes out under your name; a read-through of four short pages is cheap and the cutoff is a week away.",
                   "公開物はすべてあなたの名前で出る。短い4ページの確認は安く、締切まで1週間ある。"),
    "changes_answer": L("Choose A if you have already read the drafts and are happy with them.", "下書きを読んで問題がなければ A。"),
    "decision": "", "decided": "",
})
state["decisions"].append({
    "id": "PP-TRAJ-01", "status": "open",
    "title": L("Submit agent trajectories?", "エージェントのトラジェクトリを提出するか"),
    "context": L("Some tracks judge how coding agents were used and need the session logs; without them the submission is still judged in ft-hf. The logs contain the whole conversation, local paths and account names, so they need a secret scan and redaction, and they become public.",
                 "一部の部門はコーディングエージェントの使い方を審査し、セッションログを必要とする。なくても ft-hf では審査される。ログには会話全体・ローカルパス・アカウント名が含まれるため、秘密情報の走査と伏せ字が必要で、公開される。"),
    "options": [
        {"label": "A", "text": L("No trajectories (trajectories: []).", "提出しない（trajectories: []）。"), "tradeoff": L("Nothing personal published; not entered in agent-use judging.", "個人的な内容は公開されない。エージェント利用の審査には入らない。")},
        {"label": "B", "text": L("I prepare a redacted archive of this project's sessions privately for you to read; it is published only on your later word.",
                                 "この案件のセッションを伏せ字にしたアーカイブを非公開で用意し、確認していただく。公開は後のご指示があってから。"),
         "tradeoff": L("Enters agent-use judging; you must read what would be published.", "エージェント利用の審査に入る。公開される内容を読んでいただく必要がある。")},
    ],
    "recommendation": "A", "confidence": "low",
    "rationale": L("The logs carry much personal and account detail for a small extra chance.", "わずかな追加の機会に対して、ログには個人・アカウントの情報が多く含まれる。"),
    "changes_answer": L("Choose B if the agent-use judging matters to you.", "エージェント利用の審査を重視するなら B。"),
    "decision": "", "decided": "",
})
state["next"] = {"proposal": L("Read the private drafts, then decide PP-PUB-01 and PP-TRAJ-01.", "非公開の下書きを読み、PP-PUB-01 と PP-TRAJ-01 をご判断ください。"),
                 "needs_from_you": L("PP-PUB-01 (publish), PP-TRAJ-01 (trajectories); later the X post, which you publish yourself.",
                                     "PP-PUB-01（公開）、PP-TRAJ-01（トラジェクトリ）。その後の X 投稿はご本人が行う。"),
                 "reply": L("sim-lab precisionpatch: PP-PUB-01 — go with A; PP-TRAJ-01 — A", "sim-lab precisionpatch: PP-PUB-01 は A、PP-TRAJ-01 は A で進めて")}
state["issues"] = [i for i in state["issues"] if "squashed" not in i["text"]["en"]]
state["log"].append({"date": "2026-12-03", "phase": "submission", "summary": L(
    f"Submission package prepared privately; clean-branch rerun reproduces adapter {rep['sft']['effective_rate_k']:.3f} / base {rep['base']['effective_rate_k']:.3f}. PP-PUB-01 and PP-TRAJ-01 opened.",
    f"提出物を非公開で準備。クリーンなブランチからの再実行でアダプタ {rep['sft']['effective_rate_k']:.3f}・Base {rep['base']['effective_rate_k']:.3f} を再現。PP-PUB-01 と PP-TRAJ-01 を提示。"),
    "human": "A：提出準備"})
