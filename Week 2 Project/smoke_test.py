"""Smoke test: verifies every external service before we build the pipeline.

Run:  uv run python smoke_test.py
"""

import os
import time
import traceback

from chip_10k_rag import config

results: list[tuple[str, bool, str]] = []


def check(name):
    def wrap(fn):
        print(f"\n▶ {name}")
        try:
            detail = fn() or ""
            results.append((name, True, detail))
            print(f"  PASS {detail}")
        except Exception as e:  # noqa: BLE001
            results.append((name, False, str(e)))
            print(f"  FAIL {e}")
            traceback.print_exc(limit=1)
        return fn
    return wrap


state: dict = {}


@check("1. Embeddings")
def _():
    emb = config.get_embeddings()
    vec = emb.embed_query("NVIDIA Data Center revenue grew in fiscal 2025.")
    assert len(vec) == config.EMBED_DIM, f"expected {config.EMBED_DIM} dims, got {len(vec)}"
    state["vec"] = vec
    return f"({config.EMBEDDING_PROVIDER}, {len(vec)} dims)"


@check("2. Pinecone index: create / upsert / query")
def _():
    from pinecone import Pinecone, ServerlessSpec

    pc = Pinecone(api_key=config.require("PINECONE_API_KEY"))
    state["pc"] = pc
    if not pc.has_index(config.INDEX_NAME):
        print(f"  creating index '{config.INDEX_NAME}'...")
        pc.create_index(
            name=config.INDEX_NAME,
            dimension=config.EMBED_DIM,
            metric="cosine",
            spec=ServerlessSpec(cloud=config.PINECONE_CLOUD, region=config.PINECONE_REGION),
        )
    index = pc.Index(config.INDEX_NAME)
    ns = "smoke-test"
    index.upsert(
        vectors=[{"id": "smoke-1", "values": state["vec"], "metadata": {"text": "hello"}}],
        namespace=ns,
    )
    # Serverless writes are eventually consistent: poll briefly.
    for _ in range(10):
        res = index.query(vector=state["vec"], top_k=1, namespace=ns, include_metadata=True)
        if res.matches:
            break
        time.sleep(2)
    assert res.matches and res.matches[0].id == "smoke-1", "vector not found after upsert"
    score = res.matches[0].score
    index.delete(delete_all=True, namespace=ns)
    return f"(match score {score:.3f}, test namespace cleaned up)"


@check("3. Pinecone hosted reranker")
def _():
    pc = state.get("pc")
    if pc is None:
        from pinecone import Pinecone
        pc = Pinecone(api_key=config.require("PINECONE_API_KEY"))
    docs = [
        "Intel opened a new fab in Ohio.",
        "NVIDIA's Data Center segment revenue increased due to demand for Hopper GPUs.",
        "Micron's HBM3E is used in AI accelerators.",
    ]
    out = pc.inference.rerank(
        model=config.RERANK_MODEL,
        query="What drove NVIDIA data center revenue?",
        documents=docs,
        top_n=3,
        return_documents=True,
    )
    top = out.data[0]
    assert top.index == 1, f"expected NVIDIA passage first, got index {top.index}"
    return f"(top score {top.score:.3f})"


@check("4. SEC EDGAR via edgartools")
def _():
    from edgar import Company, set_identity

    set_identity(config.require("SEC_IDENTITY"))
    filing = Company("NVDA").get_filings(form="10-K").latest()
    return f"(NVDA 10-K filed {filing.filing_date}, period {filing.period_of_report})"


@check("5. Chat model via OpenRouter")
def _():
    llm = config.get_llm()
    reply = llm.invoke("Reply with exactly the word: pong")
    assert "pong" in reply.content.lower(), f"unexpected reply: {reply.content!r}"
    return f"({config.CHAT_MODEL})"


print("\n" + "=" * 50)
for name, ok, detail in results:
    print(f"{'✅' if ok else '❌'} {name}")
print("LangSmith tracing:", "on" if os.getenv("LANGSMITH_API_KEY") else "off (optional)")
