"""Writes simlab/state.json for the Sim Lab dashboard (design phase, 2026-12-02). Numbers are copied from the
run summaries named next to them; re-run this script after updating them."""
import json
import pathlib
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
JST = timezone(timedelta(hours=9))


def L(en, ja):
    return {"en": en, "ja": ja}


REVIEW = json.loads((ROOT / "simlab/review_summary.json").read_text()) if (ROOT / "simlab/review_summary.json").exists() else None

state = {
    "schema": 1,
    "code": "precisionpatch",
    "title": L("PrecisionPatch: post-training an LLM to propose verified floating-point accuracy fixes",
               "PrecisionPatch：検証可能な浮動小数点精度改善を提案するLLMの事後学習"),
    "goal": L("Halo Competition (planned track ft-hf): post-train a small dense LLM with Halo to propose accuracy "
              "improvements of numerical expressions, and compare Base, SFT, rule search and Herbie under one "
              "verifier and budget. This round: experiment design and baseline only.",
              "Halo Competition（予定部門 ft-hf）：小型 dense LLM を Halo で事後学習し、数値式の精度改善候補を提案させる。"
              "Base・SFT・規則探索・Herbie を同一の検証器と予算で比較する。今回は実験設計とベースラインのみ。"),
    "updated": datetime.now(JST).isoformat(timespec="seconds"),
    "status": "awaiting_review",
    "headline": L(
        "Evaluator, verifier and baselines run (77 tests pass, independent review fixed); on 12 train/dev tasks rule search improves 6 and "
        "in-contract Herbie 4. The Base 4B model is not measured: no GPU credits are active and the Mac ran out of "
        "memory. Decide PP-DESIGN-01 (design lock + learning pilot).",
        "評価器・検証器・ベースラインが動作（検査77件合格、独立レビュー指摘を修正済み）。train/dev 12課題で規則探索は6件、契約内Herbieは4件を改善。"
        "Base 4Bモデルは未計測（GPUクレジットが未有効、Macはメモリ不足）。PP-DESIGN-01（設計確定＋学習パイロット）をご判断ください。"),
    "question": L(
        "Under the same input domains, protected output grammar, independent verifier and candidate budget, does SFT on "
        "verified numerical rewrites raise the rate of effective accuracy improvements on expression groups held out "
        "from the additional training?",
        "同じ入力領域・保護された出力文法・独立検証器・候補予算の下で、検証済みの数値改善例によるSFTは、追加学習から除外した"
        "式グループに対する有効な精度改善の率を上げるか。"),
    "diagnostic": L("Paired per-task difference in effective-improvement rate (certified, audit mean −max(0.1 bit,10%), "
                    "p95 not worse, no new non-finite outputs) between SFT and Base at k=8, group bootstrap CI.",
                    "k=8 における SFT と Base の有効改善率の課題対応差（認証済み・監査平均が max(0.1bit,10%) 以上低下・p95非悪化・"
                    "新規非有限値なし）、グループ単位ブートストラップ区間。"),
    "novelty": L("Unassessed beyond the closest work read (arXiv 2604.04854v4: LLMs prompted, not trained, vs Herbie). "
                 "Rediscovering known stabilisations is not claimed as novel.",
                 "最も近い既往（arXiv 2604.04854v4：学習なしのLLMとHerbieの比較）以外は未評価。既知の安定化の再発見は新規性としない。"),
    "hypotheses": [
        {"id": "H1", "role": "main", "text": L("SFT + common environment > Base + common environment on held-out groups.",
                                                "除外グループで SFT＋共通環境 > Base＋共通環境。")},
        {"id": "Hc1", "role": "competitor", "text": L("The protected grammar alone explains any gain.", "改善は保護文法だけで説明できる。")},
        {"id": "Hc2", "role": "competitor", "text": L("A simple rule search over the same rewrite space is enough.", "同じ書換空間の単純な規則探索で十分。")},
        {"id": "Hc3", "role": "competitor", "text": L("Herbie is better in both quality and total cost.", "Herbie が品質と総費用の両方で優れる。")},
        {"id": "Hc4", "role": "competitor", "text": L("Gains are memorised templates or verifier bias.", "改善はテンプレート暗記か検証器の偏りによる。")},
    ],
    "current_phase": "design",
    "phases": [
        {"id": "literature", "name": L("Literature and research gap", "文献調査と研究ギャップ"), "status": "approved",
         "gate_date": "2026-12-02", "summary": L("Project adopted before this phase (not redone).", "このフェーズ以前に採用済み（再実施なし）。")},
        {"id": "design", "name": L("Experiment design and baseline", "実験設計とベースライン"), "status": "awaiting_review",
         "gate_date": "", "summary": L("Spec, verifier, pools, baseline pilot; PP-DESIGN-01 open.", "仕様・検証器・課題プール・ベースライン試行。PP-DESIGN-01 判断待ち。")},
        {"id": "pilot", "name": L("Implementation and pilot results", "実装と初期結果"), "status": "pending", "gate_date": "", "summary": ""},
        {"id": "main", "name": L("Main experiments and analysis", "本実験と解析"), "status": "pending", "gate_date": "", "summary": ""},
        {"id": "paper", "name": L("Submission package (no paper in this project)", "提出準備（本案件では論文なし）"), "status": "skipped",
         "gate_date": "", "summary": L("The participant excluded paper/, LaTeX and slides; the final phase is the competition submission.",
                                       "依頼により paper/・LaTeX・スライドは作らない。最終段階は大会提出。")},
    ],
}
# remaining sections are filled in by part 2 (kept in one file for reproducibility)
exec((ROOT / "scripts/write_state_part2.py").read_text())
exec((ROOT / "scripts/write_state_part3.py").read_text())
exec((ROOT / "scripts/write_state_part4.py").read_text())
exec((ROOT / "scripts/write_state_part5.py").read_text())
exec((ROOT / "scripts/write_state_part6.py").read_text())
exec((ROOT / "scripts/write_state_part7.py").read_text())
exec((ROOT / "scripts/write_state_part8.py").read_text())
(ROOT / "simlab").mkdir(exist_ok=True)
(ROOT / "simlab/state.json").write_text(json.dumps(state, indent=2, ensure_ascii=False))
print("wrote simlab/state.json")
