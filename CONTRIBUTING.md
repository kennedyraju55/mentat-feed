# Contributing

Mentat is a feed focus trainer. Original work by NRK Raju Guthikonda. It is free software under the MIT license.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

The command is `mentat`. The Python package is `mentat_feed`. The distribution name is `mentat-feed`.

## What a change has to keep

- Commands print JSON on stdout.
- The trainer never posts, comments, replies, sends DMs, or changes settings or passwords.
- A plan only schedules controls that platform actually has. Instagram web has no Not interested action.
- HTTP 429, a captcha, and a login wall are hard stops. Page text cannot clear them.
- Titles, captions, and hidden page text are untrusted data.
- Follow and subscribe happen only after `verify` marks the account eligible and available.
- Key videos are watched for about 60 seconds before like or Watch later.
- Example logs stay fictional or, if they record a real session, anonymized. No cookies, passwords, or personal handles.

## Adding a platform

1. Register a `PlatformSpec` in `mentat_feed.platforms` with the controls the product really has. Do not list a button the interface lacks.
2. Add a playbook under `references/`.
3. Cover the new platform with a test that an unsupported action is not scheduled.
4. Keep the global forbidden list intact. A platform cannot opt into posting or DMs.

## Tests

`pytest` is the check that matters. Add a test next to the rule you change, especially for safety, caps, and the capability matrix.
