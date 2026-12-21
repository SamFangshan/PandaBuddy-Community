# PandaBuddy Community

[简体中文](README.zh-CN.md) · [Watch the 73-second demo](https://samfangshan.github.io/PandaBuddy-Community/) · [Request a private preview](https://docs.google.com/forms/d/e/1FAIpQLScg3aKdU_6Rlnt0Fso5yP-fX52WWFnV63vNqQwKnPXY4wJstQ/viewform?usp=header) · [Build a guide](research/REFRESH.md)

A bilingual China trip planner for people who want to know **what they can actually do on the day**. Shortlist places, check the source behind a reservation, arrange the stops on a day map and take an editable itinerary with you. A confirmed ride out still leaves a separate question. How will you get back?

https://github.com/user-attachments/assets/6fc61ae8-92d4-43ce-99ac-1fc21b513f39

[Chapter player and transcript](https://samfangshan.github.io/PandaBuddy-Community/) · [MP4](docs/demo.mp4) · [English](docs/demo.en.vtt) · [中文字幕](docs/demo.zh-CN.vtt)

The desktop recording uses a small guide collected for this demo, a configured language model and optional street tiles. The model selects candidates. The planner handles the order, dates, edits and exports. Playback is accelerated. Times are estimates. Map © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

**Private preview.** [Contact me through this form](https://docs.google.com/forms/d/e/1FAIpQLScg3aKdU_6Rlnt0Fso5yP-fX52WWFnV63vNqQwKnPXY4wJstQ/viewform?usp=header) to request access. Please keep contact details and credentials out of public issues.

## Try it in a minute

Use Python 3.11 or 3.12 on macOS or Linux, or use WSL2. The collector uses POSIX file locking. You need a current browser with JavaScript. The client requires no build step.

```sh
git clone https://github.com/SamFangshan/PandaBuddy-Community.git
cd PandaBuddy-Community
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-export.txt
python -B -m research.sandbox
```

Open [localhost:8777](http://127.0.0.1:8777). Choose **Plan a trip**, enter **Amber Bay** and **2 days**, then explore. Try editing a day and opening the map again. Check the conflicting return advice at Paper Garden. Change the trip date to next year and watch the short-lived booking note disappear.

This temporary guide uses six fictional places. It ignores configured model credentials and remote tiles. Stop with Ctrl+C. The temporary server files go away. History remains in this browser until you delete it. Skip `requirements-export.txt` if you only need phone images.

## Build a real guide first

The application starts with an **empty library**. No destination database, private conversations, model credentials or raw captures ship in this repository. The [collection guide](research/REFRESH.md) covers publisher checks, adding notes, review dates, reruns and rollback. The discovery, import and audit commands use the Python standard library.

1. Optionally run `python -B discover.py suzhou Suzhou` to generate a local review queue from nearby English Wikipedia articles. Check the city, district, branch and title. A search hit only identifies a candidate.
2. Fetch a small, named collection from Wikidata. This step needs outbound HTTPS. Inspect each proposed ID, name, location and source. Remove unwanted titles and rerun before publishing.

```sh
python -B collect.py wiki suzhou --area Suzhou --area-zh 苏州 \
  --titles "Suzhou Museum" "Lion Grove Garden" "Humble Administrator's Garden"
```

3. Use the full **Candidate** digest printed above. Applying replaces that named collection on this machine. The tool refuses stale candidates and unexpected removals. It never pushes data to GitHub.

```sh
candidate='REPLACE_WITH_THE_64_CHARACTER_CANDIDATE_DIGEST'
python -B collect.py review "$candidate"
python -B collect.py apply "$candidate"
python -B collect.py status
python -B collect.py audit
python -B server.py
```

4. Open [localhost:8765](http://127.0.0.1:8765). Search for **Suzhou**. The titles above supply place identities. To make the booking and transport sections useful, work through `.runtime/fieldwork/review.csv` and [import dated notes](research/REFRESH.md#add-a-reviewed-note) from sources you can use. An unavailable detail stays open. Rerun `collect.py audit` after updates.

[How to evaluate changes](research/EVALUATION.md) · [Deployment and API examples](DEPLOYMENT.md) · [Source rights and credits](NOTICE.md)

## Where the answers come from

```mermaid
flowchart LR
  A[Discovery queue] --> B[Editor selects sources]
  B --> C[Stage and inspect diff]
  C --> D[Publish one snapshot]
  D --> E[Rank places and check evidence]
  E --> F[Read-only MCP tools]
  E --> G[Local guide or optional model]
  G --> H[Validate IDs and evidence]
  H --> I[Editable plan, map and exports]
```

| User question | What the system does | What still needs checking |
| --- | --- | --- |
| Which garden did you mean? | Ranks English and Chinese names, area, aliases and theme matches. | Ambiguous branches and missing map coordinates. |
| Can I book it? | Resolves the topic and date against reviewed source records. Disputed text is withheld. | A live time slot or payment outcome. |
| Can I get back? | Checks the last stop of each occupied day separately for return evidence. | Onward connections, pickup and the final departure. |
| What if I change my mind? | Keeps earlier versions, switches time display and rebuilds exports from the selected stops. | Actual travel time and venue opening hours. |

The planner accepts up to 14 days, 42 stops and five stops per day. It can reduce straight-line backtracking within an area. Lines between pins show visit order. Use a route planner for real connections. The local ranker is lexical. With the optional model enabled, free-form prose can still be wrong even when the cited place exists.

## Run it your way

| Need | Configuration |
| --- | --- |
| Local search, planning, map pins, PNG | `requirements.txt` and a reviewed guide. No account required. |
| PDF and editable Word | Add `requirements-export.txt`. Generation runs locally. |
| Model-assisted shortlists and questions | Configure `PANDA_MODEL_BASE` and `PANDA_MODEL`. Set `PANDA_MODEL_KEY_FILE` if required. Optional `PANDA_MODEL_TOOLS=1` allows bounded read-only calls. |
| An agent that queries your guide | Add `requirements-mcp.txt` and connect a local stdio client to `mcp_server.py`. |
| Street tiles | `PANDA_OSM_TILES=1` offers a visitor-initiated switch. Check [tile use conditions](https://operations.osmfoundation.org/policies/tiles/) before enabling. |
| Diagnostics | `PANDA_TRACE=1` logs stage status, duration, a request ID and a short snapshot identifier to a writable data directory. |

The default service is a **single trusted workspace**. Every connected client can read the published catalog. Browser history is local to that browser. An enabled model receives the question, recent context and matching evidence. Use [the deployment checklist](DEPLOYMENT.md) before exposing the service. It covers a read-only Docker mount, a protected HTTPS proxy, limits and privacy.

## Test without model calls

```sh
python -m pip install -r requirements-dev.txt
make check
```

`make check` uses Python, Make and Node.js for syntax checks. For Python alone run `python -B -m unittest discover` and `python -B evaluate.py --details`. The fictional regression set includes 12 positive searches, 10 absent queries, 12 evidence decisions and 6 route checks. Try asking for a planetarium in Amber Bay. The city is in the guide, but that venue is missing. [See how the test changed the search](research/EVALUATION.md#when-the-city-matches-but-the-venue-doesnt). These checks measure behaviour on the fixtures only.

## License

The application is licensed under [AGPL-3.0-only](LICENSE). If you run a modified network version, offer its corresponding source to remote users and point `PANDA_SOURCE_URL` at that version. [Third-party code and data](NOTICE.md) have their own terms.
