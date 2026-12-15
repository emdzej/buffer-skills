# buffer-skills

Agent skills for [Buffer](https://buffer.com)'s GraphQL API: read your organizations, channels and posts, upload
media, and schedule posts to Instagram, Facebook, YouTube and the other networks Buffer supports, with a human
approving every post before it goes out.

| Skill | What it does |
|---|---|
| [`buffer-api`](skills/buffer-api/SKILL.md) | The API itself: key handling, `scripts/buffer.py` (orgs, channels, posts, upload, create, delete, raw GraphQL), errors, limits |
| [`buffer-publish`](skills/buffer-publish/SKILL.md) | The publishing workflow: per-network fields, caption limits, media checks, the approval step |

## Setup

1. Create a personal API key in Buffer → Settings → API. Tick the asset scopes if you want to upload media.
2. Store it in the macOS Keychain (it prompts, so the key stays out of your shell history):

   ```bash
   security add-generic-password -a "$USER" -s buffer-api-key -w
   ```

   On other systems, export `BUFFER_API_KEY` from a secret manager instead.
3. Install. The skills follow the [Agent Skills](https://agentskills.io/specification) format, so any client that
   reads it can use them; keep both skill folders side by side. For Claude Code:

   ```bash
   ln -s "$PWD/skills/buffer-api" ~/.claude/skills/buffer-api
   ln -s "$PWD/skills/buffer-publish" ~/.claude/skills/buffer-publish
   ```

4. Check: `skills/buffer-api/scripts/buffer.py orgs`

`buffer.py` needs only python3. `create` and `delete` are dry runs unless you pass `--yes`, and raw GraphQL
mutations need `--allow-mutation`.

---

Designed and built in Poland by [Michał Jaskólski](https://emdzej.pl)
