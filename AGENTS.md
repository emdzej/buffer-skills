# AGENTS.md

Guidance for AI agents working on this repository.

## What this is

Agent skills for Buffer's GraphQL API (`https://api.buffer.com`). Each folder in `skills/` is one skill: a
`SKILL.md` with YAML front matter (`name`, `description`, `compatibility`, `metadata`) and optional `scripts/`.

- `skills/buffer-api/` covers the API: `scripts/buffer.py` (python3, standard library only) and the reference notes.
- `skills/buffer-publish/` covers the workflow for preparing, approving and scheduling posts per network.

## Rules

- **The API key never appears anywhere.** Not in code, docs, examples, test output, commit messages or logs. The
  script reads it from `$BUFFER_API_KEY` or the macOS Keychain (service `buffer-api-key`) at call time. Use
  placeholders like `your_channel_id` in examples, never real organization, channel, post or asset IDs.
- **Nothing public without a human.** `create`, `delete` and mutations through `gql` stay behind `--yes` /
  `--allow-mutation`. Don't weaken these gates or add a way around them.
- **Verify against Buffer's docs**, not memory: https://developers.buffer.com/llms.txt (every page has a `.md`
  version; types at `https://developers.buffer.com/types/<Type>.md`). When you change a claim, update
  `metadata.verified` in that skill's front matter.
- Keep `buffer.py` dependency-free (python3 stdlib) and its `--help` text in step with the commands.
- `SKILL.md` descriptions say when to use the skill: they're what the agent matches on. Keep them specific.

## Testing

Read-only checks against a real account need a key in the Keychain:

```bash
skills/buffer-api/scripts/buffer.py orgs
skills/buffer-api/scripts/buffer.py channels
skills/buffer-api/scripts/buffer.py posts --status scheduled
```

Test writes only as drafts (`"saveToDraft": true`) and only with the account owner's OK; delete the draft after.
`python3 -m py_compile skills/buffer-api/scripts/buffer.py` must pass.

## Install

Symlink each skill folder into `~/.claude/skills/` (see README.md).
