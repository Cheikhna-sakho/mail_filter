from datetime import datetime, timezone

from app import config
from app.mails.extraction import extract

from .conftest import make_mail


def test_basic_fields():
    raw = make_mail(subject="Facture de mars", sender="Alice Martin <Alice@Exemple.FR>",
                    to="moi@exemple.fr", body="Votre facture est disponible.",
                    when=datetime(2026, 3, 2, 10, 30).astimezone(), message_id="<abc@exemple.fr>",
                    in_reply_to="<parent@exemple.fr>")
    e = extract(raw)
    assert e["subject"] == "Facture de mars"
    assert e["sender_name"] == "Alice Martin"
    assert e["sender_address"] == "alice@exemple.fr"
    assert e["recipients"] == "moi@exemple.fr"
    assert e["message_id"] == "<abc@exemple.fr>"
    assert e["in_reply_to"] == "<parent@exemple.fr>"
    assert e["excerpt"] == "Votre facture est disponible."
    assert e["date"].utcoffset().total_seconds() == 0  # converted to UTC


def test_rfc2047_encoded_headers():
    raw = (b"From: =?utf-8?q?Fran=C3=A7oise_B=C3=A9rard?= <fb@exemple.fr>\r\n"
           b"Subject: =?iso-8859-1?q?R=E9union_de_d=E9cembre?=\r\n"
           b"Content-Type: text/plain; charset=utf-8\r\n\r\nBonjour")
    e = extract(raw)
    assert e["sender_name"] == "Françoise Bérard"
    assert e["subject"] == "Réunion de décembre"


def test_iso_8859_1_quoted_printable_body():
    raw = (b"From: a@exemple.fr\r\nSubject: test\r\n"
           b"Content-Type: text/plain; charset=iso-8859-1\r\n"
           b"Content-Transfer-Encoding: quoted-printable\r\n\r\n"
           b"Le d=E9lai est d=E9pass=E9, merci de r=E9gler.")
    assert extract(raw)["excerpt"] == "Le délai est dépassé, merci de régler."


def test_unknown_charset_does_not_crash():
    raw = (b"From: a@exemple.fr\r\nSubject: test\r\n"
           b"Content-Type: text/plain; charset=x-inconnu\r\n\r\nTexte lisible")
    assert "Texte lisible" in extract(raw)["excerpt"]


def test_html_only_converted_to_text():
    raw = (b"From: a@exemple.fr\r\nSubject: news\r\nContent-Type: text/html; charset=utf-8\r\n\r\n"
           b"<html><head><style>p{color:red}</style></head><body><script>alert(1)</script>"
           b"<p>Bonjour &amp; bienvenue</p></body></html>")
    e = extract(raw)
    assert e["excerpt"] == "Bonjour & bienvenue"


def test_text_preferred_over_html():
    raw = make_mail(body="Version texte", html="<p>Version HTML</p>")
    assert extract(raw)["excerpt"] == "Version texte"


def test_attachments_ignored():
    raw = make_mail(body="Voir pièce jointe.", attachment=("rapport.bin", b"CONTENU-BINAIRE-SECRET" * 10))
    e = extract(raw)
    assert e["excerpt"] == "Voir pièce jointe."
    assert "CONTENU-BINAIRE" not in e["excerpt"]


def test_text_attachment_alone_not_read():
    raw = (b"From: a@exemple.fr\r\nSubject: pj\r\nMIME-Version: 1.0\r\n"
           b"Content-Type: multipart/mixed; boundary=XX\r\n\r\n"
           b"--XX\r\nContent-Type: text/plain\r\nContent-Disposition: attachment; filename=a.txt\r\n\r\n"
           b"contenu de la piece jointe\r\n--XX--\r\n")
    assert extract(raw)["excerpt"] == ""


def test_quotes_removed_and_excerpt_truncated():
    body = "Ma réponse.\n> ancien message cité\n> encore\n" + "x" * 5000
    e = extract(make_mail(body=body))
    assert "ancien message" not in e["excerpt"]
    assert e["excerpt"].startswith("Ma réponse.")
    assert len(e["excerpt"]) == config.EXCERPT_LENGTH


def test_without_date_uses_the_internal_date():
    raw = b"From: a@exemple.fr\r\nSubject: sans date\r\n\r\ncorps"
    assert extract(raw)["date"] is None
    internal = datetime(2026, 5, 1, 8, 0, tzinfo=timezone.utc)
    assert extract(raw, internal)["date"] == internal


def test_header_only_for_large_mails():
    e = extract(b"From: a@exemple.fr\r\nSubject: gros fichier\r\n\r\n")
    assert e["subject"] == "gros fichier"
    assert e["excerpt"] == ""


def test_the_app_uses_the_shared_extraction():
    """One implementation only (shared/mailtext), also imported by the evals: what they
    measure is the text stored here."""
    import mailtext

    from app.mails import extraction
    assert extraction.extract is mailtext.extract
    assert extraction.message_text is mailtext.message_text
    assert config.EXCERPT_LENGTH == mailtext.EXCERPT_LENGTH
