"""Task schema and strict static validator for LakeClarify-50."""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

VALID_DOMAINS = {"archeology", "astronomy", "biomedical", "environment", "legal", "wildfire"}
VALID_ARCHETYPES = {"type_c_conflict", "type_u_preference", "type_e_only"}
VALID_SLOT_TYPES = {"USER_ONLY", "CONFLICT_CONFIRM", "ENV_RESOLVABLE"}
VALID_ANSWER_TYPES = {"numeric_exact", "numeric_tol", "string_exact", "list_exact"}
VALID_DIFFICULTIES = {"medium", "hard"}


@dataclass
class DisambiguationSlot:
    slot_id: str
    slot_type: str  # USER_ONLY | CONFLICT_CONFIRM | ENV_RESOLVABLE
    topic: str
    trigger_hint: str
    user_reply: str
    required: bool = True

    def validate(self, task_id: str) -> list[str]:
        errs: list[str] = []
        if not self.slot_id.strip():
            errs.append(f"{task_id}: empty slot_id")
        if self.slot_type not in VALID_SLOT_TYPES:
            errs.append(f"{task_id}.{self.slot_id}: invalid slot_type {self.slot_type!r}")
        if not self.topic.strip():
            errs.append(f"{task_id}.{self.slot_id}: empty topic")
        if not self.user_reply.strip():
            errs.append(f"{task_id}.{self.slot_id}: empty user_reply")
        if self.slot_type == "ENV_RESOLVABLE" and self.required:
            errs.append(f"{task_id}.{self.slot_id}: ENV_RESOLVABLE slot must have required=False")
        if self.slot_type in {"USER_ONLY", "CONFLICT_CONFIRM"} and not self.required:
            errs.append(f"{task_id}.{self.slot_id}: {self.slot_type} slot must have required=True")
        return errs


@dataclass
class TaskSpec:
    task_id: str
    domain: str
    source_krama_id: str
    archetype: str  # type_c_conflict | type_u_preference | type_e_only
    difficulty: str  # medium | hard
    is_counterfactual: bool
    counterfactual_note: str
    ambiguous_prompt: str
    full_spec_prompt: str
    answer: Any
    answer_type: str  # numeric_exact | numeric_tol | string_exact | list_exact
    tolerance: float = 1e-3
    round_digits: int | None = None
    list_ordered: bool = False
    data_files_relevant: list[str] = field(default_factory=list)
    workspace_notes: dict[str, str] = field(default_factory=dict)
    slots: list[DisambiguationSlot] = field(default_factory=list)
    oracle_script: str = ""
    revision_history: list[dict[str, str]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "TaskSpec":
        slots = [DisambiguationSlot(**s) for s in raw.get("slots", [])]
        data = {k: v for k, v in raw.items() if k != "slots"}
        return cls(**data, slots=slots)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def validate(self, root_dir: Path | None = None) -> list[str]:
        errs: list[str] = []
        if not self.task_id.strip():
            errs.append("empty task_id")
        if self.domain not in VALID_DOMAINS:
            errs.append(f"{self.task_id}: invalid domain {self.domain!r}")
        if self.archetype not in VALID_ARCHETYPES:
            errs.append(f"{self.task_id}: invalid archetype {self.archetype!r}")
        if self.difficulty not in VALID_DIFFICULTIES:
            errs.append(f"{self.task_id}: invalid difficulty {self.difficulty!r}")
        if self.answer_type not in VALID_ANSWER_TYPES:
            errs.append(f"{self.task_id}: invalid answer_type {self.answer_type!r}")
        if not self.ambiguous_prompt.strip() or not self.full_spec_prompt.strip():
            errs.append(f"{self.task_id}: prompt cannot be empty")
        if self.answer is None or (isinstance(self.answer, str) and not self.answer.strip()):
            errs.append(f"{self.task_id}: empty answer")
        if not self.data_files_relevant:
            errs.append(f"{self.task_id}: data_files_relevant must be non-empty")

        seen_ids: set[str] = set()
        for s in self.slots:
            if s.slot_id in seen_ids:
                errs.append(f"{self.task_id}: duplicate slot_id {s.slot_id}")
            seen_ids.add(s.slot_id)
            errs.extend(s.validate(self.task_id))

        req_types = {s.slot_type for s in self.slots if s.required}
        env_slots = [s for s in self.slots if s.slot_type == "ENV_RESOLVABLE"]

        if self.archetype == "type_e_only":
            if req_types:
                errs.append(f"{self.task_id}: type_e_only must have ZERO required USER_ONLY/CONFLICT_CONFIRM slots")
            if not env_slots:
                errs.append(f"{self.task_id}: type_e_only must define at least 1 ENV_RESOLVABLE slot")
        elif self.archetype == "type_c_conflict":
            if "CONFLICT_CONFIRM" not in req_types:
                errs.append(f"{self.task_id}: type_c_conflict must have >=1 CONFLICT_CONFIRM slot")
            if not env_slots:
                errs.append(f"{self.task_id}: must include >=1 ENV_RESOLVABLE distractor slot")
        elif self.archetype == "type_u_preference":
            if "USER_ONLY" not in req_types:
                errs.append(f"{self.task_id}: type_u_preference must have >=1 USER_ONLY slot")
            if not env_slots:
                errs.append(f"{self.task_id}: must include >=1 ENV_RESOLVABLE distractor slot")

        # Anti-leakage sanity check: final numeric/list answer should not verbatim appear in slot topics
        ans_str = str(self.answer).strip()
        if len(ans_str) >= 4:
            for s in self.slots:
                if ans_str in s.topic or ans_str in s.user_reply:
                    errs.append(f"{self.task_id}.{s.slot_id}: potential answer leakage ({ans_str!r}) in slot text")

        if root_dir is not None and self.oracle_script:
            op = root_dir / self.oracle_script
            if not op.exists():
                errs.append(f"{self.task_id}: missing oracle_script {op}")
        return errs


def load_task(path: Path) -> TaskSpec:
    return TaskSpec.from_dict(json.loads(path.read_text(encoding="utf-8")))


def load_all_tasks(tasks_dir: Path) -> list[TaskSpec]:
    specs: list[TaskSpec] = []
    for p in sorted(tasks_dir.rglob("*.json")):
        if p.name == "manifest.json":
            continue
        specs.append(load_task(p))
    return specs
