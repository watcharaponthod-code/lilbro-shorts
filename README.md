# Paper Crane Tales

Retro Japanese anime Shorts with surreal "In This World" stories, English Andrew narration, top captions and the existing music library. YouTube channel: `UCczRwdCgEiEsXG-6Ji2mWew` (@PaperCraneTales).

Codex maintains the reviewed scripts and production health; GitHub Actions generates clips on Meta AI, assembles with ffmpeg and uploads through Maton. The current repository variables allow **4 uploads per rolling 24 hours**, at least **300 minutes apart**. The hourly schedule checks those limits before generation. A successful Actions badge alone is not evidence of an upload: inspect `state/history.json` for a new video ID.

## Operations

- Maintenance runbook and story contract: [MAINTENANCE.md](MAINTENANCE.md).
- Working copy: `C:\Users\db2b2\projects\paper-crane-tales`.
- Codex task: `Codex-PaperCrane-Maintenance`, every 6 hours and at user login; requires this PC and the user's logged-in session. Reports are in `.maintenance-logs/`. Cloud publishing continues from queued scripts while the PC is off.
- Preflight: `pwsh -File ops/run-maintenance.ps1 -CheckOnly`.
- Validate: `python tools/validate_queue.py`; test: `python -m unittest discover -s tests -v`.
- Cloud render: `gh workflow run short.yml -R watcharaponthod-code/lilbro-shorts -f test=true`.
- Cloud publish: dispatch `short.yml` normally when due. Do not rerun with a previously uploaded script.
- Always use the personal GitHub account (`watcharaponthod-code`), not the company account. Never commit keys or cookies.

The Hermes jobs for this channel were paused on 2026-12-02. Empty script queues fail clearly instead of spending exhausted Cloudflare writer credits. Upload failures retain the script; a provider timeout must not discard a reviewed story. Login/session failures and provider quotas still require remediation rather than pretending an upload happened.
