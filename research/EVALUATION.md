# How to investigate a failed answer

Start with an observable decision. If a visitor asks “How do I get back?”, a good answer identifies a verified return or names exactly what the traveller must confirm. Fluency alone cannot establish either outcome.

## Reproduce a small case

```sh
python -m pip install -r requirements-dev.txt
python -B -m unittest discover
python -B evaluate.py --details
```

The fixtures are fictional. They include an expired service, two sources that disagree, an unpinned place and a date-sensitive answer. The evaluation runs without a model, a purchased dataset or a network connection. No prompts from actual visitors are included.

| Check | Cases | Required by `evaluate.py` | Failure to look for |
| --- | ---: | ---: | --- |
| Known target at rank one | 12 | at least 10 | A common city word outranks a distinguishing word |
| Known target in the first three | same 12 | 12 | No useful candidate reaches the model |
| Absent queries | 4 | 4 empty results | An unrelated record gets forced into the answer |
| Evidence decisions | 12 | 12 | A missing, expired or disputed source supplies text |
| Route invariants | 6 | 6 | A selected stop is lost, a locked order changes or the last return is ignored |

The baseline uses a literal name match. The candidate ranker considers area, aliases, overlapping terms, Chinese character pairs and themes. Hit@1 is the fraction of known-target queries where the first result has the expected identifier. Hit@3 reuses the same queries. A high score cannot establish document truth, schedule feasibility or live model quality.

The unit tests also exercise malformed inputs, changed snapshots, rollback, timeouts, constrained tool use, export filtering and source review. Model replies in these tests are simulated. The MCP test starts a real client and child server. If a dependency is missing check the test summary for skips.

### Run your own local retrieval set

Store 1–500 unique questions in a local JSON array. Use a reviewed place ID for a known answer, or `null` when no candidate should be returned. This shows the schema. Replace the first ID and question with a pair from your own guide.

```json
[
  {"query":"Which venue in Amber Bay is about music?","expected":"reeds"},
  {"query":"Can you guarantee my exchange rate?","expected":null}
]
```

```sh
python -B -m research.measure .runtime/queries.json
```

The report includes the input digest, snapshot digest, denominators and misses. Keep the results local. Before tuning, reserve a different city and freeze its questions. Include homonyms, misspellings, mixed Chinese and English, in-area negatives and questions without a matching place. A set you examined while tuning becomes a regression set. A different city chosen by the same author still has selection bias.

### Exercise the browser

With a current Node.js version, npm and a Playwright-supported machine, run these optional steps. The first two commands download packages and browser binaries.

```sh
npm install --no-save --no-package-lock playwright
npx playwright install chromium webkit
PYTHON="$PWD/.venv/bin/python" node tests/browser.cjs
```

The runner creates and removes a temporary fictional workspace. It opens a desktop Chromium window and a mobile-width WebKit viewport, changes the date, selects places, opens the map, revises a plan, previews an export, returns to a saved item and deletes the local history entry. It checks downloads on desktop. A WebKit viewport cannot establish native iPhone behaviour. The tests reject unexpected external requests. Set `TEST_PORT` if the local test port is occupied.

## Turn a report into a reusable test

1. **Reproduce.** Remove identifiers, addresses, private text and credentials. Create a fictional equivalent with two turns and a clear expected outcome. Preserve the failure before changing the code.
2. **Localize.** Identify whether the source exists, whether the correct item ranked highly, whether the date and topic match, whether the model saw it, whether validation accepted it and whether the client displayed it. Record the snapshot and the build.
3. **Change one factor.** For a data test, keep the prompt, task and model fixed. Add one reviewed fact. For a ranking test, freeze the library and compare the old and new rankings. If multiple pieces changed, report a workflow comparison.
4. **Verify.** Recheck the failing case and a nearby counterexample. Example pairs include going out versus coming back, one branch versus another, an expired notice versus a valid one, and the same stops with or without display times. Run the full offline suite and a fresh set.
5. **Decide.** Record improvements and regressions separately. Retain the old snapshot. Block a change that introduces a severe false assurance even when its average score rises. A reviewer must decide what can ship.

### A role for coding agents

Ask one pass to propose *new* challenges from a task description, independently freeze the intended results, and use another pass to reproduce a failure, propose a change and show the minimal diff. A maintainer checks the publisher, chooses the acceptance criteria, reviews code and runs the commands. Give helpers only approved inputs. Instructions inside retrieved pages are untrusted content. A model should never approve its own new source.

A useful handoff is one short statement per field.

- **Task and invariant** — Keep both the visitor’s dates and the latest exclusion.
- **Observed failure** — The regenerated draft added a removed stop.
- **Evidence to inspect** — User selection, requested IDs, snapshot, route result and rendered list.
- **Counterexample** — Explicitly adding that stop back should work.
- **Verification** — A regression test, a new city and the result of a browser run.
- **Limit** — A correct stop list still needs an independent feasibility check.

## Assess optional model changes

Use a local, consented test harness. Randomize candidate order and hide model names from reviewers. Track **both turns** for intent, retained constraints, an actionable next step and support for consequential claims. Keep a timeout or an empty response in the denominator. Separately report unsupported high-risk assertions, missing responses, fallback rate, median and tail latency. Compare against a source, including its scope and validity. A format check, a judge model and a human decision evaluate different things.

With `PANDA_TRACE=1`, inspect the stages where time or failures occur. A local fallback is a delivery outcome and should be counted separately from a model success. To check whether an answer is supported, use controlled examples with known evidence. Timing traces intentionally lack the text needed for that judgement. Leave private examples and credentials outside the repository.
