from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.core import StorageContext, load_index_from_storage, Settings
from llama_index.core.prompts import PromptTemplate
from llama_index.core.postprocessor import SentenceTransformerRerank
from qdrant_client import QdrantClient
from qdrant_client.http.models import Filter, FieldCondition, MatchValue
from llama_index.core import VectorStoreIndex
from llama_index.llms.openai import OpenAI
from sentence_transformers import SparseEncoder
from huggingface_hub import login

import config
import os

from llama_index.embeddings.fastembed import FastEmbedEmbedding
from llama_index.embeddings.huggingface import HuggingFaceEmbedding

# --- Model Configuration (unchanged) ---
dense_embed_model = FastEmbedEmbedding(model_name="BAAI/bge-small-en-v1.5")
sparse_embed_model = SparseEncoder(model_name_or_path="naver/splade-cocondenser-ensembledistil")

Settings.embed_model = dense_embed_model
Settings.sparse_embed_model = sparse_embed_model
os.environ["OPENAI_API_KEY"] = os.getenv('OPENAI_API_KEY')

Settings.llm = OpenAI(model="gpt-3.5-turbo", api_key=os.environ["OPENAI_API_KEY"], temperature=0)

COLLECTION_NAME = config.QDRANT_COLLECTION_NAME


def huggingface_login():
    """Logs into Hugging Face Hub using an API key."""
    login(token=os.getenv('HUGGINGFACE_TOKEN'))
    print("Successfully logged into Hugging Face Hub.")


# --- Query Script ---
def query_index():
    try:
        print("Connecting to Qdrant client...")
        client = QdrantClient(host="localhost", port=6333)
        huggingface_login()
        print(f"Loading Qdrant collection: {COLLECTION_NAME}")
        vector_store = QdrantVectorStore(
            client=client,
            collection_name=COLLECTION_NAME,
            enable_hybrid=True,
        )

        print("Loading existing index...")
        index = VectorStoreIndex.from_vector_store(
            vector_store,
        )

        # Configure reranker (same as before)
        reranker = SentenceTransformerRerank(
            model="cross-encoder/ms-marco-MiniLM-L-6-v2",
            top_n=6,
        )

        # Retrieval modes (unchanged)
        MODES = {
            "fast": {"dense_k": 6, "sparse_k": 6, "rerank_top_n": None},
            "accurate": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 6},
            "advanced": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 6}
        }
        current_mode = "accurate"
        ALPHA = 0.5 if current_mode == "advanced" else None
        retrieval_mode = "chunks" if current_mode in ["fast", "accurate"] else "auto"

        # Prompt template (reuse yours)
        qa_template_str = """
        You are a precise and focused assistant.  
        Use only information from the provided context.  
        Do NOT include unrelated categories or information.  

        Question:
        {query_str}

        Context:
        {context_str}
        """
        qa_template = PromptTemplate(qa_template_str)

        # --- Create a filter for a specific document_id ---
        # Replace 'your-document-id-here' with the actual document ID you want to filter by.
        # LlamaIndex stores the original document ID under the 'document_id' key in metadata.
        DOCUMENT_ID_TO_FILTER = "65"
        doc_id_filter = Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=DOCUMENT_ID_TO_FILTER)
                )
            ]
        )

        # Build the query engine, applying the filter directly
        query_engine = index.as_query_engine(
            retrieval_mode=retrieval_mode,
            enable_multimodal=True,
            retrieval_targets=["chunks"],
            similarity_top_k=MODES[current_mode]["dense_k"],
            sparse_top_k=MODES[current_mode]["sparse_k"],
            alpha=ALPHA,
            node_postprocessors=[reranker],
            text_qa_template=qa_template,
            vector_store_kwargs={"query_filter": doc_id_filter}
        )

        # Interactive query loop
        print("Enter your questions (type 'exit' or press Enter twice to quit):")
        while True:
            query_text = input("Enter your question: ").strip()
            if not query_text:
                print("No question provided. Exiting query loop.")
                break
            if query_text.lower() == "exit":
                print("Exit command received. Exiting query loop.")
                break

            print("\n" + "=" * 50)
            print(f"Query: '{query_text}'")

            try:
                print("\n--- Filtered Query Results ---")
                response = query_engine.query(query_text)
                print("Final Filtered Response:")
                print(response)
                print("\nTop 3 Filtered Reranked Chunks:")
                for i, node in enumerate(response.source_nodes[:3], 1):
                    print(f"Filtered Chunk {i} (Score: {node.score:.4f}, ID: {node.node_id}):")
                    print(f"{node.text[:200]}...")

            except Exception as e:
                print(f"An error occurred: {str(e)}")

    except Exception as e:
        print(f"An error occurred: {str(e)}")


if __name__ == "__main__":
    query_index()
