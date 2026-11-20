import unittest

from app.methods.rules.method import apply_rules

from .helpers import NONE, mail


class RulesTest(unittest.TestCase):
    def test_address_rule_needs_two_other_mails_in_one_folder(self):
        mails = [mail("Banque", "alertes@banque.fr") for _ in range(3)]
        self.assertEqual(apply_rules(mails)[0], {"pred": "Banque", "source": "address"})
        self.assertEqual(apply_rules(mails[:2])[0], {"pred": None, "source": None})

    def test_a_sender_filed_in_two_folders_has_no_rule(self):
        mails = [mail("A", "x@societe.fr"), mail("A", "x@societe.fr"), mail("B", "x@societe.fr"), mail("A", "x@societe.fr")]
        self.assertIsNone(apply_rules(mails)[0]["pred"])

    def test_the_tested_mail_is_not_its_own_example(self):
        # Without the third mail, the two others agree on A: the rule says A, and it is wrong for B
        mails = [mail("A", "x@societe.fr"), mail("A", "x@societe.fr"), mail("B", "x@societe.fr")]
        self.assertEqual(apply_rules(mails)[2]["pred"], "A")

    def test_domain_rule_when_the_address_is_new(self):
        mails = [mail("Client", "paul@client.fr"), mail("Client", "anne@client.fr"), mail("Client", "nouveau@client.fr")]
        self.assertEqual(apply_rules(mails)[2], {"pred": "Client", "source": "domain"})

    def test_no_domain_rule_for_a_consumer_webmail(self):
        mails = [mail("Famille", "paul@gmail.com"), mail("Famille", "anne@gmail.com"), mail("Famille", "luc@gmail.com")]
        self.assertIsNone(apply_rules(mails)[2]["pred"])

    def test_address_rule_wins_over_domain_rule(self):
        mails = [mail("Factures", "compta@societe.fr")] * 3 + [mail("Projets", "chef@societe.fr")] * 3
        mails = [dict(m) for m in mails]
        self.assertEqual(apply_rules(mails)[0], {"pred": "Factures", "source": "address"})

    def test_chronological_only_older_mails_count(self):
        mails = [mail("A", "x@societe.fr", date=f"2026-01-0{d} 09:00") for d in (1, 2, 3)]
        results = apply_rules(mails, chronological=True)
        self.assertEqual([r["pred"] for r in results], [None, None, "A"])
        self.assertEqual([r["pred"] for r in apply_rules(mails)], ["A", "A", "A"])

    def test_chronological_ignores_mails_without_a_date(self):
        mails = [mail("A", "x@societe.fr", date=""), mail("A", "x@societe.fr", date=""),
                 mail("A", "x@societe.fr", date="2026-01-03 09:00")]
        self.assertIsNone(apply_rules(mails, chronological=True)[2]["pred"])

    def test_no_folder_mails_are_never_examples(self):
        mails = [mail(NONE, "x@societe.fr"), mail(NONE, "x@societe.fr"), mail("A", "x@societe.fr")]
        self.assertIsNone(apply_rules(mails)[2]["pred"])

    def test_a_rule_can_fire_on_a_no_folder_mail(self):
        # Known sender, new kind of mail: the rule files it, and the metrics count the error
        mails = [mail("A", "x@societe.fr"), mail("A", "x@societe.fr"), mail(NONE, "x@societe.fr")]
        self.assertEqual(apply_rules(mails)[2]["pred"], "A")

    def test_mail_without_sender(self):
        self.assertEqual(apply_rules([mail("A", "")] * 3)[0], {"pred": None, "source": None})


if __name__ == "__main__":
    unittest.main()
