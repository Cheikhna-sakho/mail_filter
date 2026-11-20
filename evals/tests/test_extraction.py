import unittest

import mailtext

from app import config
from app.dataset import extraction
from app.dataset.extraction import dataset_row
from app.methods import common

RAW = (b"From: =?utf-8?q?Fran=C3=A7oise_B=C3=A9rard?= <FB@Exemple.fr>\r\n"
       b"Subject: Facture de mars\r\nMessage-ID: <abc@exemple.fr>\r\n"
       b"Date: Mon, 02 Mar 2026 10:30:00 +0200\r\n"
       b"Content-Type: text/html; charset=utf-8\r\n\r\n"
       b"<html><head><style>p{color:red}</style></head><body><p>Votre facture</p>\r\n<b>pay&eacute;e</b>\r\n&gt; ancien message</body></html>")


class SharedExtractionTest(unittest.TestCase):
    def test_the_evals_use_the_function_of_the_app(self):
        """One implementation only: the evals measure the text the app produces."""
        self.assertIs(extraction.message_text, mailtext.message_text)
        self.assertIs(extraction.extract, mailtext.extract)
        self.assertIs(common.state_text, mailtext.model_text)
        self.assertEqual(config.EXCERPT_LENGTH, mailtext.EXCERPT_LENGTH)

    def test_dataset_row(self):
        row = dataset_row(RAW, "Factures", fallback_id="Factures:1")
        self.assertEqual(row["message_id"], "<abc@exemple.fr>")
        self.assertEqual(row["folder"], "Factures")
        self.assertEqual(row["sender_name"], "Françoise Bérard")
        self.assertEqual(row["sender_address"], "fb@exemple.fr")
        self.assertEqual(row["date"], "2026-03-02 08:30")  # written in UTC
        self.assertEqual(row["excerpt"], "Votre facture payée")  # style and quoted reply dropped

    def test_fallback_id_and_missing_date(self):
        row = dataset_row(b"From: a@exemple.fr\r\nSubject: x\r\n\r\ncorps", "A", fallback_id="A:7")
        self.assertEqual((row["message_id"], row["date"], row["excerpt"]), ("A:7", "", "corps"))

    def test_model_text(self):
        m = {"sender_name": "Alice", "sender_address": "a@exemple.fr", "subject": "Bonjour", "excerpt": "Texte"}
        self.assertEqual(mailtext.model_text(m, "fr"), "De : Alice <a@exemple.fr>\nObjet : Bonjour\n\nTexte")
        self.assertEqual(mailtext.model_text(m, "en"), "From : Alice <a@exemple.fr>\nSubject : Bonjour\n\nTexte")


if __name__ == "__main__":
    unittest.main()
