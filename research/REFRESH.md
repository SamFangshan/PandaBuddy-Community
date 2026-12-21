# From a city name to a reviewed guide

Use this procedure for a first import or a refresh. A collector can find candidate records. An editor decides which place they describe, what claim a source supports, and when that claim must be checked again. The application serves only the active snapshot.

## 1. Decide what to cover

Pick an area, the traveller's language and one task a visitor might actually attempt. For a day trip, write down the interchange, venue entrance, admission channel and last way back. Include a query where the right answer is “I cannot confirm it.” Record who may use each source and what you may store, show and export. See [credits and conditions](../NOTICE.md).

A reproducible acquisition run records **how to ask again**. An identical replay requires the original inputs as well as the code. A selection made from someone's experience cannot be recovered from a place name. Keep consented originals and decision notes in your own protected workspace.

## 2. Discover candidates

Run from the repository root. Files go under `.runtime` unless you set `PANDA_HOME`. Use a separate directory for experiments.

```sh
python3 -B discover.py suzhou Suzhou --radius 10000
python3 -B discover.py suzhou
```

The first call resolves an English Wikipedia title through [Wikidata](https://www.wikidata.org/), then queries [Wikipedia GeoSearch](https://www.mediawiki.org/wiki/API:Geosearch). The second repeats the saved centre title and radius. Inspect `.runtime/queues/suzhou.json`. The title heuristics separate likely sights and transport. The queue is capped at 120 hits and 10 km. A language edition, a centre point and a small radius introduce coverage bias. Search another centre for outlying places, compare official visitor lists, and record missing areas. Nothing here goes live.

An optional [GeoNames](https://www.geonames.org/export/) starting list for editors is available with `python3 -B -m research.build_cities cities15000.zip .runtime/cities.tsv` after downloading the [cities archive](https://download.geonames.org/export/dump/cities15000.zip) and creating `.runtime`. The result uses heuristics for bilingual city names. It is a worklist only. Verify homonyms, branches and transliterations before import.

## 3. Stage a selection

```sh
python3 -B collect.py wiki suzhou --area Suzhou --area-zh 苏州 \
  --titles "Suzhou Museum" "Lion Grove Garden" "Humble Administrator's Garden"
```

Use 1–18 exact English article titles per group. The collector checks country statements, uses entity IDs, and only sets a point for a unique usable Earth coordinate after rank filtering. A point for a museum could still be across town or at a different branch. Check it on a map. The area label is yours. The collector does not establish district membership.

**If one title fails, the whole group stays unpublished.** A search can find a Wikipedia article before it has a matching Wikidata entity. An entity can also lack a current country statement. For `unresolved title #3` check the third title after `--titles`, including the spelling and redirects. For an entity warning, look up its Q number on Wikidata and inspect the country field (P17). Neither warning establishes that a venue is closed or absent.

Keep unresolved titles on a review list with the reason. On a first import, retry a smaller set of checked titles and review the resulting change. On a refresh, keep the previous group active until you have resolved the discrepancy. Dropping a title from the same group proposes a deletion. If an editor later verifies it independently, import a separate manual record with the original source after checking for duplicates. Never substitute a nearby venue or renew an expired note just to clear the queue.

Another optional adapter is `python3 -B collect.py unesco`. This stages the China subset of UNESCO’s [World Heritage List](https://data.unesco.org/explore/dataset/whc001/information/). A serial property may contain several sites and have no single pin. Treat the entries as an index. The adapter stops on an unexpectedly small or truncated result. Check overlap with existing places across providers. Different identifiers may mean the same attraction.

Each call stores a raw input and a candidate locally. The candidate includes the current library digest, source digest, acquisition specification and normalized records. Inspect the entire change report, including deletions. Apply one group before staging the next.

```sh
candidate='REPLACE_WITH_CANDIDATE_DIGEST'
python3 -B collect.py review "$candidate"
python3 -B collect.py apply "$candidate"
python3 -B collect.py status
python3 -B collect.py audit
```

A stale base, edited candidate, changed raw bytes, unknown place reference or duplicated ID blocks publication. An intentional deletion requires `apply "$candidate" --allow-removals` after review. Publication uses a local writer lock, saves the old snapshot and replaces the library file atomically. A digest detects changes to the reviewed bytes. It says nothing about whether a publisher is right.

## 4. Check the gaps

Open `.runtime/fieldwork/review.csv` locally. Visit, access, booking, outbound transport and return are separate questions. A missing Chinese name or pin gets its own row. Food is an optional topic. Expiring notes enter the review queue seven days ahead. Conflict rows count sources. This worksheet guides review and is never automatically imported.

| Claim | Useful evidence | Common mistake |
| --- | --- | --- |
| Venue or branch | Current venue page with an address and branch name | Treat the city centre as the entrance |
| Admission | Named visitor category, date, branch and official entry instructions | Treat a phone country selector as proof a purchase works |
| Transport | Origin, stop, direction, season, service date and operator | Reverse the outbound route and invent a last departure |
| A local activity | Dated operator notice naming the experience, audience and signup method | Confuse a park ticket with a workshop |
| Closure or hazard | Latest competent authority notice for the exact road, area or site, plus any reopening notice | Infer all-clear from silence, a photo or an old route |

Use community posts and AI answers as leads for questions. Follow references back to the originating publisher. Two reposts of one notice are a single observation. Preserve the narrower scope when sources differ. Do not copy private messages, people's identifiers, review text or media into the guide.

## Add a reviewed note

Use the lowercase `id` from `collect.py review` or the worksheet. Write a small UTF-8 file outside Git. This deliberately fictional example shows the shape. **Replace the ID, wording, source and both dates before use.** If you have no evidence, leave the gap.

```json
{
  "notes": [
    {
      "place": "example-museum",
      "topic": "booking",
      "text": "The museum asks visitors to select a branch before a time slot.",
      "zh": "场馆要求先选择分馆，再选时段。",
      "source": "https://example.org/venue/booking",
      "checked": "2026-01-10",
      "until": "2026-01-17"
    }
  ]
}
```

```sh
python3 -B collect.py import venue-notes .runtime/venue-notes.json
# Read the diff. Use the new digest and repeat review, apply, status and audit.
```

- `checked` is the UTC date of your check. `until` is your inclusive review deadline, limited by any actual end date. Pick a shorter window for volatile facts. Extend it only after rechecking. No note may be future-checked.
- Topics are `visit`, `access`, `booking`, `transport`, `return` and `food`. Use one note per place, topic and source URL. A different valid text for the same place and topic sends both versions to review, even when harmless paraphrases differ. Keep source links, resolve the discrepancy and resubmit the group.
- A manual file can contain `places`, `notes` or both. Required place fields are `id`, `name`, `area`, `source` and `checked`. Optional fields are `zh`, `area_zh`, `kind`, `description`, `description_zh` and `point` as WGS 84 latitude then longitude, or `null`. [The schema](../guide/catalog.py) defines allowed lengths and fields. Supply public HTTPS pages without credentials. A valid URL alone proves nothing.
- Every import replaces the entire named group. Keep the original file, including unchanged rows. Keep editorial justifications and the permission record separately. Only import material that every intended reader may receive.

## 5. Recheck, reproduce and roll back

```sh
python3 -B collect.py refresh suzhou
# Review and apply the new candidate if appropriate.
python3 -B collect.py audit
python3 -B -m research.check_page .runtime/before.html .runtime/after.html --marker "Booking"
```

The last command compares two permitted local captures. A missing marker or changed visible text exits with status 1 for review. Dynamic content, hidden changes and stale publisher pages can escape detection. No script renews a manual claim just because the page still contains its name. If a source is down, retain the prior snapshot, let short-lived claims expire and record the unresolved check.

`.runtime/fieldwork/recipe.json` records centre searches, chosen titles and supported feed specifications. It includes only counts and a checksum for manual groups. It may reveal your editorial selection. Keep it private unless deliberately sharing it.

```sh
PANDA_HOME="$PWD/.runtime/replay" python3 -B collect.py rebuild .runtime/fieldwork/recipe.json suzhou
# Review this new proposal and use the same PANDA_HOME for the next commands.
PANDA_HOME="$PWD/.runtime/replay" python3 -B collect.py apply REPLAY_CANDIDATE_DIGEST
PANDA_HOME="$PWD/.runtime/replay" python3 -B collect.py status
```

Compare the IDs, coordinates, labels and source pages. An upstream edit or a later check date can legitimately change the snapshot hash. Re-import the retained, rechecked manual files separately. To undo a publication, use `python3 -B collect.py restore PREVIOUS_VERSION_DIGEST` from the publish output. Restore replaces the entire local library and keeps the displaced version. Rerun status, audit and [the evaluation](EVALUATION.md) afterwards. Refresh open browser tabs. Recreate a Docker container if it has a bind mount to the old file.

For each update report what changed, what stayed in place and why, which claims are still missing, the previous and current versions, and the tests run. Keep the report local. No scheduled job, external model or publication service is required.
