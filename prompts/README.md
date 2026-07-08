# Prompts

Editable prompts for the crew. Change the wording here to retune the agent without
touching code. Files are plain text; `pilot/prompt_loader.py` loads them and fills
`{{placeholders}}` at runtime.

## Files & placeholders
- `research.system.md` — market-brief analyst. Placeholders: `{{brand}}`, `{{competitors}}`.
- `research.user.md`   — the request. Placeholders: `{{month}}`, `{{brand}}`, `{{competitors}}`, `{{scanned_block}}`.
- `calendar.system.md` — content planner/copywriter. Placeholders: `{{brand}}`, `{{positioning}}`, `{{voice}}`.
- `calendar.user.md`   — the request. Placeholders: `{{month}}`, `{{focus}}`, `{{n}}`, `{{slots}}`.

## Editing rules (important)
- Keep the **output-shape instructions** intact (the JSON keys / array shape). The code
  parses the model's reply against exactly that shape — remove or rename a key and the
  parser breaks.
- Keep the **HARD RULE** lines (no clinical/health advice). The no-go screen still enforces
  this as a backstop, but the prompt is the first line of defence.
- Use `{{name}}` for variables; normal `{` and `}` are fine (they're left untouched).
- Brand voice, competitors, pillars, and targets are filled from `canon/` and the code —
  edit those for content, edit these files for how the agent is instructed.
