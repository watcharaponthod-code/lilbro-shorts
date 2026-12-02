# Paper Crane Tales: Codex maintenance

The owner transferred this channel from Hermes to Codex on 2026-12-02 and authorized fixes, scheduled maintenance, creating stories, pushing the repository, and automatic YouTube uploads. This is the Japanese retro anime / surreal stories channel, not VDstudio or BudyStory.

Channel: `UCczRwdCgEiEsXG-6Ji2mWew`, @PaperCraneTales (old names Lil Bro Chaos / monkey). Repository: `watcharaponthod-code/lilbro-shorts`. Local working copy: `C:/Users/db2b2/projects/paper-crane-tales`.

## Every maintenance run

1. Set the process-only `GH_TOKEN` with `gh auth token -u watcharaponthod-code`, without displaying it. Never use the company GitHub account. Check `git status`, then pull with rebase only when clean. Do not overwrite another session's edits. Read this file and README.md.
2. Read repository variables (currently LOOK=anime, DAILY_MAX=4, MIN_GAP_MIN=300), `state/history.json`, last 12 lines of `state/runs.jsonl`, `state/limit.json`, script queue, and latest 10 GitHub Actions runs. An Actions success alone does not prove an upload: require a new video ID in history. Check the latest actual upload's age. Inspect failed logs/diagnostic artifacts when needed. Do not print any cookies, secrets or tokens.
3. Keep **12 reviewed scripts** ready in `state/script_queue/`. If below 12, write enough NEW scripts to restore 12. All current new stories should be surreal "In This World" stories with emotional, funny or surprising rule-driven payoffs. Use a new rule, cast and setting for each; read all history and queued stories to avoid repetition. Alternate format families. Register any new family in state/formats.json with look=anime. Do not revive previously uploaded or failed scripts without understanding the reason.
4. Validate `python tools/validate_queue.py` and `python -m unittest discover -s tests`. Fix failures, commit and push using the personal account. Do not lower quality gates or change posting frequency to make an error disappear. Do not silently replace anime video with still-image slideshows.
5. If a clip is due and there is no run active/queued, and no unexpired provider cooldown, dispatch `short.yml` once. Observe it through completion when fixing a production failure. Avoid overlapping Meta generation with an active tvtoon-shorts run; those repos share a Meta account. Do not cancel or modify the other channel. Scheduled GitHub runs handle publishing independently of this PC.
6. Download the newest successful artifact when available, inspect a contact sheet of final.mp4, and use ffprobe for duration/audio. Confirm anime style, consistent characters, usable captions and matched footage. Check actual published video status through the existing upload connection when possible. Do not claim success before observing it. Report latest upload URL, queue count, current errors and changes in concise Thai.

## Script contract

Each JSON has format, title (max 60 characters, Title Case, no emoji), description (hook, one viewer question, #anime #shorts #animestory #retroanime), music_mood (funny/mystery/dramatic/emotional/epic), exactly 15 English tags, characters map and exactly 6 scenes. Each scene contains say (25-32 spoken English words), video and sfx (usually []). Names in the characters map have fixed age, nationality, hair, outfit and colors. No unintroduced major characters.

Narration starts with a concrete "In this world" rule. Establish the rule, restriction and stakes clearly. Every scene causes the next. Set up the final reveal in scenes 2-3. A twist must obey the established rule; no arbitrary new magical exception. Numbers must add up. End with a satisfying payoff/echo, not a moral lecture. Self-edit for logic, rhythm, originality and visual clarity before enqueueing; aim for at least 8/10 on all four. No factual claims presented as real history in these fictional stories.

Each video prompt uses [0-4s], [4-7s], [7-10s]. Name the exact place and characters in every shot. Look: late-80s/early-90s hand-drawn Japanese TV anime, faded natural palette, watercolor backgrounds, quiet medium shots/close-ups of 1-3 ordinary humans. No Roblox, chibi, CGI or glossy modern anime. One clear magical element per shot. No crowds, fireworks, glitter, neon, readable signs, phone text, maps, scoreboards or documents. No invented accessories. The pipeline adds the shared style prompt; do not contradict it.

Use new cast names across the queue. Keep magical premises visually feasible. Avoid war, weapons, gore, suicide, sexual content or real fatal disasters in generation prompts. Preserve the upload's synthetic-media disclosure. Keep the existing warm Andrew narration, music library and top captions.

Save as `state/script_queue/YYYYMMDD_HHMM_NNN_family.json` sorted into the intended publication order. Do not delete the first script merely because Meta timed out: inspect whether it is a service/session problem or an actual prompt refusal. Do not label a rendering failure success.

## Runtime boundaries

All Meta video generation runs on GitHub Actions. Never open or drive Chrome/meta.ai locally, never refresh browser cookies without an actual need and user participation if login is required. Do not run make.py for generation on this PC. Local unit tests, ffmpeg inspection, queue validation and GitHub API operations are fine.

Cloudflare's free fallback writer ran out of allocation and produced rejected stories; Codex now supplies the reviewed queue. Do not re-enable automatic fallback generation for an empty queue. If Meta cookies expire or another provider requires interactive login/payment, report the concrete failure; do not buy a plan or send messages to third parties. Do all other repairs that are authorized and possible.

Hermes jobs for this channel are paused: anime-script-writer, anime-shorts-review-6h, anime-shorts-watch-20min, lilbro-hourly-kick, chibi-daily-watchdog. Do not resume them. The unrelated VDstudio jobs are outside this migration.
