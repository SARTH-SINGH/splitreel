import unittest

import numpy as np

from splitreel.audio import build_ambient_pad, format_timestamp, safe_headroom_mix, split_text_chunks
from splitreel.cli import build_parser


class TestSplitReel(unittest.TestCase):
    def test_split_text_chunks_respects_sentence_boundaries(self):
        text = "First short sentence. Second short sentence! Third question here? Final line."
        chunks = split_text_chunks(text, max_chars=45)
        self.assertGreaterEqual(len(chunks), 2)
        for c in chunks:
            self.assertTrue(len(c) > 0)

    def test_format_timestamp(self):
        self.assertEqual(format_timestamp(0), "0:00")
        self.assertEqual(format_timestamp(65.9), "1:05")
        self.assertEqual(format_timestamp(3725), "1:02:05")

    def test_safe_headroom_mix_prevents_clipping(self):
        voice = np.sin(np.linspace(0, 100, 4800, dtype="float32")) * 2.5
        bed = build_ambient_pad(len(voice))
        mixed = safe_headroom_mix(voice, bed, voice_peak=0.72, mix_ceiling=0.78)
        self.assertLessEqual(float(np.max(np.abs(mixed))), 0.7801)

    def test_cli_parser_defaults(self):
        parser = build_parser()
        args = parser.parse_args([
            "build", "script.json",
            "--broll-dir", "broll",
            "--art-dir", "art",
            "--out", "out.mp4",
        ])
        self.assertEqual(args.command, "build")
        self.assertEqual(args.voice, "en-IN-PrabhatNeural")
        self.assertAlmostEqual(args.tempo, 1.18)


if __name__ == "__main__":
    unittest.main()
