# EDEN WP2 Repository Harvester

Collects metadata about research data repositories from their landing pages (embedded JSON-LD, meta tags, Signposting, FAIRiCAT and other service links) and from re3data, FAIRsharing and CoreTrustSeal, and merges it into one DCAT description per repository. The records are stored in an Apache Jena Fuseki triple store. It runs as a web API with a demo page and as a batch job over a list of repositories.

Documentation: https://eosc-eden.github.io/wp2-repo-harvester/

Demo: https://eden-harvester.vm.fedcloud.eu/

```bash
pip install .
FUSEKI_PATH= python main.py   # http://127.0.0.1:8080/, without a triple store
```
