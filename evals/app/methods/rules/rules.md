# Rules

The baseline, without any AI: **a sender that always landed in the same folder goes there again.**

## How it decides

For a mail, look at the other mails of the dataset from the same sender:

1. same **address**, at least 2 other mails, all in one folder → that folder;
2. otherwise same **domain**, with the same condition, except consumer webmails
   (`gmail.com`, `orange.fr`… see `WEBMAILS` in `config.py`): there the domain says nothing about who writes;
3. otherwise no answer.

The tested mail never counts as its own example (leave-one-out). With `--chronological`, only
older mails count, as in real life. A "no folder" mail is never an example; but a rule can fire on
one (known sender, new kind of mail), and the report counts that as an error.

## Output

`RuleResult`: `pred` (folder or nothing) and `source` (`address` or `domain`). There is no confidence:
a rule applies or it does not.

## What it is for

It costs nothing and answers instantly, so it runs first in every cascade. The report shows which share
of the mails it covers and how often it is right; the other methods are then judged on **the mails no
rule covers**, which is where a model is actually needed.
