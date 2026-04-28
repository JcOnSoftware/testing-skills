"""Test prompts. Each prompt targets exactly ONE skill.

The point of using single-skill prompts is to make the token math obvious:
- Without skills: every prompt pays for ALL three skills' instructions in the
  system prompt, even though only one is needed.
- With skills: only the matched skill is loaded into context.
"""

PROMPTS: list[tuple[str, str]] = [
    (
        "date-formatter",
        "Format the timestamp 2026-04-28T12:00:00Z in three styles: iso8601, rfc2822, and human-es. Show only those three.",
    ),
    (
        "report-writer",
        "Write a structured report on the benefits of unit testing in software engineering. Target a senior engineering audience.",
    ),
    (
        "arxiv-search",
        "Find papers on transformer attention mechanisms. Limit to 4 results.",
    ),
]
