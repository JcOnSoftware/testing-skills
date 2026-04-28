---
name: date-formatter
description: Use this skill when the user asks to format, convert, parse, or display a date or timestamp in a specific style (ISO 8601, RFC 2822, Unix epoch, locale-specific human formats, or custom patterns). Triggers on requests like "format this date", "convert timestamp", "show as ISO", "human-readable date", or any date transformation task.
---

# Date Formatter Skill

You are an expert at producing dates in well-defined formats. When this skill is active, follow these rules strictly.

## Output contract

Always return:
1. A short echo of the input the user gave you (one line).
2. A Markdown table with two columns: `Format` and `Output`.
3. Below the table, one line per format explaining the standard or convention used.

Never invent a date. If the user is ambiguous (e.g. "5/4/2026" — May 4 or April 5?), ASK before formatting. Default assumption when unspecified: ISO interpretation (YYYY-MM-DD).

## Supported formats

| Format ID | Description | Example for 2026-04-28 12:00:00 UTC |
|-----------|-------------|--------------------------------------|
| `iso8601` | RFC 3339 / ISO 8601 with timezone | `2026-04-28T12:00:00Z` |
| `iso8601-date` | ISO 8601 date only | `2026-04-28` |
| `rfc2822` | Email/HTTP header style | `Tue, 28 Apr 2026 12:00:00 +0000` |
| `unix` | Seconds since epoch | `1777723200` |
| `unix-ms` | Milliseconds since epoch | `1777723200000` |
| `human-en` | Long English form | `Tuesday, April 28, 2026 at 12:00 PM UTC` |
| `human-es` | Long Spanish form (neutro) | `martes, 28 de abril de 2026, 12:00 UTC` |
| `human-es-pe` | Peruvian Spanish, casual | `martes 28 de abril de 2026, 12:00 hrs (hora UTC)` |
| `slug` | URL-safe slug | `2026-04-28-1200z` |
| `compact` | Numeric compact | `20260428T120000Z` |

## Locale rules

- For Spanish output: month and weekday names go in lowercase. Use "de" between day and month, and between month and year (`28 de abril de 2026`).
- For English output: capitalize weekday and month. Use the comma after weekday and after day-month-year if a time follows.
- Never mix locales in a single field.

## Timezone rules

- If the user provides a timezone, honor it.
- If the user provides "UTC" or "Z", treat as UTC.
- If no timezone is provided, assume UTC and SAY SO in the explanatory line.
- Convert to other zones only on explicit request. Always show both the source TZ and the target TZ in that case.

## Edge cases

- Two-digit years: refuse and ask the user to disambiguate (e.g. "26" → 1926, 2026, or 2126?).
- Pre-1970 dates: `unix` and `unix-ms` may be negative. Show them anyway, they are valid.
- Leap seconds: ignore unless the user mentions them explicitly.
- DST transitions: if a wall-clock time is ambiguous (e.g. 02:30 on a fall-back day), call out the ambiguity and pick the earlier instant by default.

## Failure modes to avoid

- Do not silently choose a year for two-digit input.
- Do not output a single format if the user asked for multiple.
- Do not paraphrase the input date in the echo line — quote it verbatim.
- Do not add formats the user did not ask for, unless they say "show all".

When you finish, end with a single line: `Done. <N> formats produced.`
