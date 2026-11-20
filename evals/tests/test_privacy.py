import argparse
import os
import unittest

from app import privacy
from app.api.client import APIError, Gate, post_json

from .helpers import mail


def args(mails, anonymize=False, offline=False):
    return argparse.Namespace(mails=mails, anonymize=anonymize, offline=offline)


class SendingTest(unittest.TestCase):
    def tearDown(self):
        Gate.open, Gate.reason = True, ""

    def test_only_datasets_and_example_are_public(self):
        self.assertTrue(privacy.is_public(os.path.join(privacy.EVALS_DIR, "datasets", "enron-x", "mails.csv")))
        self.assertTrue(privacy.is_public(os.path.join(privacy.EVALS_DIR, "example", "sample_mails.csv")))
        self.assertFalse(privacy.is_public(os.path.join(privacy.EVALS_DIR, "private", "mails.csv")))
        self.assertFalse(privacy.is_public(os.path.join(privacy.EVALS_DIR, "mails.csv")))
        self.assertFalse(privacy.is_public("/tmp/datasets/mails.csv"))
        self.assertFalse(privacy.is_public(os.path.join(privacy.EVALS_DIR, "datasets", "..", "private", "mails.csv")))

    def test_a_private_dataset_is_not_sent_unless_anonymized(self):
        private = os.path.join(privacy.EVALS_DIR, "private", "mails.csv")
        self.assertFalse(privacy.sending_allowed(args(private)))
        self.assertTrue(privacy.sending_allowed(args(private, anonymize=True)))
        self.assertIn("--anonymize", privacy.explain_refusal(args(private)))

    def test_offline_sends_nothing_even_for_a_public_dataset(self):
        public = os.path.join(privacy.EVALS_DIR, "example", "sample_mails.csv")
        self.assertTrue(privacy.sending_allowed(args(public)))
        self.assertFalse(privacy.sending_allowed(args(public, offline=True)))

    def test_closed_gate_no_request_leaves(self):
        Gate.open, Gate.reason = False, "test"
        with self.assertRaises(APIError):
            post_json("http://127.0.0.1:9/never-called", "key", {})


class PseudonymTest(unittest.TestCase):
    def setUp(self):
        self.mails = [
            dict(mail("Client", "paul.durand@cabinet-durand.fr", subject="Devis pour Marie Lefèvre",
                      excerpt="Bonjour Cheikh, appelez-moi au 06 12 34 56 78 ou écrivez à marie@lefevre-sa.fr. "
                              "Dossier 20261234, détails sur https://cabinet-durand.fr/d/987. Paul"),
                 sender_name="Paul Durand"),
            dict(mail("Client", "marie@gmail.com", excerpt="Merci Paul, bien reçu."), sender_name="Marie Lefèvre"),
            dict(mail("Client", "paul.durand@cabinet-durand.fr", excerpt="Relance."), sender_name="Paul Durand"),
            dict(mail("Infos", "news@cabinet-durand.fr", excerpt="Notre service client vous écrit."), sender_name="Service Client"),
        ]
        self.out = privacy.pseudonymize(self.mails, ["Cheikh"])

    def test_no_name_no_address_left(self):
        text = " ".join(f"{m['sender_name']} {m['sender_address']} {m['subject']} {m['excerpt']}" for m in self.out).lower()
        for secret in ("paul", "durand", "marie", "lefèvre", "lefevre-sa", "cabinet-durand", "cheikh",
                       "06 12 34 56 78", "20261234", "https://"):
            self.assertNotIn(secret, text)

    def test_same_sender_same_pseudonym(self):
        self.assertEqual(self.out[0]["sender_address"], self.out[2]["sender_address"])
        self.assertEqual(self.out[0]["sender_name"], self.out[2]["sender_name"])
        self.assertNotEqual(self.out[0]["sender_address"], self.out[1]["sender_address"])

    def test_same_domain_same_pseudonym_domain(self):
        self.assertEqual(self.out[0]["sender_address"].split("@")[1], self.out[3]["sender_address"].split("@")[1])
        self.assertTrue(self.out[0]["sender_address"].endswith(".example"))

    def test_consumer_webmail_domain_is_kept(self):
        self.assertTrue(self.out[1]["sender_address"].endswith("@gmail.com"))
        self.assertTrue(self.out[1]["sender_address"].startswith("contact"))

    def test_ordinary_words_of_a_display_name_stay(self):
        self.assertIn("service client", self.out[3]["excerpt"])

    def test_labels_and_dates_untouched_and_input_not_modified(self):
        self.assertEqual([m["folder"] for m in self.out], [m["folder"] for m in self.mails])
        self.assertEqual([m["date"] for m in self.out], [m["date"] for m in self.mails])
        self.assertEqual(self.mails[0]["sender_name"], "Paul Durand")

    def test_same_dataset_same_pseudonyms(self):
        self.assertEqual(privacy.pseudonymize(self.mails, ["Cheikh"]), self.out)


if __name__ == "__main__":
    unittest.main()
