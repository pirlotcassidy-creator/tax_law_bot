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
KB_JSONL = os.environ.get("KB_JSONL", "./kb.jsonl")
DEPLOYMENT_NAME = os.environ["DEPLOYMENT_NAME"]
CHAT_MODEL=os.environ['CHAT_DEPLOYMENT']
TOP_K = 8
USE_SEMANTIC = True

search = SearchClient(SEARCH_ENDPOINT, INDEX_NAME, AzureKeyCredential(SEARCH_KEY))
aoai = AzureOpenAI(api_key=AOAI_KEY, azure_endpoint=AOAI_ENDPOINT, api_version='2024-10-21')

SYSTEM = (
    "You are a Canadian tax assistant. Use ONLY the provide conteext excerpts.\n"
    "Cite precisely for key statements.\n"
    "State assumptions and risks. If a key fact is missing, as one clarifying question. Not legal advice.\n"
    "Return JSON: answer, citations[{title, section, division], assumptions[], risks[], confidence (0-1)\n"
)

def embed(text:str):
    client = OpenAI(
        base_url = AOAI_ENDPOINT,
        api_key = AOAI_KEY,
    )
    
    return client.embeddings.create(input = text, model = DEPLOYMENT_NAME).data[0].embedding
   

def retrieve(query:str, k:int = TOP_K):
    qvec = embed(query)
    vec = VectorizedQuery(vector=qvec, k_nearest_neighbors = k, fields='content_vector')
    kwargs = dict(
        search_text=query,
        vector_queries = [vec]
    )

    if USE_SEMANTIC:
        kwargs["semantic_configuration_name"] = "default"
        results = search.search(**kwargs)
        results = list(results)
        return results

def make_context(docs: List[Dict]):
    parts = []
    for d in docs:
        title = d.get("division_title") or d.get('division_name')
        text = d.get("text") or " "
        context = d.get('heading_context') or " "
        parts.append(f"{title}\n{text}\m{context}")
    return "\n\n------\n\n".join(parts)


def ask_llm(query:str, docs: List[Dict]):
    context = make_context(docs)
    user_q = f"Question: {query}\n\n Context:\n {context}"
    resp = aoai.chat.completions.create(model=CHAT_MODEL, temperature=0.1,
                                        response_format={"type": "json_object"},
                                        messages=[{"role":"system", "content":SYSTEM},
                                                  {"role":"user", "content": user_q}])
    return json.loads(resp.choices[0].message.content)




def main():
    query = ' '.join(sys.argv[1:]).strip() if len(sys.argv) > 1 else ''
    if not query:
        query = input('Enter your question: ').strip()

    if not query:
        print('No question provided')

    docs = retrieve(query, TOP_K)
    if not docs:
        print(json.dumps({
            "answer": "No sources found",
            "citations": [], 'assumptions': [], '"risks': [], "cofidence": 0.0
        }, indent = 2))
        return

    out = ask_llm(query, docs)
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
