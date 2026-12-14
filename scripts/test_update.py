import json
import unittest
from datetime import datetime
from http.client import IncompleteRead
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import update


class UpdateTests(unittest.TestCase):
    @patch("update.sleep")
    @patch("update.urlopen")
    def test_retry_interrupted_pubmed_batch(self, urlopen, sleep):
        response = urlopen.return_value.__enter__.return_value
        response.read.side_effect = [IncompleteRead(b"partial"), b"<PubmedArticleSet/>"]
        result = update.pubmed_get("efetch", {"id": "123"})
        self.assertEqual(result, b"<PubmedArticleSet/>")
        self.assertEqual(urlopen.call_count, 2)
        self.assertEqual(*urlopen.call_args_list)

    @patch("update.sleep")
    @patch("update.urlopen")
    def test_exhausted_retries_keep_old_and_continue(self, urlopen, sleep):
        urlopen.return_value.__enter__.return_value.read.side_effect = IncompleteRead(b"partial")
        today = datetime.now(update.TIMEZONE).date().isoformat()
        old = dict(journal="A", doi="old", date=today)
        new = dict(journal="B", doi="new", date=today, articleType="Article")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "papers.json"
            output.write_text(json.dumps({"papers": [old]}))
            (root / "journals.json").write_text(json.dumps([{"name": "A", "pubmed": "A"}, {"name": "B"}]))
            with patch.multiple(update, ROOT=root, OUTPUT=output), patch.object(
                update, "fetch_journal", side_effect=[[], [], [new], []]
            ):
                update.main()
            result = json.loads(output.read_text(encoding="utf8"))
            self.assertEqual(urlopen.call_count, 4)
            self.assertEqual(result["failedSources"], ["A · PubMed"])
            self.assertEqual({p["doi"] for p in result["papers"]}, {"old", "new"})
