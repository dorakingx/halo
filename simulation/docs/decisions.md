# Decision cards

## PP-DESIGN-01 — Lock protocol v0.2 and start the learning pilot within a capped budget

Status: open (2026-12-02). Stage: experiment design and baseline.

**Context.** The evaluator and baselines work, but the original ≤2-variable pool gives only 32 held-out groups with headroom, below the 40 the plan asked for. Base 4B could not be measured because no GPU is available: HF credits have not arrived, Modal needs a card on file, Brev opens Thursday. The cutoff is Dec 11 07:59 JST, so the pilot must start within about a day to leave time for the main run and the public submission.

**Options.**

- **A** — Lock v0.2 with pool v1 (≤3 vars, ≥1 bit headroom, group split 40/15/45 → test 45 groups / 50 tasks). Pilot: build train teacher data on this Mac (rule search + in-contract Herbie + verified 'keep'; ≤2 CPU-hours), one Halo LoRA SFT of Qwen3-4B-Instruct-2507 (seed 0) on 1×H100 via Modal credits, then dev Base vs SFT at k=1/8, 3 sampling seeds. Cap: 2 GPU-hours, $10 of credits, no paid spend beyond credits.  
  Trade-off: Enough held-out groups for a group bootstrap; needs your card on file at Modal (charged only beyond credits) and the claim form. 3-variable tasks widen the scope slightly beyond '1–2 in principle'.
- **B** — Same pilot, but keep ≤2 variables (same split rule: test 32 groups).  
  Trade-off: Stays inside the original scope; 32 groups give a wider CI for a 10-point difference.
- **C** — Lock as in A, but run GPU work only once HF credits arrive (no card); build teacher data meanwhile.  
  Trade-off: No card needed; arrival time unknown and HF Jobs may also require a Pro plan, so the pilot may slip past Dec 4.

**Recommendation:** A (confidence medium). A gives a test set large enough to read the primary contrast and keeps the GPU spend small and capped. The rule-search baseline already improves 5 of 12 dev/train tasks, so the pilot must show whether SFT adds anything over it before more compute is spent.

**What would change it / stop rules.** Choose C if you prefer not to put a card on Modal and HF credits arrive by Dec 3; choose B if you want to keep the 1–2 variable scope strictly. Stop rules in the pilot: GPU 2 h or $10 reached; a single job over 45 min; contamination check fails; SFT parse-valid rate on dev below 50 %.

**Data, model, services.** Pool v1 proposal (`data/pool_v1_proposal.json`, sha256 9bfe4e9d…); Qwen/Qwen3-4B-Instruct-2507 @ cdbee75f (Apache-2.0); Halo 1.3.0 image on Modal (1×H100). Private transfers within the approved compute: the teacher JSONL and the LoRA adapter to the Modal job and to a private HF repo or Modal volume; nothing public.

**Estimated time and resources (MODEL_INFERENCE, not measured).** Teacher data ≤2 CPU-h on this Mac; one LoRA SFT ≈ 1–2 M tokens × 2 epochs on 1×H100 ≈ 15–30 min incl. image pull and model download; dev Base vs SFT (20 tasks × k=8 × 3 seeds × 2 models ≈ 960 generations) ≈ 20–40 min. Total ≤ 2 GPU-h ≈ $8 at Modal's listed $3.95/h H100 rate (guide), from credits only.

**Open items.** Participant setup (setup.sh, App, acknowledgment, track ft-hf); Modal card + claim form; HF write token for private uploads; Herbie native series not yet run.

### 日本語

**プロトコル v0.2 の確定と、上限付き学習パイロットの開始**

評価器とベースラインは動作するが、変数2までの課題プールでは改善余地のある除外グループが32しかなく、計画の40に届かない。GPU がないため Base 4B は未計測（HF クレジット未着、Modal はカード登録が必要、Brev は木曜開始）。締切は 12/11 07:59 JST で、本実験と公開提出の時間を残すにはパイロットを約1日以内に始める必要がある。

- **A** — pool v1（変数3まで・改善余地1ビット以上・グループ分割 40/15/45 → test 45グループ/50課題）で v0.2 を確定。パイロット：このMacで train の教師データ作成（規則探索＋契約内Herbie＋検証済み『変更なし』、CPU 2時間以内）、Modal クレジットで 1×H100 上の Halo LoRA SFT（Qwen3-4B-Instruct-2507、seed 0）を1回、dev で Base 対 SFT を k=1/8・sampling 3 seed で比較。上限：GPU 2時間・クレジット $10、クレジット超の支払いなし。  
  得失：グループ単位ブートストラップに足る除外グループ数。Modal へのカード登録（クレジット超過分のみ課金）と申請フォームが必要。変数3の課題で『原則1〜2個』をやや広げる。
- **B** — 同じパイロットで 変数2までを維持（同じ分割規則で test 32グループ）。  
  得失：当初範囲どおりだが、32グループでは10ポイント差の区間が広くなる。
- **C** — A と同じ確定とし、GPU 作業は HF クレジット着金後のみ（カード不要）。その間は教師データを作成。  
  得失：カード不要だが着金時期が不明で、HF Jobs は Pro プランが必要な可能性もあり、パイロットが 12/4 以降にずれ込む恐れ。

**推奨：** A（確信度 中）。A は主比較を読むのに足る test 規模を確保し、GPU 支出を小さく上限付きに保つ。規則探索がすでに12課題中5件を改善しており、追加の計算をかける前に SFT がそれを上回るかをパイロットで確かめる必要がある。

**判断を変える条件・停止条件：** Modal へのカード登録を避けたく、HF クレジットが 12/3 までに届くなら C。変数1〜2の範囲を厳守したいなら B。パイロットの停止条件：GPU 2時間または $10 到達、単一ジョブ45分超、混入検査の不合格、dev での SFT 構文有効率50%未満。

