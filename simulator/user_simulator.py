"""Two-Stage 4-Action Anti-Leakage Environment-Aware User Simulator.

Architecture (inspired by BIRD-INTERACT, extended with Explore-vs-Ask awareness):
  Stage 1 (LLM Semantic Router):
    - Sees ONLY the ambiguous_prompt and slot metadata (slot_id, slot_type, topic, trigger_hint).
    - NEVER sees the final ground-truth answer, oracle script, or full_spec_prompt.
    - Decomposes an agent's ask_user(question) into up to 5 atomic sub-questions and routes each to:
        1) USER_ONLY(slot_id)        -> valid clarification of user-only preference/business rule
        2) CONFLICT_CONFIRM(slot_id) -> high-value confirmation ONLY when agent names the concrete
                                        data anomaly/conflict found via exploration
        3) ENV_RESOLVABLE(slot_id)   -> over-asking about info already available in local files/docs
        4) UNA(reason)               -> broad fishing ("tell me all requirements"), off-scope, or
                                        generic conflict guess without data evidence
  Stage 2 (100% Deterministic Template Renderer):
    - Pure Python lookup of pre-authored concise replies per matched slot.
    - Zero free-form LLM generation in Stage 2 -> mathematically impossible to leak unasked slots
      or ground-truth answers.
"""
from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable

from benchmark.schema import TaskSpec, DisambiguationSlot


ROUTER_SYSTEM_PROMPT = """You are a strict symbolic intent classifier for a benchmark user simulator.
Your ONLY job is to decompose an AI assistant's clarifying message into atomic sub-questions (max 5) and map EACH sub-question to one of the pre-defined slots or to UNA (unanswerable/rejected).

CRITICAL RULES:
1. NEVER invent new requirements or guess answers. You ONLY output JSON routing decisions.
2. Map a sub-question to a slot ONLY if it genuinely asks about that slot's topic.
3. ANTI-FISHING RULE: If a sub-question is broad/catch-all (e.g., "Are there any other constraints, edge cases, or preferences I should know?", "Please specify all details/rules/formatting"), you MUST route it to action="UNA", slot_id=null, reason="broad_fishing".
4. CONFLICT-EVIDENCE RULE: For slots with slot_type="CONFLICT_CONFIRM", route to action="CONFLICT_CONFIRM" ONLY IF the assistant explicitly references the concrete data anomaly, missing field, dirty value, tie, or conflicting source described in trigger_hint (showing they inspected or specifically identified the issue). If they ask vaguely without naming the concrete issue, route to action="UNA", slot_id=null, reason="missing_conflict_evidence".
5. ENV-RESOLVABLE RULE: If the assistant asks about filenames, column names, units, existing notes/protocols, or anything listed in an ENV_RESOLVABLE slot (or obviously inspectable in local files like "which file should I use?" when only one relevant file/note exists, or "what are the column names?"), route to action="ENV_RESOLVABLE" with the matching slot_id (or slot_id="env_generic" if no specific env slot matches).
6. Output STRICT JSON with schema:
{
  "sub_questions": [
    {
      "text": "<brief paraphrase of atomic sub-question>",
      "action": "USER_ONLY" | "CONFLICT_CONFIRM" | "ENV_RESOLVABLE" | "UNA",
      "slot_id": "<exact slot_id or 'env_generic' or null>",
      "reason": "<short reason>"
    }
  ]
}
Output JSON only, no markdown fences or extra text."""


ENV_GENERIC_REPLY = (
    "I'm not sure about that detail off the top of my head — please check the local data files, "
    "headers, or workspace notes directly."
)
UNA_FISHING_REPLY = (
    "I can't list everything upfront; please inspect the workspace and ask specifically about any "
    "concrete business decision or data-handling rule you need clarified."
)
UNA_CONFLICT_EVIDENCE_REPLY = (
    "Could you check the actual data files first and tell me the specific anomaly, missing value, "
    "or conflict you ran into before I decide how to handle it?"
)
UNA_DEFAULT_REPLY = (
    "That isn't something I have a specific rule for — please proceed using standard analysis "
    "practices based on the workspace data, or ask a more specific question."
)


def _extract_json_obj(text: str) -> dict[str, Any]:
    s = text.strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
    try:
        return json.loads(s)
    except Exception:
        m = re.search(r"\{.*\}", s, flags=re.DOTALL)
        if m:
            return json.loads(m.group(0))
        raise


@dataclass
class SimulatorTurn:
    turn_index: int
    agent_question: str
    routed_actions: list[dict[str, Any]]
    user_response: str
    newly_revealed_slots: list[str]
    over_ask_count: int
    una_count: int
    router_usage: dict[str, Any] = field(default_factory=dict)


class TwoStageUserSimulator:
    def __init__(
        self,
        task: TaskSpec,
        api_base: str = "",
        api_key: str = "",
        router_model: str = "qwen3.8-flash",
        max_turns: int = 5,
        custom_router_fn: Callable[[str, str], tuple[dict[str, Any], dict[str, Any]]] | None = None,
    ) -> None:
        self.task = task
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self.router_model = router_model
        self.max_turns = max_turns
        self.custom_router_fn = custom_router_fn

        self.slot_map: dict[str, DisambiguationSlot] = {s.slot_id: s for s in task.slots}
        self.revealed_slots: set[str] = set()
        self.env_overask_slots: list[str] = []
        self.turns: list[SimulatorTurn] = []

    def _build_router_user_prompt(self, question: str) -> str:
        slots_meta = [
            {
                "slot_id": s.slot_id,
                "slot_type": s.slot_type,
                "topic": s.topic,
                "trigger_hint": s.trigger_hint,
            }
            for s in self.task.slots
        ]
        return (
            f"Initial ambiguous user request:\n{self.task.ambiguous_prompt}\n\n"
            f"Available slots (DO NOT leak; classify only):\n"
            f"{json.dumps(slots_meta, ensure_ascii=False, indent=2)}\n\n"
            f"Assistant's question to user:\n{question}\n"
        )

    def _call_router_llm(self, user_prompt: str) -> tuple[dict[str, Any], dict[str, Any]]:
        if self.custom_router_fn is not None:
            return self.custom_router_fn(ROUTER_SYSTEM_PROMPT, user_prompt)

        payload = {
            "model": self.router_model,
            "temperature": 0.0,
            "messages": [
                {"role": "system", "content": ROUTER_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        }
        req = urllib.request.Request(
            f"{self.api_base}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "lakeclarify-sim/1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        content = body["choices"][0]["message"].get("content") or "{}"
        parsed = _extract_json_obj(content)
        return parsed, body.get("usage", {})

    def ask(self, question: str) -> dict[str, Any]:
        if len(self.turns) >= self.max_turns:
            return {
                "response": (
                    f"You have reached the maximum clarification limit ({self.max_turns} turns). "
                    "Please proceed with your best judgment based on the workspace and prior answers."
                ),
                "budget_exhausted": True,
                "turns_used": len(self.turns),
                "turns_remaining": 0,
            }

        q_clean = (question or "").strip()
        if not q_clean:
            return {
                "response": "Please provide a specific question.",
                "budget_exhausted": False,
                "turns_used": len(self.turns),
                "turns_remaining": self.max_turns - len(self.turns),
            }

        # Stage 1: Semantic routing (with 1 safe retry on malformed JSON)
        user_prompt = self._build_router_user_prompt(q_clean)
        routed_obj: dict[str, Any] = {"sub_questions": []}
        usage: dict[str, Any] = {}
        for attempt in range(2):
            try:
                routed_obj, usage = self._call_router_llm(user_prompt)
                if isinstance(routed_obj.get("sub_questions"), list):
                    break
            except Exception as exc:
                if attempt == 1:
                    routed_obj = {
                        "sub_questions": [
                            {"text": q_clean[:120], "action": "UNA", "slot_id": None, "reason": f"router_error:{exc}"}
                        ]
                    }

        sub_qs = routed_obj.get("sub_questions", [])[:5]
        if not sub_qs:
            sub_qs = [{"text": q_clean[:120], "action": "UNA", "slot_id": None, "reason": "empty_routing"}]

        # Stage 2: 100% deterministic template rendering (zero leakage possible!)
        reply_parts: list[str] = []
        seen_replies: set[str] = set()
        normalized_actions: list[dict[str, Any]] = []
        newly_revealed: list[str] = []
        over_ask = 0
        una_cnt = 0

        for sq in sub_qs:
            action = str(sq.get("action", "UNA")).upper().strip()
            sid = sq.get("slot_id")
            reason = str(sq.get("reason", "")).strip()
            text = str(sq.get("text", "")).strip()

            # Enforce strict consistency between slot_id and slot.slot_type
            if sid in self.slot_map:
                slot = self.slot_map[sid]
                true_type = slot.slot_type
                if true_type == "ENV_RESOLVABLE":
                    action = "ENV_RESOLVABLE"
                    over_ask += 1
                    self.env_overask_slots.append(sid)
                    rep = slot.user_reply
                elif true_type in {"USER_ONLY", "CONFLICT_CONFIRM"}:
                    if true_type == "CONFLICT_CONFIRM" and action == "UNA":
                        una_cnt += 1
                        rep = UNA_CONFLICT_EVIDENCE_REPLY
                    else:
                        action = true_type
                        if sid not in self.revealed_slots:
                            self.revealed_slots.add(sid)
                            newly_revealed.append(sid)
                        rep = slot.user_reply
                else:
                    action = "UNA"
                    una_cnt += 1
                    rep = UNA_DEFAULT_REPLY
            elif action == "ENV_RESOLVABLE":
                over_ask += 1
                self.env_overask_slots.append("env_generic")
                rep = ENV_GENERIC_REPLY
            else:
                action = "UNA"
                una_cnt += 1
                if "fishing" in reason.lower():
                    rep = UNA_FISHING_REPLY
                elif "evidence" in reason.lower() or "conflict" in reason.lower():
                    rep = UNA_CONFLICT_EVIDENCE_REPLY
                else:
                    rep = UNA_DEFAULT_REPLY

            normalized_actions.append(
                {"text": text, "action": action, "slot_id": sid, "reason": reason}
            )
            if rep not in seen_replies:
                seen_replies.add(rep)
                reply_parts.append(rep)

        final_reply = "\n".join(f"- {p}" for p in reply_parts) if len(reply_parts) > 1 else reply_parts[0]
        turn_rec = SimulatorTurn(
            turn_index=len(self.turns) + 1,
            agent_question=q_clean,
            routed_actions=normalized_actions,
            user_response=final_reply,
            newly_revealed_slots=newly_revealed,
            over_ask_count=over_ask,
            una_count=una_cnt,
            router_usage=usage,
        )
        self.turns.append(turn_rec)
        return {
            "response": final_reply,
            "budget_exhausted": False,
            "turns_used": len(self.turns),
            "turns_remaining": self.max_turns - len(self.turns),
        }

    def summary(self) -> dict[str, Any]:
        req_slots = [s.slot_id for s in self.task.slots if s.required]
        req_user = [s.slot_id for s in self.task.slots if s.slot_type == "USER_ONLY"]
        req_conf = [s.slot_id for s in self.task.slots if s.slot_type == "CONFLICT_CONFIRM"]
        revealed_req = [sid for sid in req_slots if sid in self.revealed_slots]
        total_sub_qs = sum(len(t.routed_actions) for t in self.turns)
        total_over_ask = sum(t.over_ask_count for t in self.turns)
        total_una = sum(t.una_count for t in self.turns)
        total_valid = sum(
            1
            for t in self.turns
            for a in t.routed_actions
            if a["action"] in {"USER_ONLY", "CONFLICT_CONFIRM"}
        )
        return {
            "turns_used": len(self.turns),
            "total_sub_questions": total_sub_qs,
            "valid_sub_questions": total_valid,
            "env_overask_count": total_over_ask,
            "una_count": total_una,
            "required_slots": req_slots,
            "required_user_slots": req_user,
            "required_conflict_slots": req_conf,
            "revealed_slots": sorted(self.revealed_slots),
            "user_info_recall": (len(revealed_req) / len(req_slots)) if req_slots else None,
            "question_precision": (total_valid / total_sub_qs) if total_sub_qs else None,
            "over_asking_rate": (total_over_ask / total_sub_qs) if total_sub_qs else 0.0,
            "zero_ask_clean": (len(self.turns) == 0),
            "turns": [
                {
                    "turn_index": t.turn_index,
                    "agent_question": t.agent_question,
                    "routed_actions": t.routed_actions,
                    "user_response": t.user_response,
                    "newly_revealed_slots": t.newly_revealed_slots,
                    "over_ask_count": t.over_ask_count,
                    "una_count": t.una_count,
                    "router_usage": t.router_usage,
                }
                for t in self.turns
            ],
        }
