from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from Models.models import SearchRequest
import mysql.connector
from config import MYSQL_CONNECTION
import threading
import asyncio
import json
import time
import tiktoken
from llama_index.core.base.llms.types import ChatMessage, MessageRole
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core import Settings
from llama_index.core.postprocessor import SentenceTransformerRerank
from llama_index.core.chat_engine import ContextChatEngine
from auth import db
import logger
import llama_service

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Copied from original
_cache_lock = threading.Lock()

def generate_conversation_title(query):
    stop_words = {'a', 'an', 'the', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'must', 'can', 'shall', 'and', 'or', 'but', 'if', 'then', 'else', 'when', 'where', 'why', 'how', 'what', 'which', 'who', 'whom', 'whose', 'that', 'this', 'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us', 'them', 'my', 'your', 'his', 'its', 'our', 'their', 'mine', 'yours', 'hers', 'ours', 'theirs', 'to', 'from', 'in', 'on', 'at', 'by', 'for', 'with', 'about', 'against', 'between', 'into', 'through', 'during', 'before', 'after', 'above', 'below', 'up', 'down', 'in', 'out', 'on', 'off', 'over', 'under', 'again', 'further', 'then', 'once'}
    words = query.split()
    filtered_words = [word for word in words if word.lower() not in stop_words]
    title = ' '.join(filtered_words).title()
    return title[:50] if title else query[:50]

# Configure tokenizer and token limits
MAX_TOKENS = 8000
TOKEN_BUFFER = 5500
HISTORY_TOKEN_LIMIT = MAX_TOKENS - TOKEN_BUFFER

# Configure reranker
reranker = SentenceTransformerRerank(
    model="cross-encoder/ms-marco-MiniLM-L-6-v2",
    top_n=6,
)

@app.api_route("/test/searchGpt/stream", methods=["POST", "OPTIONS"])
async def test_search_gpt_stream(request: SearchRequest = None):
    if request is None:  # OPTIONS request
        return Response(status_code=200, headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "POST, OPTIONS",
            "Access-Control-Allow-Headers": "*",
            "Access-Control-Allow-Credentials": "true",
        })
    headers = {
        "Cache-Control": "no-cache",
        "Content-Type": "text/event-stream",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Credentials": "true",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }
    async def generate_response():
        agent_prompt = db.get_agent_prompt_by_id(request.AgentId)
        project_id = request.SearchInDocument
        q = getattr(request, "query", None) or getattr(request, "Query", None)
        if not q:
            yield "event: error\n"
            yield "data: " + json.dumps({"StatusCode": 400, "Message": "Missing 'query' in request"}) + "\n\n"
            return
        # Handle conversation
        conversation_id = request.EntryId if request.EntryId != "0" else None
        is_new_conversation = conversation_id is None
        if is_new_conversation:
            title = generate_conversation_title(q)
            conversation_id = db.create_conversation(request.SearchInDocument, request.user_id, title=title)
        # Fetch history
        try:
            history_data = db.get_last_messages_by_conversation(conversation_id, 30)
        except Exception as e:
            history_data = []
        # Fetch project summary
        conn = mysql.connector.connect(**MYSQL_CONNECTION)
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT summary FROM Projects WHERE project_id = %s", (project_id,))
        project = cursor.fetchone()
        cursor.close()
        conn.close()

        # Add user message
        db.add_message_to_conversation(conversation_id, 'user', q)
        # Convert to ChatMessage format
        chat_history = [
            ChatMessage(
                content=msg['content'],
                role=MessageRole.USER if msg['role'] == 'user' else MessageRole.ASSISTANT
            ) for msg in history_data
        ]

        # Prepend project summary
        if project and project['summary']:
            summary_content = f"Here is the document summary: {project['summary']}"
            chat_history.insert(0, ChatMessage(content=summary_content, role=MessageRole.SYSTEM))

        # Memory
        memory = ChatMemoryBuffer.from_defaults(token_limit=HISTORY_TOKEN_LIMIT)
        memory.put_messages(chat_history)

        # Build query engine
        with _cache_lock:
            cache = llama_service.query_engine_cache
            qe = cache.get(project_id)
            if qe is None:
                qe = llama_service.build_query_engine_for_project_stream(
                    request.SearchInDocument, agent_prompt, request.user_id
                )
                cache[project_id] = qe

        # User name
        user_name = "User"
        if request.user_id:
            try:
                conn = mysql.connector.connect(**MYSQL_CONNECTION)
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT user_name FROM users WHERE id = %s", (request.user_id,))
                user = cursor.fetchone()
                cursor.close()
                conn.close()
                user_name = user['user_name'] if user else "User"
            except Exception as e:
                user_name = "User"

        default_system_prompt = (
            """You are a helpful AI assistant and an expert in the provided documents.
            Your primary purpose is to answer questions based *only* on the information in the provided context and chat history.
            You **must not** use any prior knowledge or make assumptions beyond what is explicitly stated.

            When answering:
            - Always address the user as {user_name} in your responses.
            - If relevant context is found in the documents, provide the answer directly.
            - If the information is not in the documents but can be inferred from the document summary, provide the answer from the summary.
            - If the information is not in the documents and cannot be inferred from the summary,
            then suggest the top 5 questions that can be answered based on the document summary.

            Special cases:
            - If the user asks for suggestions to improve the structure, clarity, or readability of the documents,
            provide recommendations based strictly on the content and structure of the documents, without adding external knowledge.
            - If the user greets you (e.g., "hi", "hello"), respond with a friendly greeting.
            - If the user asks for a summary, provide a thorough and detailed summary strictly based on the documents.

            Always adhere strictly to the provided documents, summary, and chat history.
            """
        )

        system_prompt = default_system_prompt.format(user_name=user_name)

        try:
            chat_engine = ContextChatEngine.from_defaults(
                retriever=qe.retriever,
                llm=Settings.llm,
                memory=memory,
                system_prompt=system_prompt,
                verbose=True,
                node_postprocessors=[reranker]
            )

            resp = chat_engine.stream_chat(q)
        except Exception as e:
            yield "event: error\n"
            yield "data: " + json.dumps({"StatusCode": 500, "Message": "Chat engine creation or chat start failed: " + str(e)}) + "\n\n"
            return
        token_gen = getattr(resp, "response_gen", None)
        one_shot = getattr(resp, "response", None) or getattr(resp, "text", None)
        has_stream = token_gen is not None
        chunks: list[str] = []
        HEARTBEAT_SEC = 15
        last_ping = time.time()
        q_tokens: asyncio.Queue = asyncio.Queue()
        SENTINEL = object()
        loop = asyncio.get_event_loop()
        def pump_tokens_sync(loop):
            try:
                if has_stream:
                    for tok in token_gen:
                        s = str(tok) if tok is not None else ""
                        if s:
                            loop.call_soon_threadsafe(q_tokens.put_nowait, s)
            except Exception as e:
                loop.call_soon_threadsafe(
                    q_tokens.put_nowait,
                    json.dumps({"__STREAM_ERROR__": str(e)}),
                )
            finally:
                loop.call_soon_threadsafe(q_tokens.put_nowait, SENTINEL)
        if has_stream:
            threading.Thread(target=pump_tokens_sync, args=(loop,), daemon=True).start()
        try:
            if has_stream:
                logger.log_info(f"[DEBUG] Starting live token streaming")
                while True:
                    item = await q_tokens.get()
                    if item is SENTINEL:
                        break
                    try:
                        maybe_err = json.loads(item)
                        if isinstance(maybe_err, dict) and "__STREAM_ERROR__" in maybe_err:
                            raise RuntimeError(maybe_err["__STREAM_ERROR__"])
                    except json.JSONDecodeError:
                        pass
                    token = item if not isinstance(item, bytes) else item.decode("utf-8", "ignore")
                    chunks.append(token)
                    yield "event: token\n"
                    yield "data: " + json.dumps({"token": token}) + "\n\n"
                    if time.time() - last_ping > HEARTBEAT_SEC:
                        yield ": ping\n\n"
                        last_ping = time.time()
                finalize = getattr(resp, "get_response", None)
                if callable(finalize):
                    try:
                        finalize()
                    except Exception as _:
                        pass
                final_text = (
                    (getattr(resp, "response", None) or getattr(resp, "text", None)) or
                    ("".join(chunks) if chunks else None) or
                    str(resp)
                )
                final_text = "" if final_text is None else str(final_text)
                message_id = db.add_message_to_conversation(conversation_id, 'assistant', final_text)
            else:
                final_text = str(one_shot) if one_shot is not None else str(resp)
                yield "event: token\n"
                yield "data: " + json.dumps({"token": final_text}) + "\n\n"
                message_id = db.add_message_to_conversation(conversation_id, 'assistant', final_text)
            rerank_data = {"chunk_ids": [], "scores": []}
            try:
                src_nodes = getattr(resp, "source_nodes", None) or []
                for node in src_nodes:
                    score = float(getattr(node, "score", 0.0) or 0.0)
                    chunk_id = getattr(node, "metadata", {}).get("chunk_id")
                    if chunk_id:
                        rerank_data["chunk_ids"].append(chunk_id)
                        rerank_data["scores"].append(round(score, 2))
            except Exception as rerank_ex:
                pass
            try:
                context_text = "\n".join([node.get_content() for node in src_nodes])
                context_length = len(context_text)
                encoding = tiktoken.get_encoding("cl100k_base")
                context_token_count = len(encoding.encode(context_text))
                history_text = "\n".join([msg.content for msg in chat_history])
                history_token_count = len(encoding.encode(history_text))
                print(f"[DEBUG] Context submitted by query engine: {len(src_nodes)} nodes, {context_length} characters, {context_token_count} tokens")
                print(f"[DEBUG] History submitted to GPT: {len(chat_history)} messages, {len(history_text)} characters, {history_token_count} tokens")
            except Exception as log_ex:
                pass
            done_payload = {
                "StatusCode": 200,
                "Message": "OK",
                "Data": {
                    "Id": conversation_id,
                    "SessionId": getattr(request, "SessionId", 0) or 0,
                    "ChatSessionName": getattr(request, "ChatSessionName", "") or "",
                    "AnalysisSummary": rerank_data,
                    "Answer": final_text,
                    "Response": final_text,
                    "message_id": message_id,
                },
            }
            yield "event: done\n"
            yield "data: " + json.dumps(done_payload) + "\n\n"
        except (BrokenPipeError, ConnectionResetError, asyncio.CancelledError) as e:
            return
        except Exception as inner_ex:
            yield "event: error\n"
            yield "data: " + json.dumps({"StatusCode": 500, "Message": str(inner_ex)}) + "\n\n"
    return StreamingResponse(generate_response(), media_type="text/event-stream", headers=headers)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)
