"""Tests for publisher and provider as two separate roles.

dct:publisher is the one responsible organisation; schema:provider lists the
organisations that provide the repository (a consortium and its member
institutions, say). Providers must survive extraction, harmonization and
export, and must stay the dct:publisher fallback for pages that name no
publisher.
"""
import json
from unittest import mock

import jmespath

from repo_harvester_server.helper.GraphHelper import JSONGraph
from repo_harvester_server.helper.JMESPATHQueries import DCAT_EXPORT_QUERY, REPO_INFO_QUERY
from repo_harvester_server.helper.RepositoryHarmonizer import RepositoryHarmonizer

REPO = 'https://example.org/'

CONSORTIUM = {'@type': 'Organization', 'name': 'Example Consortium', 'url': 'https://consortium.example'}
INSTITUTE_A = {'@type': 'Organization', 'name': 'Institute A', 'url': 'https://a.example'}
INSTITUTE_B = {'@type': 'Organization', 'name': 'Institute B', 'url': 'https://b.example'}


def _extract(page):
    """Run REPO_INFO_QUERY the way MetadataHelper.get_jsonld_metadata_simple does."""
    graph = JSONGraph()
    graph.parse(json.dumps(page), REPO)
    return graph.query(REPO_INFO_QUERY)


def _page(**properties):
    return dict({'@id': REPO, '@type': 'DataCatalog', 'name': 'Example repository'}, **properties)


def _export(**catalog_info):
    return jmespath.search(DCAT_EXPORT_QUERY, dict({'id': REPO, 'title': 'Example repository'}, **catalog_info))


def _names(agents):
    return [agent['foaf:name'] for agent in agents]


class TestExtraction:

    def test_publisher_only_leaves_provider_empty(self):
        metadata = _extract(_page(publisher=CONSORTIUM))

        assert [p['name'] for p in metadata['publisher']] == ['Example Consortium']
        assert not metadata.get('provider')

    def test_provider_only_is_not_read_as_publisher(self):
        metadata = _extract(_page(provider=INSTITUTE_A))

        assert not metadata.get('publisher')
        assert [p['name'] for p in metadata['provider']] == ['Institute A']

    def test_both_roles_are_kept_apart(self):
        metadata = _extract(_page(publisher=CONSORTIUM, provider=[INSTITUTE_A, INSTITUTE_B]))

        assert [p['name'] for p in metadata['publisher']] == ['Example Consortium']
        assert [p['name'] for p in metadata['provider']] == ['Institute A', 'Institute B']

    def test_providers_come_out_as_one_flat_list(self):
        metadata = _extract(_page(provider=[INSTITUTE_A, INSTITUTE_B]))

        assert all(isinstance(p, dict) for p in metadata['provider'])

    def test_publisher_reference_to_a_node_defined_under_author_is_resolved(self):
        """The organisation is described once, under author, and publisher only points at it."""
        organisation = dict(CONSORTIUM, **{'@id': 'https://consortium.example/#org'})
        metadata = _extract(_page(author=organisation, publisher={'@id': organisation['@id']}))

        assert [p['name'] for p in metadata['publisher']] == ['Example Consortium']

    def test_provider_reference_to_a_node_defined_under_author_is_resolved(self):
        organisation = dict(INSTITUTE_A, **{'@id': 'https://a.example/#org'})
        metadata = _extract(_page(author=organisation, provider=[{'@id': organisation['@id']}]))

        assert [p['name'] for p in metadata['provider']] == ['Institute A']

    def test_cyclic_references_still_parse(self):
        """Two organisations pointing at each other must not stop the page from being read."""
        a = {'@id': 'urn:a', 'name': 'Institute A', 'member': {'@id': 'urn:b', 'name': 'Institute B',
                                                                'parent': {'@id': 'urn:a'}}}
        metadata = _extract(_page(publisher=a))

        assert [p['name'] for p in metadata['publisher']] == ['Institute A']


class TestExport:

    def test_publisher_only_exports_no_provider(self):
        record = _export(publisher=[{'name': 'Example Consortium'}])

        assert _names(record['foaf:primaryTopic']['dct:publisher']) == ['Example Consortium']
        assert not record['foaf:primaryTopic']['schema:provider']

    def test_provider_only_falls_back_to_dct_publisher(self):
        record = _export(provider=[{'name': 'Institute A'}, {'name': 'Institute B'}])
        topic = record['foaf:primaryTopic']

        assert _names(topic['dct:publisher']) == ['Institute A', 'Institute B']
        assert _names(topic['schema:provider']) == ['Institute A', 'Institute B']

    def test_publisher_wins_over_providers_in_dct_publisher(self):
        record = _export(publisher=[{'name': 'Example Consortium'}],
                         provider=[{'name': 'Institute A'}, {'name': 'Institute B'}])
        topic = record['foaf:primaryTopic']

        assert _names(topic['dct:publisher']) == ['Example Consortium']
        assert _names(topic['schema:provider']) == ['Institute A', 'Institute B']

    def test_a_single_provider_object_is_exported_like_a_list_of_one(self):
        """The harmonizer hands back a bare dict when only one record is left."""
        topic = _export(provider={'name': 'Institute A'})['foaf:primaryTopic']

        assert _names(topic['schema:provider']) == ['Institute A']
        assert _names(topic['dct:publisher']) == ['Institute A']

    def test_a_single_publisher_object_is_exported_like_a_list_of_one(self):
        topic = _export(publisher={'name': 'Example Consortium'})['foaf:primaryTopic']

        assert _names(topic['dct:publisher']) == ['Example Consortium']

    def test_provider_has_the_same_shape_as_publisher(self):
        agent = {'name': 'Institute A', 'country': 'NL', 'url': 'https://a.example'}
        topic = _export(publisher=[agent], provider=[agent])['foaf:primaryTopic']

        assert topic['schema:provider'] == topic['dct:publisher']
        assert topic['schema:provider'][0] == {
            '@type': 'foaf:Agent',
            'foaf:name': 'Institute A',
            'vcard:country': 'NL',
            'foaf:homepage': 'https://a.example',
        }

    def test_no_publisher_and_no_provider_exports_no_agents(self):
        topic = _export()['foaf:primaryTopic']

        assert not [a for a in (topic['dct:publisher'] or []) if a]
        assert not [a for a in (topic['schema:provider'] or []) if a]


def _stored_graph(source, **properties):
    """A graph as FUSEKI holds it after a harvest: the export of one source."""
    uri = 'eden://harvester/{}/{}'.format(source, REPO)
    topic = dict({'@id': REPO, '@type': ['dcat:Catalog'], 'dct:title': 'Example repository'}, **properties)
    return uri, {'@id': uri, '@type': 'dcat:CatalogRecord', 'foaf:primaryTopic': topic}


def _agent(name):
    return {'@type': 'foaf:Agent', 'foaf:name': name}


def _harmonize(*graphs):
    fuseki = mock.Mock()
    fuseki.get_repo_graphs.return_value = dict(graphs)
    fuseki.save.return_value = 1
    with mock.patch('repo_harvester_server.helper.RepositoryHarmonizer.FUSEKIHelper', return_value=fuseki):
        return RepositoryHarmonizer(REPO).harmonize()


class TestHarmonizer:

    def test_providers_survive_the_merge(self):
        record = _harmonize(_stored_graph(
            'embedded_jsonld',
            **{'dct:publisher': _agent('Example Consortium'),
               'schema:provider': [_agent('Institute A'), _agent('Institute B')]}))
        topic = record['foaf:primaryTopic']

        assert _names(topic['dct:publisher']) == ['Example Consortium']
        assert _names(topic['schema:provider']) == ['Institute A', 'Institute B']

    def test_provider_only_page_keeps_dct_publisher(self):
        record = _harmonize(_stored_graph(
            'embedded_jsonld', **{'schema:provider': [_agent('Institute A')]}))
        topic = record['foaf:primaryTopic']

        assert _names(topic['dct:publisher']) == ['Institute A']
        assert _names(topic['schema:provider']) == ['Institute A']

    def test_providers_of_the_best_source_are_kept_whole(self):
        """One source's providers are taken together, not cut down to a single one."""
        record = _harmonize(
            _stored_graph('embedded_jsonld',
                          **{'schema:provider': [_agent('Institute A'), _agent('Institute B')]}),
            _stored_graph('re3data', **{'schema:provider': [_agent('Institute C')]}),
        )
        providers = _names(record['foaf:primaryTopic']['schema:provider'])

        assert providers in (['Institute A', 'Institute B'], ['Institute C'])
