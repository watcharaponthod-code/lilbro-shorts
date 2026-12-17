"""Publish an inspected cloud render, without paying to generate the same scenes again."""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make

FIELDS = ('format', 'title', 'description', 'music_mood', 'tags', 'characters', 'scenes', 'duration_seconds')


def find_script(script, queue, history):
    if any(h.get('id') and h.get('title') == script.get('title') for h in history):
        raise ValueError('This title already has a published video; refusing a duplicate')
    matches = [p for p in queue if all(make.jload(p, {}).get(k) == script.get(k) for k in FIELDS)]
    if len(matches) != 1:
        raise ValueError('Reviewed artifact must match exactly one current queued script')
    return matches[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('artifact_dir', type=Path)
    ap.add_argument('--run-id', required=True)
    args = ap.parse_args()
    finals = list(args.artifact_dir.rglob('final.mp4'))
    if len(finals) != 1:
        raise ValueError('Expected exactly one reviewed final.mp4')
    final = finals[0]
    script = make.jload(final.parent / 'script.json', None)
    if not script or script.get('look') != 'anime':
        raise ValueError('Missing anime script alongside final.mp4')
    hist = make.jload(make.STATE / 'history.json', [])
    queued = find_script(script, list((make.STATE / 'script_queue').glob('*.json')), hist)
    reason = make.stop_reason()
    if reason:
        raise RuntimeError('Cannot publish now: ' + reason)
    probe = json.loads(make.sh(make.FP, '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(final),
                              capture_output=True, text=True).stdout)
    streams = probe['streams']
    video = next(s for s in streams if s['codec_type'] == 'video')
    if not any(s['codec_type'] == 'audio' for s in streams):
        raise ValueError('Reviewed render has no audio stream')
    duration = float(probe['format']['duration'])
    micro = script.get('duration_seconds') == 10
    duration_ok = abs(duration - 10) <= 0.05 if micro else 45 <= duration <= 150
    if not duration_ok or video['width'] >= video['height']:
        expected = '10' if micro else '45-150'
        raise ValueError(f'Reviewed render must be a {expected} second portrait Short')
    video_id = make.upload(final, script)
    now = time.time()
    record = {'id': video_id, 't': now, 'format': script['format'], 'title': script['title'],
              'why': 'codex-reviewed-artifact', 'source_run': args.run_id,
              'cast': list(script.get('characters', {}))}
    if script.get("mode") == "banter":
        record["dialogue"] = script["scenes"][0]["say"]
    hist.append(record)
    (make.STATE / 'history.json').write_text(json.dumps(hist[-500:], ensure_ascii=False, indent=1), encoding='utf-8')
    queued.unlink()
    with (make.STATE / 'runs.jsonl').open('a', encoding='utf-8') as f:
        f.write(json.dumps({**record, 'url': f'https://youtube.com/shorts/{video_id}', 'dur': duration}) + '\n')
    print('UPLOADED https://youtube.com/shorts/' + video_id)


if __name__ == '__main__':
    main()
