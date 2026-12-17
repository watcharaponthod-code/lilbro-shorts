# Cloud-only maintenance

The owner explicitly requires GitHub and Cloudflare execution only. No Windows scheduled task, local Codex CLI job, Hermes automation, self-hosted runner or local browser generation may be installed for this channel. The erroneously created Codex-PaperCrane-Maintenance task was removed on 2026-12-02 before any full editorial model run occurred (only a preflight had been tested).

## Runtime

1. GitHub-hosted `cloud-maintenance` runs every two hours and on workflow_dispatch. It writes at most three stories per run toward a reserve of twelve. Cloudflare is the primary author route; the existing Meta AI session on the GitHub runner is the fallback author and independent editor. No new paid service, quota upgrade or local authentication export is authorized.
2. Editorial requirements live in WRITING.md. Never reduce the score threshold merely to make a run green. Structural validation rejects wrong scene/word counts, duplicate titles and reused cast. Each accepted script stores its seven review scores.
3. `short` checks pacing twice an hour and tries one reviewed refill if empty, consumes the oldest queued story and records the published video ID. Current values are LOOK=anime, DAILY_MAX=10, MIN_GAP_MIN=105. New scripts target 10 seconds each. The pipeline's public uploads are authorized; synthetic-media disclosure stays enabled.
4. Use `state/cloud_health.json`, Actions summaries and actual IDs/timestamps in `state/history.json` to diagnose health. Workflow success by itself is not proof of an upload. Scheduled maintenance with no accepted candidate, empty queue or more than 36 hours without an upload fails maintenance visibly. Rejections are retained in the summary even if another candidate passed. GitHub notification delivery depends on the owner's existing notification preferences; no external messaging was configured.
5. Review failed logs, render artifacts and script feedback before changing a premise. Do not discard a valid story for a temporary provider/session timeout. Cookie expiration must be reported accurately; if interactive reauthentication is needed, ask the user then. Do not buy a plan or message any third party.
6. Developer fixes may be edited/tested in the local checkout and pushed with the personal GitHub account (watcharaponthod-code), but all production model calls, browser generation and scheduled work must run in the cloud. Other channels (VDstudio, BudyStory, Velic) are outside scope.

Five former Hermes jobs remain paused: anime-script-writer, anime-shorts-review-6h, anime-shorts-watch-20min, lilbro-hourly-kick, chibi-daily-watchdog. Do not resume them.

## Commands

Set process-only GH_TOKEN from `gh auth token -u watcharaponthod-code`, without printing it. `gh workflow run maintain.yml -R watcharaponthod-code/lilbro-shorts` tests cloud refill. `gh workflow run short.yml -R watcharaponthod-code/lilbro-shorts -f test=true` renders without uploading. Validate queue and unit tests before pushing code changes. Publication from inspected artifacts uses publish-reviewed.yml with a successful source run ID and matching queued script; duplicate titles are refused.

## Modern anime dialogue
One ten-second vertical Meta clip per story, English banter A|B|A. The original MP4 is copied unchanged after a duration, aspect ratio and native speech check. No external voice, music, or captions. The former narration backlog is archived under state/archive_narration. Drafts still need independent editorial review.
Measure each new cohort at 24-30 and 72-78 hours after publication when statistics are available. Compare median views, likes per thousand views and, separately in Studio, stayed-to-watch and average percentage viewed. First week: alternate everyday disputes, surreal betrayals and visual reversals. Keep the duration fixed. After at least ten measured episodes per group, give the strongest group half of future slots while testing fresh premises. Never recycle a punchline. Monitor actual published IDs separately from successful Actions runs.
