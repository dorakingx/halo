# Part 5: main experiment result (2026-12-03) and decision PP-SUB-01.
mr = json.loads((ROOT / "analysis/main_result.json").read_text())
c = mr["contrasts"]; rk = mr["rates"]["k"]; dg = mr["diagnostics"]
def ci(name):
    v = c[name]; return f"{v['point']:+.3f} [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]"
state["status"] = "awaiting_review"
state["current_phase"] = "main"
for ph in state["phases"]:
    if ph["id"] == "pilot":
        ph.update(status="approved", gate_date="2026-12-03", summary=L("PP-MAIN-01 = A.", "PP-MAIN-01 = A。"))
    if ph["id"] == "main":
        ph.update(status="awaiting_review", summary=L(f"Test (54 tasks, 40 groups): SFT − Base {ci('sft_minus_base_k')} — positive; SFT vs rule search not resolved.",
                                                      f"test（54課題・40グループ）：SFT − Base {ci('sft_minus_base_k')} で正。規則探索との差は未決着。"))
state["headline"] = L(
    f"Main result (pre-registered): on 54 held-out test tasks SFT raises the effective-improvement rate from {rk['base']:.3f} (Base) to {rk['sft']:.3f}; "
    f"SFT − Base = {ci('sft_minus_base_k')} (95% group bootstrap, positive). It does not beat the rule search ({rk['rules']:.3f}; SFT − rules {ci('sft_minus_rules_k')}). Decide PP-SUB-01.",
    f"本実験の結果（事前登録）：test の除外課題54件で、SFT は有効改善率を Base の {rk['base']:.3f} から {rk['sft']:.3f} に上げた。SFT − Base = {ci('sft_minus_base_k')}（95% グループ・ブートストラップ、正）。"
    f"ただし規則探索（{rk['rules']:.3f}）は上回らない（SFT − 規則 {ci('sft_minus_rules_k')}）。PP-SUB-01 をご判断ください。")
state["this_round"] = {
    "title": L("Main experiment on the test split", "test での本実験"), "date": "2026-12-03",
    "done": [
        L("Pre-registered the analysis (analysis/main_analysis.py, commit 42cc1859) before any test result; test opened only under PP-MAIN-01.",
          "test の結果が出る前に解析を事前登録（analysis/main_analysis.py、commit 42cc1859）。test は PP-MAIN-01 の下でのみ開いた。"),
        L("Trained SFT seeds 0, 1, 2 (each ~130 s on 1x H200); evaluated Base, few-shot Base (3 sampling seeds each) and SFT (3 x 3) on 54 test tasks in 40 groups; rule search and Herbie on the same cohorts on CPU.",
          "SFT を seed 0・1・2 で学習（1x H200 で各約130秒）。Base・few-shot Base（各 sampling 3 seed）と SFT（3×3）を test 54課題・40グループで評価。規則探索と Herbie を同じ評価入力で CPU 実行。"),
        L(f"Rates (k=8): Base {rk['base']:.3f}, few-shot Base {rk['fewshot']:.3f}, SFT {rk['sft']:.3f} (per training seed {', '.join(f'{v:.3f}' for v in mr['per_training_seed'].values())}), rule search {rk['rules']:.3f}, in-contract Herbie {rk['herbie']:.3f}.",
          f"有効改善率（k=8）：Base {rk['base']:.3f}、few-shot Base {rk['fewshot']:.3f}、SFT {rk['sft']:.3f}（学習 seed 別 {', '.join(f'{v:.3f}' for v in mr['per_training_seed'].values())}）、規則探索 {rk['rules']:.3f}、契約内 Herbie {rk['herbie']:.3f}。"),
        L(f"Contrasts (95% group bootstrap): SFT − Base {ci('sft_minus_base_k')} positive; k=1 {ci('sft_minus_base_k1')} positive; SFT − few-shot {ci('sft_minus_fewshot_k')}, SFT − rules {ci('sft_minus_rules_k')}, SFT − Herbie {ci('sft_minus_herbie_k')} all contain 0.",
          f"対比（95% グループ・ブートストラップ）：SFT − Base {ci('sft_minus_base_k')} は正、k=1 でも {ci('sft_minus_base_k1')} で正。SFT − few-shot {ci('sft_minus_fewshot_k')}、SFT − 規則 {ci('sft_minus_rules_k')}、SFT − Herbie {ci('sft_minus_herbie_k')} はいずれも0を含む。"),
        L("Per task: SFT improves 7 tasks, the rule search 9; 5 in common, 2 only SFT (two variants of sqrt(x+1) − sqrt(x)), 4 only the rule search.",
          "課題別：SFT は7課題、規則探索は9課題を改善。共通5、SFT のみ2（sqrt(x+1) − sqrt(x) の2変種）、規則探索のみ4。"),
        L("Cost: HF Jobs H200 1.1 h, $5.50 of credits in total (pilot included); $144.92 left.",
          "費用：HF Jobs の H200 累計1.1時間・クレジット $5.50（パイロット込み）。残高 $144.92。"),
    ],
    "not_done": [
        L("No claim that SFT beats the rule search or Herbie: those intervals contain 0. Nothing published yet.",
          "SFT が規則探索や Herbie を上回るとは主張しない（区間が0を含む）。まだ何も公開していない。"),
        L("Older commits of the private copy contain local paths in two run records; the public submission must use a fresh branch from competition with one squashed commit.",
          "非公開コピーの過去のコミットには2件の run 記録にローカルパスが残る。公開提出は competition から作る新しいブランチに1コミットで載せる必要がある。"),
    ],
}
state["results"].insert(0, {
    "id": "R-main", "title": L("Main result on the held-out test split", "除外 test での本実験の結果"), "kind": "measured", "figure": "figures/main_test.png",
    "caption": L("Left: effective-improvement rate (k=8) over 54 test tasks (40 groups); LLM bars average 3 sampling seeds (Base, few-shot) or 3 training x 3 sampling seeds (SFT). Right: paired per-task differences with 95% group-bootstrap intervals (10,000 resamples of the 40 groups).",
                 "左：test 54課題（40グループ）での有効改善率（k=8）。LLM の棒は sampling 3 seed（Base・few-shot）または学習3×sampling 3（SFT）の平均。右：課題対応差と95%グループ・ブートストラップ区間（40グループを1万回再標本化）。"),
    "supports": L(f"H1: SFT on verified rewrites raises the effective-improvement rate over Base on held-out groups ({ci('sft_minus_base_k')}); certified candidates {dg['sft']['certified_rate']:.3f} vs {dg['base']['certified_rate']:.3f}.",
                  f"H1：検証済み書換での SFT は除外グループで Base より有効改善率を上げる（{ci('sft_minus_base_k')}）。認証済み候補 {dg['sft']['certified_rate']:.3f} 対 {dg['base']['certified_rate']:.3f}。"),
    "not_supported": L("That SFT beats the rule search or Herbie, or few-shot Base (intervals contain 0); generalisation beyond FPBench/Herbie-style expressions; that the public benchmarks were unseen in pre-training.",
                       "SFT が規則探索・Herbie・few-shot Base を上回ること（区間が0を含む）。FPBench/Herbie 型以外の式への一般化。公開ベンチマークが事前学習に含まれていないこと。"),
    "runs": ["main-001", "main-001-cpu"], "exploratory": False,
})
state["claims"].append({"id": "C6", "text": L("Post-training Qwen3-4B on verified rewrites raises the effective-improvement rate over Base on held-out expression groups.",
                                              "検証済み書換で Qwen3-4B を事後学習すると、除外した式グループで Base より有効改善率が上がる。"),
                        "state": "CONFIRMED", "kind": "measured", "evidence": f"analysis/main_result.md: SFT − Base {ci('sft_minus_base_k')}",
                        "scope": L("pool v1 test (54 tasks, 40 groups), k=8, 3 training x 3 sampling seeds, verifier 0.4", "pool v1 の test（54課題・40グループ）、k=8、学習3×sampling 3 seed、検証器 0.4")})
state["claims"].append({"id": "C7", "text": L("SFT is not better than a rule search over the same rewrite space.", "SFT は同じ書換空間の規則探索より良いとは言えない。"),
                        "state": "CONFIRMED", "kind": "measured", "evidence": f"SFT − rules {ci('sft_minus_rules_k')}", "scope": L("same as C6", "C6 と同じ")})
state["decisions"].append({
    "id": "PP-SUB-01", "status": "open",
    "title": L("Submission package: what to publish, and whether to try one exploratory improvement first", "提出物：何を公開するか、先に探索的な改善を1回試すか"),
    "context": L(
        "The ft-hf track needs, before Dec 11 07:59 JST: the final code on a branch of the public fork, the model and dataset public on Hugging Face (cards naming the White Circle Halo Competition), a writeup on an HF Space or Lovable, and an X post linking it. "
        "Publishing and posting are your decisions. The honest headline is 'SFT > Base, ≈ rule search'.",
        "ft-hf 部門は 12/11 07:59 JST までに次が必要：公開 fork のブランチ上の最終コード、Hugging Face でのモデルとデータの公開（カードに White Circle Halo Competition と明記）、HF Space か Lovable 上の writeup、それを紹介する X 投稿。"
        "公開と投稿はご本人の判断。正直な見出しは『SFT > Base、規則探索とは同等』。"),
    "options": [
        {"label": "A", "text": L("Prepare everything privately now (model card + adapter of SFT seed 0, dataset card + teacher_v1 + pool + eval data, writeup as an HF Space, manifest, SUBMISSION.md, clean squashed branch for the public fork), then ask you to approve each publication.",
                                 "今すぐすべてを非公開で準備（SFT seed 0 のモデルカードとアダプタ、データカードと teacher_v1・プール・評価データ、HF Space の writeup、マニフェスト、SUBMISSION.md、公開 fork 用の1コミットのブランチ）し、公開は項目ごとにご承認をいただく。"),
         "tradeoff": L("Safest for the deadline; the result stays modest.", "締切に最も安全。結果は控えめなまま。")},
        {"label": "B", "text": L("A, plus in parallel one exploratory teacher iteration (teacher_v2 with Herbie-derived and multi-step rewrites; dev-only selection; ≤ 1 H200-hour). Any test number from v2 is labelled exploratory, never replaces the pre-registered result.",
                                 "A に加えて、並行して探索的な教師データ改善を1回（Herbie 由来・多段の書換を含む teacher_v2、選択は dev のみ、H200 1時間以内）。v2 の test の数字は探索的と明記し、事前登録の結果は置き換えない。"),
         "tradeoff": L("Might give a stronger story; costs about a day of work and must be labelled exploratory.", "より強い結果になる可能性。約1日の作業が増え、探索的と明記が必要。")},
    ],
    "recommendation": "A", "confidence": "medium",
    "rationale": L("The pre-registered answer is in; the remaining days are best spent on a clean, reproducible submission. B is worth it only if you want to compete on the objective score.",
                   "事前登録の答えは出た。残りの日数は、きれいで再現可能な提出物に使うのが最善。客観スコアで競いたい場合にだけ B の価値がある。"),
    "changes_answer": L("Choose B if you prefer to try for an SFT-beats-rules result and accept the extra work.", "SFT が規則を超える結果を狙い、追加作業を受け入れるなら B。"),
    "decision": "", "decided": "",
})
state["next"] = {"proposal": L("On A: prepare the submission package privately and show it for approval item by item.", "A の場合：提出物を非公開で準備し、項目ごとに承認を依頼。"),
                 "needs_from_you": L("Decision PP-SUB-01; later, approvals to publish (model, dataset, writeup, public fork push) and the X post.",
                                     "PP-SUB-01 のご判断。その後、公開（モデル・データ・writeup・公開 fork への push）と X 投稿のご承認。"),
                 "reply": L("sim-lab precisionpatch: PP-SUB-01 — go with A", "sim-lab precisionpatch: PP-SUB-01 は A で進めて")}
state["issues"][0] = {"severity": "medium", "text": L("SFT ≈ rule search on test: the usefulness claim must stay modest.", "test で SFT ≈ 規則探索：有用性の主張は控えめに。")}
state["issues"].insert(1, {"severity": "medium", "text": L("Private history contains local paths in two run records: submit from a fresh squashed branch.", "非公開の履歴に2件の run 記録のローカルパスが残る：新しい1コミットのブランチから提出する。")})
state["log"].append({"date": "2026-12-03", "phase": "main", "summary": L(f"Main run done: SFT − Base {ci('sft_minus_base_k')} (positive); SFT vs rules null. $5.50 total. PP-SUB-01 opened.",
                                                                       f"本実験完了：SFT − Base {ci('sft_minus_base_k')}（正）、SFT と規則探索の差は未決着。累計 $5.50。PP-SUB-01 を提示。"),
                     "human": "A：今すぐ実行"})
