# Path to Pay

Find the keyboard path to the same payment control in two fictional checkout pages. Show exactly where a button lacks a name and how a real skip link changes the route.

## Use case

An accessibility consultant can compare a before/after flow without treating every focus stop as equally helpful. Both fixtures sell one fictional notebook for 24 demo credits, use the same starting point (before the first Tab), and end with the same purely local confirmation. They do not accept personal or payment information and do not contact a real checkout. Open [`site/index.html`](site/index.html) for the two variants. No hosting or build step is required; transfer the whole `site/` folder, not only a single HTML file.

## How it uses Relate

In the command output, `bad` is the problem page and `good` is the improved page.

- **Mode: single file, embedded Python (Relate 1.5.0).**
- Why this mode: Relate stores typed relationships and answers Cypher traversal queries in process. The snapshot is committed so reviewers can query it without recapturing a page, deploying a server, or using a service key.
- What the graph models: `Page` contains `Element` nodes with stable DOM ID, AX role, name and state. `NEXT_FOCUS` records Tab transitions, `SKIP_TO_LANDMARK` the observed Enter shortcut, and `ARROW_IN_GROUP` an observed movement within a radio group. `ACTIVATES` links Pay to its confirmation. `IN_LANDMARK` and `LABELLED_BY` retain structural context. `VIOLATES` links the two unnamed buttons to WCAG 4.1.2. This is not a full WCAG conformance audit.
- **What “path” means:** One action is a recorded Tab or Enter; focus on Pay is the target, so the final Enter to activate Pay is not counted. The **predicted keyboard path** comes from Chrome focus evidence. The **observed VoiceOver path** is a separate Safari recording, not something inferred from the accessibility tree. A nameless control breaks meaningful orientation, not the Tab sequence. “Not reached” means not encountered through the captured Tab cycle or tested radio-group arrow movement, not inaccessible by every method.

## Setup and run

With [uv](https://docs.astral.sh/uv/getting-started/installation/) installed, run the same command from the repository root on Windows, macOS or Linux. The first run may need network access to download Python 3.12 and `relate-db==1.5.0`. The read-only query itself needs no network, Chrome, or keys.

```sh
uv run -p 3.12 --with relate-db==1.5.0 python -m pathpay query
```

If you install the optional [Relate CLI](https://relatedb.ai/docs/get-started/install) for inspection, use **1.5.0**. Run `relate telemetry off`, then `relate telemetry status` to verify the CLI setting. The reviewer command uses the embedded Python library, not that CLI.

Expected output:

- `shortest`: bad 24 Tab actions, good 3 actions (Tab to Skip to payment, Enter to Payment, Tab to Pay).
- `unnamed`: bad `summary-help` at action 8 and `coupon-help` at action 19, both reported under WCAG `4.1.2`.
- `unreachable`: bad `receipt-help`, named “Receipt help”, not reached by the captured keyboard probes. `delivery-pickup` is reached with the radio-group arrow key and is not misreported here.
- `landmark`: good `Payment`, 25 Tab-only versus 3 with the skip link, saving 22 actions on the good page itself.
- `compare`: predicted keyboard best routes 24 versus 3; the mapped Pay utterance is #56 on bad and #3 on good. The store has 24/1 `SPOKEN_NEXT` edges and 20/1 unmapped utterances, respectively. An edge count is not a movement count.
- `divergence`: on bad, the first Tab lands on `coupon-apply` (`tabindex=1`); VoiceOver announces that element at utterance #39. The earliest mapped VoiceOver element also in the Tab sequence is `overview` (Demo home) at utterance #3. The comparison uses the first common mappable elements, not guesses at unmapped utterances. The good recording starts with the skip link already selected, so this start-position comparison is not run on good.

For concise terminal rows without speech text, add `--brief` to `query shortest`, `query unnamed` or `query compare`.

To repeat collection from only the bundled fixtures, install Google Chrome and run:

```sh
uv run -p 3.12 --with relate-db==1.5.0 --with playwright==1.65.3 python -m pathpay capture --db voiceover-review.rl
uv run -p 3.12 --with relate-db==1.5.0 --with playwright==1.65.3 python -m unittest discover -s tests -v
```

## Where the data lives

[`data/path-to-pay.rl`](data/path-to-pay.rl) is the committed, single-file graph. Querying opens it read-only. Collection uses only the bundled synthetic fixtures and installs the new store after closing it successfully. It refuses to overwrite a store with imported spoken evidence. To recollect, use `capture --db` with a new path. Do not collect customer data with this demo.

## Observed VoiceOver path

- **Environment:** macOS 27.0.1, Safari 27.0.1, VoiceOver Alex (English), rate setting 55. Same frozen synthetic site; one recording per variant. The observer used VoiceOver+Right Arrow, starting from the first page item. On the bad variant the cursor started on the banner; on the good variant it started on **Skip to payment**, which was activated before the recorded traversal.
- **What happened:** bad reached Pay on the **56th VO+Right**. Both unnamed icons were spoken as **“collapsed button”** (observations #16 and #40), without a name. The good version reached Pay after **3 VO+Right moves following skip-link activation**; that activation is additional. Both Pay activations announced “Demo order complete. No payment was made.”
- **Limits:** this is one run on one environment per variant, not a browser/screen-reader generalization. The supervising AI agent, Claude Code Opus, mapped the utterances to elements; ambiguous utterances remain unmapped. The blank bridge observation on activating the good skip link was not an utterance and is not in the imported sequence. VoiceOver gestures, utterance indexes, graph edges, and Chrome Tab counts are different measures. The reviewed [mapping notes and traces](evidence/voiceover/) contain only the fictional demo. Raw recordings are not in the repository.

### Optional: Import a reviewed VoiceOver trace into a working copy

Use `capture --db voiceover-review.rl` with the Playwright command above to make a new keyboard-only working copy; the bundled store already has the two reviewed traces and will refuse replacements. `python -m pathpay site-fingerprint` prints its normalized file SHA-256. A UTF-8 trace contains `trace_id`, `variant` (`good` or `bad`), `site_sha256`, and `records`. Each record has `order` (consecutive, starting at 1), `utterance` (verbatim speech), and `element_id` (an exact supplied ID, or JSON `null` when the mapping is ambiguous). Do not include any personal or production content.

```sh
uv run -p 3.12 --with relate-db==1.5.0 python -m pathpay import-voiceover reviewed-trace.json --db voiceover-review.rl
uv run -p 3.12 --with relate-db==1.5.0 python -m pathpay query compare --db voiceover-review.rl
```

The graph stores VoiceOver utterance text with element links where a mapping is available; it does not store raw audio. The query shows the complete ordered spoken trace, mapped or not. `SPOKEN_NEXT` links elements only when both adjacent utterances have explicit mappings. An unresolved utterance does not disappear and the importer will not infer a jump across it. The position of the mapped Pay utterance is not a count of screen-reader gestures, and is shown separately from the predicted keyboard path. Keep raw audio and unreviewed traces out of the submission.

## Prior work and tools

This is a fresh project started December 7, 2026. No earlier project source, graphs, user data, or assets were copied; an earlier disposable Relate smoke test informed the API choice. Third-party dependencies: Relate (embedded Cypher), Playwright, and Chrome (keyboard/AX capture). AI agents wrote the code, tests, and documentation, captured the screens, and edited the video. Claude Code Opus coordinated specification and review. The demo video uses Fish Audio AI narration and discloses it on screen. The VoiceOver audio in the video is an actual recording. The runtime does not call an AI model. Apache-2.0 project license; no sponsor branding or endorsement implied.
