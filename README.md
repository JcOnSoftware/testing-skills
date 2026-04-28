# testing-skills

A small Python demo that compares **two ways of giving an LLM agent multiple capabilities**:

1. **`without_skills.py`** — naive baseline. Stuff every capability's instructions into one fat system prompt. The model sees ALL of them on every call.
2. **`with_skills.py`** — uses [LangChain DeepAgents skills](https://docs.langchain.com/oss/python/deepagents/skills). The main agent delegates work to a `general-purpose` subagent via the `task` tool; that subagent loads only the relevant `SKILL.md` (progressive disclosure) inside its own isolated context.

The same three prompts run through both implementations. We measure tokens per call and print a side-by-side table.

## What you should learn from this demo

This demo will surprise you. **Skills do not magically reduce tokens.** What they actually do, and what this demo is here to make visible:

1. **Skills are loaded by SUBAGENTS, not the main agent.** In deepagents, the main agent uses the `task` tool to delegate to a `general-purpose` subagent; that subagent reads the matching `SKILL.md` in an isolated context. Token cost = main-agent overhead + subagent invocation. For a single short query, that almost always **costs more** than a direct LLM call with a fat system prompt.
2. **The benefit of skills is architectural, not raw tokens.** The win is: the main agent's context stays small regardless of how many skills exist; each subagent gets focused instructions, not a kitchen-sink prompt; and you can add/remove skills without rewriting the system prompt.
3. **The "system prompt scales linearly with capabilities" argument is real but slow.** With 3 skills the baseline is fine. With 30 skills the baseline pays 30× the per-call instruction cost; skills stay constant. Past some break-even point, skills win on raw tokens too — but you have to actually be at scale.
4. **Tooling can hurt you.** When the main agent has filesystem write tools, it tends to invent work for itself ("let me save this report to disk") which inflates the loop with retries on errors. The `with_skills.py` system prompt firmly forbids those calls. Keep your agent's toolbelt narrow.

If you want to see the raw evidence of point 4, run `uv run python -m src.diagnose report-writer` and look at the per-turn breakdown.

## Project layout

```
testing-skills/
├── pyproject.toml          # uv-managed project
├── env.sample              # copy to .env and fill in your OpenAI key
├── skills/
│   ├── date-formatter/SKILL.md
│   ├── report-writer/SKILL.md
│   └── arxiv-search/SKILL.md
├── src/
│   ├── shared/
│   │   ├── prompts.py          # the 3 test prompts
│   │   ├── instructions.py     # builds the fat system prompt for the baseline
│   │   ├── token_tracker.py    # extracts usage from agent results
│   │   ├── tracing.py          # per-turn breakdown for diagnostics
│   │   ├── bootstrap.py        # loads .env, validates the API key
│   │   └── paths.py
│   ├── without_skills.py       # baseline runner
│   ├── with_skills.py          # skills-enabled runner
│   ├── cli.py                  # interactive menu (recommended entry point)
│   ├── compare.py              # batch: run all 3 prompts both ways
│   └── diagnose.py             # single-prompt deep trace (debugging)
└── results/                    # auto-saved JSON of each run/trace
```

## Setup

```bash
# 1) install dependencies
uv sync

# 2) copy the sample env and fill in your OpenAI key
cp env.sample .env
# then edit .env

# 3a) interactive mode (recommended) — pick prompts from a menu or type your own
uv run python -m src.cli

# 3b) batch mode — runs all 3 prompts and prints the totals table
uv run python -m src.compare

# 3c) diagnostic mode — run ONE prompt and dump the agent's full per-turn trace
uv run python -m src.diagnose report-writer
```

By default the demo uses `gpt-4o-mini` — cheap and fast. Override via `OPENAI_MODEL` in `.env`.

## Interactive mode

`src.cli` gives you a menu:

```
Suggested prompts:
  [1] date-formatter   Format the timestamp 2026-04-28T12:00:00Z in three styles...
  [2] report-writer    Write a structured report on the benefits of unit testing...
  [3] arxiv-search     Find papers on transformer attention mechanisms...
  [4] Run ALL and show totals
  [5] Enter your own prompt
  [q] Quit
```

For every choice it runs BOTH approaches against the same prompt and shows a token comparison table plus (optionally) both answers. Option **[5]** lets you type any prompt — useful for asking something OUTSIDE the three skills and watching how each agent reacts.

## Running each side independently

```bash
uv run python -m src.without_skills    # baseline only
uv run python -m src.with_skills       # skills version only
```

## Diagnostic mode

`src.diagnose <label-or-prompt>` runs ONE prompt through the skills agent and prints a turn-by-turn table: every AI message with its token cost, every tool call with its arguments, every tool result with its size. Plus aggregate stats: tool-call frequency, files touched (and which were re-read), and anomalies like reads outside `skills/`.

Use it when you see suspicious token counts. It saved this project from a misleading benchmark — see "What the diagnostics found" below.

## Findings from diagnostics

When this demo first ran, the skills version cost **14×** more tokens than the baseline on `report-writer` (49,382 vs 3,525). Running `src.diagnose report-writer` revealed three real issues — none of which had to do with skills being inherently expensive:

1. **The main agent guessed the wrong `subagent_type`.** It tried `task(subagent_type="report-writer")` (the skill name) and got an error back. Wasted ~6,000 tokens on the failed call before it figured out to use `"general-purpose"`. Fix: make the system prompt explicit.
2. **The main agent invented filesystem work.** With `FilesystemBackend` exposing `write_file`, the agent decided to save the report to `/structured_unit_testing_report.md` (an absolute path). With `virtual_mode=False`, that resolved to the literal system root — read-only — so it failed. The agent retried 4 times with slightly different paths, **each retry carrying the full report content (~600 tokens) into the chat history** before giving up. ~30,000 tokens lost. Fix: forbid `write_file` in the system prompt; switch to `virtual_mode=True` so absolute paths get sandboxed inside `root_dir`.
3. **The actual skill work happens inside an isolated subagent.** The main-agent trace never shows `read_file('/skills/.../SKILL.md')` because that read happens inside the subagent's separate context, which our trace doesn't capture. So the token count we measure is **everything the main agent paid PLUS the subagent's full cost**.

After fixes (1) and (2), the skills version is far cheaper than 14×, but you should still expect it to use **more** tokens than the baseline for a single short query. That's by design — see point 1 in "What you should learn".

## Troubleshooting

**`OpenAIError: api_key must be set`**
Your `.env` is missing or still has the placeholder. Edit `.env` and put a real key starting with `sk-`. The bootstrap module checks for the placeholder explicitly and prints a clear message.

**`ModuleNotFoundError: No module named 'src'`**
You ran `python src/compare.py` (script-style). Use `python -m src.compare` instead — the demo uses package-relative imports.

**`.env` exists but key isn't picked up**
The bootstrap loads `.env` from the PROJECT ROOT (next to `pyproject.toml`), not your current working directory. Make sure `.env` lives there. Quotes around the key are stripped automatically.

**Want to see the raw comparison data?**
`compare.py` saves a JSON snapshot per run under `results/run-<timestamp>.json`. `diagnose.py` saves per-turn traces as `results/trace-<label>-<timestamp>.json`.

## Where to look next

- The frontmatter `description` field is the make-or-break detail. Bad descriptions cause wrong skills to load (or none). Read the doc on writing good skill descriptions.
- Custom subagents: instead of always using `general-purpose`, you can register named subagents with their own skill subsets. See `subagents=` in `create_deep_agent()`.
- Permissions: the `permissions=` parameter on `create_deep_agent()` lets you restrict what filesystem operations the agent can do. Tighter than relying on a system prompt.
- Skills can be SHARED across agents and across projects via the [Agent Skills specification](https://agentskills.io/specification).
- For LangChain-specific subagent / backend behavior, see [the official docs](https://docs.langchain.com/oss/python/deepagents/skills).
