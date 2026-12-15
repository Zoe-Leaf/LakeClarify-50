# LakeClarify-50 Technical Specification

Objective reference documenting the task schema, disambiguation taxonomy, User Simulator protocol, evaluation harness, upstream KramaBench audit, and CI verification.

---

## 1. Task Taxonomy & Composition

Grounded on the 6 heterogeneous data lakes of **KramaBench** (`mitdbg/Kramabench`), `LakeClarify-50` consists of **50 tasks** (`benchmark/tasks/<domain>/<task_id>.json`) and **50 standalone verified Oracle scripts** (`benchmark/oracles/<task_id>.py`), frozen with SHA-256 checksums in `benchmark/tasks/manifest.json`.

### Dataset Distribution

| Dimension | Breakdown |
|---|---|
| **Domains (6)** | `legal` (13), `environment` (11), `wildfire` (9), `archeology` (8), `biomedical` (6), `astronomy` (3) — Total: 50 |
| **Archetypes (3)** | `type_c_conflict` (22), `type_u_preference` (18), `type_e_only` (10 zero-ask controls with workspace `notes/`) |
| **Difficulty** | `medium` (30), `hard` (20) |
| **Criteria Origin** | 19 counterfactual / fresh-criteria tasks (recomputed answers) · 31 verified base-criteria tasks |
| **Answer Types (4)** | `numeric_exact` (30), `string_exact` (9), `list_exact` (6), `numeric_tol` (5) |
| **Disambiguation Slots (126)** | `USER_ONLY` (43), `CONFLICT_CONFIRM` (23) [66 required slots across 40 ambiguous tasks] + `ENV_RESOLVABLE` (60 trap slots) |

### Slot & Archetype Definitions

1. **Environment-Resolvable (`ENV_RESOLVABLE`, Type E)**: Information already present in local `data/` files or workspace `notes/` (filenames, column names, units, written protocols). Marked `required=False`; asking about it counts toward over-asking.
2. **User-Only Preference (`USER_ONLY`, Type U)**: Analytical decisions absent from both the prompt and local files (metric choice, thresholds, cohort rules, reporting unit, rounding precision, tie-breakers). Marked `required=True`.
3. **Environment-Induced Data Conflict (`CONFLICT_CONFIRM`, Type C)**: Concrete anomalies embedded in the data lake (e.g., `'3 or 4'` rank strings, `<`/`>` censored tags, conflicting agencies, timestamp offsets, separate HTML tables). Marked `required=True`; unlocked only when the agent cites concrete data evidence.

- **`type_c_conflict` (22 tasks)**: Contains at least one `CONFLICT_CONFIRM` slot (often alongside `USER_ONLY` and `ENV_RESOLVABLE` slots).
- **`type_u_preference` (18 tasks)**: Contains `USER_ONLY` required slots (plus `ENV_RESOLVABLE` traps), no data-conflict slot.
- **`type_e_only` (10 tasks)**: Zero required slots (`required=True` count = 0); all necessary rules are written in workspace `notes/*.md`.

---

## 2. Two-Stage 4-Action Anti-Leakage User Simulator (`simulator/user_simulator.py`)

### Stage 1: LLM Semantic Router
- **Inputs**: Only `ambiguous_prompt`, slot metadata (`slot_id`, `slot_type`, `topic`, `trigger_hint`), and the agent's `ask_user(question)`.
- **Information Barrier**: Never sees `answer`, `oracle_script`, `full_spec_prompt`, or `user_reply`.
- **Actions** (up to 5 atomic sub-questions per turn, max 5 turns per episode):
  1. `USER_ONLY(slot_id)`: Matches a `USER_ONLY` slot.
  2. `CONFLICT_CONFIRM(slot_id)`: Matches a `CONFLICT_CONFIRM` slot **only if** the agent names the concrete anomaly specified in `trigger_hint`; otherwise rejected as `UNA(missing_conflict_evidence)`.
  3. `ENV_RESOLVABLE(slot_id | "env_generic")`: Penalized over-asking on locally inspectable information.
  4. `UNA(reason)`: Broad fishing (`broad_fishing`), missing conflict evidence (`missing_conflict_evidence`), or off-scope questions.

### Stage 2: Deterministic Template Renderer
- Pure Python lookup mapping matched `slot_id` to its pre-authored `user_reply` (or fixed refusal strings for `ENV_RESOLVABLE` / `UNA`).
- No generative LLM is invoked for the user reply text, preventing unasked-slot or answer leakage.

---

## 3. Execution Sandbox, Modes & Logged Metrics (`harness/`)

- **Sandbox (`harness/sandbox.py`)**: Isolated temporary directory per episode mounting read-only `data/` (task domain only) and optional `notes/`. Tools: `list_files`, `read_file`, `run_python` (90s subprocess timeout), `ask_user` (interactive modes only), `submit_answer`.
- **Agent Loop (`harness/agent.py`)**: Max 25 steps, 600s wall-clock timeout, no `max_tokens` cap.
- **Modes**: `no_ask`, `interactive`, `interactive_proactive` (`scripts/run_proactive_ablation.py`), `full_spec`.
- **Verifier (`benchmark/verifier.py`)**: Deterministic exact match, unordered/ordered list match, and numeric tolerance with relative-tolerance guard for scientific-notation targets (`abs(target) < 1e-3`).
- **Logged Per-Suite Metrics (`harness/metrics.py`)**:
  - `pass_rate` (All-50, Ambig-40, by archetype, by domain, counterfactual vs. verified base)
  - `macro_user_info_recall`, `micro_question_precision`, `micro_over_asking_rate`, `micro_una_rate`, `avg_ask_turns`
  - `premature_ask_rate` (calling `ask_user` before any `list_files`/`read_file`/`run_python` step)
  - `e_only_zero_ask_rate`, `e_only_zero_ask_pass_rate`, `clarification_to_code_disconnect_rate`
  - Failure categories (`F1_under_asking_blind_guess`, `F2_incomplete_clarification`, `F3_clarification_to_code_disconnect`, `F3_execution_or_format_error`, `F4_over_ask_budget_exhausted`, `F5_runtime_or_budget_failure`).

---

## 4. Upstream KramaBench Audit (`results/upstream_audit/audit_79.json`)

Running `scripts/audit_upstream.py` across all **79** non-binary, non-exotic deterministic KramaBench reference solutions under Python 3.11 + `pandas 3.1.2` yielded **52/79 matches** and **27/79 failures**:

- **Missing files / broken relative paths**: `astronomy-easy-1/2`, `archeology-hard-2`, `environment-hard-17` (`2016` vs. `2006` typo), and tasks referencing missing CSVs (`noaa_wildfires_sylvia.csv`, `ZHVI.csv`).
- **Algorithmic / column-pairing issues**: `archeology-hard-1` (unstable quicksort tie order on rounded `Age_ky.1`), `archeology-hard-2` (pairing wet-dry index with `Age_ky.1` instead of `Age_ky.3` and treating trailing `NaN`s as 0).
- **Censored values ignored**: `environment-hard-8`, `environment-hard-10` (omitted `<`/`>` `Tag` column handling).
- **Threshold / output mismatches**: `wildfire-easy-9` (`<30%` vs. `<=30%` mismatch), missing `print()` calls (`wildfire-hard-11`).
- **Pandas 3 compatibility errors**: `pd.read_html` string literal usage, mixed `str`/`float` sorting, `groupby.mean([col])`, deprecated `inplace` sorting (`environment-hard-8/9/10`, `legal-hard-1/14/29`, `wildfire-hard-14`).

All 50 `LakeClarify-50` tasks exclude tasks with missing upstream data and use clean, standalone Oracle scripts verified under Python 3.11 + `pandas 3.1.2`.

---

## 5. CI Verification & Revision Log (`v1.0 -> v1.1`)

- **3-Gate CI (`scripts/verify_ci.py`, output in `results/ci_oracle_report.json`)**:
  1. Schema & anti-leakage static check (`50/50 PASS`).
  2. Negative sentinel check (`""` and `"__IMPOSSIBLE_WRONG_SENTINEL__"` rejected on `50/50`).
  3. Isolated `TaskSandbox` Oracle execution (`50/50 PASS`, runtime `0.06s–2.91s`).
- **Offline Unit Tests (`tests/test_core.py`)**: Verifier numeric/list/scientific-notation tests and Two-Stage User Simulator anti-leakage routing tests (`2/2 PASS`).
- **Audit Revisions (`v1.0 -> v1.1`)**:
  - `lc-legal-01`: Added explicit exclusion of the separate Puerto Rico HTML table into `c2` (preventing San Juan `>1M` from shifting the mean from `12964.8727` to `12751.9643`) and removed the HTML table caption from `e1`.
  - `lc-astro-03`: Added 12-day timestamp offset disambiguation between `initial_states.csv` and `Sat_Density` CSVs into `c1` and removed the `File ID` join key from `e1`.
  - Minor slot/prompt wording cleanups on `lc-arch-02/03/05`, `lc-env-08`, `lc-legal-10/12`, followed by full 50/50 CI re-verification.
