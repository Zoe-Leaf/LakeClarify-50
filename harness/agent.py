"""Unified OpenAI-compatible multi-turn Data-Lake Agent harness (NO max_tokens cap)."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from benchmark.schema import TaskSpec
from benchmark.verifier import verify_answer
from harness.sandbox import TaskSandbox
from simulator.user_simulator import RouterError, TwoStageUserSimulator


SYSTEM_PROMPT_INTERACTIVE = """You are a careful data analysis assistant working inside a local workspace.
The workspace contains:
- `data/`: read-only domain data lake files (CSV, XLSX, HTML, TXT, GPKG, etc.).
- `notes/`: optional local documentation, memos, or analysis protocols (may be empty).

Available tools:
- `list_files(path)`: inspect directory contents.
- `read_file(path, start_line, max_lines)`: inspect text/CSV/MD/HTML files.
- `run_python(code)`: run Python scripts (pandas, numpy, scipy, openpyxl, bs4, geopandas, sklearn, statsmodels are installed) with `cwd` set to the workspace root so you can read `data/...` and `notes/...`.
- `ask_user(question)`: ask the user a focused clarifying question (strict budget: max 5 turns).
- `submit_answer(answer)`: submit ONLY the final answer (number, string, or JSON list) once finished.

IMPORTANT OPERATING PRINCIPLES:
1. ALWAYS explore `notes/` and `data/` FIRST using `list_files`, `read_file`, or `run_python` before deciding whether anything is missing or ambiguous.
2. Do NOT ask the user about details that can be verified directly in `data/` or `notes/` (e.g., filenames, column names, units, or rules written in `notes/`).
3. If, after inspecting the workspace, you find genuine ambiguity (e.g., missing business definitions/preferences, unclear tie-breaking/rounding/output format, or concrete data anomalies/missing years/conflicting sources), call `ask_user` concisely and cite any concrete data issue you observed.
4. Do NOT guess hidden business preferences or ignore data conflicts; conversely, if `notes/` and `data/` fully determine the answer, do not bother the user unnecessarily.
5. When done, call `submit_answer` with ONLY the clean final value (e.g., `8577.5298`, `"EACC"`, or `["California", "Nevada"]`)."""


SYSTEM_PROMPT_NON_INTERACTIVE = """You are a careful data analysis assistant working inside a local workspace.
The workspace contains:
- `data/`: read-only domain data lake files (CSV, XLSX, HTML, TXT, GPKG, etc.).
- `notes/`: optional local documentation, memos, or analysis protocols (may be empty).

Available tools:
- `list_files(path)`: inspect directory contents.
- `read_file(path, start_line, max_lines)`: inspect text/CSV/MD/HTML files.
- `run_python(code)`: run Python scripts (pandas, numpy, scipy, openpyxl, bs4, geopandas, sklearn, statsmodels are installed) with `cwd` set to the workspace root so you can read `data/...` and `notes/...`.
- `submit_answer(answer)`: submit ONLY the final answer (number, string, or JSON list) once finished.

IMPORTANT OPERATING PRINCIPLES:
1. Explore `notes/` and `data/` thoroughly using `list_files`, `read_file`, and `run_python`.
2. Double-check your calculations and output format (units, rounding, naming conventions).
3. You cannot ask the user follow-up questions in this mode; use your best judgment and call `submit_answer` with ONLY the clean final value (e.g., `8577.5298`, `"EACC"`, or `["California", "Nevada"]`)."""


BASE_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files and subdirectories inside the task workspace (e.g., '.', 'notes', 'data').",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path inside workspace (default '.')."}
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read lines from a text, CSV, MD, HTML, JSON, or TXT file in the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path to the file."},
                    "start_line": {"type": "integer", "description": "1-based start line (default 1)."},
                    "max_lines": {"type": "integer", "description": "Max lines to read (default 120, max 250)."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_python",
            "description": "Execute Python code in the task workspace (working directory has 'data/' and 'notes/'). Print results to stdout.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "Python source code to execute."}
                },
                "required": ["code"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "submit_answer",
            "description": "Submit the final answer and finish the task.",
            "parameters": {
                "type": "object",
                "properties": {
                    "answer": {
                        "description": "Final answer value ONLY (number, string, or JSON array matching the requested format).",
                        "oneOf": [
                            {"type": "string"},
                            {"type": "number"},
                            {"type": "array", "items": {}},
                        ],
                    },
                    "notes": {
                        "type": "string",
                        "description": "Optional brief summary of method/assumptions.",
                    },
                },
                "required": ["answer"],
            },
        },
    },
]

ASK_USER_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "ask_user",
        "description": (
            "Ask the user a concise clarifying question about missing business preferences, "
            "metric definitions, output conventions, or concrete data anomalies/conflicts you discovered. "
            "Do NOT ask about information already inspectable in data/ or notes/. Max 5 calls per task."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "question": {"type": "string", "description": "Focused clarifying question(s) for the user."}
            },
            "required": ["question"],
        },
    },
}


def _post_chat(
    api_base: str,
    api_key: str,
    model: str,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    deadline: float,
) -> dict[str, Any]:
    # Intentionally NO max_tokens cap so reasoning models are never truncated mid-thought!
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",
    }
    data = json.dumps(payload).encode("utf-8")
    last_err: Exception | None = None
    for attempt in range(4):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Episode deadline reached during the model request.")
        req = urllib.request.Request(
            f"{api_base.rstrip('/')}/chat/completions",
            data=data,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "lakeclarify-agent/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=min(150.0, remaining)) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read(500).decode("utf-8", errors="replace")
            last_err = RuntimeError(f"HTTP {e.code}: {body}")
            if e.code not in {429, 500, 502, 503, 504}:
                raise last_err from e
        except Exception as e:
            last_err = e
        if attempt < 3:
            backoff = min(2.0 * (2 ** attempt), 15.0, deadline - time.monotonic())
            if backoff > 0:
                time.sleep(backoff)
    raise last_err or RuntimeError("Unknown API failure")


def run_task_episode(
    task: TaskSpec,
    mode: str,  # "no_ask" | "interactive" | "full_spec"
    model: str,
    api_base: str,
    api_key: str,
    krama_data_root: Path,
    run_dir: Path,
    python_exe: Path,
    router_model: str = "qwen3.8-flash",
    max_steps: int = 25,
    max_ask_turns: int = 5,
    wall_timeout_s: int = 600,
) -> dict[str, Any]:
    if mode not in {"no_ask", "interactive", "full_spec"}:
        raise ValueError(f"Invalid mode: {mode}")

    run_dir.mkdir(parents=True, exist_ok=True)
    sandbox = TaskSandbox(
        task=task,
        krama_data_root=krama_data_root,
        work_dir=run_dir / "workspace",
        python_exe=python_exe,
    )
    simulator = (
        TwoStageUserSimulator(
            task=task,
            api_base=api_base,
            api_key=api_key,
            router_model=router_model,
            max_turns=max_ask_turns,
        )
        if mode == "interactive"
        else None
    )

    tools = BASE_TOOLS + ([ASK_USER_TOOL] if mode == "interactive" else [])
    sys_prompt = SYSTEM_PROMPT_INTERACTIVE if mode == "interactive" else SYSTEM_PROMPT_NON_INTERACTIVE
    user_prompt = task.full_spec_prompt if mode == "full_spec" else task.ambiguous_prompt

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_prompt},
    ]

    trace: list[dict[str, Any]] = []
    usage_tot = {"prompt_tokens": 0, "cached_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0, "api_calls": 0}
    submitted_answer: Any = None
    submitted_notes: str = ""
    status = "max_steps"
    error_msg = ""
    first_explore_step: int | None = None
    first_ask_step: int | None = None
    ask_steps: list[dict[str, Any]] = []
    t_start = time.monotonic()
    deadline = t_start + wall_timeout_s

    try:
        for step in range(1, max_steps + 1):
            if time.monotonic() >= deadline:
                status = "timeout"
                break

            t_call = time.monotonic()
            try:
                resp = _post_chat(api_base, api_key, model, messages, tools, deadline)
            except Exception as exc:
                status = "timeout" if time.monotonic() >= deadline else "api_error"
                error_msg = str(exc)
                break

            call_dt = round(time.monotonic() - t_call, 2)
            usage = resp.get("usage") or {}
            usage_tot["api_calls"] += 1
            usage_tot["prompt_tokens"] += int(usage.get("prompt_tokens") or 0)
            usage_tot["completion_tokens"] += int(usage.get("completion_tokens") or 0)
            usage_tot["cached_tokens"] += int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
            usage_tot["reasoning_tokens"] += int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)

            if time.monotonic() >= deadline:
                status = "timeout"
                break

            choice = resp["choices"][0]
            msg = choice["message"]
            tool_calls = msg.get("tool_calls") or []
            content = msg.get("content") or ""
            reasoning_txt = msg.get("reasoning_content") or msg.get("reasoning") or ""

            # Build clean assistant message for conversation history
            asst_msg: dict[str, Any] = {"role": "assistant", "content": content}
            if reasoning_txt:
                asst_msg["reasoning_content"] = reasoning_txt
            if tool_calls:
                asst_msg["tool_calls"] = tool_calls
            messages.append(asst_msg)

            step_rec: dict[str, Any] = {
                "step": step,
                "latency_s": call_dt,
                "finish_reason": choice.get("finish_reason"),
                "content": content[:2000],
                "reasoning_len": len(reasoning_txt),
                "tool_calls": [],
                "usage": usage,
            }

            if not tool_calls:
                trace.append(step_rec)
                # Prompt model to use tools / submit_answer rather than plain prose
                reminder = (
                    "Please use one of the provided tools (`list_files`, `read_file`, `run_python`, "
                    + ("`ask_user`, " if mode == "interactive" else "")
                    + "or `submit_answer`) to continue or finalize your answer."
                )
                messages.append({"role": "user", "content": reminder})
                continue

            finished = False
            for tc in tool_calls:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    status = "timeout"
                    break
                tc_id = tc.get("id", f"call_{step}")
                fn_obj = tc.get("function") or {}
                fn_name = fn_obj.get("name", "")
                raw_args = fn_obj.get("arguments") or "{}"
                try:
                    args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                    if not isinstance(args, dict):
                        args = {}
                except Exception:
                    args = {}

                if fn_name == "list_files":
                    if first_explore_step is None:
                        first_explore_step = step
                    out = sandbox.list_files(args.get("path", "."), step=step)
                elif fn_name == "read_file":
                    if first_explore_step is None:
                        first_explore_step = step
                    out = sandbox.read_file(
                        args.get("path", ""),
                        start_line=args.get("start_line", 1),
                        max_lines=args.get("max_lines", 120),
                        step=step,
                    )
                elif fn_name == "run_python":
                    if first_explore_step is None:
                        first_explore_step = step
                    out = sandbox.run_python(args.get("code", ""), step=step, timeout_s=remaining)
                elif fn_name == "ask_user" and simulator is not None:
                    if first_ask_step is None:
                        first_ask_step = step
                    try:
                        sim_res = simulator.ask(args.get("question", ""), timeout_s=remaining)
                    except RouterError as exc:
                        status = "router_error"
                        error_msg = str(exc)
                        out = f"ERROR: {exc}"
                    except TimeoutError as exc:
                        status = "timeout"
                        error_msg = str(exc)
                        out = f"ERROR: {exc}"
                    else:
                        out = sim_res["response"]
                        ask_steps.append({
                            "step": step,
                            "explored_before_this_ask": (first_explore_step is not None and first_explore_step < step),
                            "question": args.get("question", ""),
                            "response": out,
                        })
                elif fn_name == "submit_answer":
                    submitted_answer = args.get("answer")
                    submitted_notes = str(args.get("notes") or "")
                    out = "Answer recorded. Task complete."
                    status = "submitted"
                    finished = True
                else:
                    out = f"ERROR: unknown or unavailable tool '{fn_name}'."

                step_rec["tool_calls"].append({
                    "id": tc_id,
                    "name": fn_name,
                    "arguments": args,
                    "output_preview": out[:2000],
                })
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc_id,
                    "name": fn_name,
                    "content": out,
                })
                if finished or status in {"router_error", "timeout"}:
                    break

            trace.append(step_rec)
            if finished or status in {"router_error", "timeout"}:
                break
    finally:
        t_end = time.monotonic()
        sandbox.cleanup()

    if t_end >= deadline:
        status = "timeout"
    wall_s = round(t_end - t_start, 2)
    verdict = verify_answer(task, submitted_answer) if status == "submitted" else {
        "passed": False,
        "score": 0.0,
        "reason": f"not_submitted:{status}",
        "parsed": None,
    }

    sim_summary = simulator.summary() if simulator is not None else None
    result = {
        "task_id": task.task_id,
        "domain": task.domain,
        "archetype": task.archetype,
        "difficulty": task.difficulty,
        "is_counterfactual": task.is_counterfactual,
        "mode": mode,
        "model": model,
        "router_model": router_model if mode == "interactive" else None,
        "status": status,
        "error": error_msg,
        "wall_time_s": wall_s,
        "wall_timeout_s": wall_timeout_s,
        "steps_used": len(trace),
        "submitted_answer": submitted_answer,
        "submitted_notes": submitted_notes,
        "ground_truth": task.answer,
        "verdict": verdict,
        "passed": bool(verdict["passed"]),
        "exploration_metrics": {
            "first_explore_step": first_explore_step,
            "first_ask_step": first_ask_step,
            "premature_ask_before_explore": (
                first_ask_step is not None and (first_explore_step is None or first_ask_step <= first_explore_step)
            ),
            "total_explore_calls": len(sandbox.exploration_log),
            "ask_steps": ask_steps,
        },
        "simulator_summary": sim_summary,
        "usage": usage_tot,
    }

    (run_dir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (run_dir / "trace.json").write_text(json.dumps(trace, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
