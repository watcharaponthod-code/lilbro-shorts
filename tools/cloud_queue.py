"""Bounded script writing + editorial review, executed only on GitHub-hosted runners."""
import datetime as dt
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make

ROOT = Path(__file__).resolve().parents[1]
CRITERIA = ('hook', 'clarity', 'logic', 'escalation', 'payoff', 'originality', 'visual')
CF_AVAILABLE = True


def validate(s, history, queued):
    errors = []
    title = s.get('title', '')
    if not isinstance(title, str) or not title.startswith('In This World') or len(title) > 60:
        errors.append('Title must begin In This World and be at most 60 characters')
    if any(h.get('title', '').casefold() == title.casefold() for h in history + queued):
        errors.append('Duplicate title')
    names = set().union(*(set(q.get('characters', {})) for q in queued)) if queued else set()
    names.update(n for h in history for n in h.get('cast', []))
    chars = s.get('characters', {})
    if not isinstance(chars, dict) or not chars or names.intersection(chars):
        used = ', '.join(sorted(names.intersection(chars))) if isinstance(chars, dict) else ''
        errors.append('Need a new cast, with fixed full appearances'
                      + (f' (these names are already used: {used})' if used else ' (characters must be a name-to-appearance map)'))
    if s.get('music_mood') not in {'emotional', 'mystery', 'dramatic', 'epic', 'funny'}:
        errors.append('Invalid music_mood')
    if len(s.get('tags', [])) != 15:
        errors.append('Need exactly 15 tags')
    if not all(t in s.get('description', '') for t in ('#anime', '#shorts', '#animestory', '#retroanime')):
        errors.append('Missing required description hashtags')
    scenes = s.get('scenes', [])
    if not isinstance(scenes, list) or len(scenes) != 6:
        errors.append('Need exactly six scenes')
    for i, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            errors.append(f'Scene {i} must be an object'); continue
        words = len(scene.get('say', '').split())
        if not 25 <= words <= 32:
            errors.append(f'Scene {i} narration has {words} words; must have 25-32')
        scene['video'] = make.shot_text(scene.get('video'))  # store one string, whatever shape the model returned
        if not all(t in scene['video'] for t in ('[0-4s]', '[4-7s]', '[7-10s]')):
            errors.append(f'Scene {i} needs all three shot timings')
        if not isinstance(scene.get('sfx'), list):
            errors.append(f'Scene {i} needs an sfx array')
    return errors


def accepted(review):
    try:
        scores = [float(review['scores'][k]) for k in CRITERIA]
        return all(6 <= v <= 10 for v in scores) and sum(scores) / len(scores) >= 7.5
    except (KeyError, TypeError, ValueError):
        return False


def save_accepted(s, review, history, queued, path):
    if validate(s, history, queued) or not accepted(review):
        return False
    scores = {k: float(review['scores'][k]) for k in CRITERIA}
    s['quality'] = {'avg': round(sum(scores.values()) / len(scores), 2), 'scores': scores,
                    'reviewer': 'cloud-editor', 'reviewed_at': dt.datetime.now(dt.UTC).isoformat()}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(s, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return True


def cloud_json(prompt, label, prefer_meta=False):
    global CF_AVAILABLE
    work = ROOT / 'work/cloud-writer'
    work.mkdir(parents=True, exist_ok=True)
    url, token = os.environ.get('WORKER_URL'), os.environ.get('ADMIN_TOKEN')
    if CF_AVAILABLE and url and token and not prefer_meta:
        try:
            response = requests.post(url.rstrip('/') + '/llm', timeout=240,
                headers={'Authorization': 'Bearer ' + token},
                json={'prompt': prompt + '\nReply with only one JSON object.',
                      'model': '@cf/openai/gpt-oss-120b', 'temperature': 0.65,
                      'max_tokens': 6000, 'effort': 'medium'})
        except requests.RequestException:
            response = None
        if response is not None and response.ok:
            try:
                return make._parse_json(response.json()['text'])
            except (ValueError, KeyError, TypeError):
                print('Cloudflare response was not complete JSON; using cloud-runner fallback')
        else:
            # Never log provider bodies: keep credentials and echoed request data out of Actions logs.
            status = response.status_code if response is not None else 'transport failure'
            print(f'Cloudflare writer {status}; using existing Meta session on GitHub')
            CF_AVAILABLE = False  # one failed CF request per run, not a quota-burning retry loop
    prompt_file, output_file = work / f'{label}.txt', work / f'{label}.json'
    prompt_file.write_text(prompt + '\nReply with ONLY the JSON object, no markdown.', encoding='utf-8')
    output_file.unlink(missing_ok=True)
    subprocess.run(['node', str(ROOT / 'ask_meta.mjs'), str(prompt_file), str(output_file)], check=True, timeout=300)
    return json.loads(output_file.read_text(encoding='utf-8'))


def main():
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise RuntimeError('Production writing is restricted to GitHub Actions; no local model/browser jobs')
    queue_dir = ROOT / 'state/script_queue'
    history = make.jload(ROOT / 'state/history.json', [])
    queued = [make.jload(p, {}) for p in sorted(queue_dir.glob('*.json'))]
    report = {'checked_at': dt.datetime.now(dt.UTC).isoformat(), 'before': len(queued), 'added': [], 'rejected': []}
    formats = [f for f in make.jload(ROOT / 'state/formats.json', []) if f.get('look') == 'anime' and not f.get('style')]
    briefs = make.jload(ROOT / 'state/story_briefs.json', [])
    rules = (ROOT / 'WRITING.md').read_text(encoding='utf-8')
    max_new = min(2, max(0, 6 - len(queued)))
    try:
        for index in range(max_new):
            previous = queued[-1].get('format') if queued else (history[-1].get('format') if history else None)
            used_titles = {s.get('title') for s in history + queued}
            brief = next((b for b in briefs if b['title'] not in used_titles and b['format'] != previous), None)
            fmt = next(f for f in formats if f['id'] == brief['format']) if brief else random.choice([f for f in formats if f['id'] != previous])
            avoid = [{'title': h.get('title'), 'cast': h.get('cast', list(h.get('characters', {})))} for h in (history[-80:] + queued)]
            if brief is None:
                brief = cloud_json(f'''Plan ONE new surreal anime story, not the full script yet.
Return JSON {{"id":"unique_slug","format":"{fmt['id']}","title":"In This World ...",
"rule":"one exact rule and its one limitation","cast":["new names"],"beats":["six causal beats"],"visual_constraints":"locations and props"}}.
Choose a small visible magical change to an everyday object or action. Avoid life-hour trading, time travel,
rewinds, invisible numerical counters and vague memory exchange; they easily contradict themselves.
Use 2-3 people, one practical obstacle, one fair clue in beat 2, and a reveal that uses that clue in beat 4-5.
The resolution must require a human choice, not a new magical exception. Explain why the problem cannot be
solved immediately. Beat 6 shows a concrete changed relationship. No surprise death or new final-scene character.
Use exactly six distinct beats. Each can be narrated in 25-32 words and filmed with three quiet shots.
Do not reuse these premises or cast: {json.dumps(avoid)}
Example of the required planning detail (do not copy its story): {json.dumps(briefs[0] if briefs else {})}
Editorial brief: {rules}''', f'{index}-plan')
                if not isinstance(brief, dict) or len(brief.get('beats', [])) != 6 or not brief.get('rule'):
                    raise ValueError('Cloud planner returned no complete six-beat rule-consistent blueprint')
                brief['format'] = fmt['id']
                (ROOT / 'work/cloud-writer' / f'{index}-blueprint.json').write_text(json.dumps(brief, indent=2), encoding='utf-8')
            prompt = f'''Write ONE finished, original Paper Crane Tales story as JSON. Follow this editorial brief exactly:
{rules}
Required format: {json.dumps(fmt)}
Immutable story blueprint (if present, follow its rule, title, cast and six beats; do not invent a different premise): {json.dumps(brief)}
Already used stories/cast; invent a distinctly different premise and new names: {json.dumps(avoid)}
Plan the magic rule, the constraint, and the final reveal before writing. Check cause/effect and word counts silently.
Use six scenes, each say 25-32 words. Each "video" is ONE string (not an object or list) containing [0-4s], [4-7s] and [7-10s].
Return the complete script JSON, not an outline.'''
            script = cloud_json(prompt, f'{index}-draft')
            review = {}
            for attempt in range(3):
                script['format'] = fmt['id']
                errors = validate(script, history, queued)
                if not errors:
                    review = cloud_json(f'''Independently edit this surreal retro-anime story for teens/adults, not a Roblox comedy.
Score each criterion 1-10; 5 is average, 8 is strong. Criteria: {', '.join(CRITERIA)}.
The quiet emotional payoff may be tender, surprising OR funny; a forced joke or escalating spectacle is not required.
Check the actual magical rule stays consistent, every reveal is set up, characters and motives are introduced,
each scene causes the next, visuals show the narrated action, and no scene requires unreadable text or a crowd.
Do not reward generic morals, arbitrary magic exceptions or disconnected twists. Do not rubber-stamp the story.
Return {{"scores":{{criterion:number for all seven criteria}},"weakest":"specific defect or none","fixes":["concrete changes"]}}.
Immutable blueprint, if any: {json.dumps(brief)}
SCRIPT: {json.dumps(script, ensure_ascii=False)}''', f'{index}-{attempt}-review', prefer_meta=True)
                    print('editor scores', json.dumps(review.get('scores', {})), 'weakest:', str(review.get('weakest', ''))[:180])
                    name = dt.datetime.now(dt.UTC).strftime('%Y%m%d_%H%M%S') + f'_{index:02d}_{fmt["id"]}.json'
                    if brief:
                        script['story_brief'] = brief['id']
                    if save_accepted(script, review, history, queued, queue_dir / name):
                        report['added'].append(script['title']); queued.append(script)
                        print('QUEUED', script['title']); break
                if attempt == 2:
                    report['rejected'].append({'title': script.get('title'), 'errors': errors, 'review': review})
                    print('REJECTED; no script queued'); break
                fixes = errors + review.get('fixes', [])
                script = cloud_json(f'''Rewrite the full script JSON. Preserve the one core magic rule and fix these exact problems:
{json.dumps(fixes)}. Every say must have 25-32 words; exactly six scenes.
Each "video" is ONE string containing [0-4s], [4-7s] and [7-10s].
Keep the same schema and obey this brief: {rules}
IMMUTABLE BLUEPRINT: {json.dumps(brief)}. Do not change its rule, title, cast, or six-scene causal sequence.
SCRIPT: {json.dumps(script, ensure_ascii=False)}''', f'{index}-{attempt}-rewrite')
        report['queue_count'] = len(queued)
        latest = max((h.get('t', 0) for h in history if h.get('id')), default=0)
        report['hours_since_upload'] = round((time.time() - latest) / 3600, 2) if latest else None
        if (max_new and not report['added']) or not queued or (latest and time.time() - latest > 36 * 3600):
            raise RuntimeError('Cloud maintenance needs attention; see state/cloud_health.json')
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {str(exc)[:250]}'
        raise
    finally:
        (ROOT / 'state/cloud_health.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        if os.environ.get('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
                f.write('## Paper Crane Tales cloud maintenance\n```json\n' + json.dumps(report, ensure_ascii=False, indent=2) + '\n```\n')


if __name__ == '__main__':
    main()
