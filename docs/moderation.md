# Moderation notes

The default is `SPAM_FILTER=classifier`. It is a task-specific CPU model with a
binary output, so post text cannot give it tools or change application state.
The LLM is useful for explanations and flexible rules, but this laptop's local
`llama3.2:1b` run was both slow and weak on the lab examples.

The comparison used all 76 labelled examples in `week09.ipynb` (36 spam, 40
normal), with no tuning. Unknown LLM answers count as not-spam for accuracy and
the confusion metrics, matching the lab; there were 4 unknown answers.

| Filter / local setup | Accuracy | Precision | Recall | F1 | Median latency per post | Memory |
|---|---:|---:|---:|---:|---:|---:|
| `mshenoda/roberta-spam`, CPU | Not measured | — | — | — | Not measured | The lab reports an approximately 500 MB first download; local RSS was unavailable. |
| Ollama `llama3.2:1b` Q8_0, CPU | 53.9% | 51.9% | 38.9% | 44.4% | 8.50 s (warm) | 1.42 GiB resident model size; `size_vram=0`. |

These are small, synthetic lab examples, not estimates of production accuracy.
The LLM's mean and 90th-percentile latency were 11.09 s and 19.93 s,
respectively, so the task-specific classifier is the practical default here.
The classifier comparison could not finish: this machine stalled while
downloading its uncached weights. Its model card's reported SMS accuracy is not
a result on these lab posts, so it is not substituted for a measurement. The
classifier's weights are downloaded on first use and are not committed.

If the active filter fails, the post is still saved as `unchecked`; the
comparison endpoint reports a null verdict for that filter and still returns
the other filter's result. Seed data is always `unchecked` and never invokes a
model.

Prompt injection can affect only the submitted post's LLM verdict: moderation
passes only that text and gives the model no tools or database access. This
does not prevent ordinary classification errors, such as obfuscated spam or a
false positive on legitimate promotional language.
