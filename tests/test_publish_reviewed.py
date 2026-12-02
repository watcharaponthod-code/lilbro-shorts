import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import publish_reviewed as publisher


class ReviewedPublicationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = self.root / 'state'
        queue = self.state / 'script_queue'
        queue.mkdir(parents=True)
        self.script = dict(format='anime_test', title='Reviewed title', description='Description',
                           music_mood='emotional', tags=['anime'], characters={'A': 'Person'}, scenes=[])
        self.queued = queue / '001.json'
        self.queued.write_text(json.dumps(self.script))
        self.artifact = self.root / 'render'
        self.artifact.mkdir()
        (self.artifact / 'final.mp4').write_bytes(b'fixture')
        (self.artifact / 'script.json').write_text(json.dumps({**self.script, 'look': 'anime'}))

    def test_refuses_already_published_story(self):
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            publisher.find_script(self.script, [self.queued], [{'id': 'existing', 'title': self.script['title']}])

    def test_refuses_modified_or_unqueued_render(self):
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            publisher.find_script({**self.script, 'scenes': ['changed']}, [self.queued], [])

    def test_publishes_and_records_verified_render_once(self):
        probe = {'streams': [{'codec_type': 'video', 'width': 1080, 'height': 1920}, {'codec_type': 'audio'}], 'format': {'duration': '65'}}
        with patch.object(publisher.make, 'STATE', self.state), \
             patch.object(publisher.make, 'stop_reason', return_value=None), \
             patch.object(publisher.make, 'sh', return_value=SimpleNamespace(stdout=json.dumps(probe))) as shell, \
             patch.object(publisher.make, 'upload', return_value='published-id') as upload, \
             patch.object(sys, 'argv', ['publish', str(self.artifact), '--run-id', '123']):
            publisher.main()
        self.assertEqual(upload.call_count, 1)
        self.assertTrue(shell.call_args.kwargs['capture_output'])
        self.assertFalse(self.queued.exists())
        self.assertEqual(json.loads((self.state / 'history.json').read_text())[0]['id'], 'published-id')
