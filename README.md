# Path to Pay

Find the keyboard path to the same payment control in two fictional checkout pages. Show exactly where a button lacks a name and how a real skip link changes the route.

## Use case

An accessibility consultant can compare a before/after flow without treating every focus stop as equally helpful. Both fixtures sell one fictional notebook for 24 demo credits, use the same starting point (before the first Tab), and end with the same purely local confirmation. They do not accept personal or payment information and do not contact a real checkout. Open [`site/index.html`](site/index.html) for the two variants. No hosting or build step is required; transfer the whole `site/` folder, not only a single HTML file.

## How it uses Relate

- **Mode: single file, embedded Python (Relate 1.5.0).** Relate stores typed relationships and answers Cypher traversal queries in process. The snapshot is committed so reviewers can query it without recapturing a page, deploying a server, or using a service key.
- **Graph model:** `Page` contains `Element` nodes with stable DOM ID, AX role, name and state. `NEXT_FOCUS` records real Tab transitions and `SKIP_TO_LANDMARK` records the observed Enter shortcut. `ACTIVATES` links Pay to its confirmation. `IN_LANDMARK` and `LABELLED_BY` retain structural context. `VIOLATES` points from the synthetic unnamed button to WCAG 4.1.2. This example is not a full WCAG conformance audit.
- **What “path” means:** One action is a recorded Tab or Enter; focus on Pay is the target, so the final Enter to activate Pay is not counted. These are **predicted keyboard/focus paths**, not screen-reader gestures or speech. A nameless control interrupts meaningful orientation, but it does **not** stop Tab. “Not reached” means not encountered in the captured sequential Tab cycle, not inaccessible by every method. VoiceOver `SPOKEN_NEXT` stays separate: no trace has been added and zero edges means **not measured**, not zero moves.

## Setup and run

With [uv](https://docs.astral.sh/uv/getting-started/installation/) installed, this same command works in a Windows, macOS or Linux terminal from the clone. The first run can download Python 3.12 and `relate-db==1.5.0`; after dependency caching, add `--offline` just after `run`. The actual read-only query requires no network, Chrome, or keys.

```sh
uv run -p 3.12 --with relate-db==1.5.0 python -m pathpay query
```

If you install the optional [Relate CLI](https://relatedb.ai/docs/get-started/install) for inspection, use **1.5.0**. Run `relate telemetry off`, then `relate telemetry status` to verify the CLI setting. The reviewer command uses the embedded Python library, not that CLI.

Expected output:

- `shortest`: bad 5 actions, good 3 actions (Tab to skip, Enter to Payment, Tab to Pay).
- `unnamed`: bad `unnamed`, WCAG `4.1.2`, encountered at action 3 with 2 Tabs still to Pay.
- `unreachable`: bad `receipt-help`, named “Receipt help”, was not reached by the observed sequential cycle.
- `landmark`: good `Payment`, 5 Tab-only versus 3 with the skip link, saving 2 actions.
- `compare`: both pages take 5 Tab-only actions; best keyboard routes are 5 versus 3. `spoken_edges: 0` on both means no VoiceOver trace is present yet.

To repeat collection from only the bundled fixtures, install Google Chrome and run:

```sh
uv run -p 3.12 --with relate-db==1.5.0 --with playwright==1.65.3 python -m pathpay capture
uv run -p 3.12 --with relate-db==1.5.0 --with playwright==1.65.3 python -m unittest discover -s tests -v
```

## Where the data lives

[`data/path-to-pay.rl`](data/path-to-pay.rl) is the committed, single-file graph. Querying opens it read-only. Collection creates a fresh store from the two local fixture files and replaces that snapshot only after closing it successfully. Do not collect customer data with this demo.

## Prior work and tools

This is a fresh project started December 7, 2026. No earlier project source, graphs, user data, or assets were copied; an earlier disposable Relate smoke test informed the API choice. Third-party dependencies: Relate (embedded Cypher), Playwright, and Chrome (keyboard/AX capture). Hermes GPT assisted implementation, test authoring, and documentation; Claude Code Opus coordinated specification and review. The runtime does not call an AI model. Apache-2.0 project license; no sponsor branding or endorsement implied.
