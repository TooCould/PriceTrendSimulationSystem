import json
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from gold.cli import main


class CliTests(unittest.TestCase):
    def test_local_workflow(self):
        with TemporaryDirectory() as folder, chdir(folder):
            with redirect_stderr(StringIO()) as errors:
                self.assertEqual(main(["assets", "list"]), 1)
                self.assertIn("gold init", errors.getvalue())
                self.assertFalse(Path("data/gold.db").exists())
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(main(["init"]), 0)
                self.assertEqual(main(["init"]), 0)
                self.assertEqual(main(["assets", "list"]), 0)
                self.assertIn("XAUUSD", output.getvalue())
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(main(["assets", "list", "--json"]), 0)
                self.assertEqual(json.loads(output.getvalue()), [{
                    "id": "AST-001", "symbol": "XAUUSD", "name": "黄金",
                    "category": "贵金属", "unit": "美元/金衡盎司"
                }])
