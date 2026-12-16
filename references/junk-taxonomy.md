# Junk taxonomy

Junk is a feed signal that should not train the algorithm, even when it borrows the topic's vocabulary. Off-topic is something else entirely. A cooking video during a harness session is off-topic. A "get rich with agents, DM me" post is junk.

## Always junk

These patterns label the item junk even if the topic words are also present:

- income bait: passive income, get rich, make $N, make money fast
- giveaways and airdrops
- hard sells: buy my course, limited spots

On YouTube, mark junk Not interested. On Instagram web, scroll past. There is no Not interested control.

## Bait that yields when the item actually teaches

These are junk when the item does not teach the goal, and a warning when it does:

- "DM me" or "message me"
- "link in bio"
- "you won't believe", "wait for it"
- "drop a comment"

A carousel that explains the concept and also says "notes in the link in bio" can stay on-topic. Do not comment, and do not DM. The deterministic junk label still wins over a model hint. `needs_llm` is only for the gray zone, where a few topic words are not enough to like.

## Off-topic, not junk

Recipes, celebrity gossip, sports highlights, makeup, travel vlogs, and gaming highlights are negative signals unless they are the goal. Leave them. On YouTube you may mark them Not interested. On Instagram, scroll past.

## Not junk

A real lecture, a sharp joke that still teaches the concept, or a conference talk that uses the vocabulary. Entertainment is fine when the idea arrives with it.
