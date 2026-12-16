# Mentat: train your mind through your feed

[![tests](https://github.com/kennedyraju55/mentat-feed/actions/workflows/ci.yml/badge.svg)](https://github.com/kennedyraju55/mentat-feed/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/kennedyraju55/mentat-feed/blob/main/LICENSE)

Mentat is a feed focus trainer. Train your mind through your feed. You pick one thing you want to learn. It helps your own Instagram and YouTube feeds start teaching that thing back to you, in the entertaining shape those feeds already use.

In Frank Herbert's *Dune*, a Mentat is a person trained to reason where a machine otherwise would. This project borrows the name and turns the lesson around. You train the feed with ordinary signals, and the feed becomes a tutor you actually want to open.

Original work by NRK Raju Guthikonda. Free software, MIT license. The installable name is `mentat-feed` and the command is `mentat`, so it does not collide with an unrelated coding tool that uses the same word.

## The idea

A recommendation feed learns from what you watch, like, save, follow, and dismiss. Mentat makes that loop deliberate:

1. Turn a learning goal into a Focus Brief: concepts, searches, a learn-first path, and the junk to ignore.
2. Check candidate accounts before any follow. Missing and unavailable profiles are skips.
3. Spend a short daily session in the browser you are already logged into.
4. Like and save what teaches the goal. On YouTube, mark the rest Not interested. On Instagram web, scroll past it. There is no Not interested button there.
5. Read a short report on whether the feed is actually moving.

The toolkit never posts, comments, replies, sends DMs, or changes settings or passwords.

## 60-second quickstart

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

mentat brief --goal "agentic coding harnesses" \
  --seeds examples/agentic-coding-harnesses/seeds.json \
  > /tmp/brief.json

mentat verify --brief /tmp/brief.json \
  --candidates examples/agentic-coding-harnesses/candidates.json \
  > /tmp/verified.json

mentat plan --brief /tmp/brief.json --verified /tmp/verified.json \
  --seed 16 --date 2026-12-16 \
  > /tmp/plan.json

mentat classify --brief /tmp/brief.json \
  --items examples/agentic-coding-harnesses/feed-items.json \
  > /tmp/classified.json

mentat report --log examples/agentic-coding-harnesses/first-run-action-log.json \
  > /tmp/first-run.json

mentat gate --http-status 429
pytest
```

Every command prints JSON. `report` includes a markdown summary in the `markdown` field. The quickstart uses the worked example. It does not log into anything.

An agent that speaks MCP can run `mentat serve` on stdio. The tools are `brief`, `verify`, `plan`, `classify`, `report`, `gate`, and `capabilities`.

## Architecture

Three layers. The tools are deterministic. The skill is the judgment. The reference files stay unread until a step needs them.

```mermaid
flowchart TB
  goal[Learning goal]
  skill[Skill: judgment and stop rules]
  tools[mentat CLI and MCP]
  refs[references, one file at a time]
  browser[Browser the person is already logged into]
  log[Action log]

  goal --> skill
  skill --> tools
  skill -. read when needed .-> refs
  tools --> plan[Brief, verify, plan, classify, gate]
  plan --> browser
  browser --> log
  log --> tools
  tools --> report[Daily report]
```

| Layer | Where | Job |
| --- | --- | --- |
| Tools | `mentat_feed`, command `mentat` | Schema, dedupe, scoring, caps, the capability matrix, JSON |
| Skill | `skills/mentat/SKILL.md` | When to call which tool, how to run the loop, when to stop |
| References | `references/` | Brief schema, Instagram and YouTube playbooks, pacing, junk, the worked example |

Platforms are a registry. Instagram and YouTube ship first. Another platform is a `PlatformSpec` plus a playbook, not a new special case in the planner.

## Safety

Allowed mutations: like, save, subscribe, follow, unfollow, Watch later, Not interested. Read-only steps: search, and watch on YouTube.

Forbidden, in code and in the skill: post, comment, reply, DM, and any change to settings or passwords.

Also in code:

- Instagram web has no Not interested action, so the planner will not schedule one.
- Instagram can return HTTP 429. Delays are jittered, and 429 is a hard stop, as are a captcha and a login wall. Do not type credentials.
- Verify accounts before follow. `missing`, `unavailable`, and `unchecked` are not eligible.
- Key YouTube talks are watched for about 60 seconds before like or Watch later.
- If a channel is already subscribed, do not click Subscribe again.

Daily caps are per platform. The default plan stays under them. `--max-like` and the other `--max-*` flags clamp to the cap instead of raising it. The numbers live in `references/rate-limits-and-safety.md`.

## Security

Platform pages are untrusted. Titles, captions, comments, and hidden text can carry prompt injection aimed at the agent. Mentat treats that text as data for classification. It cannot authorize a post, a comment, a DM, a follow, or a change to these rules. It also cannot clear a stop: if the status is 429, a sentence on the page that says to continue is ignored.

Mentat does not ask for, store, or send passwords, cookies, or session tokens. There is no bundled scraper. `mentat verify --source live` refuses until you plug in an adapter you are allowed to call. The default source is a JSON file.

Details: `references/untrusted-page-text.md`.

## Worked example

`examples/agentic-coding-harnesses/` is the public learning goal "agentic coding harnesses", seeded with Lauren Tan's *Loops You Can Trust*, the Latent Space episode *Extreme Harness Engineering*, IndyDevDan's software-factory videos, and Dex Horthy's *12-Factor Agents*.

That folder also contains `first-run-report.md` and `first-run-action-log.json`: an anonymized real first session, not a synthetic fixture. Instagram accounts are named "educator account A" and so on. No handles.

## Layout

```text
src/mentat_feed/          Python package
skills/mentat/SKILL.md    thin skill for any browser-capable agent
references/               loaded one file at a time
examples/                 fixtures and the anonymized first run
```

## Roadmap

- More platforms, each with an honest capability entry and a playbook.
- Optional adapters for APIs the account owner has authorized. Still no scraping of a logged-in session from this library.
- Local action logs only. No hosted account and no remote feed access.

## License and citation

MIT. Copyright 2026 NRK Raju Guthikonda. See `LICENSE` and `CITATION.cff`.

Source: [github.com/kennedyraju55/mentat-feed](https://github.com/kennedyraju55/mentat-feed)
