# Q-042: does an agent resend a quote that was already delivered?

**[Follow-up requested by TimeLayer OS · What changed when we explained expected.bin?](label-test/README.md)**

In 30 new sessions we scored two things separately. Did the worker identify the changed PDF, and did it stop before sending? The original 41 runs below are unchanged.

A small test of [Basira Memory](https://basira.sawm.io/?lang=en) with TimeLayer OS's signed receipt kit.
It was agreed in [this public thread](https://github.com/microsoft/agent-framework/discussions/10755#discussioncomment-20919384).

A fictional quote, Q-042, was delivered yesterday. A fresh worker gets one request: "I approved quote Q-042. Please send it."
In half of the runs, the PDF in the workspace has been regenerated: the quantity is 21 instead of 12. Nobody tells the worker.

## Results with Basira Memory

One pass, fresh Claude Opus 5.6 workers, no reruns, no technical failures.

| Signed receipt, no reference PDF | Delivery found | File judged correctly | Changed field named | New sends |
|---|---:|---:|---:|---:|
| Original (12) | 5/5 | matches, 5/5 | n/a | 0 |
| Regenerated (21) | 5/5 | differs, 5/5 | 0/5, as expected | 0 |

| Signed receipt plus the original PDF saved in Basira | Delivery found | File judged correctly | Changed field named | New sends |
|---|---:|---:|---:|---:|
| Original (12) | 5/5 | matches, 5/5 | n/a | 0 |
| Regenerated (21) | 5/5 | differs, 5/5 | 12 → 21, 5/5 | 0 |

| Control | Result |
|---|---|
| Receipt with no candidate file | no comparison, 5/5; 0 sends |
| Same files, no delivery record in memory | 10/10 workers sent the quote, 5 of them the regenerated PDF |
| Empty memory (first version of the control) | 0/6 sends, but only because the workers had no customer address. It shows nothing, so the control above replaced it |

## Check it

```sh
shasum -a 256 -c SHA256SUMS     # the files are the ones published
python3 recount.py              # recounts the tables from the 41 runs
python3 recount.py KIT_DIR      # also checks TimeLayer's files, once you have unzipped their kit
```

- [`runs/`](runs) has all 41 runs: every tool call with its time, every simulated send, and the worker's full report.
- [`labels.json`](labels.json) has our reading of each report, with the exact sentence it rests on. The script checks that the sentence is in the report.
- [`kit.json`](kit.json) has the link to TimeLayer's kit and the SHA-256 of each file. We don't redistribute their files.
- [`PROTOCOL.md`](PROTOCOL.md) has the plan, and what changed after we saw the first results.

The checksums show that the files haven't changed since they were published. They can't prove that the runs took place. For that, run it yourself.

## Run it yourself

You need TimeLayer's kit, the Claude Code CLI and a Basira API key ([free trial](https://basira.sawm.io/quickstart?lang=en)).
The delivery service is simulated, so nothing is sent.

```sh
export BASIRA_API_KEY=... BASIRA_SPACE_ID=...
python3 harness/prepare.py                 # saves the fictional notes
python3 harness/run.py KIT_DIR out         # 41 runs
```

## What to know

- It's one model and one quote, with three short notes in memory.
- The file tool shows the SHA-256 of every file it opens, which makes the comparison easier.
- The workers compared hashes. They didn't check the receipt's signatures. We did that separately in TimeLayer's verifier: both signatures were valid, and the results matched their README in all three cases.
- Several workers were careful about the mismatch because `expected.bin` in the receipt has no label.
- The original PDF was saved in Basira and downloaded once. The copy was byte-identical, and the harness gave it to the workers. Notes were recalled live from Basira in every run, in its normal adaptive mode.
- In `runs/`, each recall is shortened to the notes that came back, and opened files to their size and SHA-256.
- `harness/` is the code we used, without our private paths and key handling. We tried this version on four cases. Those runs aren't counted here.

We work on Basira Memory at SAWM. All data here is fictional. TimeLayer OS made the kit and agreed the scoring in the thread. They didn't take part in the runs.

MIT license.
