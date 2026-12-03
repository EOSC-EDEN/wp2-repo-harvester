# a jmespath query to retrieve all basic info from a repo JSON-LD
# which previously was harmonised / simplified by the GraphHelper
# the resulting DICT/JSON is a DCAT JSON-LD
DCAT_EXPORT_QUERY = '''
{
  "@context": {
    "dcat": 'http://www.w3.org/ns/dcat#',
    "dct":  'http://purl.org/dc/terms/',
    "dc":  'http://purl.org/dc/terms/',
    "schema" : 'http://schema.org/',
    "vcard": 'http://www.w3.org/2006/vcard/ns#',
    "foaf": 'http://xmlns.com/foaf/0.1/',
    "prov": 'http://www.w3.org/ns/prov#',
    "premis": 'http://www.loc.gov/premis/rdf/v3/',
    "fsharing": 'http://fairsharing.org/model/fairsharing_record_schema#',
    "dqv": 'http://www.w3.org/ns/dqv#',
    "ldqd": 'http://www.w3.org/2016/05/ldqd#',
    "skos": 'http://www.w3.org/2004/02/skos/core#',
    "rdf": 'http://www.w3.org/1999/02/22-rdf-syntax-ns#',
    "rdfs": 'http://www.w3.org/2000/01/rdf-schema#',
    "xsd": 'http://www.w3.org/2001/XMLSchema#',
    "oa": 'http://www.w3.org/ns/oa#'
  },
   "@type": 'dcat:CatalogRecord',
   "prov:wasGeneratedBy":{
       "@type": 'prov:Activity',
       "rdfs:label": 'Metadata harvesting and extraction activity'
   },
   "prov:wasAssociatedWith":{
   "@id": 'eden://harvester',
   "@type": 'prov:SoftwareAgent',
   "rdfs:label" : 'EDEN Catalog Service Harvester'
   },
   "foaf:primaryTopic": {
  "@id": id,
  "@type": ['dcat:Catalog', 'foaf:Project'],
  "dct:type": resource_type || null,
  "dct:isPartOf": fidelis_member && {"@id": 'https://eden-fidelis.eu/network-member'} || null,
  "dct:title": title,
  "dct:identifier": identifier,
  "dct:publisher": [publisher || provider][].{
    "@type": 'foaf:Agent', 
    "foaf:name":name,
    "vcard:country":country||address.addressCountry,
    "foaf:homepage":url
  },
  "schema:provider": provider && [provider][].{
    "@type": 'foaf:Agent',
    "foaf:name": name,
    "vcard:country": country||address.addressCountry,
    "foaf:homepage": url
  } || null,
  "prov:hadPrimarySource" :   hadPrimarySource || null,
  "dct:description": description,
  "dct:language": language,
  "dcat:contactPoint": ([contact]||contact[])[].{
      "@type": 'vcard:Kind',
      "vcard:hasTelephone": telephone || null,
      "vcard:fn": fn || null,
      "vcard:hasEmail": hasEmail || email || (contains(to_string(@), '@') && @) || null, 
      "vcard:url": url || (contains(to_string(@), 'http') && @) || null
  },
  "dct:license": license || null,
  "dcat:keyword": [subject, keywords, theme][],
  "dcat:service": services[].{
      "@id": endpoint_uri,
      "@type": 'dcat:DataService',
      "dcat:endpointURL": endpoint_uri,
      "dct:conformsTo": conforms_to || null,
      "dct:title": title || null,
      "dct:format": output_format || null,
      "dct:type": type || null,
      "dqv:hasQualityMeasurement": dqv_measurements || null
  },
  "dct:conformsTo": policies[?policy_uri].{
  "@id": policy_uri,
  "@type": ['dct:Policy', type][],
  "dct:title": title || null
  },
  "dqv:hasQualityAnnotation": certificates[].{
      "@type": 'dqv:QualityCertificate',
      "oa:motivatedBy": {"@id": 'dqv:qualityAssessment'},
      "oa:hasTarget": target && {"@id": target} || null,
      "prov:hadPrimarySource": hadPrimarySource || null,
      "oa:hasBody": url && {"@id": url} || null,
      "dct:title": name || null,
      "dct:creator": issuer || null,
      "dct:issued": issued || null,
      "dct:valid": expires || null,
      "schema:certificationStatus": active == `true` && {"@id": 'schema:CertificationActive'}
                                    || active == `false` && {"@id": 'schema:CertificationInactive'}
                                    || null
  }
}}
'''

REPO_INFO_QUERY = '''{
title: name || headline[*]."@value" || headline || title || null,
identifier: ["@id" , identifier][] || null,
resource_type: "@type",
publisher: [(publisher)] | [].{
    name: (name || @), 
    country: (country||"country-name" || address.addressCountry || null),
    url: url||homepage||address.url
} || null,
provider: [(provider)] | [].{
    name: (name || @), 
    country: (country||"country-name" || address.addressCountry || null),
    url: url||homepage||address.url
} || null,
description: description || abstract || null,
language: inLanguage || language || null,
access_terms: accessRights || conditionsOfAccess || ((isAccessibleForFree || free) == `true` && 'unrestricted' || (isAccessibleForFree || free) == `false` && 'restricted' || null),
contact: ([contactPoint]||contactPoint[])[].{
    email: email||hasEmail.hasValue||hasEmail||null, 
    telephone: telephone||tel||hasTelephone.hasValue||hasTelephone||null, 
    url: url||hasURL.hasValue||hasUrl||null 
} || null,
subject: [subjects, keyword, keywords, theme][] || null,
license: license.url ||license."@id" || license.id || license.name || license || null
}
'''

# a jmespath query to retrieve service info in graphs containing WebAPI, Service or similar objects.
# conformsTo names the standard, documentation often only a manual, so the standard
# goes out as conforms_to. spec_candidates feeds profile matching only: MetadataHelper
# pops it, so a recognisable documentation URL can still type the service.
SERVICE_INFO_QUERY  = '''{
endpoint_uri : url || target.urlTemplate || target.url || target || endpointURL || landingPage || null,
type : type || "@type",
title : title || name || null,
output_format: serviceOutput.identifier || mediaType || null,
conforms_to: conformsTo || documentation,
spec_candidates: [conformsTo, documentation][]
}'''

# a jmespath to identify policies in graphs containing Policy objects
POLICY_INFO_QUERY = '''{
policy_uri:  url || "@id",
type : ["@type", additionalType][],
title: title || name || null
}'''

CERTIFICATE_INFO_QUERY = '''{
url: url || homepage || hasBody || "@id",
name: name || title || credentialCategory.name || credentialCategory || null,
issuer: issuedBy.name || issuedBy.url || recognizedBy.name || recognizedBy.url || creator || publisher || null,
issued: datePublished || dateCreated || issued || created || null , 
expires: expires || valid || null,
active: certificationStatus && contains(to_string(certificationStatus), 'CertificationActive')
}'''

#certificationStatus && contains(to_string(certificationStatus), 'CertificationActive')
#certificationStatus == 'CertificationActive' gives a wrong active:false in some cases after harmonisation


# a jmespath query to parse metadata delivered by the FAIRsharing API
FAIRSHARING_QUERY ='''
{
    title: attributes.metadata.name || null,
    identifier: [attributes.metadata.doi, attributes.metadata.cross_references[?portal=='re3data'].url][] || null,
    resource_type:  join('', ['fairsharing:',attributes.record_type]) || null,
    publisher:  attributes.organisation_links[?relation=='maintains'][].{name: organisation_name} || attributes.grants[?relation=='maintains'][].{name: saved_state.name} || null,
    description: attributes.metadata.description || null,
    access_terms: attributes.metadata.data_access_condition.type|| null,
    contact : attributes.metadata.contacts[].{email: contact_email},
    subject: attributes.subjects[],
    license: attributes.licence_links[?relation!='undefined'].licence_url || null ,
    policies: [
        attributes.metadata.data_preservation_policy.{type: 'premis:PreservationPolicy', policy_uri:url, title: name},
        attributes.metadata.data_deposition_condition.{type: 'dct:accrualPolicy', policy_uri:url, title: name},
        attributes.metadata.resource_sustainability.{type: 'fsharing:SustainabilityPolicy', policy_uri:url, title: name}
    ]
}
'''