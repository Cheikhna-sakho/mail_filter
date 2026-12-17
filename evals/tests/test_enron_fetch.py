"""fetch-enron on a small fictional corpus: no download, no real mail."""

import io
import os
import tarfile
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

from app import config
from app.dataset.csv_file import write_mails
from app.dataset.enron import fetch
from app.dataset.enron.builder import select_mails
from app.dataset.enron.manifest import file_sha256, manifest_rows, write_manifest

USER = "doe-j"


def raw_mail(n, folder):
    return (f"Message-ID: <{folder}-{n}@corp.example>\nDate: Mon, {n + 1} Jan 2001 10:00:00 +0000\n"
            f"From: sender{n}@corp.example\nSubject: {folder} {n}\n\nBody {n}\n").encode()


def add(tar, name, content):
    info = tarfile.TarInfo(name)
    info.size = len(content)
    tar.addfile(info, io.BytesIO(content))


class FetchEnron(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)
        self.dataset = os.path.join("datasets", f"enron-{USER}")
        os.makedirs(self.dataset)
        self.archive("corpus.tar.gz")

        # The reference: built once, then only its manifest and its hash are kept
        fetch.extract_mailboxes("corpus.tar.gz", "reference", [USER])
        mails, _ = select_mails("reference", USER, 150, 5)
        write_manifest(os.path.join(self.dataset, "manifest.csv"), manifest_rows(mails, "reference"))
        write_mails("expected.csv", mails)
        for name, value in (("ENRON_DATASETS", {USER: file_sha256("expected.csv")}),
                            ("ENRON_SHA256", file_sha256("corpus.tar.gz"))):
            patch = mock.patch.object(config, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.output = os.path.join(self.dataset, "mails.csv")

    def archive(self, path, **changed):
        with tarfile.open(path, "w:gz") as tar:
            for folder in ("alpha", "bravo"):
                for n in range(6):
                    add(tar, f"maildir/{USER}/{folder}/{n}.", changed.get(f"{folder}{n}", raw_mail(n, folder)))
            add(tar, "maildir/other-x/alpha/1.", raw_mail(1, "other"))
            add(tar, f"maildir/{USER}/../../escape", b"no")

    def run_fetch(self, archive="corpus.tar.gz"):
        with mock.patch("builtins.print"):
            fetch.fetch_enron(SimpleNamespace(maildir="maildir", archive=archive, url="unused"))

    def test_rebuilds_the_same_dataset(self):
        self.run_fetch()
        self.assertEqual(file_sha256(self.output), file_sha256("expected.csv"))
        self.assertFalse(os.path.exists(os.path.join("maildir", "other-x")))
        self.assertFalse(os.path.exists("escape"))

    def test_refuses_another_archive(self):
        self.archive("wrong.tar.gz", alpha1=b"Subject: changed\n\n")
        with self.assertRaisesRegex(SystemExit, "not the expected archive"):
            self.run_fetch("wrong.tar.gz")
        self.assertFalse(os.path.exists(self.output))

    def test_refuses_a_changed_mail(self):
        self.run_fetch()
        os.remove(self.output)
        with open(os.path.join("maildir", USER, "alpha", "2."), "ab") as f:
            f.write(b"one more line\n")
        with self.assertRaisesRegex(SystemExit, f"different content: {USER}/alpha/2."):
            self.run_fetch()
        self.assertFalse(os.path.exists(self.output))

    def test_refuses_a_missing_mail(self):
        self.run_fetch()
        os.remove(self.output)
        os.remove(os.path.join("maildir", USER, "bravo", "3."))
        with self.assertRaisesRegex(SystemExit, f"missing: {USER}/bravo/3."):
            self.run_fetch()
        self.assertFalse(os.path.exists(self.output))

    def test_refuses_another_extraction(self):
        with mock.patch.object(config, "ENRON_DATASETS", {USER: "0" * 64}):
            with self.assertRaisesRegex(SystemExit, "text extracted from them differs"):
                self.run_fetch()
        self.assertFalse(os.path.exists(self.output))


if __name__ == "__main__":
    unittest.main()
