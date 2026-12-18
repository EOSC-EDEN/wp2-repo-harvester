# Quickstart

## Public demo

A public instance runs at <https://eden-harvester.vm.fedcloud.eu/>. Paste a repository's landing page URL and it shows what the page itself exposes and what each registry knows, source by source. The JSON API is at `/api/?url=...`:

```bash
curl "https://eden-harvester.vm.fedcloud.eu/api/?url=https://pangaea.de"
```

The demo is experimental. It neither merges the sources nor stores anything, and it runs only a few harvests at a time. For more than a few lookups, run your own copy.

## Install

You need Python 3.9 or newer and git, because one dependency, the [EDEN Service Validator](https://eosc-eden.github.io/wp2-service-validator/), is installed from GitHub.

```bash
git clone https://github.com/EOSC-EDEN/wp2-repo-harvester.git
cd wp2-repo-harvester

python3 -m venv venv
source venv/bin/activate
pip install .
```

## Run the server

By default the server stores every harvest in a Fuseki triple store at `http://localhost:3030/service_registry_store/data` and merges the records there. To try it without a triple store, set `FUSEKI_PATH` to an empty value. Nothing is then stored or merged:

```bash
FUSEKI_PATH= python main.py
```

To store results, set up Fuseki first ([Fuseki triple store](fuseki.md)) and run `python main.py` with `FUSEKI_USERNAME` and `FUSEKI_PASSWORD` set.

The server listens on port 8080:

- demo page: <http://127.0.0.1:8080/>
- JSON API: <http://127.0.0.1:8080/api/?url=...>
- interactive API docs: <http://127.0.0.1:8080/api/ui/>

All three registries are consulted by default. FAIRsharing needs an account, see [FAIRsharing access](fairsharing.md). To leave a registry out, list the others in `EDEN_ENABLED_REGISTRIES`, for example `EDEN_ENABLED_REGISTRIES=re3data,coretrustseal`. All variables are in the [Reference](reference.md#environment-variables).

## Harvest one repository

```bash
curl "http://127.0.0.1:8080/api/?url=https://pangaea.de"
```

The answer holds the repository's URL after redirects, the first harvested record and every service found by any source. The fields are described in the [Reference](reference.md#get-api). With a triple store configured, each source's record and the merged record are in Fuseki as well.

## Run with Docker

```bash
docker build -t eden-harvester .
docker run -p 8080:8080 -e FUSEKI_PATH= eden-harvester
```

To store results from the container, set `FUSEKI_PATH` to a Fuseki address the container can reach (inside the container, `localhost` is the container itself), together with `FUSEKI_USERNAME` and `FUSEKI_PASSWORD`. Pass `FAIRSHARING_USERNAME` and `FAIRSHARING_PASSWORD` the same way.

## Batch harvesting

`harvest_all.py` harvests every repository in `repo_harvester_server/data/SG4 FIDELIS repos.csv`, stores the records in Fuseki and merges them. To store anything it needs `FUSEKI_USERNAME` and `FUSEKI_PASSWORD`.

```bash
# Show what would be harvested
python harvest_all.py --dry-run

# Harvest everything
python harvest_all.py

# Only repositories whose name or URL contains "pangaea"
python harvest_all.py --filter pangaea

# The first three matches only
python harvest_all.py --filter dans --limit 3
```

It writes to `output/`:

- one JSON file per repository, in the same shape as the API answer,
- `_harvest_summary.json`, with counts per stage and one entry per repository,
- `harvest-<run id>.log`, a copy of the console output.

The run ends with a verdict and a matching exit code, see [Batch harvest](reference.md#batch-harvest). The JSON files are intermediate results. The merged records exist only in Fuseki.

## Export merged records as Turtle

`export_ttl.py` reads the merged records from Fuseki and saves them as Turtle files in `output/ttl/`, one per repository. It needs the same Fuseki variables.

```bash
# List the merged records in the store
python export_ttl.py

# One repository
python export_ttl.py https://pangaea.de/

# All of them
python export_ttl.py --all
```

## Input files

| File | Purpose |
|------|---------|
| `repo_harvester_server/data/SG4 FIDELIS repos.csv` | Repositories for batch harvesting. Read are `name`, `URL_to_harvest` (rows without one are skipped) and `FIDELIS member`, which marks a merged record as part of the FIDELIS network |
| `repo_harvester_server/data/service_profiles.json` | Known service types and their specification URLs, used to type and validate services. Maintained in a separate repository and synced in automatically, so edits made here are overwritten |

## Troubleshooting

**Fuseki unreachable or wrong credentials.** Harvesting continues and the results are kept in `output/`, but nothing is stored or merged. A batch run says so at the start and ends with `LOCAL ONLY` and exit code 1.

**FAIRsharing is slow.** The harvester waits 7.5 seconds between FAIRsharing requests, because faster requests get rejected. A registry that cannot be reached is skipped for that repository, and the record is reported as incomplete.

**A landing page answers 403.** Some sites block clients that are not browsers, for example behind Cloudflare's bot protection. The harvester does not try to get around that. The registries are still consulted.
