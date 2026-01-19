import os
from azure.core.credentials import AzureKeyCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex, SimpleField, SearchableField, SearchField, SearchFieldDataType,
    VectorSearch, HnswAlgorithmConfiguration, SemanticSearch, VectorSearchProfile,
    SemanticConfiguration, SemanticField, SemanticPrioritizedFields
)

SEARCH_ENDPOINT = os.environ['AZURE_SEARCH_ENDPOINT']
SEARCH_KEY = os.environ["AZURE_SEARCH_API_KEY"]
INDEX_NAME = os.environ.get("SEARCH_INDEX", "cantax")


index_client = SearchIndexClient(SEARCH_ENDPOINT, AzureKeyCredential(SEARCH_KEY))

search_alg = HnswAlgorithmConfiguration(name="hnsw-config")
vprofiles = [VectorSearchProfile(name="vector-hnsw-profile", algorithm_configuration_name="hnsw-config")]
vsearch = VectorSearch(algorithms=[search_alg], profiles = vprofiles)

fields = [
    SimpleField(name='id', type=SearchFieldDataType.String, key = True, filterable=True),
    SearchableField(name='text', type=SearchFieldDataType.String, filterable=True, sortable=False),
    SimpleField(name='source_file', type=SearchFieldDataType.String, filterable=True),
    SimpleField(name='division_name', type=SearchFieldDataType.String, filterable=True),
    SearchableField(name='division_title', type=SearchFieldDataType.String, filterable=True),
    SimpleField(name='section_number', type=SearchFieldDataType.String, filterable=True, sortable=True),
    SearchableField(name='marginal_note', type=SearchFieldDataType.String, filterable=True),
    SearchableField(name='heading_context', type=SearchFieldDataType.String, filterable=True),
    SimpleField(name='section_index', type=SearchFieldDataType.String, filterable=True, sortable=True),
    SearchField(
        name='content_vector',
        type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
        searchable=True,
        vector_search_dimensions=3072,
        vector_search_profile_name='vector-hnsw-profile'
    )]

semantic = SemanticSearch(configurations = [
    SemanticConfiguration(
        name="default",
        prioritized_fields = SemanticPrioritizedFields(
            title_field=SemanticField(field_name="title"),
            content_fields=[SemanticField(field_name="content")]
        )
    )
])


index = SearchIndex(name=INDEX_NAME,
                    fields=fields,
                    vector_search=vsearch,
                    semantic_settings = semantic)


try:
    index_client.delete_index(INDEX_NAME)
except Exception:
    pass

index_client.create_index(index)
print(f'Created index {INDEX_NAME}')
