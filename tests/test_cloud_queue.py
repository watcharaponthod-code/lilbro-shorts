import importlib.util
import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CloudQueueTests(unittest.TestCase):
    def module(self):
        path = ROOT / 'tools/cloud_queue.py'
        self.assertTrue(path.exists(), 'Cloud queue maintenance must run without local Codex')
        spec = importlib.util.spec_from_file_location('cloud_queue', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def script(self):
        return {'format': 'anime_object_memories', 'title': 'In This World Test Objects Remember',
                'description': '#anime #shorts #animestory #retroanime', 'music_mood': 'emotional',
                'tags': [f'tag{i}' for i in range(15)], 'characters': {'TestPerson': 'A fictional test character'},
                'scenes': [{'say': ' '.join(['word'] * 28),
                            'video': '[0-4s] A room. [4-7s] A room. [7-10s] A room.', 'sfx': []}
                           for _ in range(6)]}

    def test_accepts_shots_returned_as_an_object_and_stores_one_string(self):
        module = self.module()
        script = self.script()
        for scene in script['scenes']:
            scene['video'] = {'0-4s': 'A room.', '[4-7s]': 'A door.', '[7-10s]': 'A desk.'}
        self.assertEqual(module.validate(script, [], []), [])
        self.assertEqual(script['scenes'][0]['video'], '[0-4s] A room. [4-7s] A door. [7-10s] A desk.')
        self.assertIn('A door.', module.make.video_prompt(script['scenes'][0], script['characters']))

    def test_rejects_duplicate_or_malformed_stories(self):
        module = self.module()
        script = self.script()
        self.assertEqual(module.validate(script, [], []), [])
        self.assertTrue(module.validate(script, [{'id': 'published', 'title': script['title']}], []))
        script['scenes'][0]['say'] = 'Too short'
        self.assertTrue(module.validate(script, [], []))

    def test_quality_gate_requires_all_criteria_and_threshold(self):
        module = self.module()
        good = {'scores': {k: 8 for k in module.CRITERIA}}
        self.assertTrue(module.accepted(good))
        self.assertFalse(module.accepted({'scores': {'hook': 10}}))
        good['scores']['logic'] = 5
        self.assertFalse(module.accepted(good))

    def test_candidate_does_not_enter_queue_without_passing_review(self):
        module = self.module()
        script = self.script()
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / 'candidate.json'
            rejected = {'scores': {k: 5 for k in module.CRITERIA}}
            self.assertFalse(module.save_accepted(script, rejected, [], [], target))
            self.assertFalse(target.exists())
            approved = {'scores': {k: 8 for k in module.CRITERIA}}
            self.assertTrue(module.save_accepted(script, approved, [], [], target))
            self.assertEqual(json.loads(target.read_text())['quality']['avg'], 8)

    def test_production_writer_refuses_local_execution(self):
        module = self.module()
        with patch.dict('os.environ', {'GITHUB_ACTIONS': 'false'}):
            with self.assertRaisesRegex(RuntimeError, 'restricted to GitHub Actions'):
                module.main()


if __name__ == '__main__':
    unittest.main()
