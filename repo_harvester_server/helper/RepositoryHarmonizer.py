import csv
import json
import logging
import os
from collections import Counter
from functools import lru_cache

import jmespath
import requests


from repo_harvester_server.config import FUSEKI_PATH
from repo_harvester_server.helper.FUSEKIHelper import FUSEKIHelper
from repo_harvester_server.helper.JMESPATHQueries import DCAT_EXPORT_QUERY
from repo_harvester_server.helper.MetadataHelper import MetadataHelper
from repo_harvester_server.helper.GraphHelper import JSONGraph
from repo_harvester_server.helper.HarvestTime import datetime_literal, harvest_timestamp
from repo_harvester_server.helper.ServiceInfoHelper import ServiceInfoHelper
from repo_harvester_server.id_to_iri import resolve_identifier

import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)

# Maintained by data/fidelis_scraper.py
MEMBERS_CSV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'SG4 FIDELIS repos.csv')


def _norm_url(url):
    return url.strip().rstrip('/').lower()


@lru_cache(maxsize=1)
def fidelis_member_urls():
    """URL_to_harvest of every CSV row flagged as a FIDELIS member.

    Looked up here rather than passed in by harvest_all, because a single-repo
    API harvest rewrites the harmonized graph too and has no CSV row to pass.
    Read once per process: a running server needs a restart to see CSV edits.
    A member harvested from any URL other than its URL_to_harvest is not recognised.
    """
    try:
        with open(MEMBERS_CSV, encoding='utf-8-sig', newline='') as f:
            return frozenset(
                _norm_url(row['URL_to_harvest']) for row in csv.DictReader(f)
                if row.get('FIDELIS member') == 'True' and row.get('URL_to_harvest')
            )
    except OSError as e:
        logging.getLogger('RepositoryHarmonizer').warning(
            'FIDELIS membership unknown, %s not readable: %s', MEMBERS_CSV, e)
        return frozenset()


def _merge_certificates(records, catalog_id):
    """One annotation per certificate: grouped by url, or by issuer/name when a
    source has no url. Fields from every source are combined, so the page's
    status and re3data's dates end up on the same annotation. On a conflict
    CoreTrustSeal wins, as the issuer's own record of its certificates; then
    the claim with more fields, then the source name, which keeps the result
    independent of the order FUSEKI returns graphs in."""
    merged = {}
    for r in sorted(records, key=lambda r: (r['source'] != 'coretrustseal', -len(r['value']), r['source'])):
        cert = r['value']
        key = (cert.get('url') or cert.get('issuer') or cert.get('name')).strip().lower()
        m = merged.setdefault(key, {'target': catalog_id, 'hadPrimarySource': []})
        for field, value in cert.items():
            m.setdefault(field, value)
        m['hadPrimarySource'].append(f"eden://harvester/{r['source']}/{catalog_id}")
    return list(merged.values())


def _normalize_identifiers(identifiers, logger=None):
    """Normalize a list of raw identifier strings into deduplicated,
    machine-actionable IRIs using idutils/resolve_identifier."""
    if not identifiers:
        return []

    if isinstance(identifiers, (str, bytes)):
        identifiers = [identifiers]

    normalized_pids = set()
    for raw_id in identifiers:
        if not raw_id:
            continue
        cleaned = str(raw_id).strip().strip("<>").strip('"').strip("'")
        if not cleaned:
            continue
        try:
            resolution = resolve_identifier(cleaned)
            normalized_pids.add(resolution.iri)
        except ValueError as e:
            if logger:
                logger.debug("Could not resolve identifier %r: %s", cleaned, e)
            normalized_pids.add(cleaned)

    return list(normalized_pids)


class RepositoryHarmonizer:
    logger = logging.getLogger('RepositoryHarmonizer')

    def __init__(self, repouri, run_id=None):
        self.repouri = repouri
        self.run_id = run_id  # identifies the validation run in the DQV provenance
        self.fuseki = FUSEKIHelper()
        # True once the harmonized graph was actually written to FUSEKI —
        # the record itself only ever lives there, so this is the one flag
        # that says whether the pipeline's end product exists.
        self.persisted = False

    def clean_none(self, obj):
        """
        Recursively:
          - Remove keys with value None from dictionaries
          - Remove None entries from lists
          - Deduplicate lists
        """
        try:
            if isinstance(obj, dict):
                return {
                    k: self.clean_none(v)
                    for k, v in obj.items()
                    if v is not None
                }
            elif isinstance(obj, list):
                cleaned_list = [self.clean_none(item) for item in obj if item is not None]

                # Deduplicate while preserving order for hashable items
                seen = set()
                deduped = []
                for item in cleaned_list:
                    # Only deduplicate hashable items
                    if isinstance(item, (str, int, float, bool)):
                        if item not in seen:
                            deduped.append(item)
                            seen.add(item)
                    else:
                        # Non-hashable items (dicts, lists) are added as-is
                        deduped.append(item)
                return deduped
            else:
                return obj
        except Exception as e:
            return obj

    def harmonize(self):
        """
        actually THE harmonize method which should be called to perform the harmonization
        """
        def clean_value(value):
            if isinstance(value, str):
                return value
            elif isinstance(value, dict):
                if list(value.keys()) == ['@id']:
                    return value['@id']
            else:
                return str(value)



        started = harvest_timestamp()
        combined = {}
        basic_props = ['title', 'description', 'publisher', 'provider', 'contact']

        self.logger.info('--- Starting Harmonization ---')

        # Build combined dict from all graphs
        all_graphs = self.fuseki.get_repo_graphs(self.repouri)
        if not all_graphs:
            self.logger.error('Could not find any data related to this repo in FUSEKI: {}'.format(str(self.repouri)) )
            self.logger.warning('No FUSEKI records found to harmonize')

            self.logger.info('--- Stopping Harmonization ---')
            return False
        else:
            self.logger.info('Found {} raw records related to this repo in FUSEKI: {}'.format(str(len(all_graphs.items())),str(self.repouri)))

        for gid, g in all_graphs.items():
            mh = MetadataHelper()
            rg = JSONGraph()
            rg.parse(json.dumps(g), gid)
            catalog_graph = jmespath.search('primaryTopic', rg.jsonld)
            catalog_dict = mh.get_jsonld_metadata_simple(json.dumps(catalog_graph), self.repouri)
            src = gid.split('/')[3]
            for k, v in catalog_dict.items():
                items = v if isinstance(v, list) else [v]
                combined.setdefault(k, []).extend(
                    {'source': src, 'value': item} for item in items
                )

        catalog_info = {"id": self.repouri, "hadPrimarySource": []}
        service_info = []
        policy_info = []
        certificate_info = []

        for k, v in combined.items():
            sources = [f'eden://harvester/{s.get("source")}/{self.repouri}' for s in v if s.get('source')]
            catalog_info['hadPrimarySource'].extend(sources)
            if k in basic_props:
                catalog_info[k], source = self.get_best_records(v)
            elif k == 'services':
                service_info.extend(v)
            elif k == 'policies':
                policy_info.extend(v)
            elif k == 'certificates':
                certificate_info.extend(v)
            else:
                values = [clean_value(vl.get("value")) for vl in v]
                catalog_info[k] = list(set(catalog_info.get(k, []) + values))

        if isinstance(catalog_info.get("subject"), list):
            catalog_info["subject"] = list({kw.lower() for kw in catalog_info["subject"]})

        if "identifier" in catalog_info:
            catalog_info["identifier"] = _normalize_identifiers(
                catalog_info["identifier"], logger=self.logger
            )

        catalog_info["hadPrimarySource"] = list(set(catalog_info["hadPrimarySource"]))
        catalog_info["policies"] = self.merge(policy_info, merge_fields=["title", "type"],
                                              key_field="policy_uri", catalog_id=self.repouri)
        catalog_info["services"] = self.merge(service_info,
                                              merge_fields=["title", "type", "conforms_to", "output_format"],
                                              key_field="endpoint_uri", catalog_id=self.repouri)
        catalog_info["certificates"] = _merge_certificates(certificate_info, self.repouri)
        # Titles + DQV validation as a separate stage, keeping live endpoint
        # checks out of the merge logic above (still one write per harvest run).
        self.enrich_services_with_validation(catalog_info)
        catalog_info["fidelis_member"] = _norm_url(self.repouri) in fidelis_member_urls()

        merged_catalog_dcat = self.clean_none(jmespath.search(DCAT_EXPORT_QUERY, catalog_info))

        # Every value here is as of this harmonization; without the date nobody
        # reading the graph can tell how old, say, a certification status is.
        merged_catalog_dcat["dct:issued"] = datetime_literal(started)
        if merged_catalog_dcat.get("prov:wasGeneratedBy"):
            merged_catalog_dcat["prov:wasGeneratedBy"]["rdfs:label"] = 'Metadata harmonizing activity'
            merged_catalog_dcat["prov:wasGeneratedBy"]["prov:startedAtTime"] = datetime_literal(started)
        merged_uri = f"eden://harvester/harmonized/"+str(self.repouri)
        merged_catalog_dcat["@id"] = merged_uri

        # save harmonized record in FUSEKI
        saved_triples = self.fuseki.save(merged_uri, json.dumps(merged_catalog_dcat))
        self.persisted = saved_triples is not None
        if not self.persisted:
            self.logger.warning('Harmonized record was NOT persisted to FUSEKI: %s', merged_uri)

        self.logger.info('--- Finished Harmonization ---')

        return merged_catalog_dcat

    def enrich_services_with_validation(self, catalog_info):
        """Give each harmonized service a title, live-validate its endpoint and
        attach DQV QualityMeasurement nodes. Runs as its own stage so the live
        HTTP checks stay out of harmonize()'s merge logic. Failures on a single
        endpoint never abort harmonization (see ServiceInfoHelper.validate)."""
        sih = ServiceInfoHelper()
        for service in catalog_info.get("services", []):
            if not service.get("title"):
                stype = service.get("type") or "Service"
                if isinstance(stype, list):
                    stype = stype[0] if stype else "Service"
                service["title"] = "{} - {}".format(stype, catalog_info.get("title", ""))
            measurements = sih.validate(
                service.get("endpoint_uri"),
                expected_type=service.get("type"),
                conforms_to=service.get("conforms_to"),
                service_title=service.get("title"),
                run_id=self.run_id,
            )
            if measurements:
                service["dqv_measurements"] = measurements

    def merge(self, records, merge_fields, key_field, catalog_id):
        """
        Save merging of lists and dicts etc within a graph
        """
        def as_list(x):
            return x if isinstance(x, list) else [x] if x else []

        def clean_value(x):
            if isinstance(x, list):
                x = list(set(x))
                if len(x) == 1:
                    x = x[0]
            return x

        merged = {}

        for rec in records:
            val = rec["value"]
            key = val[key_field]

            source_part = rec.get("source")
            source = (
                f"eden://harvester/{source_part}/{catalog_id}"
                if source_part else None
            )

            if key not in merged:
                new_val = dict(val)
                for f in merge_fields:
                    new_val[f] = as_list(val.get(f))
                new_val["hadPrimarySource"] = as_list(source)
                merged[key] = new_val
                continue

            m = merged[key]

            for f in merge_fields:
                m[f].extend(as_list(val.get(f)))

            if source:
                m["hadPrimarySource"].append(source)

        # Final cleanup: dedupe + flatten
        return [
            {k: clean_value(v) for k, v in item.items()}
            for item in merged.values()
        ]



    def get_best_records(self, records, size_weight=1.0, source_weight=0.5, freq_weight=1.0):
        """
        Sort records by combined score, deduplicate, and attach the score to each record.
        """
        source_priority = {'re3data': 0, 'fairsharing': 1}

        # Helper to get frequency key and size
        def get_freq_and_size(value):
            if isinstance(value, dict):
                freq_key = str(value)
                size = sum(1 for k in value if value.get(k))
            elif isinstance(value, str):
                freq_key = value
                size = len(value)
            else:
                freq_key = str(value)
                size = 0
            return freq_key, size

        # Precompute freq keys and sizes
        precomputed = []
        for r in records:
            value = r.get('value')
            fk, sz = get_freq_and_size(value)
            precomputed.append({'record': r, 'freq_key': fk, 'size': sz})

        freq_counter = Counter(item['freq_key'] for item in precomputed)
        max_freq = max(freq_counter.values(), default=1)
        max_size = max(item['size'] for item in precomputed) if precomputed else 1
        max_rank = max(source_priority.values(), default=99)

        # Compute scores and sum per source
        source_scores = {}
        for item in precomputed:
            r = item['record']
            source = r.get('source', 'unknown')
            size_score = item['size'] / max_size if max_size else 0
            source_rank = source_priority.get(source, max_rank)
            source_score = 1 - (source_rank / max_rank)
            freq_score = freq_counter[item['freq_key']] / max_freq
            score = size_score * size_weight + source_score * source_weight + freq_score * freq_weight

            r['_score'] = score  # attach score to record

            source_scores[source] = source_scores.get(source, 0) + score

        best_source = max(source_scores, key=source_scores.get)

        best_records = [r['record']['value'] for r in precomputed if r['record'].get('source') == best_source]

        if isinstance(best_records, list):
            if len(best_records) == 1:
                best_records = best_records[0]
        return best_records, best_source


'''Usage:
h = RepositoryHarmonizer(catalog_id)
catalog_info = h.harmonize()
print(json.dumps(catalog_info , indent=2))'''

