import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ['LOOK'] = 'anime'
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = self.root / 'state'
        self.state.mkdir()
        self.script = {'format': 'anime_test', 'title': 'Test', 'scenes': [
            {'say': 'Test narration', 'video': 'Test scene', 'sfx': []} for _ in range(6)]}

    def run_main(self, args=(), **overrides):
        replacements = dict(D=self.root, STATE=self.state, LOOK='anime',
                            stop_reason=lambda: None, refresh_stats=lambda h: None,
                            drain_queue=lambda h: False, tts=lambda *a: None,
                            dur=lambda p: 10, assemble=lambda *a: (self.root / 'final.mp4', 60))
        replacements.update(overrides)
        with patch.multiple(make, **replacements), patch.object(sys, 'argv', ['make.py', *args]), contextlib.redirect_stdout(io.StringIO()):
            make.main()

    def test_empty_anime_queue_fails_without_using_fallback_writer(self):
        calls = []
        def fallback(*a):
            calls.append(True)
            raise make.QualityReject('bad fallback')
        with self.assertRaises(SystemExit) as caught:
            self.run_main(pick_format=lambda *a: ({'id': 'anime_test'}, 'test'), quality_script=fallback)
        self.assertEqual(caught.exception.code, 1)
        self.assertEqual(calls, [])
        self.assertIn('script queue empty', (self.state / 'runs.jsonl').read_text())

    def test_quality_rejection_reports_failure(self):
        def reject(*a):
            raise make.QualityReject('below bar')
        with patch.dict(os.environ, {'FORCE_FORMAT': 'anime_test'}), self.assertRaises(SystemExit) as caught:
            self.run_main(pick_format=lambda *a: ({'id': 'anime_test'}, 'forced'), quality_script=reject)
        self.assertEqual(caught.exception.code, 1)

    def test_upload_failure_keeps_queued_script(self):
        q = self.state / 'script_queue'
        q.mkdir()
        script_path = q / '001.json'
        script_path.write_text(json.dumps(self.script))
        clips = self.root / 'clips'
        clips.mkdir()
        for i in range(1, 7):
            (clips / f'clip{i}.mp4').write_bytes(b'clip')
        def fail_upload(*a):
            raise RuntimeError('temporary upload outage')
        with self.assertRaises(SystemExit):
            self.run_main(['--clips', str(clips)], upload=fail_upload)
        self.assertTrue(script_path.exists(), 'Do not consume a script before upload succeeds')

    def test_successful_upload_consumes_script_and_records_video(self):
        q = self.state / 'script_queue'
        q.mkdir()
        script_path = q / '001.json'
        script_path.write_text(json.dumps(self.script))
        clips = self.root / 'clips'
        clips.mkdir()
        for i in range(1, 7):
            (clips / f'clip{i}.mp4').write_bytes(b'clip')
        self.run_main(['--clips', str(clips)], upload=lambda *a: 'video-id')
        self.assertFalse(script_path.exists())
        self.assertEqual(json.loads((self.state / 'history.json').read_text())[-1]['id'], 'video-id')

    def test_missing_footage_does_not_discard_a_reviewed_script(self):
        q = self.state / 'script_queue'
        q.mkdir()
        script_path = q / '001.json'
        script_path.write_text(json.dumps(self.script))
        with self.assertRaises(SystemExit):
            self.run_main(['--clips', str(self.root / 'missing')])
        self.assertTrue(script_path.exists())

    def test_failed_release_storage_is_not_reported_as_durable_queue(self):
        from types import SimpleNamespace
        with patch.object(make, 'gh', return_value=SimpleNamespace(returncode=1, stderr='storage unavailable')):
            with self.assertRaises(RuntimeError):
                make.enqueue(self.root / 'final.mp4', self.script, 'test', 'test')


if __name__ == '__main__':
    unittest.main()
