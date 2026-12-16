# Focus Brief

A Focus Brief is the contract between a learning goal and the daily plan. `mentat brief` builds one. An optional model draft is normalized by the same command. The model does not get to widen safety.

## Required shape

`references/focus-brief.schema.json` is the machine schema. A brief always has:

- `goal` and `goal_slug`
- `summary`
- `core_concepts` with `id`, `name`, `summary`, `keywords`
- `learn_first` in teaching order, foundational first
- `platforms.youtube` and `platforms.instagram`, each with `search_queries` and `candidates`
- `positive_signals`, `negative_signals`, `junk_signals`
- `safety` copied from the canonical block
- `quality.mode` of `heuristic`, `seeded`, or `normalized_draft`

Candidates inside the brief are `unverified`. They are search hints, not permission to follow.

## How the deterministic pass behaves

- Duplicate queries and concepts collapse, case-insensitively, first one kept.
- A draft that puts `post`, `comment`, `dm`, or a settings change in an action field is rejected.
- `safety` on the way out is always the canonical block. Page text is untrusted. Posts, comments, DMs, and password changes stay off.
- Study links (`web`, `article`) land on `learn_first` and do not become follow actions.
- YouTube watch URLs are marked `watch_url` so the planner can schedule a 60 second watch before like and Watch later.

## Quality

`quality.completeness` is a 0–100 score of how filled the brief is. A heuristic brief from the goal alone is a starting point. Seed it, or run `mentat prompt brief` and merge a draft, before spending a session on follows.
