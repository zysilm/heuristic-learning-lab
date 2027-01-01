import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from projects.dex5s_pen_spinning.evaluation import judge as j


class JudgeTests(unittest.TestCase):
    def test_encoded_policy(self):
        for codec in ("bz2", "gzip", "lzma", "zlib"):
            with self.subTest(codec=codec):
                source = f"""import base64, struct, {codec} as codec
encoded = base64.b85encode(codec.compress(struct.pack("<f", 7)))
value, = struct.unpack("<f", codec.decompress(base64.b85decode(encoded)))
def play(e): return [], [[value] * 22]
"""
                np.testing.assert_array_equal(j.generate(source.encode(), np.zeros(6)), 7)

    def test_standard_library_import(self):
        source = b"from fractions import Fraction\ndef play(e):return [],[[float(Fraction(1,2))]*22]"
        np.testing.assert_array_equal(j.generate(source, np.zeros(6)), 0.5)

    def test_missing_import(self):
        with self.assertRaisesRegex(RuntimeError, "module 'missing_policy_module' unavailable"):
            j.generate(b"import missing_policy_module", np.zeros(6))

    def test_action_validation(self):
        for source in [
            b"def play(e):return [],[]",
            b"def play(e):return [],[[0]*20]",
            b"def plan(e):return [[0]]",
            b"def play(e):return [],[[float('nan')]*22]",
        ]:
            with self.assertRaises((ValueError, RuntimeError)):
                j.generate(source, np.zeros(6))
        targets = j.generate(
            b"import numpy as np\ndef plan(e):return np.zeros((1,3000,22))", np.zeros(6)
        )
        self.assertEqual(targets.shape, (3000, 22))

    def test_freeze(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(j, "PRIVATE", Path(tmp)),
        ):
            test = Path(tmp) / "candidate.py"
            test.write_text("play=lambda e:([],[[0]*22])")
            identity = j.freeze(test)
            self.assertEqual(identity, j.freeze(test))
            frozen = Path(tmp) / identity / "policy.py"
            frozen.chmod(0o600)
            frozen.write_text("pass")
            with self.assertRaises(ValueError):
                j.evaluate(identity, 1, 1)


if __name__ == "__main__":
    unittest.main()
