"""Isolated local workspace sandbox for LakeClarify-50 agents."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from benchmark.schema import TaskSpec


class TaskSandbox:
    """Provides read-only access to the domain data lake + per-task notes and scratch dir."""

    def __init__(
        self,
        task: TaskSpec,
        krama_data_root: Path,
        work_dir: Path,
        python_exe: Path | None = None,
        py_timeout_s: int = 60,
    ) -> None:
        self.task = task
        self.source_data_dir = (krama_data_root / task.domain / "input").resolve()
        self.work_dir = work_dir.resolve()
        self.notes_dir = self.work_dir / "notes"
        self.data_link = self.work_dir / "data"
        self.python_exe = Path(python_exe) if python_exe else Path(sys.executable)
        self.py_timeout_s = py_timeout_s
        self.exploration_log: list[dict[str, Any]] = []

        self._setup()

    def _setup(self) -> None:
        if self.work_dir.exists():
            # Remove junction safely before rmtree so source data is NEVER touched
            if self.data_link.exists() or self.data_link.is_symlink():
                self._remove_junction(self.data_link)
            shutil.rmtree(self.work_dir, ignore_errors=True)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.notes_dir.mkdir(parents=True, exist_ok=True)

        # Write task-specific workspace notes/memos
        for rel_name, content in self.task.workspace_notes.items():
            target = (self.notes_dir / rel_name).resolve()
            if not str(target).startswith(str(self.notes_dir)):
                raise ValueError(f"Unsafe note path: {rel_name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

        # Link read-only domain data lake into work_dir/data
        if os.name == "nt":
            proc = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(self.data_link), str(self.source_data_dir)],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"Failed to create data junction: {proc.stderr or proc.stdout}")
        else:
            os.symlink(self.source_data_dir, self.data_link, target_is_directory=True)

    @staticmethod
    def _remove_junction(path: Path) -> None:
        if os.name == "nt":
            subprocess.run(["cmd", "/c", "rmdir", str(path)], capture_output=True)
        else:
            try:
                path.unlink()
            except FileNotFoundError:
                pass

    def cleanup(self) -> None:
        if self.data_link.exists() or self.data_link.is_symlink():
            self._remove_junction(self.data_link)

    def _resolve_safe(self, rel_path: str) -> Path:
        p_str = (rel_path or ".").strip().replace("\\", "/")
        if p_str.startswith("/workspace/"):
            p_str = p_str[len("/workspace/"):]
        elif p_str == "/workspace":
            p_str = "."
        p_str = p_str.lstrip("/")
        candidate = (self.work_dir / p_str)
        # Allow traversing into data/ junction -> resolves inside source_data_dir
        resolved = candidate.resolve()
        in_work = str(resolved).lower().startswith(str(self.work_dir).lower())
        in_data = str(resolved).lower().startswith(str(self.source_data_dir).lower())
        if not (in_work or in_data):
            raise PermissionError(f"Access outside task workspace denied: {rel_path}")
        return resolved

    def list_files(self, path: str = ".", step: int = 0, max_entries: int = 120) -> str:
        try:
            target = self._resolve_safe(path)
        except PermissionError as e:
            return f"ERROR: {e}"
        if not target.exists():
            return f"ERROR: path does not exist: {path}"
        if target.is_file():
            sz = target.stat().st_size
            self.exploration_log.append({"step": step, "tool": "list_files", "path": path})
            return f"{path} (file, {sz} bytes)"

        entries = sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
        lines: list[str] = []
        for ent in entries[:max_entries]:
            if ent.is_dir():
                try:
                    n_sub = sum(1 for _ in ent.iterdir())
                except Exception:
                    n_sub = -1
                lines.append(f"[DIR]  {ent.name}/ ({n_sub} items)")
            else:
                sz = ent.stat().st_size
                lines.append(f"[FILE] {ent.name} ({sz:,} bytes)")
        if len(entries) > max_entries:
            lines.append(f"... ({len(entries) - max_entries} more entries truncated)")
        if not lines:
            lines.append("(empty directory)")
        self.exploration_log.append({"step": step, "tool": "list_files", "path": path, "count": len(entries)})
        return "\n".join(lines)

    def read_file(self, path: str, start_line: int = 1, max_lines: int = 120, step: int = 0) -> str:
        try:
            target = self._resolve_safe(path)
        except PermissionError as e:
            return f"ERROR: {e}"
        if not target.exists():
            return f"ERROR: file does not exist: {path}"
        if target.is_dir():
            return f"ERROR: {path} is a directory; use list_files instead."

        ext = target.suffix.lower()
        if ext in {".xlsx", ".xls", ".gpkg", ".npz", ".parquet", ".pdf", ".png", ".jpg"}:
            self.exploration_log.append({"step": step, "tool": "read_file", "path": path, "binary": True})
            return (
                f"INFO: {path} is a binary/structured file ({ext}, {target.stat().st_size:,} bytes). "
                "Use run_python (e.g., pandas/openpyxl/geopandas) to inspect its sheets, columns, and rows."
            )

        start = max(1, int(start_line))
        limit = max(1, min(int(max_lines), 250))
        out_lines: list[str] = []
        total_lines = 0
        with target.open("r", encoding="utf-8", errors="replace") as f:
            for idx, line in enumerate(f, start=1):
                total_lines = idx
                if start <= idx < start + limit:
                    out_lines.append(f"{idx}: {line.rstrip()}")
                elif idx >= start + limit:
                    # Keep counting up to reasonable bound
                    if idx > start + limit + 5000:
                        total_lines = -1
                        break

        text = "\n".join(out_lines)
        if len(text) > 12000:
            text = text[:12000] + "\n... [output truncated at 12,000 chars]"
        header = f"--- {path} (lines {start}-{start + len(out_lines) - 1}, total={'5000+' if total_lines == -1 else total_lines}) ---"
        self.exploration_log.append({"step": step, "tool": "read_file", "path": path})
        return f"{header}\n{text}"

    def run_python(self, code: str, step: int = 0, *, timeout_s: float | None = None) -> str:
        if not (code or "").strip():
            return "ERROR: empty Python code."

        # Basic safety guard against deleting/modifying read-only source data
        if re.search(r"\b(rmtree|unlink|remove)\b", code) and "data" in code:
            return "ERROR: modifying or deleting files in data/ is prohibited."

        script_path = self.work_dir / f"_agent_step_{step:02d}.py"
        script_path.write_text(code, encoding="utf-8")

        env = os.environ.copy()
        env["DATA_DIR"] = str(self.data_link)
        env["NOTES_DIR"] = str(self.notes_dir)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"

        timeout = self.py_timeout_s if timeout_s is None else min(self.py_timeout_s, timeout_s)
        t0 = time.time()
        try:
            proc = subprocess.run(
                [str(self.python_exe), "-X", "utf8", str(script_path)],
                cwd=str(self.work_dir),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            dt = round(time.time() - t0, 2)
            stdout = (proc.stdout or "").strip()
            stderr = (proc.stderr or "").strip()
            if len(stdout) > 8000:
                stdout = stdout[:4000] + "\n... [stdout middle truncated] ...\n" + stdout[-3500:]
            if len(stderr) > 4000:
                stderr = stderr[:1500] + "\n... [stderr middle truncated] ...\n" + stderr[-2000:]
            self.exploration_log.append({
                "step": step,
                "tool": "run_python",
                "code_snippet": code[:500],
                "returncode": proc.returncode,
                "runtime_s": dt,
            })
            parts = [f"exit_code={proc.returncode} ({dt}s)"]
            if stdout:
                parts.append(f"STDOUT:\n{stdout}")
            if stderr:
                parts.append(f"STDERR:\n{stderr}")
            if not stdout and not stderr:
                parts.append("(no output)")
            return "\n".join(parts)
        except subprocess.TimeoutExpired:
            self.exploration_log.append({
                "step": step,
                "tool": "run_python",
                "code_snippet": code[:500],
                "returncode": -1,
                "timeout": True,
            })
            return f"ERROR: Python execution timed out after {timeout:.2f}s."
