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

    def test_malformed_provider_reply(self):
        draft = self.drafts[0]
        draft.update(tags=None, characters=None, title=None, description=None)
        draft["scenes"][0]["say"] = ["a", "b"]
        self.assertTrue(validate(draft, [], []))

    def test_native_copy(self):
        import tempfile
        from unittest.mock import patch, Mock
        from types import SimpleNamespace
        probe = {"format": {"duration": "10"}, "streams": [
            {"codec_type": "video", "width": 720, "height": 1280}, {"codec_type": "audio"}]}
        line = self.drafts[0]["scenes"][0]["say"]
        model = Mock()
        model.transcribe.return_value = ([SimpleNamespace(text=line.replace("|", " "))], None)
        with tempfile.TemporaryDirectory() as tmp, patch.dict("sys.modules", {
                "faster_whisper": SimpleNamespace(WhisperModel=lambda *a, **kw: model)
        }), patch.object(make.subprocess, "check_output", side_effect=[json.dumps(probe), bytes(64)]):
            source = Path(tmp) / "input.mp4"
            source.write_bytes(b"original audio and video")
            final, duration = make.native_short(source, Path(tmp), line)
            self.assertEqual(duration, 10)
            self.assertEqual(final.read_bytes(), source.read_bytes())
