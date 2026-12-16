# Worked example

Learning goal: agentic coding harnesses.

The folder `examples/agentic-coding-harnesses/` holds two different things.

## Example data

`seeds.json`, `candidates.json`, `feed-items.json`, `focus-brief.json`, `verified.json`, `plan.json`, `action-log.json`, `report.json`, and `report.md` are fixtures. They are marked example data. The public talks are real. The Instagram-style accounts in the candidate file are illustrative placeholders on `example.com`, not profiles to follow.

Pedagogical order in the brief:

1. Dex Horthy, 12-Factor Agents. Own prompts, context, control flow, and state.
2. Lauren Tan, Loops You Can Trust. Verification before autonomy.
3. IndyDevDan, My Super Simple Software Factory. Deterministic code around agents.
4. Latent Space, Extreme Harness Engineering. What the harness looks like when a team builds for agents.

Lauren's canonical pages are a talk and an article, not a YouTube subscribe target. The plan lists them under `study`. The three YouTube talks are watch, then like, then Watch later.

## Anonymized first live run

`first-run-action-log.json` and `first-run-report.md` are a real session, anonymized, not synthetic. Instagram accounts are "educator account A" and so on. No handles. The run did not hit a 429, a captcha, or a login wall, and it did not post, comment, or change settings. The product rules still say: pace Instagram, stop on 429, verify before follow, and watch key talks for about 60 seconds before liking them.

Regenerate the machine summary with:

```bash
mentat report --log examples/agentic-coding-harnesses/first-run-action-log.json
```
