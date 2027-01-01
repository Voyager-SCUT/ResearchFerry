import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import record


class RecordTest(unittest.TestCase):
    def setUp(self):
        self.args = ["--code", record.__file__, "--output", __file__,
                     "--input", __file__, "--input", record.__file__,
                     "--package", "sample.lib", "--seed", "123"]
        self.data = b""

    def call(self, action, args, version="1.0"):
        regular = record.regular

        @contextlib.contextmanager
        def memory(path, create=False):
            if path != "in-memory":
                with regular(path, create) as f:
                    yield f
            elif create:
                buf = io.BytesIO()
                yield buf
                self.data = buf.getvalue()
            else:
                yield io.BytesIO(self.data)

        out = io.StringIO()
        with patch.object(record, "regular", memory), \
                patch.object(record.metadata, "version", return_value=version), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = record.main([action, "in-memory", *args])
        self.assertNotIn(Path(__file__).name, out.getvalue())
        return code, out.getvalue()

    def test_save_verify_redaction(self):
        code, result = self.call("save", self.args)
        self.assertEqual(code, 0)
        self.assertNotIn(Path(__file__).name.encode(), self.data)
        self.assertNotIn(Path(record.__file__).name.encode(), self.data)
        self.assertNotIn(b"--code", self.data)
        self.assertEqual(json.loads(self.data)["environment"]["packages"], {"sample-lib": "1.0"})
        code2, result2 = self.call("verify", self.args)
        self.assertEqual(code2, 0)
        self.assertEqual(json.loads(result)["manifest_sha256"], json.loads(result2)["manifest_sha256"])
        self.assertFalse(json.loads(result2)["rerun"])

    def test_input_order_version_seed_and_corruption(self):
        self.assertEqual(self.call("verify", self.args)[0], 1)
        self.call("save", self.args)
        swapped = self.args.copy()
        swapped[5], swapped[7] = swapped[7], swapped[5]
        for args in (swapped, self.args[:-1] + ["0"], self.args + ["--output", __file__],
                     self.args + ["--package", "/path/secret"]):
            self.assertEqual(self.call("verify", args)[0], 1)
        self.assertEqual(self.call("verify", self.args, "1.1")[0], 1)
        self.data += b" "
        self.assertEqual(self.call("verify", self.args)[0], 1)

    def test_exclusive_creation(self):
        with self.assertRaises(FileExistsError):
            with record.regular(__file__, create=True):
                self.fail("existing file opened for writing")

    @unittest.skipUnless(sys.platform.startswith("linux"), "procfs symlinks")
    def test_refuses_symlink_leaf_and_parent(self):
        for path in (f"/proc/{record.os.getpid()}/exe", "/proc/self/status"):
            with self.assertRaises(OSError):
                record.digest(path)


if __name__ == "__main__":
    unittest.main()
