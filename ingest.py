import os
import orjson as oj
from typing import Iterable, Dict, List
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from openai import AzureOpenAI, OpenAI


SEARCH_ENDPOINT = os.environ['AZURE_SEARCH_ENDPOINT']
SEARCH_KEY = os.environ["AZURE_SEARCH_API_KEY"]
INDEX_NAME = os.environ.get("SEARCH_INDEX", "cantax")

AOAI_ENDPOINT = os.environ["AZURE_OPENAI_ENDPOINT"]
AOAI_KEY = os.environ["AZURE_OPENAI_API_KEY"]
EMBED_DEPLOYMENT = os.environ.get("EMBEDDING_DEPLOYMENT", 'text-embedding-3-large')
other_endpoint = "https://eastus.api.cognitive.microsoft.com/"
KB_JSONL = os.environ.get("KB_JSONL", "./kb.jsonl")

search = SearchClient(SEARCH_ENDPOINT, INDEX_NAME, AzureKeyCredential(SEARCH_KEY))
aoai = AzureOpenAI(api_key=AOAI_KEY, azure_endpoint=AOAI_ENDPOINT, api_version="2024-10-21")
#openai_client = OpenAI(api_key=AOAI_KEY, base_url='https://myaoai31515.openai.azure.com/openai/v1/')

from azure.search.documents.indexes import SearchIndexClient
import json
idx = SearchIndexClient(os.environ["AZURE_SEARCH_ENDPOINT"], AzureKeyCredential(os.environ["AZURE_SEARCH_API_KEY"]))
schema = idx.get_index(os.environ["SEARCH_INDEX"])
print(json.dumps(schema.as_dict()["fields"], indent=2))

from openai import OpenAI

endpoint = "https://eastus.api.cognitive.microsoft.com/openai/v1/"
deployment_name = "my-embed"
api_key = os.environ["AZURE_OPENAI_API_KEY"]

client = OpenAI(
    base_url = endpoint,
    api_key = api_key,
)

# response = client.embeddings.create(
#     input = "How do I use Python in VS Code?",
#     model = deployment_name
# )
# print(response.data[0].embedding)



def read_jsonl(path:str):
    with open(path, 'rb') as file:
        for line in file:
            if line.strip():
                yield oj.loads(line)


def embed_batch(texts: List[str]):
    #resp = openai_client.embeddings.create(model=EMBED_DEPLOYMENT, input = texts)
    #resp = aoai.embeddings.create(model=EMBED_DEPLOYMENT, input=texts)
    resp = client.embeddings.create(input = texts, model = deployment_name)
    return [d.embedding for d in resp.data]


def map_doc(rec:Dict, vec:List[float]):
    print(len(vec))
    if "id" not in rec:
        raise ValueError("Missing ID")
    if 'text' not in rec:
        raise ValueError(f"Record {rec['id']} missing content")
    if isinstance(rec['heading_context'], list):
        rec['heading_context'] = rec['heading_context'][0] if rec['heading_context'] else None
    if isinstance(rec['text'], list):
        rec['text'] = rec['text'][0] if rec['text'] else None
    rec['section_index'] = str(rec['section_index'])
    return { "id": rec["id"],
             "text": rec['text'],
             "source_file": rec["source_file"],
             "division_name": rec["division_name"],
             "division_title": rec["division_title"],
             'section_number': rec["section_number"],
             'marginal_note': rec["marginal_note"],
             "heading_context": rec["heading_context"],
             "section_index": rec["section_index"],
             "content_vector": vec}


def main():
    batch, total = [], 0
    B = int(os.environ.get('BATCH_SIZE', "32"))

    for rec in read_jsonl(KB_JSONL):

        if "id" not in rec or "text" not in rec:
            continue
        batch.append(rec)
        if len(batch) >= B:
            vecs = embed_batch([b["text"] for b in batch])
            docs = [map_doc(r,v) for r, v in zip(batch, vecs)]

            search.upload_documents(docs)

            total += len(docs)
            batch.clear()
    if batch:
        vecs = embed_batch([b["text"] for b in batch])
        docs = [map_doc(r,v) for r, v in zip(batch, vecs)]
        search.upload_documents(docs)
        total += len(docs)

    print(f'Indexed {total} chunks')

#https://eastus.api.cognitive.microsoft.com/
if __name__ == "__main__":
    main()
