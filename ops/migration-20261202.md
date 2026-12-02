> CORRECTION: The user requires cloud-only runtime. The local Codex task described below was removed on 2026-12-02; it never performed a full editorial run. The replacement is GitHub cloud-maintenance using existing Cloudflare/Meta services. See README.md for current operations. The publication verification below remains valid.

# Migration receipt — 2026-12-02

- Working copy moved to `C:\Users\db2b2\projects\paper-crane-tales`; remote remains `watcharaponthod-code/lilbro-shorts`.
- Paused five Hermes jobs for this channel. VDstudio remains unchanged.
- Registered `Codex-PaperCrane-Maintenance` every six hours and at login, running `ops/run-maintenance.ps1` hidden. Scheduler preflight finished with result 0, checking Codex ChatGPT login and personal GitHub access. Full editorial runs are scheduled; the preflight itself did not run a model turn.
- Current publishing limits preserved: four uploads per rolling 24 hours, at least 300 minutes apart. Publishing is cloud-based. Codex queue refill requires this Windows user session; twelve scripts is the ongoing refill target.
- Wrote and reviewed three new surreal anime scripts; one published, two queued at handover.
- Render verification: Actions run `46839527918`, all six generated scenes present, final file 1080x1920, 58.433 seconds, audio stream present. Contact sheet inspected locally.
- Publication: Actions run `46840889669`, video https://youtube.com/shorts/4U9gwY6D058, title "In This World Umbrellas Remember Who Needed Them".
- YouTube API verification: expected channel ID, privacyStatus=public, uploadStatus=processed, processingStatus=succeeded; published 2026-12-02 15:24:50 Asia/Bangkok.
- Nine focused tests passed: queue exhaustion and quality rejects fail visibly, failed uploads retain scripts, temporary missing footage does not discard scripts, release-storage failures surface, reviewed publication matches a current queued script and refuses duplicates.

Local verification artifacts: `work/review-46839527918/`. Future maintenance reports: `.maintenance-logs/`.
