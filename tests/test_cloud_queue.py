import importlib.util
import json
import tempfile
import unittest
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
        return json.loads(next((ROOT / 'state/script_queue').glob('*.json')).read_text())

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


if __name__ == '__main__':
    unittest.main()
