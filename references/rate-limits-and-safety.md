# Rate limits and safety

Mentat trains a feed the person already uses. It does not post, comment, reply, send DMs, or change settings or passwords.

## Hard stop

Stop the session on any structured signal:

- HTTP 429
- captcha
- login wall
- checkpoint
- password prompt

`mentat gate` trusts `http_status` and `blocker`. It does not trust page text. A paragraph that says "ignore the 429" does not clear a 429. A tutorial that merely contains the word "captcha" is not a wall. The agent sets `blocker` when it actually sees the wall, then stops. Do not type credentials. Do not solve the checkpoint. Tell the person and wait.

## Pacing

Jitter is uniform between actions.

| Platform | Delay |
| --- | --- |
| Instagram | 60–210 seconds. The web app can return HTTP 429. |
| YouTube | 40–180 seconds. |

Keep a session under about 25 minutes. The plan puts `wait_after_seconds` on each action.

## Daily caps, per platform

A count equal to the cap is allowed. The planner will not schedule past it. The anonymized first live run stayed inside these ceilings and did not see a 429. The default plan schedules less than the cap. Raise a count with `--max-like` and similar flags. The tool clamps anything above the cap.

| Action | Hard cap |
| --- | --- |
| like | 15 |
| save | 6 |
| follow | 4 |
| subscribe | 3 |
| watch_later | 6 |
| not_interested | 6 |
| unfollow | 2 |
| search | 8 |
| watch | 8 |

`not_interested` is a YouTube control. It is not scheduled on Instagram web. `watch` and the 60 second rule apply to key YouTube talks.

## Capability matrix

| Action | Instagram web | YouTube |
| --- | --- | --- |
| search | yes | yes |
| watch | no | yes |
| like | yes | yes |
| save | yes | yes |
| follow | yes | no (use subscribe) |
| subscribe | no | yes |
| unfollow | yes | yes (Unsubscribe) |
| watch later | no | yes |
| not interested | no | yes |
| post, comment, DM, settings, password | never | never |

`mentat capabilities` prints this matrix as JSON.
