# Part 2 of write_state.py (executed inside it; uses `state`, `L`, `REVIEW`).
pilot = json.loads((ROOT / "runs/pilot-rules-herbie-004/summary.json").read_text())
n_pilot = sum(1 for t in pilot if "methods" in t)
eff_rules = sum(int(t["methods"]["rules"]["select_k"]["effective"]) for t in pilot if "methods" in t)
eff_herbie = sum(int(t["methods"]["herbie"]["select_k"]["effective"]) for t in pilot if "methods" in t)
ref_n = sum(1 for t in pilot if "methods" in t and "reference_series_audit" in t["methods"]["herbie"]["notes"])
ref_eff = sum(int(t["methods"]["herbie"]["notes"].get("reference_series_effective_numeric", False)) for t in pilot if "methods" in t)
v1 = json.loads((ROOT / "data/pool_v1_proposal.json").read_text())
hg = v1["headroom_groups_by_split"]

state["this_round"] = {
    "title": L("Experiment design and baseline", "実験設計とベースライン"), "date": "2026-12-02",
    "done": [
        L("Prepared the project root as a clone of whitecircle/halo branch competition (now at cd5d8f79) with a local "
          "branch work; all project code is under simulation/. Nothing pushed (the private copy does not exist yet).",
          "whitecircle/halo の competition ブランチ（現在 cd5d8f79）を作業ツリーとし、ローカルブランチ work を作成。実装は simulation/ に集約。"
          "非公開コピーが未作成のため未push。"),
        L("Read the official conditions: cutoff Dec 10 11:59 PM CET (= Dec 11 07:59 JST); post-training scoring "
          "35/20/20/25; eval is one command rerun on base and trained model with 3 seeds plus fresh items.",
          "公式条件を確認：締切 Dec 10 11:59 PM CET（=12/11 07:59 JST）、事後学習部門の配点 35/20/20/25、評価は1コマンドで"
          "ベースと学習後を3 seed 再実行し新規項目でも検査。"),
        L("Checked credits in the participant's Brave session and mail: HF credits not received ($0.00), Modal "
          "needs a card on file + form, NVIDIA Brev opens Thursday. No codes or keys were copied anywhere.",
          "Brave と受信メールでクレジットを確認：HF 未着（$0.00）、Modal はカード登録＋フォームが必要、NVIDIA Brev は木曜開始。"
          "コードや鍵はどこにも保存していない。"),
        L("Implemented semantics spec v0.1: binary64 with correctly rounded log/exp/log1p/expm1, arb oracle with "
          "certified rounding (128–4096 bits), typed constants, fixed binary64 guards, cohort with exclusion counts.",
          "意味仕様 v0.1 を実装：log/exp/log1p/expm1 を正しく丸めた binary64、正しい丸めを認証する arb 参照値（128〜4096ビット）、"
          "型付き定数、binary64 で固定する guard、除外数つきの評価入力集合。"),
        L("Built the verifier (grammar/protection → rule-chain certificate or exact disproof → probe/audit scoring) "
          "and the common selector; 70 known-answer tests pass.",
          "検証器（文法・保護 → 規則チェーン認証または厳密な反証 → probe/audit 採点）と共通 selector を実装。既知例の検査70件合格。"),
        L(f"Public pools: v0 (≤2 vars) 214 unique tasks in 197 groups; v1 proposal (≤3 vars) 301 tasks, "
          f"{sum(hg.values())} groups with ≥1 bit headroom → test {hg.get('test')}, dev {hg.get('dev')}, train {hg.get('train')}.",
          f"公開課題プール：v0（変数2まで）214課題・197グループ。v1案（変数3まで）301課題、改善余地1ビット以上のグループ "
          f"{sum(hg.values())} → test {hg.get('test')}・dev {hg.get('dev')}・train {hg.get('train')}。"),
        L(f"Baseline pilot on {n_pilot} train/dev tasks: rule search {eff_rules}/{n_pilot}, in-contract Herbie "
          f"{eff_herbie}/{n_pilot} effective improvements; Herbie output as-is improves {ref_eff}/{ref_n} numerically "
          "but uses new literals, fma or Taylor approximations (outside the contract).",
          f"train/dev {n_pilot}課題のベースライン試行：規則探索 {eff_rules}/{n_pilot}、契約内 Herbie {eff_herbie}/{n_pilot} が有効改善。"
          f"Herbie の出力そのままは {ref_eff}/{ref_n} で数値的に改善するが、新しい定数・fma・Taylor 近似を含み契約外。"),
        L("Independent AI review: 4 high, 5 medium, 7 low findings; all high fixed or turned into design changes "
          "(pilot tasks pinned to train, near-duplicate grouping, Herbie constant-ID bug, co-primary diagnostics and a "
          "few-shot format control against verifier-vocabulary bias). Details: docs/review-2026-12-02.md.",
          "独立AIレビュー：高4・中5・低7件。高はすべて修正または設計変更（パイロット課題の train 固定、近似重複のグループ化、"
          "Herbie 定数IDの不具合、検証器語彙への偏りに対する副主指標と few-shot 形式対照）。詳細は docs/review-2026-12-02.md。"),
        L("LLM path checked end to end with Qwen3-0.6B (plumbing only: 0/8 outputs parsed into valid expressions).",
          "LLM 経路を Qwen3-0.6B で端から端まで確認（配線確認のみ：8出力中0件が有効な式として解析可能）。"),
    ],
    "not_done": [
        L("Base Qwen3-4B-Instruct-2507 not measured: local MPS run stalled with swap 36.7/37.9 GB; no GPU credit active.",
          "Base Qwen3-4B-Instruct-2507 は未計測：ローカル MPS 実行がスワップ 36.7/37.9GB で停止、GPU クレジット未有効。"),
        L("No training, no test-split evaluation, no Herbie-native series yet; Halo itself was not run (needs Hopper/Blackwell).",
          "学習・test 評価・Herbie native 系列は未実施。Halo 自体は未実行（Hopper/Blackwell が必要）。"),
        L("Official setup.sh, acknowledgment and track entry are the participant's steps; not done.",
          "公式 setup.sh・同意記録・部門記入は参加者本人の手順のため未実施。"),
        L("GPU throughput, VRAM and cost were not measured; the budget below is an estimate.",
          "GPU のスループット・VRAM・費用は未計測。下の予算は推定。"),
    ],
}

state["decisions"] = [{
    "id": "PP-DESIGN-01", "status": "open",
    "title": L("Lock protocol v0.2 and start the learning pilot within a capped budget",
               "プロトコル v0.2 の確定と、上限付き学習パイロットの開始"),
    "context": L(
        "The evaluator and baselines work, but with ≤2 variables only 27 held-out groups have fixable headroom "
        "after the review fixes, below the 40 the plan asked for; ≤3 variables gives exactly 40. Base 4B could not be measured because no GPU is available: HF "
        "credits have not arrived, Modal needs a card on file, Brev opens Thursday. The cutoff is Dec 11 07:59 JST, "
        "so the pilot must start within about a day to leave time for the main run and the public submission.",
        "評価器とベースラインは動作するが、レビュー修正後、変数2までだと改善余地のある除外グループは27で計画の40に届かず、変数3までで40になる。"
        "GPU がないため Base 4B は未計測（HF クレジット未着、Modal はカード登録が必要、Brev は木曜開始）。締切は 12/11 07:59 JST で、"
        "本実験と公開提出の時間を残すにはパイロットを約1日以内に始める必要がある。"),
    "options": [
        {"label": "A", "text": L(
            "Lock protocol v0 (verifier 0.4) with pool v1 (≤3 vars, ≥1 bit fixable headroom, exact group split → test 40 groups / 54 tasks, dev 10, design-phase tasks pinned to train). Pilot: "
            "build train teacher data on this Mac (rule search + in-contract Herbie + verified 'keep'; ≤2 CPU-hours), one "
            "Halo LoRA SFT of Qwen3-4B-Instruct-2507 (seed 0) on 1×H100 via Modal credits, then dev Base vs SFT at k=1/8, "
            "3 sampling seeds. Cap: 2 GPU-hours, $10 of credits, no paid spend beyond credits.",
            "pool v1（変数3まで・除去可能な改善余地1ビット以上・件数固定のグループ分割 → test 40グループ/54課題・dev 10、設計段階の課題は train に固定）で検証器 0.4 のプロトコルを確定。パイロット："
            "このMacで train の教師データ作成（規則探索＋契約内Herbie＋検証済み『変更なし』、CPU 2時間以内）、Modal クレジットで "
            "1×H100 上の Halo LoRA SFT（Qwen3-4B-Instruct-2507、seed 0）を1回、dev で Base 対 SFT を k=1/8・sampling 3 seed で比較。"
            "上限：GPU 2時間・クレジット $10、クレジット超の支払いなし。"),
         "tradeoff": L("Enough held-out groups for a group bootstrap; needs your card on file at Modal (charged only "
                       "beyond credits) and the claim form. 3-variable tasks widen the scope slightly beyond '1–2 in principle'.",
                       "グループ単位ブートストラップに足る除外グループ数。Modal へのカード登録（クレジット超過分のみ課金）と申請フォームが必要。"
                       "変数3の課題で『原則1〜2個』をやや広げる。")},
        {"label": "B", "text": L("Same pilot, but keep ≤2 variables (same split rule: test 27 groups, dev 7).",
                                 "同じパイロットで変数2までを維持（同じ分割規則で test 27グループ・dev 7）。"),
         "tradeoff": L("Stays inside the original scope; 27 groups give a wide CI for a 10-point difference.",
                       "当初範囲どおりだが、27グループでは10ポイント差の区間が広い。")},
        {"label": "C", "text": L("Lock as in A, but run GPU work only once HF credits arrive (no card); build teacher data meanwhile.",
                                 "A と同じ確定とし、GPU 作業は HF クレジット着金後のみ（カード不要）。その間は教師データを作成。"),
         "tradeoff": L("No card needed; arrival time unknown and HF Jobs may also require a Pro plan, so the pilot may slip past Dec 4.",
                       "カード不要だが着金時期が不明で、HF Jobs は Pro プランが必要な可能性もあり、パイロットが 12/4 以降にずれ込む恐れ。")},
    ],
    "recommendation": "A", "confidence": "medium",
    "rationale": L(
        "A gives a test set large enough to read the primary contrast and keeps the GPU spend small and capped. The "
        "rule-search baseline already improves 6 of 12 train/dev tasks, so the pilot must show whether SFT adds "
        "anything over it before more compute is spent.",
        "A は主比較を読むのに足る test 規模を確保し、GPU 支出を小さく上限付きに保つ。規則探索がすでに12課題中6件を改善しており、"
        "追加の計算をかける前に SFT がそれを上回るかをパイロットで確かめる必要がある。"),
    "changes_answer": L(
        "Choose C if you prefer not to put a card on Modal and HF credits arrive by Dec 3; choose B if you want to keep "
        "the 1–2 variable scope strictly. Stop rules in the pilot: GPU 2 h or $10 reached; a single job over 45 min; "
        "contamination check fails; SFT parse-valid rate on dev below 50 %.",
        "Modal へのカード登録を避けたく、HF クレジットが 12/3 までに届くなら C。変数1〜2の範囲を厳守したいなら B。パイロットの"
        "停止条件：GPU 2時間または $10 到達、単一ジョブ45分超、混入検査の不合格、dev での SFT 構文有効率50%未満。"),
    "reply_template": L("sim-lab precisionpatch: PP-DESIGN-01 — go with {label}", "sim-lab precisionpatch: PP-DESIGN-01 は {label} で進めて"),
    "decision": "A で進めて", "decided": "2026-12-02",
}]
state["decisions"][0]["status"] = "decided"

state["next"] = {
    "proposal": L("After approval: run the participant steps (setup.sh, acknowledgment, track ft-hf), commit and push the "
                  "locked protocol to the private copy, generate teacher data, one SFT run, dev comparison; then PP-MAIN-01.",
                  "承認後：参加者手順（setup.sh・同意記録・部門 ft-hf）、確定プロトコルを非公開コピーへ commit/push、教師データ作成、"
                  "SFT 1回、dev 比較。その後 PP-MAIN-01。"),
    "needs_from_you": L(
        "1) PP-DESIGN-01. 2) In your terminal, from Developer/Sim: f=$(mktemp) && curl -fsSL "
        "https://raw.githubusercontent.com/whitecircle/halo/competition/competition/setup.sh -o \"$f\" && bash \"$f\" --dir precisionpatch "
        "(creates dorakingx/halo-private, installs the App). 3) Confirm the AGENTS.md acknowledgment and track ft-hf. "
        "4) For option A: Modal account with a card on file and the credit claim form (credits claim window ends about Dec 5 06:16 JST).",
        "1) PP-DESIGN-01。2) ターミナルで Developer/Sim から：f=$(mktemp) && curl -fsSL "
        "https://raw.githubusercontent.com/whitecircle/halo/competition/competition/setup.sh -o \"$f\" && bash \"$f\" --dir precisionpatch "
        "（dorakingx/halo-private 作成と App 導入）。3) AGENTS.md の同意事項と部門 ft-hf の確認。4) A の場合：Modal にカード登録し"
        "クレジット申請フォームを提出（申請期限は 12/5 06:16 JST 頃）。"),
    "reply": L("sim-lab precisionpatch: PP-DESIGN-01 — go with A", "sim-lab precisionpatch: PP-DESIGN-01 は A で進めて"),
}

state["checks"] = [
    {"name": L("Code runs", "コードが動く"), "status": "pass",
     "evidence": L("pytest 77 passed; runs pilot-rules-herbie-001..004 and llm-plumbing-000 exited 0", "pytest 77件合格。pilot-rules-herbie-001〜004・llm-plumbing-000 が正常終了")},
    {"name": L("Implements the rounding conventions", "丸め規約どおりに実装"), "status": "pass",
     "evidence": L("RN-even incl. subnormals/overflow vs CPython on 20k rationals; CR transcendentals within 1 ulp of libm; 0.1 input vs decimal 0.1 test",
                   "非正規数・overflow を含む RN-even を 2万件の有理数で CPython と照合。正しく丸めた超越関数が libm と1ulp以内。0.1 入力と十進 0.1 の区別を検査")},
    {"name": L("Measures the research question", "研究の問いを測っている"), "status": "not_checked",
     "evidence": L("Base/SFT not run yet; verifier coverage (certified vs numerically_checked) on real model outputs unknown",
                   "Base/SFT 未実行。実際のモデル出力に対する検証器の網羅性（認証済み対数値検査のみ）は未知")},
    {"name": L("Supports the hypothesis", "仮説を支持"), "status": "not_checked", "evidence": L("before any training", "学習前")},
]
if REVIEW:
    state["checks"].append({"name": L("Independent AI review", "独立AIレビュー"), "status": REVIEW["status"], "evidence": REVIEW["evidence"]})

state["design"] = {
    "locked": "2026-12-02 (commit e0080c50; configs/protocol_lock.json)",
    "items": [
        {"label": L("Primary metric", "主指標"), "value": L("Effective-improvement rate over all eligible test tasks (failures, keeps, rejections count as 0); SFT − Base paired, k=8",
                                                          "全適格 test 課題に対する有効改善率（失敗・変更なし・棄却は0）。SFT − Base の対応差、k=8")},
        {"label": L("Effective improvement", "有効改善"), "value": L("certified; audit mean −max(0.1 bit, 10%); audit p95 not worse; no new non-finite outputs",
                                                                    "認証済み・監査平均 −max(0.1bit,10%)・監査p95 非悪化・新規非有限値なし")},
        {"label": L("Error", "誤差"), "value": "b = log2(1 + ULP distance) vs certified RN-even reference; NaN/inf = 64 bits"},
        {"label": L("Unit / statistics", "単位・統計"), "value": L("group; 10,000-resample group bootstrap 95% CI", "グループ。グループ単位ブートストラップ 1万回 95%区間")},
        {"label": L("Selection", "選択"), "value": L("probe 256 inputs only; audit 4096 disjoint inputs scored once", "probe 256点のみで選択、互いに素な audit 4096点で1回採点")},
        {"label": L("Model", "モデル"), "value": "Qwen/Qwen3-4B-Instruct-2507 @ cdbee75f (non-thinking), bf16, LoRA via Halo 1.3.0"},
        {"label": L("Compute budget (pilot, proposed)", "計算予算（パイロット案）"), "value": L("≤2 GPU-h H100, ≤$10 credits; ≤2 CPU-h local", "H100 2時間以内・クレジット $10 以内・ローカル CPU 2時間以内")},
    ],
    "params": [
        {"name": "pool", "range": "v1 proposal: ≤3 vars, 301 tasks, 67 headroom groups; 35 groups pinned to train", "note": L("≤2 vars: 45 headroom groups", "変数2まで：改善余地グループ45")},
        {"name": "split", "range": "test 40 / dev 10 / train 17 headroom groups (exact counts by hash order)", "note": L("no-headroom and design-phase groups → train", "改善余地なし・設計段階のグループは train")},
        {"name": "k", "range": "1, 8", "note": L("greedy first, then T=0.7, top-p 0.95; 3 sampling seeds", "最初は greedy、残りは T=0.7・top-p 0.95、sampling 3 seed")},
    ],
    "amendments": [
        {"date": "2026-12-02", "when": "before_results",
         "text": L("Verifier 0.2 → 0.3 (review fixes) → 0.4 (AC normal form, division rules) on the same pinned train/dev tasks; pool v1 regrouped (commutation, renaming, name stems), fixable headroom, design-phase tasks pinned to train. Test never evaluated.",
                   "同じ train 固定課題で検証器 0.2 → 0.3（レビュー修正）→ 0.4（AC 正規形・除算規則）。pool v1 を再グループ化（交換律・変数名替え・名前語幹）、除去可能な改善余地、設計段階課題の train 固定。test は未評価。")},
        {"date": "2026-12-02", "when": "before_results",
         "text": L("Verifier 0.1 → 0.2 (3 cancellation rules, sqrt of products, x+x, non-negative squares, box bisection) after pilot-001 on train/dev; the test split was never evaluated.",
                   "pilot-001（train/dev）の後に検証器 0.1 → 0.2（相殺規則3つ、積の平方根、x+x、非負の平方、区間の二分割）。test は未評価。")},
    ],
}

state["results"] = [{
    "id": "R1", "title": L("Baseline pilot on 12 train/dev tasks (verifier 0.4)", "train/dev 12課題のベースライン試行（検証器 0.4）"),
    "kind": "measured", "figure": "figures/pilot_rules_herbie.png",
    "caption": L(
        "Each marker is one task: x = original audit mean error, y = error of the deployed (or kept) program, both in "
        "bits over 4096 audit inputs; markers on the dashed line kept the original. Squares: rule beam search; "
        "triangles: Herbie 2.3 guard-fixed, in-contract only. n = 12 tasks in 12 groups, one deterministic run each.",
        "各点が1課題：x は元式の監査平均誤差、y は配備（または維持）したプログラムの誤差（いずれも監査4096点のビット）。破線上は元式維持。"
        "四角＝規則探索、三角＝契約内の guard 固定 Herbie 2.3。n=12課題・12グループ、各1回の決定論的実行。"),
    "supports": L(f"The pipeline separates certified improvements from kept programs; rule search {eff_rules}/12 and Herbie {eff_herbie}/12 effective improvements on these tasks.",
                  f"パイプラインは認証済み改善と維持を区別できる。これらの課題で規則探索 {eff_rules}/12、Herbie {eff_herbie}/12 が有効改善。"),
    "not_supported": L("Nothing about LLMs, Base vs SFT, or held-out performance: the rule set was tuned on these tasks (3→5→6 improvements across verifier 0.1→0.4) and n is tiny. These tasks are pinned to train.",
                       "LLM・Base 対 SFT・除外課題での性能については何も言えない。規則はこれらの課題で調整済み（検証器0.1→0.4で3→5→6件）で n も小さい。これらの課題は train に固定。"),
    "runs": ["pilot-rules-herbie-001", "pilot-rules-herbie-002", "pilot-rules-herbie-003", "pilot-rules-herbie-004"], "exploratory": True,
}]

state["claims"] = [
    {"id": "C1", "text": L("The reference oracle certifies correct rounding for every primary-metric input.", "主指標に入る全入力で参照値の正しい丸めを認証している。"),
     "state": "CONFIRMED", "kind": "derived", "evidence": "evaluate.reference, tests/test_semantics.py", "scope": L("ops of spec v0.1; arb (python-flint 0.7.1)", "仕様 v0.1 の演算、arb (python-flint 0.7.1)")},
    {"id": "C2", "text": L("Certified candidates are equal to the original wherever it is defined on the branch box.", "認証済み候補は分岐の入力箱上で元式が定義される全点で元式と等しい。"),
     "state": "MODEL_INFERENCE", "kind": "derived", "evidence": L("per-rule reasoning + random-point soundness tests; no machine-checked proof", "規則ごとの推論と乱点での健全性検査。機械検証された証明はない"),
     "scope": L("rules.py at verifier 0.4; reviewer fuzz of 1,109 two-step chains (at 0.3) found no unsound result", "検証器 0.4 の rules.py。レビュー担当の2段連鎖1,109件のファズ（0.3時点）で不健全な結果なし")},
    {"id": "C3", "text": L("SFT improves the effective-improvement rate over Base.", "SFT は Base より有効改善率を上げる。"),
     "state": "EXPERIMENT_CHECK_REQUIRED", "kind": "hypothesis", "evidence": "—", "scope": "—"},
    {"id": "C4", "text": L("macOS libm differs from correct rounding on 6/3000 exp and 2/3000 expm1 random inputs (≤1 ulp).", "macOS の libm は乱数入力 exp 3000件中6件、expm1 3000件中2件で正しい丸めと異なる（1ulp以内）。"),
     "state": "CONFIRMED", "kind": "measured", "evidence": "analysis/libm_vs_cr.py → analysis/libm_vs_cr.json", "scope": "macOS 27.0.1 arm64"},
]

state["literature"] = [
    {"title": "Assessing Large Language Models for Stabilizing Numerical Expressions in Scientific Software",
     "authors": "T. Nguyen, K. Sundararajah, M. A. Gulzar", "year": "2026", "venue": "arXiv 2604.04854v4",
     "url": "https://arxiv.org/abs/2604.04854v4", "category": "closest", "status": "full_text_read",
     "note": L("Prompted LLMs vs Herbie on 2,037 composed expressions; no training; LLM rewrites were inequivalent in >46% of cases; constants and branches were frequent failure points. Motivates our protected grammar and certification.",
               "2,037 個の合成式で、プロンプトのみの LLM と Herbie を比較。学習なし。LLM の書換は46%超で非等価、定数と分岐が主な失敗点。保護文法と認証を採る動機。")},
    {"title": "Herbie 2.3 (documentation: input format, options, error measure)", "authors": "Herbie project", "year": "2026",
     "venue": "herbie.uwplse.org", "url": "https://herbie.uwplse.org/doc/latest/input.html", "category": "method", "status": "full_text_read",
     "note": L("Baseline; installed natively (Racket 9.3). Bits-of-error definition matches ours (log2(1+n)).", "比較対象。ネイティブ導入（Racket 9.3）。誤差ビットの定義（log2(1+n)）は本研究と同じ。")},
    {"title": "FPBench benchmarks", "authors": "FPBench project", "year": "2026", "venue": "GitHub FPBench/FPBench @408c85c0",
     "url": "https://github.com/FPBench/FPBench", "category": "data", "status": "full_text_read",
     "note": L("MIT license; task source together with Herbie's bench/ (MIT).", "MIT ライセンス。Herbie の bench/（MIT）とともに課題の出典。")},
]

state["issues"] = [
    {"severity": "high", "text": L("No GPU compute is active; the Base 4B baseline and all training depend on Modal (card) or HF/Brev credits.",
                                   "GPU 計算資源が未有効。Base 4B ベースラインと学習はすべて Modal（カード）または HF/Brev クレジット次第。")},
    {"severity": "high", "text": L("The private copy, App, acknowledgment and track are not set up; competition work is not being recorded yet.",
                                   "非公開コピー・App・同意記録・部門記入が未設定で、大会作業がまだ記録されていない。")},
    {"severity": "medium", "text": L("Post-training submissions must publish model, dataset and writeup and post on X; each needs your approval later.",
                                     "事後学習部門はモデル・データ・writeup の公開と X 投稿が必要。いずれも後で承認が要る。")},
    {"severity": "medium", "text": L("Verifier coverage is limited to ~50 rules; correct LLM rewrites outside them become numerically_checked, not certified.",
                                     "検証器は約50規則に限られ、それ以外の正しい書換は認証済みではなく数値検査のみになる。")},
    {"severity": "low", "text": L("Rule search was tuned on the same 12 train/dev tasks it was measured on.", "規則探索は測定に使った train/dev 12課題で調整した。")},
]
state["paper"] = None
state["repo"] = {"github": "", "private": None, "pushed": "unknown"}
state["log"] = [
    {"date": "2026-12-02", "phase": "design",
     "summary": L("Design phase started from the execution prompt; Brave browser rule added on request.",
                  "実行プロンプトに基づき設計フェーズを開始。依頼により Brave ブラウザ利用の規則を追加。"),
     "human": "ブラウザを操作する際は、私が使っているbraveブラウザを操作するようにして スキルも更新して"},
    {"date": "2026-12-02", "phase": "design",
     "summary": L("Evaluator, verifier, pools and baseline pilot done; PP-DESIGN-01 opened.", "評価器・検証器・課題プール・ベースライン試行を完了。PP-DESIGN-01 を提示。"),
     "human": ""},
]
