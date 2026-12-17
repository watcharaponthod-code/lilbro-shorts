"""Offline structural checks for reviewed scripts; story/visual quality still requires editorial review."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    history = json.loads((ROOT / 'state/history.json').read_text(encoding='utf-8'))
    titles = {h.get('title', '').casefold() for h in history if h.get('id')}
    formats = {f['id'] for f in json.loads((ROOT / 'state/formats.json').read_text(encoding='utf-8')) if f.get('look') == 'anime'}
    errors = []
    names = set()
    previous_format = None
    paths = sorted((ROOT / 'state/script_queue').glob('*.json'))
    for path in paths:
        try:
            s = json.loads(path.read_text(encoding='utf-8'))
            def check(condition, message):
                if not condition:
                    errors.append(f'{path.name}: {message}')
            title = s.get('title', '')
            check(0 < len(title) <= 60, 'title must be 1-60 characters')
            check(title.casefold() not in titles, 'duplicate queued/published title')
            titles.add(title.casefold())
            check(s.get('format') in formats, 'format must be registered as anime')
            check(s.get('format') != previous_format, 'do not repeat adjacent format families')
            previous_format = s.get('format')
            check(s.get('music_mood') in {'funny', 'mystery', 'dramatic', 'emotional', 'epic'}, 'invalid music mood')
            check(len(s.get('tags', [])) == 15, 'need exactly 15 tags')
            check(all(t in s.get('description', '') for t in ['#anime', '#shorts', '#animestory', '#animecomedy' if s.get('mode') == 'banter' else '#retroanime']), 'missing hashtags')
            characters = s.get('characters', {})
            check(bool(characters), 'characters required')
            check(not (set(characters) & names), 'reused cast name in queue')
            names.update(characters)
            scenes = s.get('scenes', [])
            micro = s.get('duration_seconds') == 10
            count, low, high = (1, 15, 22) if micro else (6, 25, 32)
            check(len(scenes) == count, f'need {count} scenes')
            for i, sc in enumerate(scenes, 1):
                words = len(sc.get('say', '').replace('|', ' ').split())
                check(low <= words <= high, f'scene {i}: narration has {words} words, expected {low}-{high}')
                check(isinstance(sc.get('video'), str) and all(t in sc['video'] for t in ['[0-4s]', '[4-7s]', '[7-10s]']), f'scene {i}: missing shot timing')
                check(isinstance(sc.get('sfx'), list), f'scene {i}: sfx must be a list')
        except (ValueError, TypeError, KeyError) as exc:
            errors.append(f'{path.name}: {exc}')
    for error in errors:
        print(error)
    print(f'{len(paths)} scripts checked; {len(errors)} errors. Editorial review is separate.')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
