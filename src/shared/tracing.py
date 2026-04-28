"""Extract a structured, per-turn trace from a LangGraph agent result.

The point: when skills "explodes" the token count, we want to know WHY.
This walks the message list and reports, for every turn:
  - kind (AIMessage / ToolMessage / HumanMessage / SystemMessage)
  - tokens consumed by that turn (only AIMessages have usage_metadata)
  - tool calls issued (name + args)
  - tool result content size and preview
  - cumulative tokens so far

Plus aggregate anomaly detectors:
  - tool-call frequency by name
  - files read more than once (suggests redundant work)
  - paths read outside the expected skills/ tree
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any


@dataclass
class TurnRecord:
    index: int
    kind: str
    input_tokens: int = 0
    output_tokens: int = 0
    cum_input: int = 0
    cum_output: int = 0
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    tool_name: str | None = None
    content_length: int = 0
    content_preview: str = ""

    def as_dict(self) -> dict:
        return {
            "index": self.index,
            "kind": self.kind,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "cum_input": self.cum_input,
            "cum_output": self.cum_output,
            "tool_calls": self.tool_calls,
            "tool_name": self.tool_name,
            "content_length": self.content_length,
            "content_preview": self.content_preview,
        }


@dataclass
class TraceReport:
    turns: list[TurnRecord]
    total_input: int
    total_output: int
    total_tokens: int
    ai_turns: int
    tool_turns: int
    tool_call_frequency: Counter
    files_read: Counter
    redundant_reads: list[str]
    paths_outside_skills: list[str]

    def as_dict(self) -> dict:
        return {
            "totals": {
                "input": self.total_input,
                "output": self.total_output,
                "total": self.total_tokens,
                "ai_turns": self.ai_turns,
                "tool_turns": self.tool_turns,
            },
            "tool_call_frequency": dict(self.tool_call_frequency),
            "files_read": dict(self.files_read),
            "redundant_reads": self.redundant_reads,
            "paths_outside_skills": self.paths_outside_skills,
            "turns": [t.as_dict() for t in self.turns],
        }


def _extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for c in content:
            if isinstance(c, dict):
                parts.append(c.get("text", "") or str(c))
            else:
                parts.append(str(c))
        return "\n".join(parts)
    return str(content) if content is not None else ""


def build_trace(result: dict) -> TraceReport:
    messages = result.get("messages", [])
    turns: list[TurnRecord] = []

    cum_in = 0
    cum_out = 0
    ai_turns = 0
    tool_turns = 0
    tool_freq: Counter = Counter()
    files_read: Counter = Counter()
    paths_outside_skills: list[str] = []

    for i, msg in enumerate(messages):
        kind = msg.__class__.__name__
        usage = getattr(msg, "usage_metadata", None) or {}
        in_tok = int(usage.get("input_tokens", 0) or 0)
        out_tok = int(usage.get("output_tokens", 0) or 0)
        cum_in += in_tok
        cum_out += out_tok

        if in_tok or out_tok:
            ai_turns += 1
        if kind == "ToolMessage":
            tool_turns += 1

        tool_calls_raw = getattr(msg, "tool_calls", None) or []
        tool_calls: list[dict[str, Any]] = []
        for tc in tool_calls_raw:
            name = tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", None)
            args = tc.get("args") if isinstance(tc, dict) else getattr(tc, "args", None)
            tool_calls.append({"name": name, "args": args})
            if name:
                tool_freq[name] += 1
                if isinstance(args, dict):
                    path = args.get("file_path") or args.get("path") or args.get("filename")
                    if isinstance(path, str):
                        files_read[path] += 1
                        if "skills" not in path and not path.startswith("/skills"):
                            paths_outside_skills.append(path)

        content_text = _extract_text(getattr(msg, "content", ""))
        preview = content_text[:200].replace("\n", " ")
        if len(content_text) > 200:
            preview += "..."

        turns.append(
            TurnRecord(
                index=i,
                kind=kind,
                input_tokens=in_tok,
                output_tokens=out_tok,
                cum_input=cum_in,
                cum_output=cum_out,
                tool_calls=tool_calls,
                tool_name=getattr(msg, "name", None),
                content_length=len(content_text),
                content_preview=preview,
            )
        )

    redundant_reads = [path for path, count in files_read.items() if count > 1]

    return TraceReport(
        turns=turns,
        total_input=cum_in,
        total_output=cum_out,
        total_tokens=cum_in + cum_out,
        ai_turns=ai_turns,
        tool_turns=tool_turns,
        tool_call_frequency=tool_freq,
        files_read=files_read,
        redundant_reads=redundant_reads,
        paths_outside_skills=sorted(set(paths_outside_skills)),
    )
