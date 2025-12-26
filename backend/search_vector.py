import mysql.connector
import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.http.models import PointStruct, VectorParams, Distance, Filter, FieldCondition, MatchValue
import uuid
from typing import List, Dict
from qdrant_client.models import Filter, FieldCondition, MatchAny
import re
from config import MYSQL_CONNECTION, QDRANT_HOST, QDRANT_PORT, QDRANT_COLLECTION_NAME



# BATCH_SIZE = 100  # Recommended batch size for text-embedding-3-small


# Initialize Qdrant client



# Connect to MySQL database
# def connect_db():
#     return mysql.connector.connect(**MYSQL_CONNECTION)


# # Create or connect to Qdrant collection
# def init_qdrant_collection():
#     collections = qdrant_client.get_collections()
#     if QDRANT_COLLECTION_NAME not in [c.name for c in collections.collections]:
#         qdrant_client.create_collection(
#             collection_name=QDRANT_COLLECTION_NAME,
#             vectors_config=VectorParams(
#                 size=1536,  # Dimension for text-embedding-3-small
#                 distance=Distance.COSINE
#             )
#         )
#     return QDRANT_COLLECTION_NAME


# Fetch keywords from MySQL (only unprocessed ones)
# def fetch_keywords() -> List[Dict]:
#     conn = connect_db()
#     cursor = conn.cursor(dictionary=True)
#     # Assuming a column 'embedding_processed' (0 = not processed, 1 = processed)
#     query = """
#     SELECT product_keywords.id, product_keywords.name as keyword,products.name as productname FROM antragpt.product_keywords
#     Join products on product_keywords.product_id=products.id
#     where product_keywords.is_vector_generated = 0;
#     """
#     cursor.execute(query)
#     data = cursor.fetchall()
#     cursor.close()
#     conn.close()
#     return data


# Update MySQL to mark keywords as processed
# def mark_keywords_as_processed(ids: List[int]):
#     try:
#         conn = connect_db()
#         cursor = conn.cursor()
#         # Update embedding_processed to 1 for the given IDs
#         query = "UPDATE product_keywords SET is_vector_generated = 1 WHERE id IN (%s)" % ','.join(['%s'] * len(ids))
#         cursor.execute(query, ids)
#         conn.commit()
#         cursor.close()
#         conn.close()
#         print(f"Marked {len(ids)} keywords as processed in MySQL")
#     except Exception as e:
#         print(f"Error updating MySQL for IDs {ids}: {e}")
#
#



#
# def normalize_vector(vec):
#     norm = np.linalg.norm(vec)
#     if norm == 0:
#         return vec
#     return vec / norm




# Generate embeddings using OpenAI
# def generate_embeddings_old(keywords: List[str]) -> List[List[float]]:
#     keywords_np = np.array(keywords)
#     vectorized_normalize = np.vectorize(normalize_text)
#     normalized_keywords = vectorized_normalize(keywords_np)
#
#     # response = openai_client.embeddings.create(
#     #     input=normalized_keywords,
#     #     model="text-embedding-3-small"
#     # )
#
#     return [item.embedding for item in normalized_keywords.data]

#
# def generate_embeddings(keywords: List[str]) -> List[List[float]]:
#     keywords_np = np.array(keywords)
#     vectorized_normalize = np.vectorize(normalize_text)
#     normalized_keywords = vectorized_normalize(keywords_np)
#
#     response = openai_client.embeddings.create(
#         input=normalized_keywords.tolist(),
#         model="text-embedding-3-small"
#     )
#
#     embeddings = [np.array(item.embedding) for item in response.data]
#     normalized_embeddings = [normalize_vector(embed).tolist() for embed in embeddings]
#
#     return normalized_embeddings
#
# # Process and store vectors in batches
# def store_vectors_in_batches(collection_name: str, data: List[Dict]):
#     batch = []
#     for item in data:
#         batch.append(item)
#         if len(batch) >= BATCH_SIZE:
#             process_batch(collection_name, batch)
#             batch = []
#     if batch:  # Process remaining items
#         process_batch(collection_name, batch)
#
#
# def process_batch(collection_name: str, batch: List[Dict]):
#     keywords = [item['keyword'] for item in batch]
#     batch_ids = [item['id'] for item in batch]
#     try:
#         embeddings = generate_embeddings(keywords)
#         points = []
#         for i, item in enumerate(batch):
#             vector_id = str(uuid.uuid4())
#             points.append(
#                 PointStruct(
#                     id=vector_id,
#                     vector=embeddings[i],
#                     payload={
#                         "keyword": item['keyword'],
#                         "productname": item['productname'],
#                         "original_id": item['id']
#                     }
#                 )
#             )
#         qdrant_client.upsert(
#             collection_name=collection_name,
#             points=points
#         )
#         # Mark batch as processed in MySQL
#         mark_keywords_as_processed(batch_ids)
#         print(f"Processed batch of {len(batch)} keywords")
#     except Exception as e:
#         print(f"Error processing batch: {e}")
#
# #Delete Collection


#
# # Delete vectors by original_id
# def delete_vectors_by_original_id(collection_name: str, original_id: int) -> bool:
#     try:
#         filter_condition = Filter(
#             must=[
#                 FieldCondition(
#                     key="original_id",
#                     match=MatchValue(value=original_id)
#                 )
#             ]
#         )
#         result = qdrant_client.delete(
#             collection_name=collection_name,
#             points_selector=filter_condition
#         )
#         print(f"Deleted vectors for original_id {original_id}")
#         return True
#     except Exception as e:
#         print(f"Error deleting vectors for original_id {original_id}: {e}")
#         return False
#
#
# # Search for top K similar keywords



