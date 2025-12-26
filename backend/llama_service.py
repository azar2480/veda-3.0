from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.core import StorageContext, load_index_from_storage,Settings, Document
from llama_index.core.prompts import PromptTemplate
from llama_index.core.postprocessor import SentenceTransformerRerank
from llama_index.core.response_synthesizers import get_response_synthesizer
from llama_index.core.node_parser import SentenceSplitter
from qdrant_client import QdrantClient
from llama_index.core import VectorStoreIndex
from llama_index.llms.openai import OpenAI
from sentence_transformers import SparseEncoder
from huggingface_hub import login
from config import MYSQL_CONNECTION
import mysql.connector

import config
from Models.models import SearchResponse

COLLECTION_NAME = config.QDRANT_COLLECTION_NAME
import os

from llama_index.embeddings.fastembed import FastEmbedEmbedding
from llama_index.embeddings.huggingface import HuggingFaceEmbedding

dense_embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-small-en-v1.5", device=None) # Auto-detect device (CUDA/CPU)
sparse_embed_model = SparseEncoder(model_name_or_path="naver/splade-cocondenser-ensembledistil", device=None)


os.environ["OPENAI_API_KEY"] = os.getenv('OPENAI_API_KEY')

#Settings.llm = OpenAI(model="gpt-4-turbo", api_key=os.environ["OPENAI_API_KEY"], temperature=0)
Settings.llm = OpenAI(
    model=config.GPT_Model,
    api_key=os.environ["OPENAI_API_KEY"], 
    temperature=0.2,
    top_p=0.9,
    timeout=120.0,
    max_tokens=2000, # Reduced from 1000 for faster streaming
    streaming=True  # Enable streaming
)
Settings.embed_model = dense_embed_model
Settings.sparse_embed_model = sparse_embed_model
Settings.embed_batch_size = 64
Settings.sparse_embed_batch_size = 64

def huggingface_login():
    """Logs into Hugging Face Hub using an API key."""
    login(token=os.getenv('HUGGINGFACE_TOKEN'))
    print("Successfully logged into Hugging Face Hub.")

# Global cache for project-specific indexes
index_cache = {}


from sentence_transformers import CrossEncoder


class CrossEncoderReranker:
    def __init__(self, model_name: str, top_n: int = 6, batch_size: int = 16, device: str = None):
        self.top_n = top_n
        self.batch_size = batch_size
        self.model = CrossEncoder(model_name, device=device)

    def postprocess_nodes(self, nodes, query_bundle, **kwargs):
        """
        nodes: list of Node objects
        query_bundle: QueryBundle object containing the query text
        """
        query_text = query_bundle.query_str  # extract actual query
        texts = [node.get_content() if hasattr(node, "get_content") else str(node) for node in nodes]
        pairs = [(query_text, text) for text in texts]
        scores = self.model.predict(pairs, batch_size=self.batch_size)
        # Log reranking scores
        import logging
        logger = logging.getLogger('search_gpt_stream')
        logger.info(f"[LOG] Reranking scores for top {len(scores)} nodes: {scores}")
        reranked = sorted(zip(nodes, scores), key=lambda x: x[1], reverse=True)
        return [node for node, _ in reranked[:self.top_n]]


try:
    print("Connecting to Qdrant client...")
    client = QdrantClient(host="localhost", port=6333)
    
    huggingface_login()

    reranker = CrossEncoderReranker(
        model_name="cross-encoder/ms-marco-MiniLM-L-6-v2",
        #model_name="BAAI/bge-reranker-base",
        top_n=6,
        device=None
    )



except Exception as e:
    print(f"An error occurred: {str(e)}")

from llama_index.core.vector_stores import (
    MetadataFilter,
    MetadataFilters,
    FilterOperator,
)

from llama_index.core.indices.postprocessor import SentenceTransformerRerank  # if needed
#from llama_index.core.vector_stores.types import ExactMatchFilter
from qdrant_client.http.models import Filter, FieldCondition, MatchValue, SetPayload
from llama_index.core.query_engine import RetrieverQueryEngine

def build_query_engine_for_project(project_id, agent_prompt: str = None):
    try:
        # Check cache
        if project_id in index_cache:
            print(f"Using cached index for project {project_id}")
            index = index_cache[project_id]
        else:
            print(f"Creating new index for project {project_id}")
            collection_name = f"{config.QDRANT_COLLECTION_NAME}_project_{project_id}"
            vector_store = QdrantVectorStore(
                client=client,
                collection_name=collection_name,
                enable_hybrid=True,
            )
            index = VectorStoreIndex.from_vector_store(
                vector_store,
                # Embedding model should match the original embedding model
                # embed_model=Settings.embed_model
            )
            index_cache[project_id] = index

        MODES = {
            "fast": {"dense_k": 6, "sparse_k": 6, "rerank_top_n": None},
            "accurate": {"dense_k": 10, "sparse_k": 10, "rerank_top_n": 6},
            "advanced": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 10},
        }
        current_mode = "advanced"
        ALPHA = 0.5 if current_mode == "advanced" else None
        retrieval_mode = "chunks" if current_mode in ["fast", "accurate"] else "auto"

        # No filter for project-wide search
        qdrant_filter = None

        # Build query engine - let the system prompt handle formatting
        query_engine = index.as_query_engine(
            retrieval_mode=retrieval_mode,
            enable_multimodal=False,
            retrieval_targets=["chunks"],
            similarity_top_k=MODES[current_mode]["dense_k"],
            sparse_top_k=MODES[current_mode]["sparse_k"],
            alpha=ALPHA,
            node_postprocessors=[reranker],
            vector_store_kwargs={"qdrant_filters": qdrant_filter},
            streaming=True,
        )

        return query_engine

    except Exception as e:
        raise e


from llama_index.core import DocumentSummaryIndex
from llama_index.core.vector_stores.types import ExactMatchFilter, MetadataFilters





def build_global_query_engine(return_type: str = "query_engine"):
    """
    Build a global query engine (not project or user specific).
    Always creates a fresh index with a default system prompt.
    
    Args:
        return_type (str): "query_engine" (default) or "index"
    Returns:
        QueryEngine or VectorStoreIndex object
    """

    try:
        print("[build_global_query_engine] Building global query engine...")

        # ✅ Always create a new global index
        collection_name = f"{config.QDRANT_COLLECTION_NAME}_global"
        vector_store = QdrantVectorStore(
            client=client,
            collection_name=collection_name,
            enable_hybrid=True,
            batch_size=3,  # Tune based on performance
        )

        index = VectorStoreIndex.from_vector_store(vector_store)

        if return_type == "index":
            print("[build_global_query_engine] ✅ Returning index object")
            return index

        # ✅ Retrieval configurations
        MODES = {
            "fast": {"dense_k": 6, "sparse_k": 6, "rerank_top_n": None},
            "accurate": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 10},
            "advanced": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 10},
        }

        current_mode = "advanced"
        ALPHA = 0.5 if current_mode == "advanced" else None
        retrieval_mode = "auto"

        # ✅ Default system prompt
        qa_template_str = """
        You are a precise and focused assistant.
        Your goal is to provide a clear, structured answer based **only** on the provided context.
        Do NOT include any information outside the context.
        Do NOT invent or assume any details.

        Question:
        {query_str}

        Context:
        {context_str}
        """

        qa_template = PromptTemplate(qa_template_str)
        print("[build_global_query_engine] Using default prompt template")

        # ✅ No vector filter (global)
        qdrant_filter = None

        # ✅ Build query engine
        query_engine = index.as_query_engine(
            retrieval_mode=retrieval_mode,
            enable_multimodal=True,
            retrieval_targets=["chunks"],
            similarity_top_k=MODES[current_mode]["dense_k"],
            sparse_top_k=MODES[current_mode]["sparse_k"],
            # rerank_top_n=MODES[current_mode]["rerank_top_n"],
            alpha=ALPHA,
            node_postprocessors=[reranker],
            text_qa_template=qa_template,
            vector_store_kwargs={"qdrant_filters": qdrant_filter},
            streaming=True,
            batch_size=3,
        )

        print("[build_global_query_engine] ✅ Returning query engine object")
        return query_engine

    except Exception as e:
        print(f"[QE-BUILD][ERROR] {e}")
        raise


# To get the query engine (default)


# To get only the index
#index = build_global_query_engine(return_type="index")

def build_query_engine_for_project_stream(project_id, agent_prompt: str = None, user_id: int = None):
    try:
        print(f"[build_query_engine_for_project_stream] project_id={project_id}, user_id={user_id}")
        # Check cache
        if project_id in index_cache:
            print(f"Using cached index for project {project_id}")
            index = index_cache[project_id]
        else:
            print(f"Creating new index for project {project_id}")
            collection_name = f"{config.QDRANT_COLLECTION_NAME}_project_{project_id}"
            # Check if collection exists
           
            vector_store = QdrantVectorStore(
                client=client,
                collection_name=collection_name,
                enable_hybrid=True
                #batch_size=3,  # Adjust based on performance testing
            )
            index = VectorStoreIndex.from_vector_store(
                vector_store,
                # Embedding model should match the original embedding model
                # embed_model=Settings.embed_model
            )
            
            index_cache[project_id] = index

        MODES = {
            "fast": {"dense_k": 6, "sparse_k": 6, "rerank_top_n": None},
            "accurate": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 10},
            "advanced": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 10},
        }
        current_mode = "advanced"
        ALPHA = 0.5 if current_mode == "advanced" else None
        retrieval_mode = "chunks" if current_mode in ["fast", "accurate"] else "auto"

        print(f"[build_query_engine_for_project_stream] System prompt: {agent_prompt[:100] if agent_prompt else 'None'}...")

        # No filter for project-wide search
        qdrant_filter = None
        print(f"[QE-BUILD] No filter for project-wide search")
        
        # Create response synthesizer with streaming (no custom template - let system prompt handle formatting)
        from llama_index.core.response_synthesizers import get_response_synthesizer
        
        response_synthesizer = get_response_synthesizer(
            response_mode="compact",
            streaming=True
        )

        # Build query engine - let the system prompt handle response formatting
        query_engine = index.as_query_engine(
            retrieval_mode=retrieval_mode,
            enable_multimodal=True,
            retrieval_targets=["chunks"],
            similarity_top_k=MODES[current_mode]["dense_k"],
            sparse_top_k=MODES[current_mode]["sparse_k"],
            alpha=ALPHA,
            node_postprocessors=[reranker],
            response_synthesizer=response_synthesizer,
            vector_store_kwargs={"qdrant_filters": qdrant_filter},
            streaming=True
        )



        return query_engine

    except Exception as e:
        print(f"[QE-BUILD][ERROR] {e}")
        raise



def build_query_engine_for_project_stream_advanced(project_id, agent_prompt: str = None, user_id: int = None):
    try:
        print(f"[build_query_engine_for_project_stream] project_id={project_id}, user_id={user_id}")
        
        # ✅ Check index cache
        if project_id in index_cache:
            print(f"Using cached index for project {project_id}")
            index = index_cache[project_id]
        else:
            print(f"Creating new index for project {project_id}")
            collection_name = f"{config.QDRANT_COLLECTION_NAME}_project_{project_id}"

            # Check if collection exists
            try:
                collections = client.get_collections()
                collection_names = [c.name for c in collections.collections]
                if collection_name not in collection_names:
                    print(f"[DEBUG] Collection {collection_name} does not exist for project {project_id}")
                else:
                    print(f"[DEBUG] Collection {collection_name} exists for project {project_id}")
            except Exception as e:
                print(f"[DEBUG] Error checking collections: {e}")

            # ✅ Initialize Qdrant Vector Store
            vector_store = QdrantVectorStore(
                client=client,
                collection_name=collection_name,
                enable_hybrid=True,
            )

            # ✅ Create VectorStoreIndex
            index = VectorStoreIndex.from_vector_store(vector_store)

            # Check vector count
            try:
                collection_info = client.get_collection(collection_name)
                vector_count = (
                    collection_info.vectors_count
                    if hasattr(collection_info, 'vectors_count')
                    else collection_info.points_count
                )
                print(f"[DEBUG] Collection {collection_name} has {vector_count} vectors")
            except Exception as e:
                print(f"[DEBUG] Error getting vector count for {collection_name}: {e}")

            index_cache[project_id] = index

        # Retrieval configuration
        MODES = {
            "fast": {"dense_k": 6, "sparse_k": 6, "rerank_top_n": None},
            "accurate": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 10},
            "advanced": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 10},
        }
        current_mode = "advanced"
        ALPHA = 0.5 if current_mode == "advanced" else None

        # ✅ Default retrieval mode
        retrieval_mode = "auto"
        qdrant_filter = None
        print(f"[QE-BUILD] Retrieval mode: {retrieval_mode}, Filter: {qdrant_filter}")

        # Build QA prompt template
        qa_template_str = f"""
        {agent_prompt.strip() if agent_prompt else ""}

        You are a precise and focused assistant.
        Your goal is to provide a clear, structured answer based **only** on the provided context and aligned with the user question.
        Do NOT include any information outside the context.
        Do NOT invent or assume any details.

        Question:
        {{query_str}}

        Context:
        {{context_str}}
        """
        qa_template = PromptTemplate(qa_template_str)

        # ✅ Build a retriever explicitly
        retriever = index.as_retriever(
            similarity_top_k=MODES[current_mode]["dense_k"],
            vector_store_kwargs={"qdrant_filters": qdrant_filter},
        )

        # ✅ Build query engine with retriever
        from llama_index.core.query_engine import RetrieverQueryEngine

        query_engine = RetrieverQueryEngine.from_args(
            retriever=retriever,
            node_postprocessors=[reranker],
            text_qa_template=qa_template,
            streaming=True,
        )

        print(f"[QE-BUILD] Successfully built retriever-based query engine for project {project_id}")
        print("QE type:", type(query_engine))
        print("Retriever:", getattr(query_engine, "retriever", None))

        return query_engine

    except Exception as e:
        print(f"[QE-BUILD][ERROR] {e}")
        raise



def build_query_engine_for_document_stream_old(document_id: str, agent_prompt: str = None):
    try:
        MODES = {
            "fast": {"dense_k": 6, "sparse_k": 6, "rerank_top_n": None},
            "accurate": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 10},
            "advanced": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 10},
        }
        current_mode = "advanced"
        ALPHA = 0.5 if current_mode == "advanced" else None
        retrieval_mode = "chunks" if current_mode in ["fast", "accurate"] else "auto"

        # ✅ Use default template if no agent_prompt passed
        if not agent_prompt or agent_prompt.strip() == "":
            qa_template_str = """
            You are a precise and focused assistant.
            Your goal is to provide a clear, structured answer based **only** on the provided context and aligned with user question.
            Do NOT include any information outside the context.
            Do NOT invent or assume any details.

            Question:
            {query_str}

            Context:
            {context_str}
            """
        else:
            qa_template_str = f"""
            {agent_prompt.strip()}

            Question:
            {{query_str}}

            Context:
            {{context_str}}
            """

        qa_template = PromptTemplate(qa_template_str)

        # Qdrant filter
        qdrant_filter = Filter(
            must=[
                FieldCondition(
                    key="custom_doc_id",
                    match=MatchValue(value=document_id),
                )
            ]
        )

        # Build query engine
        query_engine = index.as_query_engine(
            retrieval_mode=retrieval_mode,
            enable_multimodal=False,
            retrieval_targets=["chunks"],
            similarity_top_k=MODES[current_mode]["dense_k"],
            sparse_top_k=MODES[current_mode]["sparse_k"],
            rerank_top_n=MODES[current_mode]["rerank_top_n"],
            alpha=ALPHA,
            node_postprocessors=[reranker],
            text_qa_template=qa_template,
            vector_store_kwargs={"qdrant_filters": qdrant_filter},
            streaming=True
        )

        return query_engine

    except Exception as e:
        raise e



def build_query_engine_for_document_old(document_id: str,agent_prompt):
    try:
        MODES = {
            "fast": {"dense_k": 6, "sparse_k": 6, "rerank_top_n": None},
            "accurate": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 10},
            "advanced": {"dense_k": 30, "sparse_k": 30, "rerank_top_n": 10},
        }
        current_mode = "accurate"
        ALPHA = 0.5 if current_mode == "advanced" else None
        retrieval_mode = "chunks" if current_mode in ["fast", "accurate"] else "auto"

        qa_template_str = """
        You are a precise and focused assistant.
        Your goal is to provide a clear, structured answer based **only** on the provided context and aligned with user question.
        Do NOT include any information outside the context.
        Do NOT invent or assume any details.

        Question:
        {query_str}
        
        Context:
        {context_str}
        """
        qa_template = PromptTemplate(qa_template_str)

        # # ✅ LlamaIndex metadata filters
        # li_filters = MetadataFilters(
        #     filters=[ExactMatchFilter(key="document_id", value=document_id)]
        # )

        qdrant_filter = Filter(
            must=[
                FieldCondition(
                    key="custom_doc_id",
                    match=MatchValue(value=document_id),
                )
            ]
        )

        # filter_retriever = index.as_retriever(
        #
        #     #vector_store_kwargs={"qdrant_filters": qdrant_filter},
        #     # filters=metadata_filter,
        #     # filters=filters,
        #     retrieval_mode=retrieval_mode,
        #     enable_multimodal=True,
        #     retrieval_targets=["chunks"],
        #     similarity_top_k=MODES[current_mode]["dense_k"],
        #     sparse_top_k=MODES[current_mode]["sparse_k"],
        #     rerank_top_n=MODES[current_mode]["rerank_top_n"],
        #     alpha=ALPHA,
        #     node_postprocessors=[reranker],
        #     text_qa_template=qa_template
        #
        # )

        #query_engine = RetrieverQueryEngine(filter_retriever)
        query_engine = index.as_query_engine(
            retrieval_mode=retrieval_mode,
            enable_multimodal=False,
            retrieval_targets=["chunks"],
            similarity_top_k=MODES[current_mode]["dense_k"],
            sparse_top_k=MODES[current_mode]["sparse_k"],
            rerank_top_n=MODES[current_mode]["rerank_top_n"],
            alpha=ALPHA,
            node_postprocessors=[reranker],
            text_qa_template=qa_template,
            # 👇 this is the important part
            vector_store_kwargs={"qdrant_filters": qdrant_filter}
        )

        return query_engine

    except Exception as e:
        raise e

query_engine_cache = {}
def hybrid_search(query_text, project_id,agent_prompt):
    print(f"Query: '{query_text}'")
    response_summary = ""
    try:
        print(f"Project ID for Query: {project_id}")

        # Check if the query engine for this project_id is already in the cache
        if project_id in query_engine_cache:
            print("Using cached query engine.")
            query_engine = query_engine_cache[project_id]
        else:
            print("Creating new query engine and adding to cache.")
            # Build the query engine if it's not in the cache
            query_engine = build_query_engine_for_project(project_id,agent_prompt)
            # Store the newly created query engine in the cache
            query_engine_cache[project_id] = query_engine

        # Get top 3 reranked chunks from query engine
        print("Index Query Start")
        response = query_engine.query(query_text)
        print("Index Query end")
        response_summary += "<br><b>Reranked</b><br>"
        for i, node in enumerate(response.source_nodes, 1):
            response_summary += f"<br>Reranked-{i}-{float(node.score):.2f}: {node.text}"
        print(f"response = {response}")
        return SearchResponse(Response=str(response), AnalysisSummary=response_summary)

    except Exception as e:
        print(f"An error occurred: {str(e)}")
        return SearchResponse(AnalysisSummary=str(e))


def hybrid_search_old(query_text,document_id:str):
    print(f"Query: '{query_text}'")
    response_summary = ""
    try:
        print(f"document ID for Query {document_id}")

        filters = MetadataFilters(
            filters=[
                MetadataFilter(key="document_id", operator=FilterOperator.EQ, value=document_id),
            ]
        )
        query_engine= build_query_engine_for_project(document_id)

        # # Get top 5 dense chunks
        # dense_retriever = index.as_retriever(
        #     vector_store_query_mode="default",
        #     similarity_top_k=5,
        #
        # )
        # dense_nodes = dense_retriever.retrieve(query_text)
        # response_summary += "<b>Dense</b><br>"
        # for i, node in enumerate(dense_nodes, 1):
        #     response_summary += f"<br>{i}-{float(node.score):.2f}: {node.text}"
        #
        # # Get top 5 sparse chunks
        # sparse_retriever = index.as_retriever(
        #     vector_store_query_mode="sparse",
        #     similarity_top_k=5,
        #
        # )
        # sparse_nodes = sparse_retriever.retrieve(query_text)
        # response_summary += "<br><b>Sparse</b><br>"
        # for i, node in enumerate(sparse_nodes, 1):
        #     response_summary += f"<br>Sparse-{i}-{float(node.score):.2f}: {node.text}"

        # Get top 3 reranked chunks from query engine
        response = query_engine.query(query_text)
        #print(response)
        response_summary += "<br><b>Reranked</b><br>"
        for i, node in enumerate(response.source_nodes, 1):  # Limit to top 3
            response_summary += f"<br>Reranked-{i}-{float(node.score):.2f}: {node.text}"

        return SearchResponse(Response = str(response), AnalysisSummary=response_summary)

    except Exception as e:
        print(f"An error occurred: {str(e)}")
        return SearchResponse(AnalysisSummary=str(e))
        # raise


# resp = hybrid_search("What is antra cloud")
# print(f"resp = {resp.Response}")
# print(f"AnalysisSummary = {resp.AnalysisSummary}")

def create_update_index_for_document_with_summary(doc_id, project_id=None):
    """
    Generates recursive summaries for the document's nodes until the summary is under 1500 tokens.
    Returns the final summary for the document.
    """
    print(f"[CREATE_SUMMARY] Starting recursive summary creation for doc_id={doc_id}, project_id={project_id}")
    
    # --- Load Index and Vector Store ---
    collection_name = f"{config.QDRANT_COLLECTION_NAME}_project_{project_id}" if project_id else config.QDRANT_COLLECTION_NAME
    print(f"[CREATE_SUMMARY] Using collection: {collection_name}")
    
    vector_store = QdrantVectorStore(
        collection_name=collection_name,
        client=client,
        enable_hybrid=True,
    )

    index = VectorStoreIndex.from_vector_store(
        vector_store,
        embed_model=Settings.embed_model,
        llm=Settings.llm
    )
    print(f"[CREATE_SUMMARY] Index loaded successfully")

    # --- Retrieve existing nodes for the document ---
    qdrant_filter = Filter(
        must=[
            FieldCondition(
                key="custom_doc_id",
                match=MatchValue(value=doc_id),
            )
        ]
    )
    
    retriever = index.as_retriever(
        similarity_top_k=100,  # Assume up to 100 nodes per document, adjust if needed
        vector_store_kwargs={"qdrant_filters": qdrant_filter}
    )
    
    # Get all nodes for the document
    nodes = retriever.retrieve("dummy query")  # Retrieve all matching nodes
    print(f"[CREATE_SUMMARY] Retrieved {len(nodes)} existing nodes for Document ID: {doc_id}")

    # --- Generate initial summaries for each node ---
    node_summaries = []
    for node in nodes:
        print(f"[CREATE_SUMMARY] Generating initial summary for node {node.node_id}...")
        node_text = node.text
        print(f"[CREATE_SUMMARY] Node {node.node_id} text length: {len(node_text)} chars")
        node_summary = str(node_text)  # Using full text as initial summary
        node_summaries.append(node_summary)
        print(f"[CREATE_SUMMARY] Initial summary for node {node.node_id}: {len(node_summary)} chars")

    # --- Recursive summarization ---
    print(f"[CREATE_SUMMARY] Combining {len(node_summaries)} node summaries into document summary...")
    from li_summary import LISummary
    summarizer = LISummary()
    current_summary = "\n".join(node_summaries)
    print(f"[CREATE_SUMMARY] Combined text length before summarization: {len(current_summary)} chars (~{len(current_summary)//4} tokens)")
    final_summary = summarizer.summarize(current_summary)
    print(f"[CREATE_SUMMARY] Final document summary for doc_id={doc_id}: {len(final_summary)} chars (~{len(final_summary)//4} tokens)")
    print(f"[CREATE_SUMMARY] Summary preview: {final_summary[:200]}...")
    return final_summary
