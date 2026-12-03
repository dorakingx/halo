# pilot-base-000 — refused by Modal, 2026-12-02

- What: `modal run simulation/infra/modal_pilot.py --run-id pilot-base-000 --base-only` (CPU cohort job + one Base
  dev eval on 1x H100), workspace `dorakingx`, Starter plan ($1/month, no payment method).
- What happened: the Halo image `public.ecr.aws/whitecircle/halo:hopper-1.3.0` was pulled and built on Modal
  (288.8 s; now cached). The app then stopped before any function ran:
  `InvalidError('Please add a payment method to use H100 GPU functions.')`.
- Classification: account precondition, not a code or model failure. No GPU time was used; no number exists.
- Consequence: the pilot needs a payment method on the Modal workspace (participant only), then the $200 credit
  claim form, then this command again.
