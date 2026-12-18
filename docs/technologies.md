# Technologies

## Overview

The harvester reads a repository's landing page and three registries, turns each source's answer into a DCAT record of its own, and then merges the records into one. The per-source records are kept, so every statement in the merged record can be traced back to where it came from.

```mermaid
flowchart TD
    page[Landing page] --> extract[Page extractors]
    r3d[re3data] --> registries[Registry harvesters]
    fs[FAIRsharing] --> registries
    cts[CoreTrustSeal] --> registries
    extract --> export[DCAT export]
    registries --> export
    export -- one graph per source --> fuseki[(Fuseki)]
    fuseki --> harmonizer[Harmonizer]
    harmonizer -- checks endpoints --> validator[EDEN Service Validator]
    harmonizer -- merged graph --> fuseki
```

## How a harvest runs

1. **Fetch the landing page.** Redirects are followed, and the final URL identifies the repository from then on. All requests go through one HTTP session that sets the User-Agent and timeouts and refuses private and internal addresses.
2. **Read the page.** The extractors listed under [Sources](reference.md#sources) run one after the other. Typed links are collected once, from HTML `<link>` elements, HTTP `Link` headers and linksets, and shared by the extractors that need them.
3. **Ask the registries.** re3data first, by URL. FAIRsharing next, directly by the identifier re3data gives for it, otherwise by URL and name. If only FAIRsharing found the repository, re3data is asked again with what FAIRsharing knows. CoreTrustSeal comes last, because its most reliable match keys are DOIs from the re3data record.
4. **Export.** Each source's result is mapped to DCAT JSON-LD with a JMESPath query and stored in Fuseki as its own named graph, `eden://harvester/<source>/<url>`.
5. **Merge.** The harmonizer reads all per-source graphs of the repository back from Fuseki, merges them, validates the services and writes `eden://harvester/harmonized/<url>`.

When a registry cannot be reached, for example because it rate-limits the harvester, it is skipped for that repository and the record is reported as incomplete. When Fuseki cannot be reached, harvesting goes on and the results are kept locally. In both cases the run says so at the end instead of stopping.

## How records are merged

| Field | Rule |
|-------|------|
| Title, description, publisher, provider, contact | Taken from one source. A score favours fuller values, values that several sources agree on, and re3data. FAIRsharing and the landing page count the same |
| Services | Grouped by endpoint URL. Titles, types, specifications and formats of the same endpoint are combined |
| Policies | Grouped by policy URL |
| Certificates | Grouped by certificate URL, or by issuer and name when there is no URL. On conflicting values CoreTrustSeal wins, as the issuer; then the source with more fields |
| Everything else | Values from all sources, duplicates removed. Keywords are lower-cased |

Services, certificates and the record itself list the per-source graphs they were built from in `prov:hadPrimarySource`. After merging, every service endpoint is checked by the [EDEN Service Validator](https://eosc-eden.github.io/wp2-service-validator/), and the result is attached to the service as DQV quality measurements (see [Services](reference.md#services)).

## Stack

| Component | Use |
|-----------|-----|
| Python 3.9 or newer | Everything |
| Connexion 3 (Flask) and Uvicorn | JSON API under `/api` and the demo page |
| requests | All HTTP, with pacing and retries for the registries |
| lxml | HTML parsing |
| rdflib, JMESPath | Reading JSON-LD, mapping to and from DCAT |
| SPARQLWrapper | Reading graphs back from Fuseki |
| eden-service-validator | Endpoint validation |
| Apache Jena Fuseki 5 | Triple store, optional (see [Fuseki triple store](fuseki.md)) |

## Components

The code is in `repo_harvester_server/helper/`.

| Module | Role |
|--------|------|
| `RepositoryHarvester` | Runs a harvest: page, registries, export, merge |
| `HarvestSession` | The shared HTTP session and its address checks |
| `MetadataHelper` | Page extractors and the DCAT export |
| `SignPostingHelper` | Typed links from HTML, HTTP headers and linksets |
| `GraphHelper` | Picks the main entity of a JSON-LD graph and strips prefixes, so JMESPath can query it. Page markup is often not quite standard, and this is more forgiving than an RDF parser |
| `JMESPATHQueries` | The queries that read repository, service, policy and certificate information and write DCAT |
| `Re3DataHarvester` | re3data API v4.0 |
| `FAIRsharingHarvester` | FAIRsharing REST API, with sign-in |
| `CoreTrustSealHarvester` | CoreTrustSeal's certificate list, fetched once and refreshed daily |
| `UrlMatching` | Compares repository URLs from different sources |
| `RegistryHTTP` | Pacing and retries for registry requests. FAIRsharing gets 7.5 seconds between requests |
| `RegistryCache` | Shares registry lookups between visitors of the demo page for an hour |
| `RepositoryHarmonizer` | Merges the per-source records |
| `ServiceInfoHelper` | Types services from the service profiles and turns validation results into DQV |
| `FUSEKIHelper` | Writes and reads named graphs |

## Standards

- DCAT, Dublin Core Terms, FOAF, vCard and schema.org for the records
- PROV-O for provenance, DQV for quality measurements and certificates, Web Annotation for linking certificates to repositories
- JSON-LD 1.1 for serialisation
- RFC 8288 (Web Linking), Signposting, RFC 9264 (Linkset) and RFC 9727 (`api-catalog`) for typed links and FAIRiCAT
- OpenAPI 3.0 for the API description
