import os, json, sys
from typing import List, Dict
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.models import QueryType, VectorizedQuery
from azure.search.documents.indexes import SearchIndexClient
from openai import AzureOpenAI

SEARCH_ENDPOINT = os.environ['AZURE_SEARCH_ENDPOINT']
SEARCH_KEY = os.environ["AZURE_SEARCH_API_KEY"]
INDEX_NAME = os.environ.get("SEARCH_INDEX", "cantax")

AOAI_ENDPOINT = os.environ["AZURE_OPENAI_ENDPOINT"]
AOAI_KEY = os.environ["AZURE_OPENAI_API_KEY"]
EMBED_MODEL = os.environ.get("EMBEDDING_DEPLOYMENT", 'text-embedding-3-large')
other_endpoint = "https://eastus.api.cognitive.microsoft.com/"
KB_JSONL = os.environ.get("KB_JSONL", "./kb.jsonl")
CHAT_MODEL=os.environ['CHAT_DEPLOYMENT']
TOP_K = 8
USE_SEMANTIC = True

search = SearchClient(SEARCH_ENDPOINT, INDEX_NAME, AzureKeyCredential(SEARCH_KEY))
aoai = AzureOpenAI(api_key=AOAI_KEY, azure_endpoint=other_endpoint, api_version='2024-10-21')

SYSTEM = (
    "You are a Canadian tax assistant. Use ONLY the provide conteext excerpts.\n"
    "Cite precisely for key statements.\n"
    "State assumptions and risks. If a key fact is missing, as one clarifying question. Not legal advice.\n"
    "Return JSON: answer, citations[{title, section, division], assumptions[], risks[], confidence (0-1)\n"
)

def embed(text:str):
    endpoint = "https://eastus.api.cognitive.microsoft.com/openai/v1/"
    deployment_name = "my-embed"
    api_key = os.environ["AZURE_OPENAI_API_KEY"]
    from openai import OpenAI
    client = OpenAI(
        base_url = endpoint,
        api_key = api_key,
    )
    #aoai.embeddings.create(model=EMBED_MODEL, input=text).data[0].embedding
    return client.embeddings.create(input = text, model = deployment_name).data[0].embedding
    #return [d.embedding for d in resp.data]

def retrieve(query:str, k:int = TOP_K):
    qvec = embed(query)
    print(100)
    vec = VectorizedQuery(vector=qvec, k_nearest_neighbors = k, fields='content_vector')
    print(99)
    kwargs = dict(
        search_text=query,
        vector_queries = [vec]
    )
    print(88)

    if USE_SEMANTIC:
        kwargs["semantic_configuration_name"] = "default"
        results = search.search(**kwargs)
        print(77)
        results = list(results)
        print(66)
        return results

def make_context(docs: List[Dict]):
    print('aa')
    parts = []
    for d in docs:
        title = d.get("division_title") or d.get('division_name')
        text = d.get("text") or " "
        context = d.get('heading_context') or " "
        parts.append(f"{title}\n{text}\m{context}")
    print('bb')
    return "\n\n------\n\n".join(parts)


def ask_llm(query:str, docs: List[Dict]):
    context = make_context(docs)
    print('cc')
    user_q = f"Question: {query}\n\n Context:\n {context}"
    print('dd')
    resp = aoai.chat.completions.create(model=CHAT_MODEL, temperature=0.1,
                                        response_format={"type": "json_object"},
                                        messages=[{"role":"system", "content":SYSTEM},
                                                  {"role":"user", "content": user_q}])
    print('ee')
    return json.loads(resp.choices[0].message.content)




def main():
    query = ' '.join(sys.argv[1:]).strip() if len(sys.argv) > 1 else ''
    if not query:
        query = input('Enter your question: ').strip()

    if not query:
        print('No question provided')

    docs = retrieve(query, TOP_K)
    print(66)
    print('GOT DOCS')
    if not docs:
        print('here')
        print(json.dumps({
            "answer": "No sources found",
            "citations": [], 'assumptions': [], '"risks': [], "cofidence": 0.0
        }, indent = 2))
        return
    print(55)
    out = ask_llm(query, docs)
    print(54)
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
