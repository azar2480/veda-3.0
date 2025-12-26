import mysql.connector
from charset_normalizer.cli import query_yes_no
from joblib import Logger
from openai import OpenAI
from qdrant_client.models import PointStruct
from qdrant_client import QdrantClient
from sentence_transformers import util
from traits.trait_types import false

import config
import database
from config import  MYSQL_CONNECTION, QDRANT_HOST, QDRANT_PORT, QDRANT_COLLECTION_NAME
from sentence_transformers import SentenceTransformer
from typing import List
from qdrant_client import QdrantClient
from qdrant_client.models import PayloadSchemaType
from qdrant_client.models import VectorParams, Distance,OptimizersConfigDiff

import re

import numpy as np
from typing import List
from typing import List, Dict
from qdrant_client.http.models import Filter, FieldCondition, MatchValue,MatchAny
from database import fetch_pending_document_chunks, get_filter_by_id, store_chunk_mappings
import  logger
from config import  openai_client
import chrunk_generator as cg
from utility import normalize_text
from sentence_transformers import CrossEncoder


qdrant_client = QdrantClient(host= QDRANT_HOST, port= QDRANT_PORT)

client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
#client = QdrantClient(
 #   url="https://b352df9f-157c-410d-8260-a2be92f33e3e.us-east4-0.gcp.cloud.qdrant.io:6333",
  #  api_key="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhY2Nlc3MiOiJtIn0.pK0iwhsg7Z_QBiLgZHhwMDRD39oEV_qfcplVbps2oJE",
#)
reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
mini_llm_model = SentenceTransformer('all-MiniLM-L6-v2')
PRICE_PER_1K = 0.00013 #0.0516



def create_collection(name, vector_size= config.vector_size):
    if not client.collection_exists(collection_name=name):
        client.create_collection(
            collection_name=name,
            vectors_config=VectorParams(
                size=vector_size,
                distance=Distance.COSINE
            ),

            on_disk_payload=True,

            optimizers_config=OptimizersConfigDiff(
                memmap_threshold=20000,
                indexing_threshold=50000
            )

        )

def calculate_chunk_cost(token_count, price_per_1k=PRICE_PER_1K):
    return round((token_count / 1000) * price_per_1k, 6)


def generate_embeddings_open_ai(texts: List[str]) -> List[List[float]]:
    # Normalize texts
    normalized_texts = [normalize_text(t) for t in texts]

    # Generate embeddings using OpenAI
    response = openai_client.embeddings.create(
        input=normalized_texts,
        model=config.embedding_Model,dimensions=config.vector_size
    )

    # Extract and convert to float32 for consistency with Qdrant
    embeddings = [embedding.embedding for embedding in response.data]
    return np.array(embeddings, dtype=np.float32).tolist()


def generate_embeddings_sentence_transformer(texts: List[str]) -> List[List[float]]:
    # Normalize texts
    normalized_texts = [normalize_text(t) for t in texts]

    # Generate embeddings
    embeddings = mini_llm_model.encode(normalized_texts, convert_to_numpy=True)

    # Convert to float32 for consistency (e.g., for Qdrant)
    return embeddings.astype(np.float32).tolist()




def generate_embeddings(keywords: List[str]) -> List[List[float]]:
    # Normalize text
    normalized_keywords = [normalize_text(k) for k in keywords]

    # Generate embeddings
    embeddings = config.open_source_embedding_model.encode(normalized_keywords, convert_to_numpy=True)

    # Ensure float32 precision (Qdrant expects this)
    return embeddings.astype(np.float32).tolist()

# def get_embeddings_batch_old(texts: List[str]) -> List[List[float]]:
#     embeddings = model.encode(texts, convert_to_numpy=True)
#     return embeddings.tolist()

def get_unique_keywords(row):
    """
    Extract and deduplicate 'ai_keywords' from a row.
    Ignores 'keywords' field entirely.
    Returns a list of unique, normalized keywords (preserving original casing).
    """
    kw2 = row.get('ai_keywords', '')
    if not kw2:
        return []

    # Split and strip
    all_keywords = [kw.strip() for kw in kw2.split(',') if kw.strip()]

    seen = set()
    unique_keywords = []
    for kw in all_keywords:
        kw_lower = normalize_text(kw.lower())
        if kw_lower not in seen:
            seen.add(kw_lower)
            unique_keywords.append(normalize_text(kw))  # preserve original casing

    return unique_keywords


from filelock import FileLock
from llama_index.core import VectorStoreIndex, StorageContext, Settings
from llama_index.core.schema import TextNode
import os
from llama_index.embeddings.fastembed import FastEmbedEmbedding
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core.postprocessor import SentenceTransformerRerank
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client.http.models import Filter, FieldCondition, MatchValue, VectorParams, SparseVectorParams
from sentence_transformers import SparseEncoder
from datetime import datetime
#Settings.llm = None   #Set to GrokLLM if needed

#import os
from llama_index.core import  load_index_from_storage
#from llama_index.vector_stores.qdrant import QdrantVectorStore
PERSIST_DIR = "./index_storage"
EXPECTED_STATE_FILES = {"docstore.json", "index_store.json", "graph_store.json"}

def _has_llamaindex_state(persist_dir: str) -> bool:
    try:
        files = set(os.listdir(persist_dir))
        # must have ALL required files
        return all(f in files for f in ["docstore.json", "index_store.json"])
    except FileNotFoundError:
        return False

def _print_dir(p: str, label: str):
    try:
        files = os.listdir(p)
        print(f"{label} | dir='{p}' contains {len(files)} items: {files}")
        for f in files:
            fp = os.path.join(p, f)
            try:
                sz = os.path.getsize(fp)
                print(f"{label} |   {f} -> {sz} bytes")
            except Exception as e:
                print(f"{label} |   {f} -> size check failed: {e}")
    except Exception as e:
        print(f"{label} | listing failed for '{p}': {e}")

def create_update_index_for_document(nodes, doc_id, project_id=None):
    global _index_cache

    # print("=== create_update_index_for_document START ===")
    # print(f"doc_id={doc_id!r}, nodes_count={len(nodes or [])}")
    #
    # persist_dir = os.path.abspath(PERSIST_DIR)
    # print(f"resolved persist_dir={persist_dir!r}")
    # os.makedirs(persist_dir, exist_ok=True)

    # Log contents
    #print("Contents BEFORE persist_dir check:", os.listdir(persist_dir))

    collection_name = f"{config.QDRANT_COLLECTION_NAME}_project_{project_id}" if project_id else config.QDRANT_COLLECTION_NAME
    vector_store = QdrantVectorStore(
        collection_name=collection_name,
        client=client,
        enable_hybrid=True,
    )

    index = VectorStoreIndex.from_vector_store(
        vector_store,
        # Embedding model should match the original embedding model
        # embed_model=Settings.embed_model
    )

    # storage_context = StorageContext.from_defaults(
    #     persist_dir=persist_dir,
    #     vector_store=vector_store,
    # )

    # # ✅ Strict check now
    # if _has_llamaindex_state(persist_dir):
    #     print("Found existing state → loading index...")
    #     index = load_index_from_storage(storage_context)
    # else:
    #     print("No state found → creating NEW index")
    #     index = VectorStoreIndex(nodes or [], storage_context=storage_context, show_progress=True)

    # Insert nodes
    if nodes:
        print(f"Inserting {len(nodes)} nodes…")
        index.insert_nodes(nodes)

    # Persist
    # print("Persisting to disk…")
    # index.storage_context.persist()
    # print("Persisted!")
    #
    # # Sanity check
    # print("Contents AFTER persist_dir check:", os.listdir(persist_dir))

    _index_cache = index
    print("=== DONE ===")
    return index

# Move login to module level for speed (if needed)
# huggingface_login()






from qdrant_client.http import models as qm

def create_or_fix_collection(client, QDRANT_COLLECTION_NAME: str, recreate_if_mismatch: bool = False):
    """
    Ensure a Qdrant collection exists with:
      - dense vector: 384-dim, cosine (for BAAI/bge-small-en-v1.5, normalize=True)
      - sparse vector: size=30522 (for naver/splade-cocondenser-ensembledistil)
    If the existing schema doesn't match and `recreate_if_mismatch=True`, it will drop and recreate.
    """
    dense_name = "text-dense"
    sparse_name = "text-sparse-new"

    wanted_dense = qm.VectorParams(size=384, distance=qm.Distance.COSINE)
    wanted_sparse = qm.SparseVectorParams()

    try:
        print(f"[INFO] Checking if collection '{QDRANT_COLLECTION_NAME}' exists...")
        if client.collection_exists(QDRANT_COLLECTION_NAME):
            print(f"[INFO] Collection '{QDRANT_COLLECTION_NAME}' exists. Fetching schema...")
            info = client.get_collection(QDRANT_COLLECTION_NAME)
            print(f"[INFO] Current collection info: {info}")

            # Extract current configs
            current_vectors = info.config.params.vectors
            current_sparse = getattr(info.config.params, "sparse_vectors", None)

            print(f"[INFO] Current dense vector config: {current_vectors}")
            print(f"[INFO] Current sparse vector config: {current_sparse}")

            def _vectors_match():
                if isinstance(current_vectors, dict):
                    v = current_vectors.get(dense_name)
                    if v:
                        print(f"[INFO] Found dense vector '{dense_name}' with size={v.size}, distance={v.distance}")
                    return v and v.size == wanted_dense.size and v.distance == wanted_dense.distance
                return False

            def _sparse_match():
                if isinstance(current_sparse, dict):
                    sv = current_sparse.get(sparse_name)
                    if sv:
                        print(f"[INFO] Found sparse vector '{sparse_name}' with size={getattr(sv, 'size', None)}")
                    return sv and getattr(sv, "size", None) == getattr(wanted_sparse, "size", None)
                return False

            dense_ok = _vectors_match()
            sparse_ok = _sparse_match()

            print(f"[INFO] Dense match: {dense_ok}, Sparse match: {sparse_ok}")

            if dense_ok and sparse_ok:
                print(f"✓ Collection '{QDRANT_COLLECTION_NAME}' already has the correct schema.")
                return
            else:
                msg = f"⚠️ Collection '{QDRANT_COLLECTION_NAME}' schema differs (dense_ok={dense_ok}, sparse_ok={sparse_ok})."
                if recreate_if_mismatch:
                    print(msg + " Recreating…")
                    client.delete_collection(QDRANT_COLLECTION_NAME)
                else:
                    print(msg + " Set recreate_if_mismatch=True to recreate automatically.")
                    return

        print(f"[INFO] Creating collection '{QDRANT_COLLECTION_NAME}' with dense+sparse config...")
        client.create_collection(
            collection_name=QDRANT_COLLECTION_NAME,
            vectors_config={dense_name: wanted_dense},
            sparse_vectors_config={sparse_name: wanted_sparse},
        )

        print(
            f"✓ Created collection '{QDRANT_COLLECTION_NAME}' with:"
            f" dense='{dense_name}' (384, cosine) and"
            f" sparse='{sparse_name}' (size=30522)."
        )

    except Exception as e:
        print(f"[ERROR] Error creating/fixing collection '{QDRANT_COLLECTION_NAME}': {e}")


def push_chunks_to_qdrant(doc_id, max_batch_tokens=8000, max_items=100, project_id=None):
    """
    Process pending chunks for a document, store in single Qdrant collection, and create index.
    Optimized for speed: no duplication checks, single batch insertion.
    """
    collection_name = f"{config.QDRANT_COLLECTION_NAME}_project_{project_id}" if project_id else config.QDRANT_COLLECTION_NAME
    create_or_fix_collection(client, collection_name, True)
    # Ensure collection exists before indexing
    #create_collection()
    Settings.embed_model = FastEmbedEmbedding(model_name="BAAI/bge-small-en-v1.5")
    Settings.sparse_embed_model = SparseEncoder(model_name_or_path="naver/splade-cocondenser-ensembledistil")

    pending_chunks = fetch_pending_document_chunks(doc_id)
    if not pending_chunks:
        print("No pending chunks to process.")
        return

    print(f"Pending chunks to process for doc_id {doc_id}: {len(pending_chunks)}")

    all_nodes = []
    total_cost = 0.0
    update_data = []
    processed_chunks = 0

    # Collect all valid chunks (assume unique, no checks)
    selected_chunks = []
    total_tokens = 0
    for row in pending_chunks:
        if total_tokens + row['token_count'] > max_batch_tokens or len(selected_chunks) >= max_items:
            break
        selected_chunks.append(row)
        total_tokens += row['token_count']

    if not selected_chunks:
        print("No chunks fit within limits.")
        return

    # Create all nodes
    for row in selected_chunks:
        node = TextNode(
            text=row['chunk_text'],
            metadata={
                "chunk_id": row['chunk_id'],
                "document_id": row['document_id'],
                "custom_project_id": row['project_id'],
                "custom_doc_id": row['document_id'],
                "token_count": row['token_count'],
                "keywords": get_unique_keywords(row),
                "header": row['header'],
                "subheader": row['subheader'],
                "page_no": row['page_no']
            }
        )
        all_nodes.append(node)

    processed_chunks = len(selected_chunks)

    # Single batch insertion with error handling
    try:
        create_update_index_for_document(all_nodes, doc_id, project_id)
        print(f"✅ Successfully inserted {processed_chunks} chunks for doc_id {doc_id}.")
    except Exception as e:
        print(f"❌ Error inserting chunks: {e}")
        return

    # Update database
    for row in selected_chunks:
        cost = calculate_chunk_cost(row['token_count'])
        update_data.append(('embedded', cost, row['chunk_id']))
        total_cost += cost

    try:
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor()
        cursor.executemany(
            "UPDATE document_chunks SET status = %s, cost = %s WHERE id = %s",
            update_data
        )
        conn.commit()
        cursor.close()
        conn.close()
        print(f"?? Total cost for this batch: ${total_cost:.6f}")
    except mysql.connector.Error as e:
        print(f"MySQL error: {str(e)}")
        return


def push_chunks_to_qdrant_old(doc_id, max_batch_tokens=8000, max_items=100, project_id=None):
    collection_name = f"{config.QDRANT_COLLECTION_NAME}_project_{project_id}" if project_id else config.QDRANT_COLLECTION_NAME
    pending_chunks = fetch_pending_document_chunks(doc_id)

    if not pending_chunks:
        print("No pending chunks to process.")
        return

    # if is_vectors_exist_for_document_id(doc_id):
    #     delete_chunk_vectors_by_document_id(doc_id)
    print(f"pending chunks to process {len(pending_chunks)}")
    selected_chunks = []
    total_tokens = 0

    for row in pending_chunks:
        if total_tokens + row['token_count'] > max_batch_tokens or len(selected_chunks) >= max_items:
            break
        if not is_vectors_exist_for_chunk_id(row['chunk_id']):
            selected_chunks.append(row)
            total_tokens += row['token_count']

    if not selected_chunks:
        print("No chunk batch fits within token limit.")
        return

    texts = [row['chunk_text'] for row in selected_chunks]


    # generating embeddings
    embeddings = generate_embeddings(texts) if config.model_using == config.open_source else generate_embeddings_open_ai(texts)
    points = []
    for row, embedding in zip(selected_chunks, embeddings):
        points.append(PointStruct(
            id=row['chunk_id'],
            vector=embedding,
            payload={
                "text": row['chunk_text'],
                "chunk_id": row['chunk_id'],
                "document_id": row['document_id'],
                "token_count": row['token_count'],
                "keywords": get_unique_keywords(row),
                "header": row['header'],
                "subheader": row['subheader'],
                "page_no": row['page_no']
            }
        )),


    #inserting in Qdrant
    client.upsert(collection_name=collection_name, points=points)
    print(f"✅ Embedded and uploaded {len(points)} chunks to Qdrant.")

    #updating in mysql
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()

    update_data = []
    total_cost = 0.0

    for row in selected_chunks:
        cost = calculate_chunk_cost(row['token_count'])
        update_data.append(('embedded', cost, row['chunk_id']))
        total_cost += cost

    cursor.executemany(
        "UPDATE document_chunks SET status = %s, cost = %s WHERE id = %s",
        update_data
    )

    conn.commit()
    cursor.close()
    conn.close()

    print(f"💰 Total cost for this batch: ${total_cost:.6f}")


def build_analysis_summary(results_with_scores, title, builder, query_tags:list=None):
    builder.append(f"<br><b>*{title}*</b>")
    if query_tags:
        builder.append(f"<br><b>Query Keywords:</b> {' '.join(query_tags)}<br>")
    for record, score in results_with_scores:
        payload = record.payload
        text = payload.get('text', '')
        document_id = payload.get('document_id')
        chunk_id = payload.get('chunk_id')

        builder.append(f"<br>{document_id}-{chunk_id}-{score:.4f} : {text}<br>")


def build_qdrant_filter(query_tags, search_in_document=None):
    must_conditions = []
    should_conditions = []

    # Add strict document filter
    if search_in_document:
        must_conditions.append(
            FieldCondition(
                key="document_id",
                match=MatchValue(value=search_in_document)
            )
        )

    # Add soft tag match (any one tag should match)
    if query_tags:
        should_conditions.append(
            FieldCondition(
                key="keywords",
                match=MatchAny(any=query_tags)
            )
        )
    # Combine into a single filter
    return Filter(
        must=must_conditions if must_conditions else None,
        should=should_conditions if should_conditions else None,
        must_not=None
    )
def keyword_search(
    document_id: int,
    collection_name: str,
    query_tags: list,
    analysis_summary: list,
    top_k: int = 10,
    entry_id=0
):
    logger.print_start_time("keyword_search")
    tag_filter = build_qdrant_filter(query_tags, document_id)

    tag_results, _ = qdrant_client.scroll(
        collection_name=collection_name,
        limit=10,
        with_vectors=False,
        with_payload=True,
        scroll_filter=tag_filter
    )

    results_with_scores = [(point, 1.0) for point in tag_results]
    store_chunk_mappings(results_with_scores, entry_id, 2, False)

    if tag_results and analysis_summary is not None:
        build_analysis_summary(results_with_scores, "Keyword", analysis_summary, query_tags)
    logger.print_end_time("keyword_search")
    return results_with_scores


def vector_search(
    document_id: int,
    collection_name: str,
    query_vector: list,
    analysis_summary: list,
    top_k: int = 10,
    entry_id=0
):
    logger.print_start_time("vector_search")
    vector_filter = build_qdrant_filter("", document_id)

    vector_results = qdrant_client.search(
        collection_name=collection_name,
        query_vector=query_vector,
        limit=top_k,
        with_vectors=False,
        with_payload=True,
        query_filter=vector_filter
        #score_threshold=0.45
    )

    # Filter only those with score >= 0.5
    filtered_results = [(point, point.score) for point in vector_results if point.score >= 0.45]
    store_chunk_mappings(filtered_results, entry_id, 1, False )
    if filtered_results:
        build_analysis_summary(filtered_results, "Semantic", analysis_summary)
    logger.print_end_time("vector_search")
    return filtered_results


def vector_search_old(
    document_id: int,
    collection_name: str,
    query_vector: list,
    analysis_summary: list,
    top_k: int = 10
):

    vector_filter = build_qdrant_filter("", document_id)

    vector_results = qdrant_client.search(
        collection_name=collection_name,
        query_vector=query_vector,
        limit=10,
        with_vectors=True,
        with_payload=True,
        query_filter=vector_filter
    )

    results_with_scores = [(point, point.score) for point in vector_results]

    if vector_results:
        build_analysis_summary(results_with_scores, "Semantic", analysis_summary)

    return results_with_scores
def hybrid_search_new(
    document_id: int,
    collection_name: str,
    query_vector: list,
    query_tags: list,
    analysis_summary: list,
    top_k_each: int = 10,
    vector_weight: float = 0.5,
    keyword_weight: float = 0.5,
    entry_id=0
):
    logger.print_start_time("hybrid_search_new")
    # Ensure both functions return List[Tuple[point, score]]
    tag_points = keyword_search(document_id, collection_name, query_tags, analysis_summary, top_k_each, entry_id)
    vector_points = vector_search(document_id, collection_name, query_vector, analysis_summary, top_k_each, entry_id)

    merged = {}

    # Apply vector weight
    for item in vector_points:
        if isinstance(item, tuple) and len(item) == 2:
            point, score = item
            merged[point.id] = (point, score * vector_weight)
        else:
            print(f"[Warning] Unexpected vector item: {item}")

    # Apply keyword weight and merge
    for item in tag_points:
        if isinstance(item, tuple) and len(item) == 2:
            point, score = item
            if point.id in merged:
                existing_score = merged[point.id][1]
                merged[point.id] = (point, existing_score + score * keyword_weight)
            else:
                merged[point.id] = (point, score * keyword_weight)
        else:
            print(f"[Warning] Unexpected keyword item: {item}")
    logger.print_end_time("hybrid_search_new")
    # Return sorted results
    return sorted(merged.values(), key=lambda x: x[1], reverse=True)

def hybrid_search(
    document_id: int,
    collection_name: str,
    query_vector: list,
    query_tags: list,
    analysis_summary:list,
    top_k_each: int = 10
):
    # 1. Build filters
    tag_filter = build_qdrant_filter(query_tags, document_id)
    vector_filter = build_qdrant_filter("", document_id)

    # 2. Tag (keyword) search
    tag_results, _ = qdrant_client.scroll(
        collection_name=collection_name,
        limit=top_k_each,
        with_vectors=True,
        with_payload=True,
        scroll_filter=tag_filter
    )

    if tag_results:
        build_analysis_summary(tag_results, "Keyword", analysis_summary)
    tag_points = {point.id: (point, 1.0) for point in tag_results}

    # 3. Vector search
    vector_results = qdrant_client.search(
        collection_name=collection_name,
        query_vector=query_vector,
        limit=top_k_each,
        with_vectors=True,
        with_payload=True,
        query_filter=vector_filter
    )
    if vector_results:
        build_analysis_summary(vector_results, "Semantic", analysis_summary)
    vector_points = {point.id: (point, point.score) for point in vector_results}

    # 4. Merge & deduplicate (favor tag_scores if duplicate)
    merged = {**vector_points, **tag_points}  # tag_points overwrite vector_points if IDs overlap

    # 5. Return merged results (unordered)
    return list(merged.values())


def hybrid_search_old(
        document_id: int,
        collection_name: str,
        query_vector: list,
        query_tags: list,
        vector_weight: float = 0.5,
        tag_weight: float = 0.5,
        top_k: int = 20,
        score_threshold: float = 0.5,
        raw_cutoff: float = 0.2  # for vector score filtering
):
    assert abs(vector_weight + tag_weight - 1.0) < 1e-6, "Weights must add up to 1.0"

    # Build filter for tag search
    filters = build_qdrant_filter(query_tags, document_id)
    filter_by_vector = build_qdrant_filter("", document_id)
    # 1. Tag search
    tag_results, _ = qdrant_client.scroll(
        collection_name=collection_name,
        limit=50,
        with_vectors=True,
        with_payload=True,
        scroll_filter=filters
    )
    tag_scores = {point.id: 1.0 for point in tag_results}
    print(f"tag_scores = {tag_scores}")

    # 2. Vector search
    vector_results = qdrant_client.search(
        collection_name=collection_name,
        query_vector=query_vector,
        limit=50,
        with_vectors=True,
        with_payload=True,
        query_filter=filter_by_vector
    )
    vector_scores = {point.id: point.score for point in vector_results}

    print("Raw vector scores (before normalization):")
    for pid, score in vector_scores.items():
        print(f"ID: {pid}, Score: {score}")

    # Normalize vector scores with cutoff
    def normalize_scores(scores_dict, raw_cutoff=0.1, min_normalized_score=0.0):
        if not scores_dict:
            return {}

        filtered = {k: v for k, v in scores_dict.items() if v >= raw_cutoff}
        if not filtered:
            print("All vector scores below cutoff.")
            return {}

        # ✅ Handle single-score edge case
        if len(filtered) == 1:
            k, _ = next(iter(filtered.items()))
            return {k: 1.0}

        max_score = max(filtered.values())
        min_score = min(filtered.values())
        range_score = max_score - min_score or 1e-6

        normalized = {}
        for k, v in filtered.items():
            norm = (v - min_score) / range_score
            if norm > 0 and norm < min_normalized_score:
                norm = min_normalized_score
            normalized[k] = norm

        print(f"Normalized scores (raw_cutoff={raw_cutoff}): {normalized}")
        return normalized

    norm_vector_scores = normalize_scores(vector_scores, raw_cutoff=raw_cutoff)
    norm_tag_scores = tag_scores  # Already normalized

    # Merge all candidate IDs
    all_ids = set(norm_vector_scores) | set(norm_tag_scores)

    # Compute hybrid scores with fallback logic
    scored_points = {}
    for pid in all_ids:
        tag_score = norm_tag_scores.get(pid, 0)
        vector_score = norm_vector_scores.get(pid, 0)

        if tag_score > 0:
            combined_score = tag_weight * tag_score + vector_weight * vector_score
        else:
            combined_score = vector_score  # fallback to vector only

        scored_points[pid] = combined_score

    # Apply threshold and sort
    filtered_points = {
        pid: score for pid, score in scored_points.items() if score >= score_threshold
    }
    top_points = sorted(filtered_points.items(), key=lambda x: x[1], reverse=True)[:top_k]

    # Combine original result objects
    combined_points = {p.id: p for p in tag_results + vector_results}

    # Return final list: (point, hybrid_score)
    return [(combined_points[pid], score) for pid, score in top_points]

def hybrid_search_old(
        document_id: int,
        collection_name: str,
        query_vector: list,
        query_tags: list,
        vector_weight: float = 0.5,
        tag_weight: float = 0.5,
        top_k: int = 5
):
    assert abs(vector_weight + tag_weight - 1.0) < 1e-6, "Weights must add up to 1.0"

    # Build filter for tag search only
    filters = build_qdrant_filter(query_tags, document_id)

    # 1. Tag-only search with filter (no scores)
    tag_results, _ = qdrant_client.scroll(
        collection_name=collection_name,
        limit=10,  # retrieve more to have enough candidates
        with_vectors=True,
        with_payload=True,
        scroll_filter=filters
    )
    #print(f"Tag Result length =  {len(tag_results)}")
    # Assign fixed tag score = 1 for matched points
    tag_scores = {point.id: 1.0 for point in tag_results}

    # 2. Vector search (no filter)
    vector_results = qdrant_client.search(
        collection_name=collection_name,
        query_vector=query_vector,
        limit=10,
        with_vectors=True,
        with_payload=True,
        # no query_filter here, vector search on whole collection
    )




    vector_scores = {point.id: point.score for point in vector_results}

    # Normalize vector scores to [0,1]
    def normalize_scores(scores_dict):
        if not scores_dict:
            return {}
        values = list(scores_dict.values())
        max_score = max(values)
        min_score = min(values)
        range_score = max_score - min_score or 1e-6
        return {k: (v - min_score) / range_score for k, v in scores_dict.items()}

    norm_vector_scores = normalize_scores(vector_scores)

    # Tag scores are already constant 1.0, no normalization needed
    norm_tag_scores = tag_scores
    print(f"norm_vector_scores = {norm_vector_scores}")
    print(f"norm_tag_scores = {norm_tag_scores}")
    # Combine all unique IDs from both searches
    all_ids = set(norm_tag_scores.keys()) | set(norm_vector_scores.keys())

    # Compute weighted hybrid score
    scored_points = {}
    for pid in all_ids:
        t_score = norm_tag_scores.get(pid, 0)
        v_score = norm_vector_scores.get(pid, 0)
        combined = tag_weight * t_score + vector_weight * v_score
        scored_points[pid] = combined

    # Get top_k points by combined score
    top_points = sorted(scored_points.items(), key=lambda x: x[1], reverse=True)[:top_k]

    # Build lookup dict from combined results
    combined_points = {p.id: p for p in tag_results + vector_results}

    # Return point objects for top results
    top_results = [(combined_points[pid], scored_points[pid]) for pid, _ in top_points]
    return top_results

import numpy as np

def cosine_similarity(vec1, vec2):
    v1 = np.array(vec1)
    v2 = np.array(vec2)
    return float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2)))

words = ["also", "continue", "more", "explain more", "go on", "elaborate", "keep going", "tell me more", "what else", "further", "expand", "add more", "keep explaining", "carry on", "next", "proceed", "what happened next", "what’s next", "describe more", "detail", "continue the answer", "say more", "complete it", "finish it", "keep talking", "go further", "additional info", "don’t stop", "more detail", "full explanation", "go deeper", "keep writing", "further explanation"]

def is_continuation(new_query: str, last_query: str) -> bool:
    print(f"new query : {new_query}")
    print(f"last query : {last_query}")

    if not last_query:
        print(f"flag is = last_query")
        return False

    if any(word in new_query.lower() for word in words):
        print(f"flag is = word matching")
        return True

    # Generate embeddings (expects list of strings)
    new_emb = generate_embeddings_sentence_transformer([new_query])
    last_emb = generate_embeddings_sentence_transformer([last_query])

    # Calculate cosine similarity (embeddings must be 2D arrays)
    score = cosine_similarity(new_emb[0], last_emb[0])
    print(f"cosine_similarity score = {score:.4f}")

    if score > 0.70:
        print(f"flag is = score")
        return True

    print(f"flag is = no any condition matched")
    return False


def search_query_results(query:str,  document_id, user_original_query:str, analysis_summary:list, filterId:int=0, entry_id:int=0):
    # Convert query to embedding
    # Calculate similarity

    #logger.print_start_time("generate_embeddings_open_ai")
    query_embedding = generate_embeddings([query])[0] if config.model_using == config.open_source else generate_embeddings_open_ai([query])[0]
    #last_query = list(database.get_last_query(entry_id))
    last_query = database.get_last_query(entry_id)
    print(last_query)
    last_query_embedding = ""
    #if last_query:
    #last_query_embedding = generate_embeddings([last_query])[0] if config.model_using == config.open_source else generate_embeddings_open_ai([last_query])[0]


    if is_continuation(query,last_query):
        return  []
    else:
        #logger.print_end_time("generate_embeddings_open_ai")
        #logger.print_start_time("query_tags = cg.generate_tag_list")
        query_tags = cg.generate_tag_list(user_original_query)
        #logger.print_end_time("query_tags = cg.generate_tag_list")

        filter = get_filter_by_id(filterId)

        project_id = database.get_project_id_from_document_id(document_id)
        collection_name = f"{config.QDRANT_COLLECTION_NAME}_project_{project_id}" if project_id else config.QDRANT_COLLECTION_NAME

        #print(f"filter = {filter}")
        if not filter:
            results = hybrid_search_new(
                document_id=document_id,
                collection_name=collection_name,
                query_vector=query_embedding,
                query_tags=query_tags,
                analysis_summary=analysis_summary,
                top_k_each=10,
                vector_weight=0.5,
                keyword_weight=0.5,
                entry_id=entry_id
            )
        else:
            results = []
            #analysis_summary = []

            if filter.filter_name_id == 1:
                # Hybrid Search with user-defined weights
                results = hybrid_search_new(
                    document_id=document_id,
                    collection_name=collection_name,
                    query_vector=query_embedding,
                    query_tags=query_tags,
                    analysis_summary=analysis_summary,
                    top_k_each=filter.top_records,
                    vector_weight=filter.vector_weight,
                    keyword_weight=filter.keyword_weight,
                    entry_id=entry_id
                )

            elif filter.filter_name_id == 2:
                # Semantic Search (Vector only)
                #print(" Semantic Search called")
                results = vector_search(
                    document_id=document_id,
                    collection_name=collection_name,
                    query_vector=query_embedding,
                    analysis_summary=analysis_summary,
                    top_k=filter.top_records,
                    entry_id=entry_id
                )

            elif filter.filter_name_id == 3:
                results = keyword_search(
                    document_id=document_id,
                    collection_name=collection_name,
                    query_tags=query_tags,
                    analysis_summary=analysis_summary,
                    top_k=filter.top_records,
                    entry_id=entry_id
                )

            else:
                #print(f"Unknown filter_name_id: {filter.filter_name_id}, using default hybrid (50/50).")
                # Fallback Hybrid Search with 50/50 weights
                results = hybrid_search_new(
                    document_id=document_id,
                    collection_name=collection_name,
                    query_vector=query_embedding,
                    query_tags=query_tags,
                    analysis_summary=analysis_summary,
                    top_k_each=10,
                    vector_weight=0.5,
                    keyword_weight=0.5,
                    entry_id=entry_id
                )

        if not results:
            return []

        # Step 4: deduplication
        #logger.print_start_time("dedupe_chunks")
        deduped = dedupe_chunks(results)
        #logger.print_end_time("dedupe_chunks")
        top_k = 5
        if filter.top_records > 0:
            top_k = filter.top_records
        # Step 5: rerank with cross encoder
        #logger.print_start_time("rerank_chunks open ai")
        #reranked = rerank_chunks(query, deduped, top_k)
        #reranked = rerank_chunks_semantic(query, deduped, mini_llm_model, top_k)
        reranked=rerank_chunks_openai(query, deduped,top_k)
        #logger.print_end_time("end rerank_chunks open ai")
        store_chunk_mappings(reranked, entry_id, 3, True)
        try:
            if reranked:
                clean_results = [(pair[0][0], pair[1]) for pair in reranked]  # (point, reranked_score)
                #logger.print_start_time("build_analysis_summary")
                build_analysis_summary(clean_results, "Reranked", analysis_summary)
               # logger.print_end_time("build_analysis_summary")
        except Exception as ex:
            print(f"Reranked= {ex}")
        #print(f"summary after rerank = {analysis_summary}")
        #print(f"rerank result ={reranked}")
        return reranked

def dedupe_chunks(points_and_scores):
    seen = set()
    deduped = []
    for point, score in points_and_scores:
        chunk = point.payload['text'].strip()
        if chunk not in seen:
            seen.add(chunk)
            deduped.append((point, score))
    return deduped

def rerank_chunks_old(query, points_and_scores, top_n=5):
    pairs = [(query, point.payload['text']) for point, _ in points_and_scores]
    scores = reranker.predict(pairs)
    reranked = sorted(zip(points_and_scores, scores), key=lambda x: x[1], reverse=True)
    return reranked[:top_n]


def rerank_chunks(query, points_and_scores, top_n=5):
    # Prepare (query, chunk_text) pairs for reranking
    pairs = [(query, point.payload['text']) for point, _ in points_and_scores]
    scores = reranker.predict(pairs)

    # Filter out low-scoring results
    filtered = [
        ((point, original_score), score)
        for (point, original_score), score in zip(points_and_scores, scores)
        if score >= -20
    ]

    if not filtered:
        return []

    # Sort by reranked score descending
    reranked = sorted(filtered, key=lambda x: x[1], reverse=True)

    # Return top-N reranked results
    return reranked[:top_n]



def rerank_chunks_semantic(query, points_and_scores, model, top_n=5, threshold=0.4):
    """
    Reranks chunks using cosine similarity between query and chunk text embeddings.

    Args:
        query (str): User's query string.
        points_and_scores (list): List of (point, original_score) tuples.
        model (SentenceTransformer): Loaded bi-encoder model.
        top_n (int): Number of top results to return.
        threshold (float): Minimum similarity score to include.

    Returns:
        List of top-N reranked results in the format [((point, original_score), sim_score)]
    """

    # Get chunk texts
    chunk_texts = [point.payload['text'] for point, _ in points_and_scores]

    # Encode query and chunks
    query_embedding = model.encode(query, convert_to_tensor=True)
    chunk_embeddings = model.encode(chunk_texts, convert_to_tensor=True)

    # Compute cosine similarities
    sim_scores = util.cos_sim(query_embedding, chunk_embeddings)[0]

    # Combine original point/score with similarity
    combined = [
        ((point, original_score), sim_score.item())
        for (point, original_score), sim_score in zip(points_and_scores, sim_scores)
    ]

    # Filter and sort
    filtered = [item for item in combined if item[1] >= threshold]
    reranked = sorted(filtered, key=lambda x: x[1], reverse=True)

    return reranked[:top_n]

def get_openai_embeddings(texts):
    """
    Get embeddings from OpenAI for a list of texts.
    Returns a list of numpy arrays.
    """
    response = openai_client.embeddings.create(
        model="text-embedding-3-small",
        input=texts
    )
    return [np.array(e.embedding) for e in response.data]

def cosine_similarity(a, b):
    """Compute cosine similarity between two numpy arrays."""
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))


def normalize(vec):
    return vec / np.linalg.norm(vec)

def rerank_chunks_openai(query, points_and_scores, top_n=5, threshold=0.5):
    """
    Reranks chunks using cosine similarity between OpenAI embeddings.

    Args:
        query (str): User query.
        points_and_scores (list): List of (point, original_score) tuples.
        top_n (int): Number of top reranked results.
        threshold (float): Cosine sim threshold.
        model (str): OpenAI embedding model to use.

    Returns:
        List of top-N reranked results: [((point, original_score), sim_score)]
    """

    # Extract texts
    chunk_texts = [point.payload['text'] for point, _ in points_and_scores]

    # Get embeddings (batch query + chunks)
    texts = [query] + chunk_texts
    embeddings = get_openai_embeddings(texts)
    embeddings = [normalize(emb) for emb in embeddings]
    query_embedding = embeddings[0]
    chunk_embeddings = embeddings[1:]


    # Compute similarities
    combined = []
    for i, ((point, original_score), chunk_emb) in enumerate(zip(points_and_scores, chunk_embeddings)):
        sim_score = cosine_similarity(query_embedding, chunk_emb)
        if sim_score >= threshold:
            combined.append(((point, original_score), sim_score))

    # Sort by similarity
    reranked = sorted(combined, key=lambda x: x[1], reverse=True)

    if not reranked:
        fallback = []
        for i, ((point, original_score), chunk_emb) in enumerate(zip(points_and_scores, chunk_embeddings)):
            sim_score = cosine_similarity(query_embedding, chunk_emb)
            fallback.append(((point, original_score), sim_score))
        reranked = sorted(fallback, key=lambda x: x[1], reverse=True)[:2]

    return reranked[:top_n]

def generate_a_tag(query:str):
    if query:
        return cg.generate_a_tag(query)
    else:
        return ""
    # Convert query to embedding
















def search_similar_keywords(collection_name: str,search_in_document, query: str, top_k: int = 4, min_score: float = 0.50) -> List[Dict]:
    # Convert query to embedding
    query_embedding = generate_embeddings([query])[0]

    # Build filter only if document_id > 0
    qdrant_filter = None
    if search_in_document > 0:
        qdrant_filter = Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=search_in_document)
                )
            ]
        )

    # Search in Qdrant
    search_result = qdrant_client.search(
        collection_name=collection_name,
        query_vector=query_embedding,
        limit=top_k,
        with_payload=True,
        query_filter=qdrant_filter
    )

    # Filter and format
    results = []
    for point in search_result:
        if point.score >= min_score:
            payload = point.payload or {}
            results.append({
                "id": point.id,
                "score": point.score,
                "text": payload.get("text"),
                "document_path": payload.get("document_path"),
                "token_count": payload.get("token_count")
            })

    return results


def search_similar_keywords_oldv2(collection_name: str, query: str, top_k: int = 10, min_score: float = 0.20) -> List[Dict]:
    # Convert query to embedding
    query_embedding = generate_embeddings([query])[0]

    # Search in Qdrant
    search_result = qdrant_client.search(
        collection_name=collection_name,
        query_vector=query_embedding,
        limit=top_k,
        with_payload=True
    )

    # Filter and format
    results = []
    for point in search_result:
        if point.score >= min_score:
            payload = point.payload or {}
            results.append({
                "id": point.id,
                "score": point.score,
                "text": payload.get("text"),
                "document_path": payload.get("document_path"),
                "token_count": payload.get("token_count")
            })

    return results




def search_similar_keywords_old(collection_name: str, query: str, top_k: int = 2) -> List[Dict]:
    # Convert query to embedding
    query_embedding = generate_embeddings([query])[0]

    # Search in Qdrant for top K similar vectors
    search_result = qdrant_client.search(
        collection_name=collection_name,
        query_vector=query_embedding,
        limit=top_k,
        with_payload=True
    )

    # Format the search results
    results = []
    for point in search_result:
        payload = point.payload or {}
        results.append({
            "id": point.id,
            "score": point.score,
            "text": payload.get("text"),
            "document_path": payload.get("document_path"),
            "token_count": payload.get("token_count")
        })

    return results

def delete_collection(collection_name: str) -> bool:
        qdrant_client.delete_collection(collection_name=collection_name)
        print(f"Collection '{collection_name}' deleted successfully.")
        if is_collection_exist(collection_name):
            return True
        else:
            return False

def is_collection_exist(collection_name: str) -> bool:
        collections = qdrant_client.get_collections().collections
        return any(c.name == collection_name for c in collections)

def delete_chunk_vectors_by_document_id(document_id: int):
    q_filter = Filter(
        must=[
            FieldCondition(
                key="document_id",
                match=MatchValue(value=document_id)
            )
        ]
    )

    response = client.delete(
        collection_name=QDRANT_COLLECTION_NAME,
        points_selector=q_filter
    )
    print(f"vector delete response = {response}")

    # Check status of the response
    if response.status == 'completed':
        print(f"✅ Delete acknowledged for document_id={document_id}")
        return True
    else:
        print(f"❌ Delete not acknowledged for document_id={document_id}. Status: {response.status}")
        return False


def is_vectors_exist_for_document_id(document_id: int) -> bool:
    q_filter = Filter(
        must=[
            FieldCondition(
                key="document_id",
                match=MatchValue(value=document_id)
            )
        ]
    )

    # Try to fetch at least 1 vector with the given document_id
    result, _ = client.scroll(
        collection_name=QDRANT_COLLECTION_NAME,
        scroll_filter=q_filter,
        limit=1
    )

    if result:
        print(f"✅ Vectors exist for document_id={document_id}")
        return True
    else:
        print(f"⭕ No vectors found for document_id={document_id}")
        return False


def is_vectors_exist_for_chunk_id(chunk_id: int) -> bool:
    q_filter = Filter(
        must=[
            FieldCondition(
                key="chunk_id",
                match=MatchValue(value=chunk_id)
            )
        ]
    )

    # Try to fetch at least 1 vector with the given document_id
    result, _ = client.scroll(
        collection_name=QDRANT_COLLECTION_NAME,
        scroll_filter=q_filter,
        limit=1
    )
    print(f"is_vectors_exist_for_chunk_id result: {result}")
    if result:
        print(f"✅ Vectors exist for document_id={chunk_id}")
        return True
    else:
        print(f"⭕ No vectors found for document_id={chunk_id}")
        return False
