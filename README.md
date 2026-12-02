# Paper Crane Tales

Retro Japanese anime Shorts with surreal "In This World" stories, English Andrew narration, top captions and the existing music library. Channel: UCczRwdCgEiEsXG-6Ji2mWew (@PaperCraneTales).

## Cloud-only operation

All scheduled work runs on GitHub-hosted runners and the existing Cloudflare Worker. There is no local Codex process, Windows task, Hermes job or self-hosted runner for this channel. The local repository is only a development checkout. The PC can be switched off.

- `cloud-maintenance` (`maintain.yml`): every six hours, write and independently review up to two new scripts per run, targeting a six-script reserve. Uses the existing Cloudflare /llm route; when unavailable, uses the existing Meta AI session from a GitHub-hosted runner. It never purchases more quota or transfers local Codex login credentials.
- `short` (`short.yml`): hourly publishing check. Existing limits remain four uploads per rolling 24 hours, at least 300 minutes apart. Generate Meta AI clips, narrate, assemble and upload through Maton on GitHub-hosted runners.
- `publish-reviewed`: manually publish an already inspected cloud render without generating it again.

All workflows share one concurrency group to serialize queue/publication state changes. Cloud maintenance reports are in Actions job summaries and `state/cloud_health.json`; actual uploads are recorded with video IDs in `state/history.json`. No script enters the queue without schema validation and editorial review (all seven scores >=6, average >=7.5). An empty queue fails clearly. Rejected stories stay out of the queue; a refill with no accepted story or overdue uploads fails visibly. Each story uses an explicit rule and six-beat blueprint before drafting; the cloud planner creates new blueprints after the initial reviewed examples are used.

Story rules: [WRITING.md](WRITING.md). Operations: [MAINTENANCE.md](MAINTENANCE.md).

Local development checks (no production generation): `python -m unittest discover -s tests -v` and `python tools/validate_queue.py`. Use the personal GitHub account watcharaponthod-code. Never commit credentials/cookies. Existing repository secrets are used unchanged.
