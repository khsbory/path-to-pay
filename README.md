# Path to Pay

Find the keyboard path to the same payment control in two fictional checkout pages. Show exactly where a button lacks a name and how a real skip link changes the route.

## Use case

An accessibility consultant can compare a before/after flow without treating every focus stop as equally helpful. Both fixtures sell one fictional notebook for 24 demo credits, use the same starting point (before the first Tab), and end with the same purely local confirmation. They do not accept personal or payment information and do not contact a real checkout. Open [`site/index.html`](site/index.html) for the two variants. No hosting or build step is required; transfer the whole `site/` folder, not only a single HTML file.

## How it uses Relate

- **Mode: single file, embedded Python (Relate 1.5.0).** Relate stores typed relationships and answers Cypher traversal queries in process. The snapshot is committed so reviewers can query it without recapturing a page, deploying a server, or using a service key.
- **Graph model:** `Page` contains `Element` nodes with stable DOM ID, AX role, name and state. `NEXT_FOCUS` records Tab transitions, `SKIP_TO_LANDMARK` the observed Enter shortcut, and `ARROW_IN_GROUP` an observed movement within a radio group. `ACTIVATES` links Pay to its confirmation. `IN_LANDMARK` and `LABELLED_BY` retain structural context. `VIOLATES` links the two unnamed buttons to WCAG 4.1.2. This is not a full WCAG conformance audit.
- **What “path” means:** One action is a recorded Tab or Enter; focus on Pay is the target, so the final Enter to activate Pay is not counted. This is a **predicted keyboard path**, based on Chrome focus evidence, not screen-reader gestures or speech. A nameless control breaks meaningful orientation, not the Tab sequence. “Not reached” means not encountered through the captured Tab cycle or tested radio-group arrow movement, not inaccessible by every method. The committed store contains no VoiceOver trace: `not_measured` does not mean zero moves.

## Setup and run

With [uv](https://docs.astral.sh/uv/getting-started/installation/) installed, this same command works in a Windows, macOS or Linux terminal from the clone. The first run can download Python 3.12 and `relate-db==1.5.0`; after dependency caching, add `--offline` just after `run`. The actual read-only query requires no network, Chrome, or keys.

```sh
uv run -p 3.12 --with relate-db==1.5.0 python -m pathpay query
```

If you install the optional [Relate CLI](https://relatedb.ai/docs/get-started/install) for inspection, use **1.5.0**. Run `relate telemetry off`, then `relate telemetry status` to verify the CLI setting. The reviewer command uses the embedded Python library, not that CLI.

Expected output:

- `shortest`: bad 24 Tab actions, good 3 actions (Tab to Skip to payment, Enter to Payment, Tab to Pay).
- `unnamed`: bad `summary-help` at action 8 and `coupon-help` at action 19, both reported under WCAG `4.1.2`.
- `unreachable`: bad `receipt-help`, named “Receipt help”, not reached by the captured keyboard probes. `delivery-pickup` is reached with the radio-group arrow key and is not misreported here.
- `landmark`: good `Payment`, 25 Tab-only versus 3 with the skip link, saving 22 actions on the good page itself.
- `compare`: bad 24 Tab-only, first focus unexpectedly on `coupon-apply` (`tabindex=1`); good 25 Tab-only, first focus on `skip`. With the skip action admitted the routes are 24 versus 3. `voiceover_status` is `not_measured` on both in the bundled store.

To repeat collection from only the bundled fixtures, install Google Chrome and run:

```sh
uv run -p 3.12 --with relate-db==1.5.0 --with playwright==1.65.3 python -m pathpay capture
uv run -p 3.12 --with relate-db==1.5.0 --with playwright==1.65.3 python -m unittest discover -s tests -v
```

## Where the data lives

[`data/path-to-pay.rl`](data/path-to-pay.rl) is the committed, single-file graph. Querying opens it read-only. Collection uses only the bundled synthetic fixtures and installs the new store after closing it successfully. It refuses to overwrite a store with imported spoken evidence. Do not collect customer data with this demo.

### Optional: Import a reviewed VoiceOver trace into a working copy

Copy `data/path-to-pay.rl` outside the tracked tree as `voiceover-review.rl`, then use only an actual reviewed recording of the frozen demo. `python -m pathpay site-fingerprint` prints its normalized file SHA-256. A UTF-8 trace contains `trace_id`, `variant` (`good` or `bad`), `site_sha256`, and `records`. Each record has `order` (consecutive, starting at 1), `utterance` (verbatim text), and `element_id` (an exact supplied ID, or JSON `null` when the mapping is ambiguous). Do not include any personal or production content.

```sh
uv run --offline -p 3.12 --with relate-db==1.5.0 python -m pathpay import-voiceover reviewed-trace.json --db voiceover-review.rl
uv run --offline -p 3.12 --with relate-db==1.5.0 python -m pathpay query compare --db voiceover-review.rl
```

The query shows the complete ordered spoken trace, mapped or not. `SPOKEN_NEXT` links elements only when both adjacent utterances have explicit mappings. An unresolved utterance does not disappear and the importer will not infer a jump across it. The position of the mapped Pay utterance is not a count of screen-reader gestures, and is shown separately from the predicted keyboard path. Keep raw audio and unreviewed traces out of the submission.

## Prior work and tools

This is a fresh project started December 7, 2026. No earlier project source, graphs, user data, or assets were copied; an earlier disposable Relate smoke test informed the API choice. Third-party dependencies: Relate (embedded Cypher), Playwright, and Chrome (keyboard/AX capture). Hermes GPT assisted implementation, test authoring, and documentation; Claude Code Opus coordinated specification and review. Fish Audio is planned for synthetic demo narration only; no narration has been generated for this draft. The runtime does not call an AI model. Apache-2.0 project license; no sponsor branding or endorsement implied.
