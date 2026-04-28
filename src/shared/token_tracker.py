"""Extract token usage from a LangGraph agent invocation result.

LangChain attaches `usage_metadata` to every AIMessage. Summing across the
message list of a single invoke() gives the total tokens consumed by THAT
turn (including any internal tool calls / reasoning rounds the agent did).
"""

from dataclasses import dataclass


@dataclass
class TokenUsage:
    input_tokens: int
    output_tokens: int
    total_tokens: int
    ai_messages: int

    def as_dict(self) -> dict:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "ai_messages": self.ai_messages,
        }


def extract_usage(result: dict) -> TokenUsage:
    input_tokens = 0
    output_tokens = 0
    ai_messages = 0

    for msg in result.get("messages", []):
        usage = getattr(msg, "usage_metadata", None)
        if not usage:
            continue
        ai_messages += 1
        input_tokens += int(usage.get("input_tokens", 0) or 0)
        output_tokens += int(usage.get("output_tokens", 0) or 0)

    return TokenUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=input_tokens + output_tokens,
        ai_messages=ai_messages,
    )


def final_text(result: dict) -> str:
    """Get the last AI message content as plain text, for display."""
    messages = result.get("messages", [])
    for msg in reversed(messages):
        if getattr(msg, "type", None) == "ai" or msg.__class__.__name__ == "AIMessage":
            content = getattr(msg, "content", "")
            if isinstance(content, list):
                return "\n".join(
                    part.get("text", "") if isinstance(part, dict) else str(part)
                    for part in content
                )
            return str(content)
    return ""
