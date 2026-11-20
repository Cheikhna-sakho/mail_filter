"""--embed-local: the vectors are computed here, cached like the API ones, and nothing is
sent. The model itself is replaced by a fake: no download, no optional dependency."""

import contextlib
import io
import os
import shutil
import tempfile
import unittest
from unittest import mock

from app.api import client
from app.api.cache import Cache
from app.api.client import APIError
from app.config import Config, parse_args
from app.dataset.csv_file import write_folders, write_mails
from app.evaluation.evaluate import evaluate
from app.methods.history import embeddings

from .helpers import mail
from .test_end_to_end import TOPICS, dataset


class FakeModel:
    calls = 0

    def embed(self, texts, batch_size=None):
        FakeModel.calls += 1
        for text in texts:
            topic = text.split("\n\n")[-1].split()[0]
            yield TOPICS.get(topic, [0.6, 0.6, 0.5])


class LocalEmbeddingsTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        FakeModel.calls = 0

    def tearDown(self):
        shutil.rmtree(self.dir)
        client.Gate.open, client.Gate.reason = True, ""

    def test_vectors_are_cached_under_the_model_name(self):
        cfg, cache = Config(embed_local="fake/model"), Cache(os.path.join(self.dir, "cache.json"))
        mails = [mail("Factures", excerpt="Factures 1"), mail("Banque", excerpt="Banque 1")]
        with mock.patch.object(embeddings, "local_model", return_value=FakeModel()), \
                contextlib.redirect_stdout(io.StringIO()):
            first = embeddings.compute_embeddings(cfg, cache, mails)
            second = embeddings.compute_embeddings(cfg, cache, mails)
        self.assertEqual([e["vector"] for e in first], [[1, 0, 0], [0, 1, 0]])
        self.assertEqual(first, second)
        self.assertEqual(FakeModel.calls, 1)                       # second time: the cache
        self.assertEqual((cfg.embed_model, cfg.embed_price), ("fake/model", 0.0))

    def test_offline_never_loads_the_model(self):
        cfg, cache = Config(offline=True, embed_local="fake/model"), Cache(os.path.join(self.dir, "cache.json"))
        with mock.patch.object(embeddings, "local_model") as model:
            with self.assertRaises(APIError):
                embeddings.compute_embeddings(cfg, cache, [mail("Factures", excerpt="Factures 1")])
        model.assert_not_called()

    def test_missing_dependency_is_explained(self):
        with mock.patch.dict("sys.modules", {"fastembed": None}):
            with self.assertRaises(APIError) as error:
                embeddings.local_model("fake/model")
        self.assertIn("requirements-local.txt", str(error.exception))

    def test_a_private_dataset_runs_without_sending_anything(self):
        """Outside datasets/ and without --anonymize the API gate is closed; the history
        still runs, because the vectors are computed here."""
        write_mails(os.path.join(self.dir, "mails.csv"), dataset())
        write_folders(os.path.join(self.dir, "folders.csv"),
                      [{"folder": f, "mail_count": 60, "description_fr": "", "description_en": ""} for f in TOPICS])
        with mock.patch.object(embeddings, "local_model", return_value=FakeModel()), \
                mock.patch.object(client, "urlopen", side_effect=AssertionError("network"), create=True), \
                mock.patch.object(client, "post_json", side_effect=AssertionError("request sent")), \
                mock.patch.dict(os.environ, {"TYPESAFE_API_KEY": "x", "LLM_API_KEY": "x"}), \
                contextlib.redirect_stdout(io.StringIO()):
            evaluate(parse_args(["run", "--dataset", self.dir, "--chronological", "--history-only",
                                 "--embed-local", "fake/model"]))
        with open(os.path.join(self.dir, "report.md"), encoding="utf-8") as f:
            report = f.read()
        self.assertIn("`fake/model` (computed on this computer, nothing sent)", report)
        self.assertIn("## 1b. Suggestions", report)


if __name__ == "__main__":
    unittest.main()
