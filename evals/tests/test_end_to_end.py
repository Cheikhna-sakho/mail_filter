"""The whole `run` command, offline: the embeddings come from a cache written by the test,
so nothing is sent and the result is the same on every machine."""

import contextlib
import io
import os
import shutil
import tempfile
import unittest

from app.api.cache import Cache
from app.api.client import Gate
from app.config import parse_args
from app.dataset.csv_file import read_mails, write_folders, write_mails
from app.evaluation.evaluate import evaluate
from app.methods.common import state_text

from .helpers import NONE, mail

TOPICS = {"Factures": [1, 0, 0], "Banque": [0, 1, 0], "Projet": [0, 0, 1]}


def dataset():
    mails = []
    for day in range(60):
        for n, folder in enumerate(TOPICS):
            mails.append(mail(folder, f"expediteur{day % 4}@{folder.lower()}.fr", excerpt=f"{folder} {day}",
                              date=f"2026-{1 + day // 28:02d}-{1 + day % 28:02d} {9 + n:02d}:00"))
        if day % 3 == 0:  # a kind of mail no folder exists for
            mails.append(dict(mail(NONE, "inconnu@ailleurs.fr", excerpt=f"Autre {day}",
                                   date=f"2026-{1 + day // 28:02d}-{1 + day % 28:02d} 15:00"), original_folder="Divers"))
    return mails


class EndToEndTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        mails = dataset()
        write_mails(os.path.join(self.dir, "mails.csv"), mails)
        mails = read_mails(os.path.join(self.dir, "mails.csv"))   # the split is assigned on reading
        write_folders(os.path.join(self.dir, "folders.csv"),
                      [{"folder": f, "mail_count": 60, "description_fr": "", "description_en": ""} for f in TOPICS])
        cache = Cache(os.path.join(self.dir, "api_cache.json.gz"))
        for m in mails:
            topic = m["excerpt"].split()[0]
            vector = TOPICS.get(topic, [0.6, 0.6, 0.5])  # the unknown kind looks a bit like everything
            cache.set(Cache.key("embed", "mistral-embed", state_text(m, "fr")), {"vector": vector, "tokens": 10, "ms": 3})
        cache.save()

    def tearDown(self):
        shutil.rmtree(self.dir)
        Gate.open, Gate.reason = True, ""

    def run_evals(self):
        with contextlib.redirect_stdout(io.StringIO()):
            evaluate(parse_args(["run", "--dataset", self.dir, "--offline", "--chronological", "--curve"]))
        with open(os.path.join(self.dir, "report.md"), encoding="utf-8") as f:
            return f.read()

    def test_report_from_the_cache_only(self):
        report = self.run_evals()
        self.assertIn("Chronological mode", report)
        self.assertIn("History (nearest neighbors)", report)
        self.assertIn("## 2. Filing automatically", report)
        self.assertNotIn("Jev,", report)          # not in the cache, and nothing may be sent
        self.assertNotIn("Traceback", report)
        with open(os.path.join(self.dir, "results_detail.csv"), encoding="utf-8-sig") as f:
            detail = f.read()
        self.assertIn("history_prediction", detail.splitlines()[0])
        self.assertEqual({line.split(",")[0] for line in detail.splitlines()[1:]}, {"validation", "test"})

    def test_history_files_the_known_kinds_and_leaves_the_unknown_one(self):
        report = self.run_evals()
        row = next(line for line in report.splitlines() if line.startswith("| History (nearest neighbors) | 0."))
        cells = [c.strip() for c in row.split("|")]
        self.assertIn("100.0%", cells[6])                     # test: correct among filed
        self.assertTrue(cells[7].startswith("0.0%"), cells)   # test: "no folder" mails filed anyway
        self.assertIn("similarity floor", row)

    def test_suggestions_section(self):
        report = self.run_evals()
        self.assertIn("## 1b. Suggestions", report)
        section = report.split("## 1b.")[1].split("## 2.")[0]
        row = next(line for line in section.splitlines() if line.startswith("| History"))
        self.assertIn("100.0%", row.split("|")[3])   # right folder among the first 3

    def test_history_only_runs_neither_jev_nor_the_llm(self):
        from unittest import mock
        with mock.patch("app.evaluation.evaluate.jev_classify") as jev, \
                mock.patch("app.evaluation.evaluate.llm_classify") as llm, \
                mock.patch.dict(os.environ, {"TYPESAFE_API_KEY": "x", "LLM_API_KEY": "x"}), \
                contextlib.redirect_stdout(io.StringIO()):
            evaluate(parse_args(["run", "--dataset", self.dir, "--offline", "--chronological", "--history-only"]))
        jev.assert_not_called()
        llm.assert_not_called()
        with open(os.path.join(self.dir, "report.md"), encoding="utf-8") as f:
            self.assertIn("History (nearest neighbors)", f.read())

    def test_same_cache_same_report(self):
        self.assertEqual(self.run_evals(), self.run_evals())

    def test_the_cache_file_is_the_same_bytes_when_rewritten(self):
        path = os.path.join(self.dir, "api_cache.json.gz")
        with open(path, "rb") as f:
            before = f.read()
        cache = Cache(path)
        cache.changes = 1
        cache.save()
        with open(path, "rb") as f:
            self.assertEqual(f.read(), before)


if __name__ == "__main__":
    unittest.main()
