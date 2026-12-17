import json
import unittest
from pathlib import Path
import make
from tools.cloud_queue import validate, repeated

class BanterTests(unittest.TestCase):
    def setUp(self):
        self.drafts = json.loads((Path(__file__).parents[1]/"state/micro_drafts.json").read_text())

    def test_all_drafts(self):
        for i, draft in enumerate(self.drafts):
            self.assertEqual(validate(draft, [], self.drafts[:i]), [])
            scene = draft["scenes"][0]
            prompt = make.video_prompt(scene, draft["characters"], native=True)
            self.assertIn("Lip-sync", prompt)
            self.assertNotIn("no dialogue", prompt)
            for turn in scene["say"].split("|"):
                self.assertIn(turn, prompt)

    def test_repeated_payoff(self):
        self.assertTrue(repeated("Oh|Hey|You owe me!", [{"dialogue":"Wait|What|You owe me?"}]))

    def test_missing_ending(self):
        line = self.drafts[0]["scenes"][0]["say"]
        make.verify_line(line, line.replace("|", " "))
        with self.assertRaises(make.QualityReject):
            make.verify_line(line, line.rsplit("|", 1)[0])
