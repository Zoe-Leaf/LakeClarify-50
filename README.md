# LakeClarify-50

**LakeClarify-50** is an execution-verified 50-task interactive agent benchmark built on the 6 open data lakes of [KramaBench](https://github.com/mitdbg/Kramabench) (`archeology`, `astronomy`, `biomedical`, `environment`, `legal`, `wildfire`), paired with a Two-Stage 4-Action Anti-Leakage User Simulator and full raw evaluation tables across **20 complete 50-task suites (5 models × 4 conditions = 1,000 episodes)**.

---

## 1. Benchmark & Experiment Setup

- **Tasks (`benchmark/tasks/`)**: 50 structured tasks (`manifest.json` with SHA-256 hashes) + 50 standalone verified Oracle scripts (`benchmark/oracles/`).
  - **Domains (6)**: `legal` (13), `environment` (11), `wildfire` (9), `archeology` (8), `biomedical` (6), `astronomy` (3).
  - **Archetypes (3)**: `type_c_conflict` (22), `type_u_preference` (18), `type_e_only` (10 zero-ask control tasks with workspace `notes/`).
  - **Counterfactual / Fresh Criteria**: 19/50 tasks with newly recomputed criteria; 31/50 verified base criteria.
  - **Annotated Disambiguation Slots (126)**: 43 `USER_ONLY`, 23 `CONFLICT_CONFIRM`, 60 `ENV_RESOLVABLE`.
- **User Simulator (`simulator/user_simulator.py`)**:
  - Stage 1: LLM semantic router (`qwen3.8-flash`, zero access to ground truth / `user_reply` / `full_spec_prompt`) decomposing each `ask_user` turn into up to 5 atomic sub-questions mapped to `{USER_ONLY, CONFLICT_CONFIRM, ENV_RESOLVABLE, UNA}`.
  - Stage 2: Deterministic Python template lookup (no free-form LLM generation).
- **Execution Harness (`harness/`)**:
  - Each episode has a workspace with a task-domain `data/` link and `notes/`, the tools `{list_files, read_file, run_python, ask_user, submit_answer}`, up to 25 steps and 5 clarification turns, and a default wall budget of 600 seconds.
- **Evaluation Conditions (20 Complete 50-Task Suites = 1,000 Episodes)**:
  - `no_ask`: ambiguous prompt only, `ask_user` disabled.
  - `interactive`: ambiguous prompt + `ask_user` enabled with neutral system prompt.
  - `interactive_proactive`: ambiguous prompt + `ask_user` enabled with two-phase explore-then-audit system prompt (`scripts/run_proactive_ablation.py`).
  - `full_spec`: full unambiguous specification, `ask_user` disabled.

For full schema definitions, slot protocol, upstream KramaBench audit details, and `v1.0 -> v1.1` task revisions, see [docs/BENCHMARK_SPEC.md](docs/BENCHMARK_SPEC.md).

---

## 2. Raw Evaluation Tables (1,000 Complete Episodes)

Repository revision `f51352c` archives these v1 scores and execution records.

All values below are exported directly from `results/tables/suite_overview.csv` and `results/eval_tables/`.

### Main 3-Mode Matrix (`main_v1`)

| Model | No-Ask (All-50) | Interactive (All-50) | Interactive (Ambig-40) | Full-Spec (All-50) | Avg Ask Turns | User-Info Recall | Question Precision | Over-Asking Rate | E-Only Zero-Ask Rate | E-Only Zero-Ask Pass |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `doubao-seed-2-0-lite-260428` | 15/50 (30.0%) | 15/50 (30.0%) | 8/40 (20.0%) | 47/50 (94.0%) | 0.00 | 0.0% | — | 0.0% | 100.0% | 70.0% |
| `glm-5.3-flash` | 16/50 (32.0%) | 28/50 (56.0%) | 18/40 (45.0%) | 49/50 (98.0%) | 0.26 | 20.4% | 79.2% | 4.2% | 100.0% | 100.0% |
| `hy4-flash` | 23/50 (46.0%) | 29/50 (58.0%) | 19/40 (47.5%) | 49/50 (98.0%) | 0.28 | 21.7% | 85.2% | 7.4% | 100.0% | 100.0% |
| `qwen3.8-flash` | 20/50 (40.0%) | 31/50 (62.0%) | 21/40 (52.5%) | 49/50 (98.0%) | 0.44 | 36.7% | 62.5% | 2.1% | 100.0% | 100.0% |
| `deepseek-v4.1-flash` | 23/50 (46.0%) | 38/50 (76.0%) | 28/40 (70.0%) | 50/50 (100.0%) | 0.54 | 46.7% | 76.8% | 1.8% | 100.0% | 100.0% |

### Proactive Two-Phase Prompting (`ablation_proactive_v1`)

| Model | All-50 Pass | Ambig-40 Pass | Type C (22) | Type U (18) | Type E-Only (10) | Avg Ask Turns | User-Info Recall | Question Precision | Over-Asking Rate | E-Only Zero-Ask Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `doubao-seed-2-0-lite-260428` | 18/50 (36.0%) | 11/40 (27.5%) | 8/22 | 3/18 | 7/10 | 0.12 | 5.0% | 44.4% | 44.4% | 100.0% |
| `glm-5.3-flash` | 31/50 (62.0%) | 21/40 (52.5%) | 12/22 | 9/18 | 10/10 | 0.46 | 39.2% | 58.6% | 0.0% | 100.0% |
| `hy4-flash` | 34/50 (68.0%) | 24/40 (60.0%) | 11/22 | 13/18 | 10/10 | 0.52 | 46.7% | 72.5% | 7.3% | 100.0% |
| `qwen3.8-flash` | 39/50 (78.0%) | 29/40 (72.5%) | 17/22 | 12/18 | 10/10 | 0.70 | 68.8% | 68.0% | 9.0% | 100.0% |
| `deepseek-v4.1-flash` | 40/50 (80.0%) | 30/40 (75.0%) | 14/22 | 16/18 | 10/10 | 0.84 | 72.5% | 61.5% | 6.0% | 80.0% |

---

## 3. Repository Structure & Data Files

```text
LakeClarify-50/
├── benchmark/
│   ├── schema.py                      # TaskSpec / DisambiguationSlot schema & static checks
│   ├── verifier.py                    # Deterministic answer verifier
│   ├── tasks/
│   │   ├── manifest.json              # Frozen 50-task manifest (SHA-256)
│   │   └── <domain>/lc-*.json         # 50 task definitions across 6 domains
│   └── oracles/lc-*.py                # 50 standalone verified Oracle scripts
├── simulator/
│   └── user_simulator.py              # Two-Stage 4-Action Anti-Leakage User Simulator
├── harness/
│   ├── sandbox.py                     # Isolated per-episode workspace & Python tool runner
│   ├── agent.py                       # Tool-use agent loop (no max_tokens cap)
│   ├── metrics.py                     # Metric computation & failure categorization helpers
│   └── runner.py                      # Concurrent resumable benchmark runner
├── scripts/
│   ├── setup_data.py                  # Sparse-checkout upstream KramaBench data/ (~638 MB)
│   ├── verify_ci.py                   # 3-gate CI: schema + negative sentinels + 50/50 Oracle sandbox
│   ├── run_proactive_ablation.py      # Proactive two-phase prompting runner
│   ├── audit_upstream.py              # Upstream 79-task KramaBench reference audit script
│   ├── export_repo_artifacts.py       # Export raw tables/traces & run secret scan
│   └── paths.py                       # Standalone & monorepo path resolver
├── tests/
│   └── test_core.py                   # Offline pytest unit tests for verifier & simulator
├── docs/
│   └── BENCHMARK_SPEC.md              # Benchmark schema, simulator protocol, audit & revision logs
└── results/
    ├── tables/
    │   ├── suite_overview.csv         # 20-row flat overview across all complete 50-task suites
    │   └── per_task_matrix.csv        # 50-row per-task pass/ask/recall/overask matrix
    ├── eval_tables/                   # All 20 complete suites: summary.json + 50-row results.csv
    ├── traces/                        # Full result.json + trace.json for 18 sampled tasks (720 files)
    ├── upstream_audit/audit_79.json   # Raw 79-task upstream KramaBench audit output
    └── ci_oracle_report.json          # 50/50 isolated TaskSandbox Oracle verification log
```

---

## 4. Quickstart & Reproduction

### 1. Environment & Data Lake Setup
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# Sparse-checkout upstream KramaBench data/ (~638 MB) into ./data/kramabench/
python scripts/setup_data.py
```

### 2. Offline Tests & 50-Task Oracle CI (No API Key Required)
```bash
pytest tests/test_core.py -v
python scripts/verify_ci.py
```

### 3. Run Model Evaluations
```bash
cp .env.example .env
# Fill in OPENLUX_API_KEY and OPENLUX_BASE_URL in .env (gitignored)

# Main 3 modes (no_ask, interactive, full_spec)
python harness/runner.py --mode all --model qwen3.8-flash --router-model qwen3.8-flash --run-tag main_v1 --tasks all --workers 6 --wall-timeout 600 --resume

# Proactive two-phase prompting ablation
python scripts/run_proactive_ablation.py --model qwen3.8-flash --router-model qwen3.8-flash --run-tag ablation_proactive_v1 --workers 6 --wall-timeout 600 --resume

# Re-export tracked tables and verify zero secrets
python scripts/export_repo_artifacts.py
```

With the original per-episode files under `results/evals/`, `--resume` re-scores reusable submissions with the current verifier. It retries episodes without a reusable submission, including submissions beyond the requested wall budget and records containing legacy clarification-router errors. Keep the original run configuration when resuming.

The current summaries keep the all-task pass rate and report clarification-router failures and the pass rate excluding those failures. Clarification metrics use episodes without router failures.

### Docker
```bash
docker build -t lakeclarify-50 .
docker run --rm lakeclarify-50
```
