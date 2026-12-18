# FAIRsharing Integration

The harvester looks up each repository's record on [FAIRsharing](https://fairsharing.org). It finds the record through the FAIRsharing identifier in the repository's re3data record, or else by URL and name. FAIRsharing's API needs an account.

## Authentication

1. Create an account at <https://fairsharing.org>.
2. Link it to your organisation at <https://fairsharing.org/profiles/edit>. The API is only available to accounts with an organisation.
3. Give the harvester the account through two environment variables:

```bash
export FAIRSHARING_USERNAME="your_username"
export FAIRSHARING_PASSWORD="your_password"
```

The server and `harvest_all.py` now include FAIRsharing records. Without an account, leave FAIRsharing out:

```bash
export EDEN_ENABLED_REGISTRIES=re3data,coretrustseal
```

The harvester waits 7.5 seconds between FAIRsharing requests, because faster requests get rejected. A batch run spends most of its time on this.

## Output example

What the harvester takes from a FAIRsharing record, before it is mapped to DCAT:

```json
{
  "title": "ABC.ResearchData",
  "identifier": ["12.34567/FAIRsharing.abcdefg", "https://www.re3data.org/repository/r3d100000000"],
  "resource_type": "fairsharing:repository",
  "publisher": [{"name": "ABC.ResearchData"}],
  "description": "ABC.ResearchData is an international data repository...",
  "access_terms": "open",
  "contact": [{"email": "example@email.com"}],
  "subject": ["Engineering", "Natural Sciences"],
  "license": ["https://creativecommons.org/licenses/by/4.0/"],
  "policies": [
    {
      "type": "premis:PreservationPolicy",
      "policy_uri": "https://...",
      "title": "Data Preservation Policy"
    }
  ]
}
```
