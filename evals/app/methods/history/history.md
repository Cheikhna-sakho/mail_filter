# History

**The mails you already filed decide for the new one.** No folder description, no prompt: only examples.
This is the method planned for the suggestions of the app (`spec.md`, sorting engine, step 3).

## How it decides

1. **Embeddings** (`embeddings.py`): each mail (sender, subject, excerpt) is sent to an embeddings model
   (`mistral-embed`) and comes back as a vector. Two mails about the same thing get close vectors, even
   without a word in common.
2. **Similarity** (`similarities`): cosine similarity between the tested mail and every other mail.
   The tested mail is never its own neighbor (leave-one-out); with `--chronological`, only older mails
   are candidates, as in real life.
3. **Vote** (`vote`): the `K_NEIGHBORS` (5) closest mails vote for their own folder, each with a weight
   equal to its similarity. A neighbor below the **similarity floor** does not vote: far mails that
   happen to agree are not evidence.
4. **Confidence**: the winner's share of 5 full votes. A missing voter (fewer than 5 neighbors, or
   neighbors below the floor) counts as a full vote for nobody. Five close neighbors in one folder →
   about 1.0; three against two → about 0.6; a single neighbor → at most 0.2. Little evidence can
   never look like certainty.

"No folder" mails are never neighbors: nobody filed them.

This is k-nearest neighbors on embeddings. It is a brute-force search (every mail compared with every
other): fine for a few thousand mails, no vector database needed.

## Output

`Prediction`: folder, confidence, embedding tokens, time.

## What the evals look at

- accuracy, and accuracy on the mails no rule covers;
- **the cascade without LLM**: rules → history → Jev → otherwise the mail stays "to sort";
- **the threshold and the floor**: both are chosen on the validation split (the pair that files the
  most mails while reaching the target precision), then verified once on the test split;
- **calibration**: is a confidence of 0.9 right 9 times out of 10?
- **the learning curve** (`--curve`): how many filed mails per folder are needed before the method
  becomes reliable (`history_curve`).

Needs `LLM_API_KEY` (the embeddings come from the same API as the LLM).
