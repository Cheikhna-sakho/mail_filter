# Jev

A classification model (TypeSafe API): it receives the mail and a list of choices, and returns one
choice with a confidence. It needs **no example**, only a description of each folder (zero-shot).

## How it decides

- The mail is sent as text: sender, subject, excerpt (`state_text`).
- Each folder becomes a criterion: its name and its description from `folders.csv`.
- Jev answers with the chosen criterion and a confidence between 0 and 1.

It is run twice: with the **French** descriptions and with the **English** ones, the mail itself staying
in French. The report compares the two (`jev_fr`, `jev_en`).

## Output

`Prediction`: folder, confidence, input tokens, time.

## What the evals look at

- accuracy, and accuracy on the mails no rule covers;
- **the confidence threshold**: chosen on the validation split to reach the target precision, verified
  on the test split. Jev always picks one of the folders: on a mail that belongs to none of them, only
  a low confidence can save it;
- **calibration**: when Jev says 0.9, is it right 9 times out of 10?

The French or English variant shown in the report is the better one on the validation split.

Needs `TYPESAFE_API_KEY`.
