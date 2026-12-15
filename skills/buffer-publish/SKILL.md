---
name: buffer-publish
description: Plan, check and schedule social posts through Buffer, one per channel, with the user approving each post before it is sent. Use when the user wants to post, publish, schedule, queue or cross-post content (a reel, short, story, video, image or text) to Instagram, Facebook, YouTube or other networks via Buffer, or asks to "put this on socials". Covers per-network fields (Instagram reel/story/post, Facebook reel, YouTube Shorts title and category), caption limits, media checks and the approval step.
compatibility: Needs the buffer-api skill (scripts/buffer.py) and its Keychain key. ffprobe is optional, for media checks.
metadata:
  repo: emdzej/buffer-skills
  verified: "2026-12-15 against developers.buffer.com type docs"
---

# Publishing through Buffer

Posting is public and hard to take back: deleting a post in Buffer does not remove it from Instagram, Facebook or
YouTube once it has gone out. So the procedure is always **prepare → show → approve → send → confirm**, and one
approval covers exactly one post on one channel.

All commands use the `buffer-api` skill's `scripts/buffer.py`. It's installed next to this skill, so from this
skill's folder it is `../buffer-api/scripts/buffer.py`.

## Procedure

1. **Channels.** `buffer.py channels`. Note each channel's `id`, `service`, `type` and `hasActiveMemberDevice`.
   Use `schedulingType: automatic` unless the channel only accepts `notification`, or the user asks for a
   reminder. Notification posts need someone with the Buffer mobile app; with `hasActiveMemberDevice: false` they fail.
2. **Media check** (before uploading). Run `ffprobe` and compare with the network notes below: duration,
   resolution and aspect ratio, codec (H.264 + AAC is safest), size (Buffer: video up to 1 GB, image 10 MB). Say what's off rather than silently converting.
3. **Write one spec per channel** as a JSON file (`CreatePostInput`), using the per-network fields below. Captions
   in the user's voice if they have a style guide; check the length limit.
4. **Show the user** a table per post: channel, post type, caption (full text), title (YouTube), media file, when
   (queue slot / exact time in the user's timezone and UTC), and anything unusual (no thumbnail chosen, AI-music
   disclosure, notification vs automatic). Ask: draft, schedule, or change something?
5. **Upload media** only after the user says go: `buffer.py upload FILE`, which gives an asset `id` with
   `status: ready`. One upload can be reused for all channels: the asset ID works across posts.
6. **Send** each approved spec: `buffer.py create spec.json --yes`. Prefer `"saveToDraft": true` the first time the
   user posts to a channel through the API, so they can check the result in Buffer before it goes live.
7. **Confirm.** `buffer.py posts --status scheduled` (or `draft`) and report each post's ID, channel and `dueAt`.
   If any create fails, stop and report. Don't retry blindly: a retry after a timeout can create a duplicate, so
   list the posts first.

## Per-network fields

### Instagram (`metadata.instagram`)

| Field | Values |
|---|---|
| `type` (required) | `post`, `reel`, `story`, `carousel` |
| `shouldShareToFeed` (required) | `true` to show a reel in the main grid |
| `firstComment` | text, up to 2,200 characters; not for stories |
| `collaborators` | up to 5 usernames; not for stories |
| `isAiGenerated` | disclosure flag |

Caption up to 2,196 characters. Reels and stories are vertical 9:16 (1080×1920). Duration limits change often:
check Instagram's current rules rather than assuming.
Pick a cover frame with `assets[].video.metadata.thumbnailOffset` (ms).

### Facebook (`metadata.facebook`)

| Field | Values |
|---|---|
| `type` (required) | `post`, `reel`, `story` |
| `firstComment` | not allowed with `reel` or `story` (rejected) |
| `linkAttachment` | only without assets |

Text up to 5,000 characters. A vertical video posted as `reel` gets Reels reach; as `post` it's a feed video.

### YouTube (`metadata.youtube`)

| Field | Values |
|---|---|
| `title` (required) | up to 100 characters, no `<` or `>` |
| `categoryId` (required) | e.g. `2` Autos & Vehicles, `28` Science & Technology, `27` Education, `22` People & Blogs; full list in the YoutubePostMetadataInput type |
| `type` | `short` (default) or `regularVideo` |
| `privacy` | `public` (default), `unlisted`, `private` |
| `madeForKids` | default `false`; set it explicitly |
| `notifySubscribers`, `embeddable`, `isAiGenerated`, `license` | optional |

The post `text` becomes the description: up to 5,000 characters, no `<` or `>`. Shorts are vertical; check
YouTube's current Shorts length limit rather than assuming.

### Other networks

Full list in https://developers.buffer.com/types/PostInputMetaData.md. Limits: X 280 (free), LinkedIn 3,000,
Threads 500, Bluesky 300, TikTok 2,200 with video, Pinterest 500 (title 100). Lengths are UTF-16 units: emoji are 2.

## Example: one reel to Instagram, Facebook and YouTube

```json
{ "channelId": "IG_ID", "schedulingType": "automatic", "mode": "customScheduled",
  "dueAt": "2026-12-20T17:00:00.000Z", "text": "Caption…",
  "assets": [{ "video": { "id": "ASSET_ID", "metadata": { "thumbnailOffset": 1000 } } }],
  "metadata": { "instagram": { "type": "reel", "shouldShareToFeed": true } } }
```

```json
{ "channelId": "FB_ID", "schedulingType": "automatic", "mode": "customScheduled",
  "dueAt": "2026-12-20T17:00:00.000Z", "text": "Caption…",
  "assets": [{ "video": { "id": "ASSET_ID" } }],
  "metadata": { "facebook": { "type": "reel" } } }
```

```json
{ "channelId": "YT_ID", "schedulingType": "automatic", "mode": "customScheduled",
  "dueAt": "2026-12-20T17:00:00.000Z", "text": "Description…",
  "assets": [{ "video": { "id": "ASSET_ID" } }],
  "metadata": { "youtube": { "title": "Title", "categoryId": "2", "type": "short",
                             "privacy": "public", "madeForKids": false } } }
```

## Things to raise with the user, not decide alone

- Hashtags and @-tags: use only ones the user chose.
- AI-generated media or music: ask whether to set `isAiGenerated`.
- Times: state the timezone. `dueAt` is UTC.
- The same caption everywhere is fine, but YouTube needs a title and has no clickable hashtags in the title.
