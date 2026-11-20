# LLM

A general-purpose language model (Mistral by default, any OpenAI-compatible API), used as the
**reference**: the most flexible method, and the most expensive per mail.

## How it decides

One prompt per mail:

- system: "you file e-mails into folders, answer only with a JSON object `{"dossier", "confiance"}`";
- user: the list of folders with their French descriptions, then the mail.

Temperature is 0 and JSON mode is requested, so the same mail gives the same answer.

## Reading the answer

A model does not always follow the format, so the parsing is tolerant:

- the first `{...}` found in the text is used, whatever surrounds it;
- a folder name written with another case or without accents is matched to the real one (`normalize`);
- an answer shaped `{"<folder>": <score>, …}` is accepted: the known folder with the highest score wins;
- anything else counts as "no answer", with confidence 0.

## Output

`Prediction`: folder, the confidence **the model states about itself**, input and output tokens, time.

## What the evals look at

Accuracy and cost per 1,000 mails, its threshold and calibration like the other methods (its confidence
is only what it says about itself), and the **cascade**: rules first, then Jev, and the LLM only when Jev
hesitates. The question is whether the cascade reaches the accuracy of the LLM alone for a fraction of
its cost.

Needs `LLM_API_KEY`. Skipped with `--no-llm`.
