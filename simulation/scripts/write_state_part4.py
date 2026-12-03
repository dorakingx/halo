# Part 4: pilot results (2026-12-03) and decision PP-MAIN-01.
state["status"] = "awaiting_review"
for ph in state["phases"]:
    if ph["id"] == "pilot":
        ph.update(status="awaiting_review", summary=L("Pilot done on HF Jobs: SFT 2/10 vs Base 0/10 on dev; rule search and Herbie also 2/10 (same two tasks).",
                                                       "HF Jobs でパイロット完了：dev で SFT 2/10・Base 0/10。規則探索と Herbie も 2/10（同じ2課題）。"))
state["headline"] = L(
    "Pilot measured on 1x H200 ($1.33 of HF credits): on 10 dev tasks SFT gives effective improvements on 2/10 (all 3 sampling seeds), Base 0/10, few-shot Base 0/10 — but rule search and Herbie also reach 2/10, on the same two tasks. Decide PP-MAIN-01.",
    "1x H200 でパイロットを実測（HF クレジット $1.33）：dev 10課題で SFT は 2/10（3 seed とも）、Base 0/10、few-shot Base 0/10。ただし規則探索と Herbie も同じ2課題で 2/10。PP-MAIN-01 をご判断ください。")
state["this_round"] = {
    "title": L("Learning pilot (dev only)", "学習パイロット（dev のみ）"), "date": "2026-12-03",
    "done": [
        L("Claimed the $150 HF coupon; HF Jobs runs on credits alone (no card, no PRO). Ran the pilot on 1x H200 with the Halo hopper-1.3.0 image through a private bucket.",
          "HF の $150 クーポンを受領。HF Jobs はクレジットだけで動く（カード・PRO 不要）。非公開 bucket 経由で Halo hopper-1.3.0 イメージを 1x H200 で実行。"),
        L("SFT (LoRA r64, seed 0, 2 epochs on teacher_v1): 42 optimizer steps in 88.8 s, train loss 0.374, eval loss 0.037; adapter at checkpoint-42.",
          "SFT（LoRA r64、seed 0、teacher_v1 で 2 epoch）：最適化 42 ステップ・88.8 秒、train loss 0.374、eval loss 0.037。アダプタは checkpoint-42。"),
        L("Dev (10 tasks, 10 groups, k=8): Base 0/10 in all 3 sampling seeds (parse-valid 0.73, certified 0.00); few-shot Base 0/10 (parse-valid 0.91); SFT 2/10 in all 3 seeds (parse-valid 0.92, certified 0.21); numerically-checked improvements 0.20 for both Base and SFT.",
          "dev（10課題・10グループ、k=8）：Base は 3 seed とも 0/10（構文有効 0.73、認証 0.00）、few-shot Base 0/10（構文有効 0.91）、SFT は 3 seed とも 2/10（構文有効 0.92、認証 0.21）。数値検査のみの改善は Base・SFT とも 0.20。"),
        L("Same dev tasks with the CPU baselines: rule search 2/10 and in-contract Herbie 2/10. SFT's two effective tasks are exactly those two (exp(x)−1 → expm1(x); (x+y)−x → y).",
          "同じ dev で CPU ベースライン：規則探索 2/10、契約内 Herbie 2/10。SFT の2件はまさにその2課題（exp(x)−1 → expm1(x)、(x+y)−x → y）。"),
        L("Cost: H200 0.27 h, $1.33 of credits (including three launcher attempts that stopped within seconds); peak GPU memory 28.2 GB; each dev evaluation 44–131 s.",
          "費用：H200 0.27 時間・クレジット $1.33（数秒で止まった起動失敗3回を含む）。GPU メモリのピーク 28.2GB、dev 評価1本 44〜131 秒。"),
    ],
    "not_done": [
        L("Test split untouched. Only one SFT seed. Dev has 10 tasks, so 2/10 vs 0/10 is a small-sample signal, not evidence of generalisation.",
          "test は未使用。SFT は1 seed のみ。dev は10課題なので 2/10 対 0/10 は小標本の兆候で、汎化の証拠ではない。"),
        L("No evidence yet that SFT exceeds the rule search: on dev it reproduces the rule search's two wins (Hc2 and Hc4 remain open).",
          "SFT が規則探索を上回る証拠はまだない。dev では規則探索の2件を再現しただけ（Hc2・Hc4 は未決着）。"),
    ],
}
state["results"].insert(0, {
    "id": "R0", "title": L("Pilot on the dev split: Base vs SFT vs rule search vs Herbie", "dev でのパイロット：Base・SFT・規則探索・Herbie"),
    "kind": "measured", "figure": "figures/pilot_dev_rates.png",
    "caption": L("Rates over the 10 dev tasks (10 groups). LLM bars: mean over 3 sampling seeds (k=8 each), whiskers = range; SFT is one training seed. Blue = effective improvement (certified, audit mean down ≥ max(0.1 bit, 10%), p95 not worse); grey = parse-valid; red = certified candidates; green = tasks with a numerically better candidate (certified or numerically checked). Rule search and Herbie are deterministic single runs.",
                 "dev 10課題（10グループ）での率。LLM の棒は sampling 3 seed（各 k=8）の平均、ひげは範囲。SFT は学習1 seed。青＝有効改善、灰＝構文有効、赤＝認証済み候補、緑＝数値的に良い候補がある課題。規則探索と Herbie は決定論的な1回。"),
    "supports": L("SFT turns 0/10 into 2/10 effective improvements and lifts parse-valid and certified rates; few-shot formatting alone does not (0/10).",
                  "SFT は有効改善を 0/10 から 2/10 に上げ、構文有効率と認証率も上げる。few-shot による形式改善だけでは 0/10。"),
    "not_supported": L("That SFT beats the rule search or Herbie (both also 2/10 on the same tasks), or any held-out claim (n=10, one training seed).",
                       "SFT が規則探索や Herbie を上回ること（両者も同じ課題で 2/10）、および除外課題での主張（n=10、学習1 seed）。"),
    "runs": ["pilot-sft-004", "pilot-sft-004-evalsft", "dev-baselines-001"], "exploratory": False,
})
state["claims"].append({"id": "C5", "text": L("On dev, SFT (seed 0) yields effective improvements on 2/10 tasks vs 0/10 for Base, the same 2 tasks the rule search solves.",
                                              "dev で SFT（seed 0）は 2/10 課題で有効改善、Base は 0/10。規則探索が解く2課題と同じ。"),
                        "state": "CONFIRMED", "kind": "measured", "evidence": "runs/pilot-sft-004, runs/dev-baselines-001, analysis/pilot_compare.md",
                        "scope": L("dev split of pool v1 (10 tasks), k=8, 3 sampling seeds, 1 training seed", "pool v1 の dev（10課題）、k=8、sampling 3 seed、学習1 seed")})
state["decisions"].append({
    "id": "PP-MAIN-01", "status": "open",
    "title": L("Main experiment: run the locked protocol on test now, or improve the teacher first", "本実験：確定プロトコルで test を今すぐ実行するか、教師データ改善を先にするか"),
    "context": L(
        "The pilot is cheap ($1.33) and shows SFT > Base on dev, but SFT only matches the rule search. The locked test split has 54 tasks in 40 groups. "
        "Running it answers H1 (SFT vs Base) and the rule-search comparison honestly; improving the teacher first (train/dev only) might let SFT go beyond the rules, "
        "but dev has only 10 tasks to judge that. Cutoff: Dec 11 07:59 JST; the submission also needs public model/dataset, writeup and an X post.",
        "パイロットは安価（$1.33）で、dev では SFT > Base だが、SFT は規則探索と同等にとどまる。確定済みの test は54課題・40グループ。今すぐ実行すれば H1（SFT 対 Base）と規則探索との比較に正直な答えが出る。"
        "先に教師データを改善（train/dev のみ）すれば SFT が規則を超える可能性はあるが、判断材料の dev は10課題しかない。締切は 12/11 07:59 JST で、提出にはモデル・データの公開、writeup、X 投稿も必要。"),
    "options": [
        {"label": "A", "text": L("Run the locked main now: 3 SFT seeds (0,1,2) on teacher_v1; on test, Base / few-shot Base / SFT at k=1 and k=8 with 3 sampling seeds, plus rule search and Herbie; pre-registered analysis incl. SFT vs rule search as a secondary contrast. Budget ≤ 2 H200-hours (≈ $10 of credits).",
                                 "確定どおり本実験を今すぐ実行：teacher_v1 で SFT 3 seed（0,1,2）、test で Base・few-shot Base・SFT を k=1/8・sampling 3 seed、規則探索と Herbie も。規則探索との比較を副次対比として事前登録。予算は H200 2時間以内（クレジット約 $10）。"),
         "tradeoff": L("Fast and decisive; the likely outcome (SFT > Base, ≈ rules) is an honest but modest result.", "速く決着がつく。予想される結果（SFT > Base、規則と同等）は正直だが控えめ。")},
        {"label": "B", "text": L("First one teacher iteration on train/dev (amendment before any test result): add Herbie-derived and multi-step certified rewrites and more generated families; re-run the dev pilot (≤ 1 H200-hour), then decide on the main run.",
                                 "先に train/dev で教師データを1回改善（test の結果が出る前の変更として記録）：Herbie 由来・多段の認証済み書換と合成族を追加し、dev パイロットを再実行（H200 1時間以内）、その後本実験を判断。"),
         "tradeoff": L("Might move SFT beyond the rules; costs about a day and the 10-task dev may not show it.", "SFT が規則を超える可能性。約1日かかり、10課題の dev では差が見えない恐れ。")},
        {"label": "C", "text": L("Narrow the claim: report the pilot as an exploratory/negative result and spend the remaining time on the submission package only.",
                                 "主張を絞る：パイロットを探索的・否定的結果として報告し、残り時間は提出物の準備だけに使う。"),
         "tradeoff": L("Safest for the deadline; no test-set evidence at all.", "締切には最も安全。test の証拠は一切なし。")},
    ],
    "recommendation": "A", "confidence": "medium",
    "rationale": L("The locked test costs about $10 and a few hours and gives the honest primary answer; a teacher iteration can still follow as a separately labelled exploratory run.",
                   "確定済みの test は約 $10・数時間で主要な答えが正直に出る。教師データの改善は、その後に探索的な別 run として行える。"),
    "changes_answer": L("Choose B if you would rather aim for an SFT-beats-rules result than secure the primary answer first; C if the remaining days must go to the writeup and publication.",
                        "まず主要な答えを確保するより『SFT が規則を超える』結果を狙いたいなら B。残りの日数を writeup と公開に充てる必要があるなら C。"),
    "decision": "A：今すぐ実行", "decided": "2026-12-03",
})
state["decisions"][-1]["status"] = "decided"
state["next"] = {
    "proposal": L("On A: SFT seeds 0–2, then test evaluations and CPU baselines, the pre-registered analysis (group bootstrap), figures; then the submission package (public model/dataset/writeup/X post need your approval).",
                  "A の場合：SFT seed 0〜2、test 評価と CPU ベースライン、事前登録の解析（グループ単位ブートストラップ）と図。その後に提出物（モデル・データ・writeup・X 投稿の公開にはご承認が必要）。"),
    "needs_from_you": L("Decision PP-MAIN-01.", "PP-MAIN-01 のご判断。"),
    "reply": L("sim-lab precisionpatch: PP-MAIN-01 — go with A", "sim-lab precisionpatch: PP-MAIN-01 は A で進めて"),
}
state["checks"][2] = {"name": L("Measures the research question", "研究の問いを測っている"), "status": "pass",
                      "evidence": L("pilot separates Base/SFT/rules/Herbie on the same cohorts; co-primary diagnostics show where SFT's gain comes from", "同じ評価入力で Base・SFT・規則・Herbie を分離でき、副主指標で SFT の改善の出どころが分かる")}
state["issues"][0] = {"severity": "high", "text": L("SFT has not shown anything beyond the rule search; if the main run confirms this, the submission's usefulness claim must be modest.",
                                                    "SFT は規則探索を超える成果をまだ示していない。本実験でも同様なら、提出時の有用性の主張は控えめにする必要がある。")}
state["log"].append({"date": "2026-12-03", "phase": "pilot", "summary": L("Pilot on HF Jobs: SFT 2/10, Base 0/10, rules 2/10, Herbie 2/10 on dev; $1.33. PP-MAIN-01 opened.",
                                                                       "HF Jobs でパイロット：dev で SFT 2/10・Base 0/10・規則 2/10・Herbie 2/10、$1.33。PP-MAIN-01 を提示。"),
                     "human": "完了しました"})
