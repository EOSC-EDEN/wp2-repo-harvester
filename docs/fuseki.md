# Apache Jena Fuseki Setup

Optional triple store for SPARQL queries over harvested metadata.

## Install

```bash
# Install outside the repo
mkdir -p ~/tools && cd ~/tools

# Download the version the harvester is used with (newer ones: https://jena.apache.org/download/)
wget https://archive.apache.org/dist/jena/binaries/apache-jena-fuseki-5.6.0.tar.gz
tar -xzf apache-jena-fuseki-5.6.0.tar.gz
cd apache-jena-fuseki-5.6.0
```

## Run

```bash
# Persistent storage (recommended)
mkdir -p ./data
./fuseki-server --update --tdb2 --loc=./data /service_registry_store

# Or in-memory (data lost on restart)
./fuseki-server --update --mem /service_registry_store
```

The `--update` flag enables the Graph Store Protocol for writing.

## Endpoints

| URL                                                 | Purpose         |
| --------------------------------------------------- | --------------- |
| http://localhost:3030/                              | Admin UI        |
| http://localhost:3030/service_registry_store/sparql | SPARQL endpoint |
| http://localhost:3030/service_registry_store/data   | Graph Store     |

## Connect the harvester

The harvester writes to the Graph Store URL above unless `FUSEKI_PATH` names another. It also needs `FUSEKI_USERNAME` and `FUSEKI_PASSWORD`, which it sends as HTTP basic auth. A Fuseki started as above accepts writes without a password, but the harvester still expects both variables to be set, so any values work there. For a Fuseki with access control, use a real account.

## Named Graphs

Data is stored in named graphs, not the default graph:

| Graph | Content |
|-------|---------|
| `eden://harvester/{source}/{repository_url}` | One source's record, for example `eden://harvester/re3data/https://pangaea.de/` |
| `eden://harvester/harmonized/{repository_url}` | The merged record |

The source names are listed in the [Reference](reference.md#sources).

## Example Queries

**List all harvested repositories:**

```sparql
PREFIX dcat: <http://www.w3.org/ns/dcat#>
PREFIX dct: <http://purl.org/dc/terms/>

SELECT ?graph ?repo ?title WHERE {
  GRAPH ?graph {
    ?repo a dcat:Catalog ;
          dct:title ?title .
  }
}
```

**List all named graphs:**
```sparql
SELECT DISTINCT ?g WHERE {
  GRAPH ?g { ?s ?p ?o }
}
```

**Find all services across repositories:**
```sparql
PREFIX dcat: <http://www.w3.org/ns/dcat#>
PREFIX dct: <http://purl.org/dc/terms/>

SELECT ?repoTitle ?serviceTitle ?endpoint WHERE {
  GRAPH ?g {
    ?repo a dcat:Catalog ;
          dct:title ?repoTitle ;
          dcat:service ?service .
    ?service dct:title ?serviceTitle ;
             dcat:endpointURL ?endpoint .
  }
}
```

These queries cover the per-source records as well. To see only the merged records, add `FILTER(STRSTARTS(STR(?graph), "eden://harvester/harmonized/"))`, using the query's graph variable.

Run queries at: http://localhost:3030/#/dataset/service_registry_store/query
