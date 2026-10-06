# History

**The mails you already filed decide for the new one.** No folder description, no prompt: only examples.
This is the method the app uses for its suggestions (`spec.md`, sorting engine, step 3).

## How it decides

1. **Embeddings** (`embeddings.py`): each mail (sender, subject, excerpt) is sent to an embeddings model
   (`mistral-embed`) and comes back as a vector. Two mails about the same thing get close vectors, even
   without a word in common.
2. **Similarity** (`similarities`): cosine similarity between the tested mail and every other mail.
   The tested mail is never its own neighbor (leave-one-out); with `--chronological`, only older mails
   are candidates, as in real life.
3. **Vote** (`vote`): the `K_NEIGHBORS` (5) closest mails vote for their own folder, each with a weight
   equal to its similarity.
4. **Confidence**: the winner's share of the vote. Five neighbors in the same folder → 1.0;
   three against two → about 0.6.

This is k-nearest neighbors on embeddings. It is a brute-force search (every mail compared with every
other): fine for a few thousand mails, no vector database needed.

## Output

`Prediction`: folder, confidence, embedding tokens, time.

## What the evals look at

- accuracy, and accuracy on the mails no rule covers;
- **the cascade without LLM**: rules → history → Jev → otherwise the mail stays "to sort";
- **calibration**: is a confidence of 0.9 right 9 times out of 10? This is what makes automatic
  filing above a threshold safe;
- **the learning curve** (`--curve`): how many filed mails per folder are needed before the method
  becomes reliable (`history_curve`).

Needs `LLM_API_KEY` (the embeddings come from the same API as the LLM).
