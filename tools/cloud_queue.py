"""Bounded script writing + editorial review, executed only on GitHub-hosted runners."""
import datetime as dt
import re
from difflib import SequenceMatcher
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


def repeated(line, items):
    def clean(text):
        return re.findall(r"[a-z0-9]+", text.lower())
    for item in items:
        prev = item.get("dialogue") or (item.get("scenes") or [{}])[0].get("say", "")
        if not prev:
            continue
        if SequenceMatcher(None, clean(line), clean(prev)).ratio() >= 0.72:
            return True
        if "|" in prev and clean(prev.split("|")[-1]) == clean(line.split("|")[-1]):
            return True
    return False


def validate(s, history, queued):
    errors = []
    title = s.get('title') if isinstance(s.get('title'), str) else ''
    if not isinstance(title, str) or not title.startswith('In This World') or len(title) > 60:
        errors.append('Title must begin In This World and be at most 60 characters')
    if any(h.get('title', '').casefold() == title.casefold() for h in history + queued):
        errors.append('Duplicate title')
    names = set().union(*(set(q.get('characters', {})) for q in queued)) if queued else set()
    names.update(n for h in history for n in h.get('cast', []))
    chars = s.get('characters') if isinstance(s.get('characters'), dict) else {}
    if not isinstance(chars, dict) or not chars or names.intersection(chars):
        used = ', '.join(sorted(names.intersection(chars))) if isinstance(chars, dict) else ''
        errors.append('Need a new cast, with fixed full appearances'
                      + (f' (these names are already used: {used})' if used else ' (characters must be a name-to-appearance map)'))
    if s.get('music_mood') not in {'emotional', 'mystery', 'dramatic', 'epic', 'funny'}:
        errors.append('Invalid music_mood')
    if not isinstance(s.get('tags'), list) or len(s['tags']) != 15 or not all(isinstance(t, str) for t in s['tags']):
        errors.append('Need exactly 15 tags')
    banter = s.get('mode') == 'banter'
    style_tag = '#animecomedy' if banter else '#retroanime'
    if not isinstance(s.get('description'), str) or not all(t in s.get('description', '') for t in ('#anime', '#shorts', '#animestory', style_tag)):
        errors.append('Missing required description hashtags')
    scenes = s.get('scenes', [])
    micro = s.get('duration_seconds') == 10
    count, low, high = (1, 15, 22) if micro else (6, 25, 32)
    if not isinstance(scenes, list) or len(scenes) != count:
        return errors + [f'Need exactly {count} scenes']
    for i, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            errors.append(f'Scene {i} must be an object'); continue
        line = scene.get('say', '')
        if not isinstance(line, str):
            errors.append('say must be a single string')
            continue
        if banter:
            turns = line.split('|')
            if len(chars) != 2 or len(turns) != 3 or any(not t.strip() for t in turns):
                errors.append('Need two speakers and three nonempty turns separated by |')
            if repeated(line, history + queued):
                errors.append('Repeated dialogue: change the premise and punchline')
        words = len(line.replace('|', ' ').split())
        if not low <= words <= high:
            errors.append(f'Scene {i} narration has {words} words; must have {low}-{high}')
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
    starters = make.jload(ROOT / 'state/micro_drafts.json', [])
    used_starters = {make.jload(p, {}).get('title') for p in (ROOT / 'state/script_failed').glob('*.json')}
    # Rotate rejected drafts out of the front of the line across runs.
    attempts_path = ROOT / 'state/draft_attempts.json'
    attempts = make.jload(attempts_path, {})
    starters.sort(key=lambda s: attempts.get(s['title'], 0))
    emergency = os.getenv("EMERGENCY_REFILL") == "1"
    max_new = min(1 if emergency else 3, max(0, 12 - len(queued)))
    try:
        for index in range(max_new):
            previous = (queued or history or [{}])[-1].get('format')
            fmt = random.choice([f for f in formats if f['id'] != previous])
            titles = [item.get('title') for item in history + queued]
            starter = next((s for s in starters if s['title'] not in titles and s['title'] not in used_starters
                            and s['format'] != previous), None)
            if starter:
                attempts[starter['title']] = attempts.get(starter['title'], 0) + 1
                attempts_path.write_text(json.dumps(attempts, indent=2) + '\n', encoding='utf-8')
                used_starters.add(starter['title'])
                fmt = next(f for f in formats if f['id'] == starter['format'])
            names = sorted({name for item in history + queued
                            for name in (item.get('cast') or item.get('characters', {}))})
            prompt = f'''Write one original 10-second Paper Crane Tales episode as JSON.
Return format, title, description, music_mood, tags, characters, and scenes.
Theme: {fmt["id"].replace("_", " ")}. Adapt to a single visible event.
Two original adults bickering in modern cinematic Japanese 2D anime, grounded lighting and facial acting.
One location, one absurd misunderstanding or impossible rule, one complete joke in 10 seconds. Start mid-conflict on frame one.
Use a new problem, prop and reversal. No lore, setup narration, cliffhanger or CTA.
Required format: {fmt['id']}. Title begins In This World, under 60 characters. Never spoil the punchline.
characters must be a map of two unused names to age, outfit, hair and voice. First left, second right.
Exactly one scene with keys say, video, sfx. say is ONE string: "accusation|defensive retort|killer comeback".
Exactly two | separators. 18-22 total words of fast colloquial American English. Left, right, left.
No speaker labels. Mild sarcasm and playful insults. No slurs. The last line must be funny on its own, even if a prop fails to move. A deadpan reaction can seal the joke.
video is a string with [0-4s] immediate visual conflict, [4-7s] visible complication, [7-10s] punchline
and reaction, same location. Both faces visible. No written words. sfx is []. music_mood is funny.
Exactly 15 English tags. Description includes #anime #shorts #animestory #animecomedy.
Titles to avoid: {json.dumps(titles)}
Names to avoid: {json.dumps(names)}'''
            feedback = ''
            tries = 1 if starter and os.getenv("FAST_REVIEW") and attempts[starter["title"]] == 1 else 3
            for attempt in range(tries):
                script = starter if attempt == 0 and starter else cloud_json(prompt + feedback, f'{index}-{attempt}-draft')
                if not isinstance(script, dict):
                    feedback = '\nReturn the complete JSON object with exactly one scene.'
                    continue
                if script is starter:
                    print('Reviewing original draft:', script['title'])
                if not isinstance(script.get('music_mood'), str):
                    script['music_mood'] = 'funny'
                script.update(format=fmt['id'], duration_seconds=10, mode='banter')
                errors = validate(script, history, queued)
                review = {}
                if not errors:
                    review = cloud_json(f'''Independently review this 10-second modern anime comedy. Two adults argue in fast English. The three lines separated by | alternate left/right/left.
Score 1-10 for {', '.join(CRITERIA)}. For escalation, one visible consequence is sufficient at this length.
Judge whether the hook is immediately visible,
the rule and payoff read in three quick shots, and the dialogue sounds spontaneous and the entire joke lands before ten seconds. Reject unresolved endings.
Do not reward complexity, repetition, or a twist that relies on unstated information.
Return {{"scores":{{criterion:number for all seven criteria}},"weakest":"specific defect or none","fixes":["concrete changes"]}}.
Script: {json.dumps(script, ensure_ascii=False)}''', f'{index}-{attempt}-review', prefer_meta=True)
                    name = dt.datetime.now(dt.UTC).strftime('%Y%m%d_%H%M%S') + f'_{index:02d}_{fmt["id"]}.json'
                    if not isinstance(review, dict):
                        review = {}
                    if save_accepted(script, review, history, queued, queue_dir / name):
                        report['added'].append(script['title'])
                        queued.append(script)
                        print('QUEUED', script['title'])
                        break
                if attempt == tries - 1:
                    report['rejected'].append({'title': script.get('title'), 'errors': errors, 'review': review})
                    print('REJECTED; no script queued')
                feedback = '\nRevise this draft: ' + json.dumps(script) + '\nFix: ' + json.dumps([errors, review.get('weakest'), review.get('fixes')])
        report['queue_count'] = len(queued)
        latest = max((h.get('t', 0) for h in history if h.get('id')), default=0)
        report['hours_since_upload'] = round((time.time() - latest) / 3600, 2) if latest else None
        if (max_new and not report['added']) or not queued or (not emergency and latest and time.time() - latest > 36 * 3600):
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
