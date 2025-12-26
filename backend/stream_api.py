import json
import time
import logging
import re
import asyncio
import threading
from datetime import datetime, timedelta

import mysql.connector
import numpy as np
import tiktoken
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import StreamingResponse, Response
from pydantic import BaseModel

from llama_index.core.agent.workflow import FunctionAgent, AgentStream, AgentOutput, ToolCall, ToolCallResult
from llama_index.core.workflow import Context
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.llms import ChatMessage, MessageRole
from llama_index.core.schema import QueryBundle
from llama_index.core.tools import FunctionTool
from llama_index.core.indices.query.query_transform.base import HyDEQueryTransform
from llama_index.core.query_engine import TransformQueryEngine, RetrieverQueryEngine
from llama_index.core.postprocessor import SentenceTransformerRerank
from llama_index.core import Settings
from qdrant_client.http.models import Filter, FieldCondition, MatchValue
from dateutil import parser

import config
import database as db
import llama_service
from Models.models import SearchRequest
from config import MYSQL_CONNECTION, DEFAULT_SYSTEM_PROMPT

# Custom RAG workflow imports
from memory_utils import create_user_memory
from rag_workflow import CustomRAGWorkflow, StreamingEvent

# Router for streaming endpoints
router = APIRouter()

_cache_lock = threading.Lock()

# Configure tokenizer and token limits
MAX_TOKENS = 8000  # GPT-4-turbo context window
TOKEN_BUFFER = 5500    # Reserve for query/response
HISTORY_TOKEN_LIMIT = MAX_TOKENS - TOKEN_BUFFER

# Configure reranker
# Configure reranker
reranker = SentenceTransformerRerank(
    model="cross-encoder/ms-marco-MiniLM-L-6-v2",
    top_n=6,
    device=None, # Auto-detect GPU for speed
)

def generate_conversation_title(query):
    stop_words = {'a', 'an', 'the', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'must', 'can', 'shall', 'and', 'or', 'but', 'if', 'then', 'else', 'when', 'where', 'why', 'how', 'what', 'which', 'who', 'whom', 'whose', 'that', 'this', 'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us', 'them', 'my', 'your', 'his', 'its', 'our', 'their', 'mine', 'yours', 'hers', 'ours', 'theirs', 'to', 'from', 'in', 'on', 'at', 'by', 'for', 'with', 'about', 'against', 'between', 'into', 'through', 'during', 'before', 'after', 'above', 'below', 'up', 'down', 'in', 'out', 'on', 'off', 'over', 'under', 'again', 'further', 'then', 'once'}
    words = query.split()
    filtered_words = [word for word in words if word.lower() not in stop_words]
    title = ' '.join(filtered_words).title()
    return title[:50] if title else query[:50]

@router.api_route("/searchGpt/stream", methods=["POST", "OPTIONS"])
async def search_gpt_stream(request: SearchRequest = None):
    # Handling CORS preflight OPTIONS request
    if request is None:
        return Response(status_code=200, headers={
            "Access-Control-Allow-Origin": "https://antragpt.tallywalas.com",
            "Access-Control-Allow-Methods": "POST, OPTIONS",
            "Access-Control-Allow-Headers": "*",
            "Access-Control-Allow-Credentials": "true",
        })

    headers = {
        "Cache-Control": "no-cache",
        "Content-Type": "text/event-stream",
        "Access-Control-Allow-Origin": "https://antragpt.tallywalas.com",
        "Access-Control-Allow-Credentials": "true",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }
    
    # Configure HyDE with custom prompt for better hypothetical document generation
    hyde_prompt = (
        "Please write a detailed passage that would answer the following question. "
        "Write as if you are an expert providing a comprehensive answer with specific details, "
        "facts, and context. The passage should be 3-5 sentences long.\n\n"
        "Question: {context_str}\n\n"
        "Answer passage:"
    )
    
    hyde = HyDEQueryTransform(
        include_original=False,  # Only use hypothetical document, not original query
        llm=Settings.llm,
        hyde_prompt=hyde_prompt
    )
    
    async def generate_response():
        # Disable console logging for root logger to prevent fallback to stderr
        logging.getLogger().handlers = []
        logging.getLogger().addHandler(logging.NullHandler())

        print(f"[PROFILE] search_gpt_stream: Started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}, project_id={request.SearchInDocument}, user_id={request.user_id}")
        # --- Initialization and Setup ---
        start_time = time.time()
        project_id = request.SearchInDocument
        q = getattr(request, "query", None) or getattr(request, "Query", None)
        if not q:
            yield "event: error\n"
            yield "data: " + json.dumps({"StatusCode": 400, "Message": "Missing 'query' in request"}) + "\n\n"
            return

        # Conversation setup
        conversation_id = request.EntryId if request.EntryId != "0" else None
        if conversation_id is None:
            title = generate_conversation_title(q)
            conversation_id = db.create_conversation(project_id, request.user_id, title=title)

        # Fetch history and add user message
        try:
            history_data = db.get_last_messages_by_conversation(conversation_id, 30)
        except Exception:
            history_data = []

        db.add_message_to_conversation(conversation_id, "user", q)

        # Get chat history for short-term memory
        chat_history = [
            ChatMessage(
                content=msg["content"],
                role=MessageRole.USER if msg["role"] == "user" else MessageRole.ASSISTANT
            ) for msg in history_data
        ]
        
        # Create memory with long-term support (project-scoped)
        # Create memory with long-term support (project-scoped)
        mem_start = time.time()
        
        # Cache key based on user and project
        mem_key = (request.user_id, project_id)
        
        with _cache_lock:
            # Use a separate cache for memory if possible, or just add to globals?
            # Ideally define memory_cache globally. For now, assuming we add it.
            if 'memory_cache' not in globals():
                global memory_cache
                memory_cache = {}
            
            memory = memory_cache.get(mem_key)
            
            if memory is None:
                print(f"[PROFILE] Memory Cache MISS for {mem_key} - Creating new memory...")
                memory = create_user_memory(
                    project_id=project_id,
                    user_id=request.user_id
                )
                memory_cache[mem_key] = memory
            else:
                print(f"[PROFILE] Memory Cache HIT for {mem_key}")
                # Optional: Reset short-term buffer if reusing? 
                # memory.reset() 

        print(f"[PROFILE] Memory init took: {time.time() - mem_start:.4f}s")
        
        # Add existing chat history to memory
        # Note: If reusing memory object, we might be accumulating duplicate history.
        # Since 'memory' variable is not currently passed to workflow.run(), this is 
        # effectively a no-op for the workflow but saves the init time.
        for msg in chat_history:
            memory.put(msg)
        
        print(f"[PROFILE] Memory initialized with long-term support, history_included={len(chat_history) > 0}")
        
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
        print(f"[DEBUG] Username: {user_name}, Question: {request.query}")    

        default_system_prompt = config.DEFAULT_SYSTEM_PROMPT
        system_prompt = default_system_prompt.format(user_name=user_name)
        print(f"[PROFILE] System prompt configured for user {user_name}, history_included={len(chat_history) > 0}")
        
        # Build or reuse query engine
        qe_start = time.time()
        with _cache_lock:
            cache = llama_service.query_engine_cache
            qe = cache.get(project_id)
            if qe is None:
                print(f"[PROFILE] Cache MISS for project {project_id} - Building new engine...")
                # FORCE GLOBAL PROMPT: Ignore DB prompt, always use our strict config prompt
                # agent_prompt = db.get_agent_prompt_by_id(request.AgentId) 
                qe = llama_service.build_query_engine_for_project_stream(
                    project_id, system_prompt, request.user_id
                )
                cache[project_id] = qe
            else:
                print(f"[PROFILE] Cache HIT for project {project_id}")
                
        print(f"[PROFILE] Query engine acquisition took: {time.time() - qe_start:.4f}s")

        # Determine retriever and query engine
        retriever_start = time.time()
       
        retriever = qe.retriever
            # Ensure we use the correct synthesizer (usually passed from llama_service)
        response_synthesizer = getattr(qe, "response_synthesizer", None)
            
        filtered_qe = RetrieverQueryEngine(
            retriever=retriever,
            node_postprocessors=[reranker],
            response_synthesizer=response_synthesizer
        )
            
        print(f"[LOG] Using full project retriever")
        print(f"[PROFILE] Retriever setup time: {time.time() - retriever_start:.2f}s")
            
        def rrf_fusion(results_list, k=60):
            """Reciprocal Rank Fusion to combine retrieval results"""
            fused_scores = {}
            node_map = {}
            
            for nodes in results_list:
                for rank, node in enumerate(nodes):
                    if node.node_id not in node_map:
                        node_map[node.node_id] = node
                        fused_scores[node.node_id] = 0.0
                    fused_scores[node.node_id] += 1.0 / (k + rank + 1)
            
            fused_nodes = []
            for node_id, score in fused_scores.items():
                node = node_map[node_id]
                node.score = score
                fused_nodes.append(node)
                
            fused_nodes.sort(key=lambda x: x.score, reverse=True)
            return fused_nodes

        # Initialize CustomRAGWorkflow (native LlamaIndex Workflow)
        rag_workflow = CustomRAGWorkflow(timeout=120, verbose=True)
        
        # === Execute Custom RAG Workflow with Native Streaming ===
        print(f"[WORKFLOW] Executing Native Streaming RAG Workflow for: '{q}'")
        print(f"[WORKFLOW] System prompt configured: {len(system_prompt)} chars")
        print(f"[WORKFLOW] Memory enabled: {config.MEMORY_ENABLED}")
        
        # Run workflow - returns a handler for streaming
        handler = rag_workflow.run(
            user_question=q,
            chat_history=chat_history,
            query_engine=filtered_qe,
            system_prompt=system_prompt,  # NOW PASSED!
            memory=memory  # NOW PASSED!
        )
        
        final_text = ""
        
        # === Native Streaming Loop ===
        # Consume events from handler.stream_events()
        try:
            async for event in handler.stream_events():
                # Handle our custom StreamingEvent
                if isinstance(event, StreamingEvent):
                    yield f"event: token\n"
                    yield f"data: {json.dumps({'token': event.delta})}\n\n"
                    final_text += event.delta
                    
        except Exception as e:
            print(f"[STREAM] Error during streaming: {e}")
            yield "event: error\n"
            yield "data: " + json.dumps({"StatusCode": 500, "Message": f"Streaming error: {str(e)}"}) + "\n\n"
            return
        
        # Await final result to get metadata
        try:
            workflow_result = await handler
        except Exception as e:
            # If workflow failed with exception
            yield "event: error\n"
            yield "data: " + json.dumps({"StatusCode": 500, "Message": f"Workflow failed: {str(e)}"}) + "\n\n"
            return

        # Get final metadata from result
        metadata = workflow_result.get("metadata", {})
        
        # If final_text is empty (maybe error in workflow handling), check result
        if not final_text:
            final_text = workflow_result.get("answer", "No answer generated.")
        
        # Extract source nodes if available
        src_nodes = []
        try:
            # Try to get source nodes from last query engine response
            if hasattr(filtered_qe, '_last_response') and hasattr(filtered_qe._last_response, 'source_nodes'):
                src_nodes = filtered_qe._last_response.source_nodes
        except:
            pass

        # === Final Done Event ===
        message_id = db.add_message_to_conversation(conversation_id, "assistant", final_text)
        
        rerank_data = {"chunk_ids": [], "scores": []}
        try:
            for node in src_nodes:
                score = float(getattr(node, "score", 0.0) or 0.0)
                chunk_id = getattr(node, "metadata", {}).get("chunk_id")
                if chunk_id:
                    rerank_data["chunk_ids"].append(chunk_id)
                    rerank_data["scores"].append(round(score, 2))
        except Exception: pass
        
        done_payload = {
            "StatusCode": 200,
            "Message": "OK",
            "Data": {
                "Id": conversation_id,
                "SessionId": getattr(request, "SessionId", 0) or 0,
                "ChatSessionName": getattr(request, "ChatSessionName", "") or "",
                "Answer": final_text,
                "AnalysisSummary": rerank_data,
                "Response": final_text,
                "message_id": message_id,
                "WorkflowMetadata": metadata
            },
        }
        
        yield "event: done\n"
        yield "data: " + json.dumps(done_payload) + "\n\n"

    return StreamingResponse(generate_response(), media_type="text/event-stream", headers=headers)

