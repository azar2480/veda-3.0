from datetime import datetime
import uuid


import mysql.connector
import chunk_operations
from typing import Optional
import chrunk_generator
import config
import logger
#import process_file
from Models.models import Filter
from chrunk_generator import num_tokens_gpt  # Ensure this function is available
from config import MYSQL_CONNECTION
from auth.crypto_utils import encrypt, decrypt

def get_document_description(doc_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    cursor.execute("""SELECT description from documents where id = %s""",
(doc_id,))
    description = cursor.fetchone()
    cursor.close()
    conn.close()
    print(f"fetch_pending_document_chunks= document Id: {doc_id}")
    return description[0] if description and description[0] is not None else ""


from typing import Optional
def get_filter_by_id(filter_id: int) -> Optional[Filter]:
    try:

        connection = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = connection.cursor(dictionary=True)  # 👈 returns rows as dictionaries

        cursor.execute("""
            SELECT 
                filter_id,
                filter_name_id,
                user_id,
                created_on,
                top_records,
                vector_weight,
                keyword_weight
            FROM user_document_filter
            WHERE filter_id = %s
        """, (filter_id,))

        result = cursor.fetchone()
        print(f"Fetched filter by ID: {filter_id}")

        return Filter(**result) if result else None

    except Exception as e:
        print(f"[Error] get_filter_by_id failed: {e}")
        return None

    finally:
        if 'cursor' in locals(): cursor.close()
        if 'connection' in locals(): connection.close()


def store_chunks_mysql(chunks, doc_id, doc_path):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    insert_sql = """
    INSERT INTO document_chunks (document_id, document_path, chunk_text, token_count, status, header, subheader, page_no )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """

    for chunk in chunks:
        page_no = chunk.source_page
        tokens = chunk.token_count
        cleaned_chunk = chunk.text.strip()

        cursor.execute(insert_sql, (doc_id, doc_path, cleaned_chunk, tokens, 'pending', '', '', page_no))

    cursor.execute("UPDATE documents SET status = %s WHERE id = %s", ('chunked',  doc_id))
    print(f"[store_chunks_mysql] Updated document {doc_id} status to 'chunked'")
    conn.commit()
    print(f"[store_chunks_mysql] Committed document status update for {doc_id}")
    print(f"{cursor.rowcount} chunks stored in database.")
    cursor.close()
    conn.close()

def extract_page_no(chunk):
    lines = chunk.strip().splitlines()
    for line in lines:
        line = line.strip()
        if line.startswith("<<PAGE_NO=") and line.endswith(">>"):
            try:
                return int(line.replace("<<PAGE_NO=", "").replace(">>", ""))
            except ValueError:
                pass
    return 0


def clean_chunk_structure_old1(chunk):
    """
    Returns a tuple:
      - cleaned_chunk: full formatted text (Header - SubHeader - Body)
      - heading_text: only the heading and subheading, for keyword generation
    """
    lines = chunk.strip().splitlines()
    header = ''
    subheader = ''
    body_lines = []

    for line in lines:
        line = line.strip()
        if line.startswith('# ') and line.endswith(' #'):
            header = line.strip('# ').strip()
        elif line.startswith('## ') and line.endswith(' ##'):
            subheader = line.strip('# ').strip()
        else:
            body_lines.append(line)

    body = ' '.join(body_lines).strip()
    heading_text = ' - '.join(filter(None, [header, subheader])).strip()

    # If no headers, return original
    if not header and not subheader:
        return chunk.strip(), ''  # heading_text is blank

    if heading_text:
        if body:
            return f"{heading_text} - {body}", heading_text
        else:
            return heading_text, heading_text

    return chunk.strip(), ''



def store_chunks_mysql_old(chunks, doc_id, doc_path):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    insert_sql = """
    INSERT INTO document_chunks (document_id, document_path, chunk_text, token_count, status, ai_keywords)
    VALUES (%s, %s, %s, %s, %s, %s)
    """

    for chunk in chunks:
        tokens = num_tokens_gpt(chunk)

        ai_keywords = chrunk_generator.generate_tags(chunk)

        heading_keywords = chrunk_generator.generate_heading_tags(chunk)

        # Combine both with comma, avoiding trailing/leading commas
        if heading_keywords:
            if ai_keywords:
                ai_keywords = ai_keywords + ', ' + heading_keywords
            else:
                ai_keywords = heading_keywords

        cursor.execute(insert_sql, (doc_id, doc_path, chunk, tokens, 'pending', ai_keywords))

    cursor.execute(
        "UPDATE documents SET status = %s WHERE id = %s",
        ('chunked', doc_id)
    )
    conn.commit()
    print(f"{cursor.rowcount} chunks stored in database.")
    cursor.close()
    conn.close()

def delete_document_in_db(doc_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()

    # First query: delete chunks for the given document
    delete_chunks_sql = "DELETE FROM document_chunks WHERE document_id = %s"
    cursor.execute(delete_chunks_sql, (doc_id,))  # Note: (doc_id,) makes it a tuple

    # Second query: delete the document itself
    delete_doc_sql = "UPDATE documents SET status = 'deleted', is_active = %s WHERE id = %s"
    cursor.execute(delete_doc_sql, (0, doc_id,))

    conn.commit()
    print(f"chunk deleted from mysql for document_id {doc_id}")
    cursor.close()
    conn.close()

    return True

def delete_project_in_db(project_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()

    # Update project status to deleted
    delete_proj_sql = "UPDATE projects SET status = 'deleted', is_active = %s WHERE project_id = %s"
    cursor.execute(delete_proj_sql, (0, project_id,))

    conn.commit()
    print(f"project deleted from mysql for project_id {project_id}")
    cursor.close()
    conn.close()

    return True

def fetch_pending_chunks_old(limit=100):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""SELECT dc.id as chunk_id, d.keywords FROM document_chunks dc
    JOIN documents d ON dc.document_id = d.id
    WHERE dc.status = 'pending'
    LIMIT %s""",
(limit,))
    chunks = cursor.fetchall()
    cursor.close()
    conn.close()
    return chunks

def fetch_pending_document_chunks(doc_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""SELECT d.project_id, dc.id as chunk_id, dc.chunk_text, dc.ai_keywords, dc.document_id, dc.token_count, dc.header, dc.subheader, dc.page_no FROM document_chunks dc
    JOIN documents d ON dc.document_id = d.id
    WHERE dc.status = 'pending' and dc.document_id = %s  limit 50""",
(doc_id,))
    chunks = cursor.fetchall()
    cursor.close()
    conn.close()
    print(f"fetch_pending_document_chunks= document Id: {doc_id}")
    return chunks


def mark_document_as_rejected(doc_id:int):
    # updating in mysql
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()

    cursor.execute(
            "UPDATE documents SET status = %s WHERE id = %s",
            ('rejected', doc_id)
    )
    conn.commit()
    cursor.close()
    conn.close()

def update_document_status_to_embedded(doc_id:int):
    # updating in mysql
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()

    # Check if any chunk still has 'pending' status for the given document
    cursor.execute(
        """SELECT
                  CASE
                    WHEN SUM(CASE WHEN status = 'embedded' THEN 1 ELSE 0 END) >= 1
                     AND SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) = 0
                    THEN 1
                    ELSE 0
                  END AS result
                FROM document_chunks
                WHERE document_id = %s;""",
        (doc_id,)
    )
    is_embedded = cursor.fetchone()[0]

    # Only update the document status if no pending chunks remain
    if is_embedded == 1:
        cursor.execute(
            "UPDATE documents SET status = %s WHERE id = %s",
            ('embedded', doc_id)
        )
    else:
        print(f"Document {doc_id} still has {is_embedded} pending chunks. Status not updated.")
    conn.commit()
    cursor.close()
    conn.close()

def update_document_status(doc_id: int, status: str):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    cursor.execute("UPDATE documents SET status = %s WHERE id = %s", (status, doc_id))
    affected_rows = cursor.rowcount
    conn.commit()
    cursor.close()
    conn.close()
    return affected_rows > 0

def fetch_pending_documents(limit=500):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""SELECT * FROM documents WHERE status = 'pending' and is_approved = 1 LIMIT %s""", (limit,))
    documents = cursor.fetchall()
    cursor.close()
    conn.close()
    return documents

def fetch_chunked_documents(limit=100):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""SELECT * FROM documents WHERE status = 'chunked' and is_approved = 1 LIMIT %s""", (limit,))
    documents = cursor.fetchall()
    cursor.close()
    conn.close()
    return documents

def fetch_delete_requested_documents(limit=100):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""SELECT id FROM documents WHERE status = 'delete_requested' LIMIT %s""", (limit,))
    documents = cursor.fetchall()
    cursor.close()
    conn.close()
    return documents

def fetch_delete_requested_projects(limit=100):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""SELECT DISTINCT project_id FROM projects WHERE status = 'delete_requested' and is_active = 1 LIMIT %s""", (limit,))
    projects = cursor.fetchall()
    cursor.close()
    conn.close()
    return projects

def fetch_update_requested_documents(limit=100):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""SELECT * FROM documents WHERE status = 'update_requested' and is_active = 1 LIMIT %s""", (limit,))
    documents = cursor.fetchall()
    cursor.close()
    conn.close()
    return documents


def get_agent_prompt_by_id(agent_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)

    query = "SELECT prompt FROM agents WHERE agent_id = %s"
    cursor.execute(query, (agent_id,))

    result = cursor.fetchone()

    cursor.close()
    conn.close()

    return result['prompt'] if result else None


def get_last_query(entry_id: int) -> str:
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)

    query = """
        SELECT query_text FROM chat_entries 
        WHERE entry_id < %s 
        AND session_id IN (
            SELECT session_id FROM chat_entries WHERE entry_id = %s
        )
        ORDER BY entry_id DESC 
        LIMIT 1
    """

    cursor.execute(query, (entry_id, entry_id))
    result = cursor.fetchone()

    cursor.close()
    conn.close()

    return result['query_text'] if result else ""



def store_chunk_mappings(results, entry_id, source_type_id, is_reranked=False):

    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()

    insert_query = """
        INSERT INTO entry_chunk_mapping (entry_id, chunk_id, score, source_type_id)
        VALUES (%s, %s, %s, %s)
    """

    try:
        for row in results:
            if is_reranked:
                (point, _), score = row
            else:
                point, score = row

            chunk_id = point.id
            cursor.execute(insert_query, (entry_id, chunk_id, score, source_type_id))

        conn.commit()
    except Exception as e:
      logger.log("store_chunk_mappings",e)
    finally:
        cursor.close()
        conn.close()

def read_answer_file(file_path:str):
    content = ""
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            content.join(file.read())
            print(content)
    except UnicodeDecodeError as e:
        print("Unicode Decode Error:", e)
    except FileNotFoundError:
        print("File not found.")
    except Exception as e:
        print("Error reading file:", e)
    return content


def fetch_curr_entry_chat_history(entry_id: int, top: int=5):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    entries = {}
    max_chunks = 50
    chunk_count = 0
    try:

        with conn.cursor(dictionary=True) as cursor:
            cursor.callproc('get_curr_entry_chat_history', (entry_id, top))

            for result in cursor.stored_results():
                rows = result.fetchall()

                for row in rows:
                    entry_id = row['entry_id']
                    chunk_count += 1
                    chunk = {
                        "chunk_id": row['chunk_id'],
                        "header": row['header'],
                        "subheader": row['subheader'],
                        "chunk_text": row['chunk_text']
                    }

                    if entry_id not in entries:
                        entries[entry_id] = {
                            "query_text": row['query_text'],
                            "fine_tune_query_text": row['fine_tune_query_text'],
                            "response_file_path": row['response_file_path'],
                            "response": "",
                            "combine_chunks":"",
                            "chunks": []
                        }

                    if chunk_count < max_chunks:
                        entries[entry_id]["chunks"].append(chunk)
    except Exception as ex:
        logger.log("fetch_curr_entry_chat_history", ex)
    finally:
        conn.close()
    try:
        # add heading for chunk
        for eid in entries:
            chunks = entries[eid]["chunks"]
            entries[eid]["combine_chunks"] = chunk_operations.add_heading_to_chunk(chunks)
            file_path = rf"{config.answer_file_path}\{entries[eid]['response_file_path']}"
            entries[eid]["response"] = read_answer_file(file_path)
            #print(f"history entry: {entries[eid]}")
    except Exception as ex:
        logger.log("fetch_curr_entry_chat_history", ex)

    return entries

# Conversation functions
def create_conversation(project_id, user_id, title="New Chat"):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    conversation_id = str(uuid.uuid4())
    created_at = datetime.now()
    encrypted_title = encrypt(title)
    cursor.execute("""
        INSERT INTO conversations (id, project_id, user_id, title, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (conversation_id, project_id, user_id, encrypted_title, created_at, created_at))
    conn.commit()
    cursor.close()
    conn.close()
    return conversation_id

def get_conversations_by_user_and_project(user_id, project_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    if project_id:
        cursor.execute("""
            SELECT id, project_id, title, created_at, updated_at
            FROM conversations
            WHERE user_id = %s AND project_id = %s
            ORDER BY updated_at DESC
        """, (user_id, project_id))
    else:
        cursor.execute("""
            SELECT id, project_id, title, created_at, updated_at
            FROM conversations
            WHERE user_id = %s
            ORDER BY updated_at DESC
        """, (user_id,))
    conversations = cursor.fetchall()
    cursor.close()
    conn.close()
    # Decrypt titles
    for conv in conversations:
        conv['title'] = decrypt(conv['title'])
    return conversations

def insert_or_update_feedback(entry_id, user_id, project_id, liked, disliked, question, dislike_reason=None):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    # Check if exists
    cursor.execute("SELECT feedback_id FROM entry_feedback WHERE entry_id = %s AND user_id = %s", (entry_id, user_id))
    result = cursor.fetchone()
    if result:
        # Update
        cursor.execute("UPDATE entry_feedback SET liked = %s, disliked = %s, question = %s, dislike_reason = %s WHERE feedback_id = %s", (liked, disliked, question, dislike_reason, result[0]))
    else:
        # Insert
        cursor.execute("INSERT INTO entry_feedback (entry_id, user_id, project_id, liked, disliked, question, dislike_reason) VALUES (%s, %s, %s, %s, %s, %s, %s)", (entry_id, user_id, project_id, liked, disliked, question, dislike_reason))
    conn.commit()
    cursor.close()
    conn.close()

def update_conversation_title(conversation_id, title):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    updated_at = datetime.now()
    encrypted_title = encrypt(title)
    cursor.execute("""
        UPDATE conversations
        SET title = %s, updated_at = %s
        WHERE id = %s
    """, (encrypted_title, updated_at, conversation_id))
    conn.commit()
    cursor.close()
    conn.close()
def add_message_to_conversation(conversation_id, role, content):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    created_at = datetime.now()
    encrypted_content = encrypt(content)
    cursor.execute("""
        INSERT INTO conversation_messages (conversation_id, role, content, created_at)
        VALUES (%s, %s, %s, %s)
    """, (conversation_id, role, encrypted_content, created_at))
    message_id = cursor.lastrowid
    conn.commit()
    cursor.close()
    conn.close()
    return message_id
def get_messages_by_conversation(conversation_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT id, role, content, created_at
        FROM conversation_messages
        WHERE conversation_id = %s
        ORDER BY created_at ASC
    """, (conversation_id,))
    messages = cursor.fetchall()
    cursor.close()
    conn.close()
    # Decrypt contents
    for msg in messages:
        msg['content'] = decrypt(msg['content'])
    return messages


def get_last_messages_by_conversation(conversation_id, limit=10):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT id, role, content, created_at
        FROM conversation_messages
        WHERE conversation_id = %s
        ORDER BY created_at DESC
        LIMIT %s
    """, (conversation_id, limit))
    messages = cursor.fetchall()
    cursor.close()
    conn.close()
    # Decrypt contents and reverse to get chronological order
    for msg in messages:
        msg['content'] = decrypt(msg['content'])
    # Reverse to get chronological order (oldest first)
    messages.reverse()
    return messages


def get_last_ai_message_id(conversation_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT id
        FROM conversation_messages
        WHERE conversation_id = %s AND role = 'assistant'
        ORDER BY created_at DESC
        LIMIT 1
    """, (conversation_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result['id'] if result else None

def get_feedback_for_message(message_id, user_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT liked, disliked
        FROM entry_feedback
        WHERE entry_id = %s AND user_id = %s
    """, (message_id, user_id))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result

def get_feedbacks_for_conversation(conversation_id, user_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT ef.entry_id, ef.liked, ef.disliked
        FROM entry_feedback ef
        JOIN conversation_messages cm ON ef.entry_id = cm.id
        WHERE cm.conversation_id = %s AND ef.user_id = %s AND cm.role = 'assistant'
    """, (conversation_id, user_id))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return {row['entry_id']: {'liked': row['liked'], 'disliked': row['disliked']} for row in results}

def get_project_id_from_document_id(document_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT project_id FROM documents WHERE id = %s", (document_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result['project_id'] if result else None

def insert_index_job(project_id, document_id, status='pending', job_type='index', conn=None):
    if conn is None:
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        own_conn = True
    else:
        own_conn = False
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO index_jobs (project_id, document_id, status, job_type) VALUES (%s, %s, %s, %s)",
            (project_id, document_id, status, job_type)
        )
        job_id = cursor.lastrowid
        if own_conn:
            conn.commit()
        return job_id
    finally:
        cursor.close()
        if own_conn:
            conn.close()

def update_index_job_status(job_id, status, error_message=None):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE index_jobs SET status = %s, error_message = %s WHERE id = %s",
        (status, error_message, job_id)
    )
    conn.commit()
    cursor.close()
    conn.close()

def fetch_index_jobs_for_project(project_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT ij.id, ij.document_id, d.file_name, ij.status, ij.created_at, ij.updated_at, ij.error_message
        FROM index_jobs ij
        JOIN documents d ON ij.document_id = d.id
        WHERE ij.project_id = %s
        ORDER BY ij.created_at DESC
    """, (project_id,))
    jobs = cursor.fetchall()
    cursor.close()
    conn.close()
    return jobs

def fetch_index_jobs_for_user(user_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT ij.id, ij.project_id, p.project_name, ij.document_id, d.file_name, ij.status, ij.created_at, ij.updated_at, ij.error_message
        FROM index_jobs ij
        JOIN documents d ON ij.document_id = d.id
        JOIN projects p ON ij.project_id = p.project_id
        WHERE p.owner_id = %s
        ORDER BY ij.created_at DESC
    """, (user_id,))
    jobs = cursor.fetchall()
    cursor.close()
    conn.close()
    return jobs

def update_index_job_status_by_document(document_id, status, error_message=None):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE index_jobs SET status = %s, error_message = %s WHERE document_id = %s",
        (status, error_message, document_id)
    )
    conn.commit()
    cursor.close()
    conn.close()

def update_documents_is_active_by_project(project_id, is_active=0):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE documents SET is_active = %s WHERE project_id = %s",
        (is_active, project_id)
    )
    conn.commit()
    cursor.close()
    conn.close()

def is_project_approved(project_id):
    conn = mysql.connector.connect(**MYSQL_CONNECTION)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT is_approved FROM Projects WHERE project_id = %s", (project_id,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    return result['is_approved'] == 1 if result else False