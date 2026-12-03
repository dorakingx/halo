# Data

| File | What | How to regenerate |
|---|---|---|
| `pool_v0.json` | public task pool: eligibility log for every FPCore form, de-duplicated tasks, provenance, groups, proposed group split, `sha256_tasks` | `python scripts/build_pool.py --out data/pool_v0.json` |
| `external/` (git-ignored) | pinned third-party sources | see below |

External sources (not committed; MIT-licensed):

```bash
git clone https://github.com/FPBench/FPBench data/external/FPBench && git -C data/external/FPBench checkout 408c85c030990e6bf08b7b9f5abeb6b23ac452e7
git clone https://github.com/herbie-fp/herbie data/external/herbie-src && git -C data/external/herbie-src checkout 884621aac3aa8a0b8f0801b67330d885ada158b0
```

FPBench `benchmarks/*.fpcore` and Herbie `bench/**/*.fpcore` are read; every form gets an eligibility status
(`eligibility_log` in the manifest). Original problem citations are kept in `provenance.cite` where FPBench
gives one. Because these benchmarks are public, the base model may have seen them in pre-training: results are
described as "held out from our additional training", not "unseen".
