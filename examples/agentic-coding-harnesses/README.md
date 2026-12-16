# Agentic coding harnesses

Two kinds of files live here.

**Example data.** `seeds.json`, `candidates.json`, `feed-items.json`, `action-log.json`, and the command output those produce (`focus-brief.json`, `verified.json`, `plan.json`, `classified.json`, `report.json`, `report.md`). The JSON files are the `mentat` envelope (`ok`, `command`, `data`). Marked as examples. Illustrative accounts point at `example.com`. They are not profiles.

**Anonymized first live run.** `first-run-action-log.json`, `first-run-report.md`, and `first-run-report.json`. A real session, not synthetic. Instagram accounts are generic labels. No handles, cookies, or personal account data.

Public resources in the brief:

- Dex Horthy, [12-Factor Agents](https://github.com/humanlayer/12-factor-agents) and the [AI Engineer talk](https://www.youtube.com/watch?v=8kMaTybvDUw)
- Lauren Tan, [Loops You Can Trust](https://poteto.fyi/en/articles/loops-you-can-trust/)
- IndyDevDan, [My Super Simple Software Factory](https://www.youtube.com/watch?v=haUfb1ievTE)
- Latent Space, [Extreme Harness Engineering](https://www.youtube.com/watch?v=CeOXx-XTYek)

Rebuild the example artifacts from a checkout:

```bash
mentat brief --goal "agentic coding harnesses" \
  --seeds examples/agentic-coding-harnesses/seeds.json \
  > examples/agentic-coding-harnesses/focus-brief.json

mentat verify --brief examples/agentic-coding-harnesses/focus-brief.json \
  --candidates examples/agentic-coding-harnesses/candidates.json \
  > examples/agentic-coding-harnesses/verified.json

mentat plan --brief examples/agentic-coding-harnesses/focus-brief.json \
  --verified examples/agentic-coding-harnesses/verified.json \
  --seed 16 --date 2026-12-16 \
  > examples/agentic-coding-harnesses/plan.json

mentat report --log examples/agentic-coding-harnesses/action-log.json \
  > examples/agentic-coding-harnesses/report.json
```
