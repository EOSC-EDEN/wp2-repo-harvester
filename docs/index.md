# EDEN Repository Harvester

The Repository Harvester collects metadata about a research data repository and turns it into one machine-actionable description. Starting from the repository's landing page, it reads what the repository publishes about itself and queries three registries (re3data, FAIRsharing and CoreTrustSeal) via the respective APIs. Each source becomes a DCAT record of its own. A harmonisation step merges these records into one description per repository, keeps track of which source contributed what, and checks whether the service endpoints it found actually respond as expected.
All records are stored in an Apache Jena Fuseki triple store, where other EDEN components query them with SPARQL.

Information about repositories is spread over their own websites and several registries, in different formats and of varying age. Collecting it by hand does not scale well, and is prone to becoming outdated. The Harvester does it the same way every time and records where each statement came from.

What it reads from the landing page:

- embedded JSON-LD (schema.org or DCAT) and HTML meta tags,
- JSON-LD documents the page links to with Signposting (`describedby`), in HTML `<link>` elements, HTTP `Link` headers or linksets,
- pointers to machine-readable services: FAIRiCAT API catalogues, sitemaps, Atom and RSS feeds, OpenSearch descriptions.

What it records about each repository: name, description, publisher, provider, contact, language, licence, keywords, services and their endpoints, policies and certificates. The [Reference](reference.md#record-format) lists the DCAT properties.

## Scope

The harvester only reads from public pages and public registry records. It does not log in anywhere and does not write back to the repositories or the registries. Of the markup embedded in a page, it reads only JSON-LD and meta tags, not RDFa or Microdata.

Whether a service endpoint responds correctly is checked by the [EDEN Service Validator](https://eosc-eden.github.io/wp2-service-validator/), which the harvester uses as a library. The result is stored with the service as a dqv:QualityMeasurement.

The [public demo](quickstart.md#public-demo) shows what each source yields for a single repository. It does not merge or store anything.

## Status

Work in progress, TRL4. The requirements are in the specification REGISTRY-HARVESTER-SERVICE-SPECIFICATION-001, a working draft that is not yet published on this site.

## CPPs
The harvester does not implement any of the [EDEN Core Preservation Processes (CPPs)](https://eosc-eden.github.io/wp1-cpp-descriptions/). They describe what a Trustworthy Digital Archive does with the objects, files and metadata it holds, whereas the harvester collects information about repositories from the outside.
The closest, CPP-024 (Enabling Discovery), covers how an archive prepares metadata about its own holdings, and leaves out publishing it to third-party catalogues.

## Where to start

| I want to | Go to |
|-----------|-------|
| Try it without installing anything | [Public demo](quickstart.md#public-demo) |
| Run it on my machine | [Quickstart](quickstart.md) |
| Harvest a list of repositories | [Batch harvesting](quickstart.md#batch-harvesting) |
| Include FAIRsharing records | [FAIRsharing access](fairsharing.md) |
| Store the results and query them with SPARQL | [Fuseki triple store](fuseki.md) |
| Look up an API route, variable, graph name or record field | [Reference](reference.md) |
| See how the parts fit together | [Technologies](technologies.md) |
