# Part 3 of write_state.py: the learning-pilot phase after PP-DESIGN-01 = A (executed inside write_state.py).
cross = json.loads((ROOT / "analysis/backend_crosscheck.json").read_text())
teach = json.loads((ROOT / "data/teacher_v1/manifest.json").read_text())

state["status"] = "blocked"
state["current_phase"] = "pilot"
for ph in state["phases"]:
    if ph["id"] == "design":
        ph.update(status="approved", gate_date="2026-12-02",
                  summary=L("PP-DESIGN-01 = A: protocol locked (configs/protocol_lock.json).",
                            "PP-DESIGN-01 = A：プロトコル確定（configs/protocol_lock.json）。"))
    if ph["id"] == "pilot":
        ph.update(status="blocked", summary=L("Teacher set, eval command and SFT job ready; waiting for a GPU account.",
                                              "教師データ・評価コマンド・SFT ジョブは準備済み。GPU アカウント待ち。"))

state["headline"] = L(
    "Pilot prepared and waiting only for a GPU: competition setup done (private copy, App, acknowledgment, ft-hf), "
    f"teacher set of {teach['rows']} train-only rows built, the eval command runs without installs in the Halo "
    "image. Modal sign-up was blocked from automation, so you need to create the Modal account and add a card.",
    "パイロットは準備完了で GPU 待ちのみ：大会セットアップ完了（非公開コピー・App・同意・ft-hf）、train のみから "
    f"{teach['rows']} 行の教師データを作成、評価コマンドは Halo イメージで追加インストールなしに動作。Modal の新規登録は自動化から"
    "実行できなかったため、Modal アカウント作成とカード登録をお願いします。")

state["this_round"] = {
    "title": L("Learning pilot: preparation", "学習パイロット：準備"), "date": "2026-12-02",
    "done": [
        L("Recorded PP-DESIGN-01 = A and locked the protocol (commit e0080c50, sha256 of spec, protocol, pool and code in configs/protocol_lock.json).",
          "PP-DESIGN-01 = A を記録し、プロトコルを確定（commit e0080c50、仕様・プロトコル・プール・コードの sha256 を configs/protocol_lock.json に記録）。"),
        L("Ran the official setup.sh (--no-fork): private copy dorakingx/halo-private (PRIVATE), base_commit cd5d8f79, App installed on that repository only; acknowledgment and track ft-hf recorded; branch work pushed and verified on GitHub.",
          "公式 setup.sh（--no-fork）を実行：非公開コピー dorakingx/halo-private（PRIVATE）、base_commit cd5d8f79、App は同リポジトリのみに導入。同意と部門 ft-hf を記録し、work ブランチを push して GitHub 上で一致を確認。"),
        L(f"Teacher set v1: {teach['rows']} rows ({teach['teacher'].get('rules', 0)} certified edits, {teach['teacher'].get('keep', 0)} keep, {teach['teacher'].get('herbie', 0)} Herbie) from the train split and generated families; {teach['generated_dropped'].get('collides_with_dev_test', 0)} generated tasks dropped for colliding with dev/test; {teach['wall_s']:.0f} s on 8 CPU workers.",
          f"教師データ v1：train 分割と合成族から {teach['rows']} 行（認証済み書換 {teach['teacher'].get('rules', 0)}・変更なし {teach['teacher'].get('keep', 0)}・Herbie {teach['teacher'].get('herbie', 0)}）。dev/test と重なる合成課題 {teach['generated_dropped'].get('collides_with_dev_test', 0)} 件を除外。CPU 8並列で {teach['wall_s']:.0f} 秒。"),
        L(f"Numeric backend abstraction (arb or mpmath.iv). The two agree bit for bit on {cross['identical_reference']}/{cross['points_in_both']} references; the cross-check first found 16 wrong zeros from mpmath's interval exp at tiny arguments (not rigorous), fixed by an outward margin. 78 tests pass on both backends.",
          f"数値バックエンドを抽象化（arb または mpmath.iv）。参照値は {cross['identical_reference']}/{cross['points_in_both']} 点でビット一致。照合で最初に、mpmath の区間 exp が極小引数で厳密でないことによる誤った 0 を16点検出し、外向きの余裕幅で修正。両バックエンドで検査78件合格。"),
        L("Single eval command (scripts/eval_model.py) runs in the Halo image without installs; checked end to end with Qwen3-0.6B on dev (plumbing only). Few-shot format control fixed (data/fewshot_v1.json).",
          "単一の評価コマンド（scripts/eval_model.py）は Halo イメージで追加インストールなしに動作。Qwen3-0.6B で dev を端から端まで確認（配線確認のみ）。few-shot 形式対照を固定（data/fewshot_v1.json）。"),
        L("Halo SFT config (Qwen3-4B-Instruct-2507 LoRA r64, 2 epochs, seed 0) and the Modal pilot job (SFT + 7 dev evaluations, 45-min job cap) written.",
          "Halo SFT 設定（Qwen3-4B-Instruct-2507 LoRA r64・2 epoch・seed 0）と Modal パイロットジョブ（SFT＋dev 評価7本、1ジョブ45分上限）を作成。"),
    ],
    "not_done": [
        L("No GPU run: Modal sign-up (accepting Modal's terms) was refused to automation; HF credits are still $0; Brev opens Thursday.",
          "GPU 実行なし：Modal の新規登録（利用規約への同意）は自動化で拒否された。HF クレジットはまだ $0、Brev は木曜開始。"),
        L("Teacher answers come almost only from the rule search (1 Herbie): the verifier-vocabulary risk (Hc4) is real and is what the few-shot control and co-primary diagnostics watch.",
          "教師解はほぼ規則探索由来（Herbie は1件）。検証器語彙への偏り（Hc4）の懸念は現実的で、few-shot 対照と副主指標で監視する。"),
        L("Known coverage gap: sqrt(x²+a²)−a family stays 'keep' because no rule folds a·a into the table constant a²; not changed after the lock.",
          "既知の網羅不足：sqrt(x²+a²)−a 族は a·a を表の定数 a² にまとめる規則がないため『変更なし』のまま。ロック後のため変更していない。"),
    ],
}

state["this_round"]["done"].append(L(
    "On your second 'do everything automatically': public fork dorakingx/halo created by the official setup.sh (holds only Halo's competition branch; none of our work), App extended to it; Modal account (workspace dorakingx, Starter plan, $1/month without a card) created via GitHub and a CLI token saved on this Mac.",
    "2回目の「全て自動で」を受け、公式 setup.sh で公開 fork dorakingx/halo を作成（Halo の competition ブランチのみで、私たちの作業は未掲載）、App の対象に追加。Modal アカウント（ワークスペース dorakingx、カードなしの Starter プランで月 $1）を GitHub 経由で作成し、この Mac に CLI トークンを保存。"))
state["decisions"].append({
    "id": "PP-GPU-01", "status": "open",
    "title": L("Get GPU access for the approved pilot", "承認済みパイロットの GPU を用意する"),
    "context": L(
        "Everything for the pilot is ready and the Modal account exists, but without a card Modal caps usage at $1 "
        "(about 15 H100-minutes), and the $200 competition credit form asks you to confirm you added a payment method. "
        "I cannot enter card details. Credits must be claimed by about Dec 5 06:16 JST.",
        "パイロットの準備は完了し、足りないのは GPU アカウントだけです。Modal の新規登録には利用規約への同意が必要で（自動化では拒否）、"
        "クレジット利用でもカード登録が必須です。カード情報は私が入力できません。クレジット申請の期限は 12/5 06:16 JST 頃です。"),
    "options": [
        {"label": "A", "text": L("You: add a card at modal.com → Settings → Usage & billing (workspace dorakingx). Then I submit the credit-claim form and launch the pilot (≤2 GPU-h, ≤$10 of credits).",
                                 "ご本人：modal.com の Settings → Usage & billing（ワークスペース dorakingx）でカードを登録。その後、私が申請フォームを提出してパイロットを起動（GPU 2時間・クレジット $10 以内）。"),
         "tradeoff": L("Fastest; card on file (charged only beyond credits).", "最速。カード登録が必要（課金はクレジット超過分のみ）。")},
        {"label": "B", "text": L("Wait for HF credits / Brev (no card).", "HF クレジットか Brev を待つ（カード不要）。"),
         "tradeoff": L("Timing unknown; HF Jobs may need a Pro plan.", "時期不明。HF Jobs は Pro プランが必要な可能性。")},
    ],
    "recommendation": "A", "confidence": "high",
    "rationale": L("The cutoff leaves little slack; the pilot result decides whether the main run is worth it.",
                   "締切まで余裕が少なく、パイロットの結果で本実験の価値が決まるため。"),
    "changes_answer": L("Choose B if HF credits arrive today.", "HF クレジットが今日届くなら B。"),
    "reply_template": L("sim-lab precisionpatch: PP-GPU-01 — {label} (done)", "sim-lab precisionpatch: PP-GPU-01 は {label}（完了）"),
    "decision": "Brev（明日開始の見込み）を待ちます", "decided": "2026-12-02",
})
state["decisions"][-1]["status"] = "decided"
state["status"] = "blocked"
state["headline"] = L(
    "Pilot ready; waiting for NVIDIA Brev credits (expected Dec 3) by your choice, without a card. The same pilot "
    "runs on any Hopper/Blackwell machine with one script (infra/gpu_pilot.sh); Modal stays unused.",
    "パイロットは準備完了。ご判断によりカードを使わず NVIDIA Brev のクレジット（12/3 開始見込み）を待っています。"
    "同じパイロットは Hopper/Blackwell の任意の GPU 機で1本のスクリプト（infra/gpu_pilot.sh）で動き、Modal は使いません。")
state["next"] = {
    "proposal": L("When Brev opens: redeem the $100 code, create a 1x H100 (or H200/B200) instance, copy the repository and run `bash simulation/infra/gpu_pilot.sh` (SFT seed 0 + dev Base/SFT k=8 x 3 seeds + few-shot Base), stop the instance, then PP-MAIN-01.",
                  "Brev 開始後：$100 のコードを適用し、1x H100（または H200/B200）インスタンスを作成、リポジトリを転送して `bash simulation/infra/gpu_pilot.sh`（SFT seed 0＋dev の Base/SFT k=8×3 seed＋few-shot Base）を実行、インスタンスを停止して PP-MAIN-01 を提示。"),
    "needs_from_you": L("Tell me when Brev credits can be redeemed (or let me check the Notion page tomorrow). If Brev also needs a card, we decide again.",
                        "Brev のクレジットが申請可能になったらお知らせください（明日、私が Notion ページを確認することも可能）。Brev もカード必須なら再度ご相談します。"),
    "reply": L("sim-lab precisionpatch: Brev is open, go ahead", "sim-lab precisionpatch: Brev が使えるようになったので進めて"),
}
state["log"].append({"date": "2026-12-02", "phase": "pilot", "summary": L(
    "PP-GPU-01 decided: wait for NVIDIA Brev (no card); generic GPU-host pilot script added.",
    "PP-GPU-01 を決定：カードを使わず NVIDIA Brev を待つ。任意の GPU 機向けパイロットスクリプトを追加。"),
    "human": "Brev（明日開始の見込み）を待ちます"})

state["next"] = {
    "proposal": L("Once Modal works: `modal run simulation/infra/modal_pilot.py --run-id pilot-sft-001` (SFT seed 0 + dev Base/SFT k=8 × 3 seeds + few-shot Base), then PP-MAIN-01 with the measured results.",
                  "Modal が使えるようになったら `modal run simulation/infra/modal_pilot.py --run-id pilot-sft-001`（SFT seed 0＋dev の Base/SFT k=8×3 seed＋few-shot Base）を実行し、実測をもとに PP-MAIN-01 を提示。"),
    "needs_from_you": L("PP-GPU-01 option A: add a card in Modal (Settings → Usage & billing). Everything else is done or automated.",
                        "PP-GPU-01 の A：Modal でカード登録（Settings → Usage & billing）。それ以外は完了済みまたは自動化済み。"),
    "reply": L("sim-lab precisionpatch: PP-GPU-01 — A (done)", "sim-lab precisionpatch: PP-GPU-01 は A（完了）"),
}

state["results"].append({
    "id": "R2", "title": L("Oracle cross-check: arb vs mpmath interval backend", "参照値の照合：arb と mpmath 区間演算"),
    "kind": "measured",
    "caption": L(f"Same probe cohorts (seed 7, 64 inputs) for {cross['tasks']} train/dev tasks built with each backend; reference values compared bit for bit.",
                 f"train/dev の {cross['tasks']} 課題で同じ probe（seed 7・64入力）を各バックエンドで作成し、参照値をビット単位で比較。"),
    "supports": L(f"{cross['identical_reference']} of {cross['points_in_both']} references identical, 0 inputs in one backend only: the certified oracle does not depend on python-flint.",
                  f"{cross['points_in_both']} 点中 {cross['identical_reference']} 点が一致、片方のみの入力は0：認証済み参照値は python-flint に依存しない。"),
    "not_supported": L("Both backends share the expression evaluator and rounding code, so this checks the enclosure arithmetic, not every line; before the margin fix mpmath gave 16 wrong certified zeros.",
                       "両バックエンドは式評価と丸めのコードを共有しており、確かめたのは囲み演算であって全行ではない。余裕幅の修正前は mpmath が誤った認証済み 0 を16点返していた。"),
    "runs": ["analysis/backend_crosscheck.py"], "exploratory": False,
})
state["checks"][1]["evidence"] = L(
    "RN-even incl. subnormals/overflow vs CPython; CR transcendentals within 1 ulp of libm; 0.1 input vs decimal 0.1; arb and mpmath.iv references identical on 15,488 inputs",
    "非正規数・overflow を含む RN-even を CPython と照合、正しく丸めた超越関数が libm と1ulp以内、0.1 入力と十進 0.1 の区別、arb と mpmath.iv の参照値が15,488入力で一致")
state["issues"] = [
    {"severity": "high", "text": L("No GPU account: the pilot cannot start until Modal (or HF/Brev credits) is usable.",
                                   "GPU アカウントがなく、Modal（または HF/Brev クレジット）が使えるまでパイロットを開始できない。")},
    {"severity": "medium", "text": L("Teacher answers are nearly all from the rule search; SFT may learn the certifier's vocabulary rather than numerical skill (Hc4).",
                                     "教師解がほぼ規則探索由来で、SFT が数値的な技能ではなく認証器の語彙を学ぶ恐れ（Hc4）。")},
    {"severity": "medium", "text": L("mpmath 1.3.0's interval exp is not rigorous at tiny arguments; the mpmath backend relies on a 4-ulp outward margin.",
                                     "mpmath 1.3.0 の区間 exp は極小引数で厳密でなく、mpmath バックエンドは4ulpの外向き余裕幅に依存。")},
    {"severity": "medium", "text": L("Post-training submissions must publish model, dataset and writeup and post on X; each needs your approval later.",
                                     "事後学習部門はモデル・データ・writeup の公開と X 投稿が必要。いずれも後で承認が要る。")},
    {"severity": "low", "text": L("Halo's CLAUDE.md keeps Markdown to agent-docs/, human-docs/ and skills/; the project's own docs live in simulation/docs as the execution plan asks. Revisit before the public submission if the judges' review applies Halo's house rules to simulation/.",
                                  "Halo の CLAUDE.md は Markdown を agent-docs/・human-docs/・skills/ に限っているが、本案件の文書は実行計画どおり simulation/docs にある。公開提出前に、審査が simulation/ にも Halo の規約を適用するか再確認する。")},
    {"severity": "low", "text": L("Pool v1 admits programs containing fma (evaluation only); candidates may not use it.",
                                  "pool v1 は fma を含む元プログラムを含む（評価のみ）。候補は fma を使えない。")},
]
state["repo"] = {"github": "dorakingx/halo-private", "private": True, "pushed": "verified"}
state["log"].append({"date": "2026-12-02", "phase": "pilot", "summary": L(
    "PP-DESIGN-01 decided (A); setup, acknowledgment, teacher set, backend cross-check, eval command and Modal job done; blocked on GPU account.",
    "PP-DESIGN-01 を A で決定。セットアップ・同意・教師データ・バックエンド照合・評価コマンド・Modal ジョブを完了。GPU アカウント待ち。"),
    "human": "A で進めて / 全て自動で実行して"})
state["this_round"]["done"].append(L(
    "Tried the Base dev eval on Modal's free $1: the Halo image was pulled and built (288.8 s, cached), then Modal refused: 'Please add a payment method to use H100 GPU functions.' No GPU time used (runs/pilot-base-000/FAILED.md).",
    "Modal の無料 $1 で Base の dev 評価を試行。Halo イメージの取得とビルドは完了（288.8秒、キャッシュ済み）したが、Modal が「H100 を使うには支払い方法の登録が必要」として拒否。GPU 時間の使用なし（runs/pilot-base-000/FAILED.md）。"))

# --- 2026-12-03: HF credits claimed; HF Jobs needs no PRO plan or card ---
state["this_round"]["done"].append(L(
    "Claimed the $150 Hugging Face competition coupon (balance $150.00, valid 365 days). HF's Jobs guide: 'Hugging Face Jobs are available to any user or organization with a positive credit balance' — no PRO plan, no card; H200 is $5.00/h. Added an HF Jobs driver (infra/hfjobs_pilot.sh: private bucket, Halo hopper-1.3.0 image, 1x H200, 45-min jobs) and the in-image steps (infra/in_image_pilot.sh).",
    "Hugging Face の大会クーポン $150 を受領（残高 $150.00、365日有効）。HF の Jobs ガイドに「クレジット残高がプラスの個人・組織なら誰でも使える」とあり、PRO もカードも不要。H200 は1時間 $5.00。HF Jobs 用の投入スクリプト（infra/hfjobs_pilot.sh：非公開 bucket、Halo hopper-1.3.0、1x H200、1ジョブ45分）とイメージ内手順（infra/in_image_pilot.sh）を追加。"))
state["headline"] = L(
    "HF credits ($150) are claimed and HF Jobs needs no card, so the pilot can run on 1x H200 now. Only one step is yours: create an HF write token and run `hf auth login` in a terminal.",
    "HF クレジット $150 を受領し、HF Jobs はカード不要と確認。パイロットは 1x H200 ですぐ実行できます。ご本人の作業は1つだけ：HF の書き込みトークンを作成し、ターミナルで `hf auth login` を実行してください。")
state["next"] = {
    "proposal": L("After `hf auth login`: `bash simulation/infra/hfjobs_pilot.sh pilot-sft-001 all` (SFT seed 0, then dev Base/SFT k=8 x 3 seeds + few-shot Base; ≤2 H200-hours ≈ $10 of credits), then PP-MAIN-01.",
                  "`hf auth login` 後：`bash simulation/infra/hfjobs_pilot.sh pilot-sft-001 all`（SFT seed 0、続いて dev の Base/SFT k=8×3 seed＋few-shot Base。H200 2時間以内 ≈ クレジット $10）、その後 PP-MAIN-01。"),
    "needs_from_you": L("Create a Write token at huggingface.co/settings/tokens and run `hf auth login` in a terminal (I cannot enter tokens).",
                        "huggingface.co/settings/tokens で Write トークンを作成し、ターミナルで `hf auth login` を実行（トークンの入力は私には代行できません）。"),
    "reply": L("sim-lab precisionpatch: hf auth login done, start the pilot", "sim-lab precisionpatch: hf auth login 完了。パイロットを開始して"),
}
state["issues"][0] = {"severity": "medium", "text": L("GPU path: HF Jobs with $150 credits; waiting only for an HF token login on this Mac.",
                                                      "GPU の経路：HF Jobs（クレジット $150）。この Mac での HF トークンのログイン待ちのみ。")}
state["log"].append({"date": "2026-12-03", "phase": "pilot", "summary": L(
    "HF credits claimed; GPU path switched to HF Jobs (no card).", "HF クレジットを受領し、GPU の経路を HF Jobs（カード不要）に変更。"),
    "human": "hugging daceのクレジットが届いていますが、これではダメなのですか？"})
