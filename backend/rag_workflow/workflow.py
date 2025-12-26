"""
Custom RAG Workflow

Implements the complete RAG workflow using LlamaIndex's event-driven Workflow architecture
with native streaming support via Context.write_event_to_stream().

Events:
- StartEvent: Triggered by workflow.run()
- RetrievalEvent: Triggers document retrieval
- QualityCheckEvent: Triggers answer evaluation
- RetryEvent: Triggers query expansion
- StopEvent: Ends workflow and returns result
"""

import logging
import asyncio
import time
from typing import Dict, Any, Optional, List
from llama_index.core.workflow import (
    Workflow,
    StartEvent,
    StopEvent,
    step,
    Event,
    Context
)
from llama_index.core.llms import ChatMessage
from llama_index.core.memory import Memory

from .evaluators import FollowUpDetector, AnswerQualityEvaluator
from .query_expander import QueryExpander
import config

logger = logging.getLogger(__name__)


# === Custom Events ===

class StreamingEvent(Event):
    """Event for streaming tokens to the client."""
    delta: str  # The token chunk
    

class RetrievalEvent(Event):
    """Event to trigger document retrieval."""
    query: str
    original_query: str
    chat_history: List[ChatMessage]
    query_engine: Any
    retry_count: int
    system_prompt: str
    memory: Optional[Any] = None  # LlamaIndex Memory object
    memory_context: str = ""  # Retrieved long-term memory context


class QualityCheckEvent(Event):
    """Event to trigger answer quality evaluation."""
    query: str
    original_query: str
    answer: str
    chat_history: List[ChatMessage]
    query_engine: Any
    retry_count: int
    system_prompt: str
    memory: Optional[Any] = None
    retrieved_nodes: Optional[List[Any]] = None  # For helpful 'not found' responses


class RetryEvent(Event):
    """Event to trigger query expansion retry."""
    original_query: str
    previous_answer: str
    chat_history: List[ChatMessage]
    query_engine: Any
    retry_count: int
    system_prompt: str
    memory: Optional[Any] = None


# === Workflow Definition ===

class CustomRAGWorkflow(Workflow):
    """
    Event-driven RAG workflow using LlamaIndex steps with native streaming.
    
    Flow:
    Start -> Detect Intent -> Retrieval -> Quality Check -> [Retry -> Retrieval] or Stop
    
    Streaming is handled via ctx.write_event_to_stream(StreamingEvent(...))
    """
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.followup_detector = FollowUpDetector()
        self.quality_evaluator = AnswerQualityEvaluator()
        self.query_expander = QueryExpander()
        self.max_retries = config.RAG_MAX_RETRIES

    @step
    async def detect_intent(self, ctx: Context, ev: StartEvent) -> RetrievalEvent:
        """
        Entry point: Detects follow-up intent, retrieves long-term memory, 
        and condenses query if needed.
        """
        start_time = time.time()
        user_question = ev.get("user_question")
        chat_history = ev.get("chat_history", [])
        query_engine = ev.get("query_engine")
        system_prompt = ev.get("system_prompt", "")
        memory = ev.get("memory")
        
        logger.info(f"[WORKFLOW] Step: detect_intent for '{user_question}'")
        
        question_lower = user_question.lower()
        
        # === LLM-based Intent Classification (no hardcoding!) ===
        try:
            intent = await self._classify_intent(user_question, chat_history)
            print(f"[WORKFLOW] Intent classified as: {intent}")
            logger.info(f"[WORKFLOW] Intent classified as: {intent}")
        except Exception as e:
            logger.error(f"[WORKFLOW] Intent classification error: {e}")
            intent = "DOCUMENT_QUERY"  # Default fallback
        
        if intent == "GREETING":
            response = """👋 **Hello!**

I'm your AI document assistant. How can I help you today?

You can ask me questions about your uploaded documents!"""
            
            print(f"[PROFILE] Step 'detect_intent' took: {time.time() - start_time:.4f}s")
            return RetrievalEvent(
                query="[CONVERSATIONAL]",
                original_query=user_question,
                chat_history=chat_history,
                query_engine=query_engine,
                retry_count=999,
                system_prompt=system_prompt,
                memory=memory,
                memory_context=response
            )
        
        elif intent == "PERSONAL_INFO":
            # Store in memory
            if memory and config.MEMORY_ENABLED:
                try:
                    memory.put(ChatMessage(role="user", content=user_question))
                    logger.info(f"[WORKFLOW] Stored personal info in memory")
                except Exception as e:
                    logger.warning(f"[WORKFLOW] Failed to store: {e}")
            
            response = """👋 **Nice to meet you!**

I'll remember that for our conversation. How can I help you today?

Feel free to ask me about any topics in your documents!"""
            
            print(f"[PROFILE] Step 'detect_intent' took: {time.time() - start_time:.4f}s")
            return RetrievalEvent(
                query="[CONVERSATIONAL]",
                original_query=user_question,
                chat_history=chat_history,
                query_engine=query_engine,
                retry_count=999,
                system_prompt=system_prompt,
                memory=memory,
                memory_context=response
            )
        
        elif intent == "META_QUESTION":
            # Questions about the conversation/memory itself
            # Let LLM handle this based on memory context - no hardcoding!
            logger.info("[WORKFLOW] Meta-question detected - using LLM to respond from memory")
            
            # Gather all memory context for LLM
            memory_context = ""
            
            # Source 1: Get from FactExtractionMemoryBlock
            if memory and config.MEMORY_ENABLED:
                try:
                    if hasattr(memory, 'memory_blocks') and memory.memory_blocks:
                        for block in memory.memory_blocks:
                            if hasattr(block, 'facts') and block.facts:
                                memory_context += f"\nExtracted Facts: {', '.join(block.facts)}"
                except Exception as e:
                    logger.warning(f"[WORKFLOW] FactExtractionMemoryBlock lookup failed: {e}")
            
            # Source 2: Query VectorMemoryBlock (long-term memory)
            if memory and config.MEMORY_ENABLED:
                try:
                    memory_results = memory.get(user_question)
                    if memory_results:
                        for msg in memory_results:
                            content = msg.content if hasattr(msg, 'content') else str(msg)
                            # Skip system-generated responses
                            if not any(skip in content for skip in ["👤", "👋", "🤔", "🙏"]):
                                memory_context += f"\nFrom memory: {content}"
                except Exception as e:
                    logger.warning(f"[WORKFLOW] VectorMemoryBlock query failed: {e}")
            
            # Source 3: Recent chat history
            if chat_history:
                recent_user_msgs = [
                    msg.content for msg in chat_history 
                    if hasattr(msg, 'role') and msg.role.value == "user"
                ][-5:]  # Last 5 user messages
                if recent_user_msgs:
                    memory_context += f"\nRecent conversation: {'; '.join(recent_user_msgs)}"
            
            # Use LLM to generate response
            meta_response = await self._generate_memory_response(user_question, memory_context)
            
            print(f"[PROFILE] Step 'detect_intent' took: {time.time() - start_time:.4f}s")
            return RetrievalEvent(
                query="[META_QUESTION]",
                original_query=user_question,
                chat_history=chat_history,
                query_engine=query_engine,
                retry_count=999,
                system_prompt=system_prompt,
                memory=memory,
                memory_context=meta_response
            )
            
            # Default: show conversation history
            history_summary = []
            for i, msg in enumerate(chat_history or []):
                if hasattr(msg, 'role') and msg.role.value == "user":
                    history_summary.append(f"{len(history_summary) + 1}. {msg.content[:100]}...")
            
            if history_summary:
                history_text = "\n".join(history_summary[-10:])  # Last 10 questions
                meta_response = f"""📋 **Your Previous Questions**

Here are the questions you've asked in this conversation:

{history_text}

Would you like me to elaborate on any of these topics?"""
            else:
                meta_response = "This appears to be your first question in this conversation!"
            
            # Return directly without document retrieval
            print(f"[PROFILE] Step 'detect_intent' took: {time.time() - start_time:.4f}s")
            
            # Store the meta-question context for streaming
            await ctx.set("meta_response", meta_response)
            
            return RetrievalEvent(
                query="[META_QUESTION]",  # Special marker
                original_query=user_question,
                chat_history=chat_history,
                query_engine=query_engine,
                retry_count=999,  # Skip retries
                system_prompt=system_prompt,
                memory=memory,
                memory_context=meta_response  # Pass as memory_context for now
            )
        
        # NOTE: Personal info (names, facts) is now automatically extracted by 
        # FactExtractionMemoryBlock in memory_utils.py - no hardcoding needed!
        
        # === Long-term Memory Retrieval ===
        memory_context = ""
        if memory and config.MEMORY_ENABLED:
            try:
                # Retrieve relevant long-term memories
                memory_messages = memory.get(user_question)
                if memory_messages:
                    memory_context = "\n".join([
                        f"[Previous Context] {msg.content[:200]}" 
                        for msg in memory_messages[:config.MEMORY_RETRIEVAL_TOP_K]
                    ])
                    logger.info(f"[WORKFLOW] Retrieved {len(memory_messages)} long-term memories")
            except Exception as e:
                logger.warning(f"[WORKFLOW] Memory retrieval failed: {e}")
        
        # === Follow-up Detection ===
        is_followup = await self.followup_detector.is_followup(
            question=user_question,
            chat_history=chat_history,
            system_context=system_prompt
        )
        
        current_query = user_question
        if is_followup:
            current_query = await self.followup_detector.condense_question(
                question=user_question,
                chat_history=chat_history
            )
            logger.info(f"[WORKFLOW] Follow-up detected. Condensed: '{current_query}'")
        else:
            logger.info(f"[WORKFLOW] New question (no follow-up detected).")

        # Emit RetrievalEvent
        print(f"[PROFILE] Step 'detect_intent' took: {time.time() - start_time:.4f}s")
        return RetrievalEvent(
            query=current_query,
            original_query=user_question,
            chat_history=chat_history,
            query_engine=query_engine,
            retry_count=0,
            system_prompt=system_prompt,
            memory=memory,
            memory_context=memory_context
        )

    @step
    async def retrieve(self, ctx: Context, ev: RetrievalEvent) -> QualityCheckEvent:
        """
        Retrieves documents and generates an answer with system prompt.
        Uses ctx.write_event_to_stream() for real-time token delivery.
        """
        from llama_index.core import Settings
        from llama_index.core.llms import ChatMessage, MessageRole
        from llama_index.core.schema import QueryBundle
        
        start_time = time.time()
        logger.info(f"[WORKFLOW] Step: retrieve for '{ev.query}'")
        
        # === Handle Meta-Questions and Conversational Statements ===
        if ev.query in ["[META_QUESTION]", "[CONVERSATIONAL]"]:
            logger.info(f"[WORKFLOW] Handling {ev.query} - streaming response directly")
            response = ev.memory_context  # Contains the formatted response
            
            # Stream the response
            ctx.write_event_to_stream(StreamingEvent(delta=response))
            
            print(f"[PROFILE] Step 'retrieve' took: {time.time() - start_time:.4f}s")
            return QualityCheckEvent(
                query=ev.query,
                original_query=ev.original_query,
                answer=response,  # Fixed: was meta_response
                chat_history=ev.chat_history,
                query_engine=ev.query_engine,
                retry_count=999,  # Skip retries
                system_prompt=ev.system_prompt,
                memory=ev.memory,
                retrieved_nodes=[]
            )
        
        def clean_query_for_retrieval(query: str) -> str:
            """Remove organization-specific terms and filler phrases that hurt dense retrieval"""
            import re
            
            # Common organization names to remove
            org_patterns = [
                # Antraweb variations
                r'\bantraweb\s*(technologies|pvt\.?\s*ltd\.?|company)?',
                r'\bantra\b',
                r'\bat\s+antraweb',
                # Entrant variations  
                r'\bentrant\s*(technologies)?',
                r'\bat\s+entrant',
                # Generic org references
                r'\btechnolog(y|ies)\b',
                r'\bin\s+the\s+company',
                r'\bin\s+our\s+(company|organization|org)',
                r'\bat\s+my\s+(company|workplace|office)',
                r'\bpvt\.?\s*ltd\.?',
            ]
            
            cleaned = query.lower()
            for pattern in org_patterns:
                cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE)
            
            # Clean up extra whitespace
            cleaned = ' '.join(cleaned.split())
            
            if cleaned != query.lower():
                logger.info(f"[WORKFLOW] Query cleaned: '{query}' -> '{cleaned}'")
            
            return cleaned or query  # Fallback to original if empty
        
        # Clean query for better retrieval
        # retrieval_query = clean_query_for_retrieval(ev.query)
        retrieval_query = ev.query  # Disabled cleaning as it removes important context
        
        def rrf_fusion(results_list, k=60):
            """Reciprocal Rank Fusion to combine retrieval results"""
            fused_scores = {}
            node_map = {}
            
            for nodes in results_list:
                for rank, node in enumerate(nodes):
                    node_id = node.node_id
                    if node_id not in node_map:
                        node_map[node_id] = node
                        fused_scores[node_id] = 0.0
                    fused_scores[node_id] += 1.0 / (k + rank + 1)
            
            fused_nodes = []
            for node_id, score in fused_scores.items():
                node = node_map[node_id]
                node.score = score
                fused_nodes.append(node)
                
            fused_nodes.sort(key=lambda x: x.score, reverse=True)
            return fused_nodes
        
        try:
            # Step 1: Retrieval
            retriever = ev.query_engine.retriever
            
            print(f"\n{'='*60}")
            print(f"[RETRIEVE] Original: '{ev.query}' | Cleaned: '{retrieval_query}'")
            
            # Check if RRF fusion is enabled via config
            if config.RAG_ENABLE_RRF_FUSION:
                # Try to access the index from query engine for custom RRF
                index = getattr(ev.query_engine, '_index', None)
                if not index:
                    index = getattr(ev.query_engine, 'index', None)
                if not index and hasattr(retriever, '_index'):
                    index = retriever._index
                    
                if index:
                    try:
                        # Dense-only retrieval (alpha=1.0 = pure semantic)
                        dense_retriever = index.as_retriever(
                            similarity_top_k=30,
                            sparse_top_k=30,
                            alpha=1.0  # Pure dense/semantic
                        )
                        dense_nodes = dense_retriever.retrieve(retrieval_query)  # Use cleaned query
                        print(f"[RETRIEVE] Dense (alpha=1.0): {len(dense_nodes)} nodes")
                        
                        # Sparse-only retrieval (alpha=0.0 = pure keyword/BM25)
                        sparse_retriever = index.as_retriever(
                            similarity_top_k=30,
                            sparse_top_k=30,
                            alpha=0.0  # Pure sparse/BM25
                        )
                        sparse_nodes = sparse_retriever.retrieve(retrieval_query)  # Use cleaned query
                        print(f"[RETRIEVE] Sparse (alpha=0.0): {len(sparse_nodes)} nodes")
                        
                        # Apply RRF fusion
                        nodes = rrf_fusion([dense_nodes, sparse_nodes], k=60)
                        print(f"[RETRIEVE] RRF fusion: {len(nodes)} unique nodes")
                        
                    except Exception as e:
                        import traceback
                        logger.warning(f"[WORKFLOW] RRF retrieval failed: {e}")
                        traceback.print_exc()
                        nodes = retriever.retrieve(retrieval_query)  # Use cleaned query
                        print(f"[RETRIEVE] Fallback (hybrid): {len(nodes)} nodes")
                else:
                    nodes = retriever.retrieve(retrieval_query)  # Use cleaned query
                    print(f"[RETRIEVE] Hybrid (alpha=0.5): {len(nodes)} nodes")
            else:
                # Use LlamaIndex default hybrid retrieval
                nodes = retriever.retrieve(retrieval_query)  # Use cleaned query
                print(f"[RETRIEVE] Default hybrid: {len(nodes)} nodes")
            
            print(f"[RETRIEVE] Before reranking: {len(nodes)} nodes")
            
            # Step 1.5: Apply reranker (node post-processors from query engine)
            if hasattr(ev.query_engine, '_node_postprocessors') and ev.query_engine._node_postprocessors:
                query_bundle = QueryBundle(query_str=ev.query)
                for postprocessor in ev.query_engine._node_postprocessors:
                    nodes = postprocessor.postprocess_nodes(nodes, query_bundle)
                print(f"[RETRIEVE] After reranking: {len(nodes)} nodes")
            
            print(f"{'='*60}")
            
            for i, node in enumerate(nodes, 1):
                score = getattr(node, 'score', 0.0) or 0.0
                doc_name = node.metadata.get('original_file_name', 'Unknown')
                chunk_id = node.metadata.get('chunk_id', 'N/A')
                text_preview = node.text[:150].replace('\n', ' ') + "..." if len(node.text) > 150 else node.text.replace('\n', ' ')
                print(f"  [{i}] Score: {score:.4f} | Doc: {doc_name} | Chunk: {chunk_id}")
                print(f"      Preview: {text_preview}")
            
            print(f"{'='*60}\n")
            logger.info(f"[WORKFLOW] Submitting {len(nodes)} nodes to LLM")
            
            # Step 2: Format context with numbered sources
            context_parts = []
            for i, node in enumerate(nodes, 1):
                doc_name = node.metadata.get('original_file_name', 'Document')
                context_parts.append(f"[{i}] (Source: {doc_name}):\n{node.text}")
            
            context_str = "\n\n---\n\n".join(context_parts)
            
            # Step 3: Build the user message with context (including memory if available)
            memory_section = ""
            if ev.memory_context:
                memory_section = f"""
PREVIOUS CONVERSATION CONTEXT (from long-term memory):
{ev.memory_context}

"""
                logger.info(f"[WORKFLOW] Including {len(ev.memory_context)} chars of memory context in prompt")
            
            user_message = f"""{memory_section}Based on the following context, please answer the question.

CONTEXT:
{context_str}

QUESTION: {ev.query}"""

            # Step 4: Create chat messages with system prompt
            messages = [
                ChatMessage(role=MessageRole.SYSTEM, content=ev.system_prompt),
                ChatMessage(role=MessageRole.USER, content=user_message)
            ]
            
            # Step 5: Stream the response using the LLM
            llm = Settings.llm
            full_answer = ""
            
            # Use streaming chat
            response_gen = await llm.astream_chat(messages)
            
            async for chunk in response_gen:
                delta = chunk.delta
                if delta:
                    ctx.write_event_to_stream(StreamingEvent(delta=delta))
                    full_answer += delta
            
            # Include memory context in final answer metadata if available
            if ev.memory_context:
                logger.info(f"[WORKFLOW] Memory context was available: {len(ev.memory_context)} chars")
            
            print(f"[PROFILE] Step 'retrieve' took: {time.time() - start_time:.4f}s")
            return QualityCheckEvent(
                query=ev.query,
                original_query=ev.original_query,
                answer=full_answer,
                chat_history=ev.chat_history,
                query_engine=ev.query_engine,
                retry_count=ev.retry_count,
                system_prompt=ev.system_prompt,
                memory=ev.memory,
                retrieved_nodes=nodes  # Pass nodes for helpful 'not found' response
            )
            
        except Exception as e:
            logger.error(f"[WORKFLOW] Retrieval failed: {e}")
            import traceback
            traceback.print_exc()
            error_msg = f"I encountered an error querying the documents: {str(e)}"
            
            # Stream error message
            ctx.write_event_to_stream(StreamingEvent(delta=error_msg))
                
            print(f"[PROFILE] Step 'retrieve' took: {time.time() - start_time:.4f}s")
            return QualityCheckEvent(
                query=ev.query,
                original_query=ev.original_query,
                answer=error_msg,
                chat_history=ev.chat_history,
                query_engine=ev.query_engine,
                retry_count=999,  # Max retries to force stop
                system_prompt=ev.system_prompt,
                memory=ev.memory
            )

    @step
    async def evaluate(self, ctx: Context, ev: QualityCheckEvent) -> Optional[RetryEvent | StopEvent]:
        """
        Evaluates answer quality and decides to retry or stop.
        """
        start_time = time.time()
        logger.info(f"[WORKFLOW] Step: evaluate answer quality (retry {ev.retry_count})")
        
        # Check if this is a genuine "not found" response (don't retry these!)
        answer_lower = ev.answer.lower()
        is_not_found = any(phrase in answer_lower for phrase in [
            "cannot find this information",
            "could not find",
            "i don't have",
            "no information available",
            "no relevant information",
            "not found in the provided documents"
        ])
        
        if is_not_found:
            logger.info("[WORKFLOW] Genuine 'not found' - no point retrying")
            
            # Generate a helpful response using LLM based on what IS in the documents
            friendly_message = await self._generate_not_found_response(
                ev.original_query, 
                ev.retrieved_nodes,
                ev.system_prompt
            )
            
            # Stream the friendly message
            ctx.write_event_to_stream(StreamingEvent(delta=friendly_message))
            
            print(f"[PROFILE] Step 'evaluate' took: {time.time() - start_time:.4f}s")
            return StopEvent(result={
                "answer": friendly_message,
                "metadata": {
                    "final_query": ev.query,
                    "retry_count": ev.retry_count,
                    "success": False,
                    "not_found": True
                }
            })
        
        # Check if answer is adequate
        is_adequate = await self._is_answer_adequate(ev.original_query, ev.answer)
        
        if is_adequate:
            logger.info("[WORKFLOW] Answer adequate. Stopping.")
            
            # Store in long-term memory if available
            if ev.memory and config.MEMORY_ENABLED:
                try:
                    # Store the Q&A pair for future reference
                    ev.memory.put(ChatMessage(role="user", content=ev.original_query))
                    ev.memory.put(ChatMessage(role="assistant", content=ev.answer[:500]))  # Truncate for storage
                    logger.info("[WORKFLOW] Stored interaction in long-term memory")
                except Exception as e:
                    logger.warning(f"[WORKFLOW] Failed to store in memory: {e}")
            
            print(f"[PROFILE] Step 'evaluate' took: {time.time() - start_time:.4f}s")
            return StopEvent(result={
                "answer": ev.answer,
                "metadata": {
                    "final_query": ev.query,
                    "retry_count": ev.retry_count,
                    "success": True
                }
            })
        
        # Not adequate - but only retry if we haven't hit the limit
        if ev.retry_count < self.max_retries:
            logger.info(f"[WORKFLOW] Answer incomplete. triggering retry {ev.retry_count + 1}")
            
            return RetryEvent(
                original_query=ev.original_query,
                previous_answer=ev.answer,
                chat_history=ev.chat_history,
                query_engine=ev.query_engine,
                retry_count=ev.retry_count + 1,
                system_prompt=ev.system_prompt,
                memory=ev.memory
            )
        else:
            logger.info("[WORKFLOW] Max retries reached. Stopping with best effort.")
            print(f"[PROFILE] Step 'evaluate' took: {time.time() - start_time:.4f}s")
            return StopEvent(result={
                "answer": ev.answer,
                "metadata": {
                    "final_query": ev.query,
                    "retry_count": ev.retry_count,
                    "success": True 
                }
            })

    @step
    async def expand_query(self, ctx: Context, ev: RetryEvent) -> RetrievalEvent:
        """
        Expands query for retry attempt.
        """
        start_time = time.time()
        logger.info(f"[WORKFLOW] Step: expand_query for retry {ev.retry_count}")
        
        expanded_query = await self.query_expander.expand_query(
            original_query=ev.original_query,
            previous_answer=ev.previous_answer,
            retry_count=ev.retry_count
        )
        
        # Trigger retrieval again with expanded query
        print(f"[PROFILE] Step 'expand_query' took: {time.time() - start_time:.4f}s")
        return RetrievalEvent(
            query=expanded_query,
            original_query=ev.original_query,
            chat_history=ev.chat_history,
            query_engine=ev.query_engine,
            retry_count=ev.retry_count,
            system_prompt=ev.system_prompt,
            memory=ev.memory,
            memory_context=""  # Already retrieved in first pass
        )

    async def _is_answer_adequate(self, question: str, answer: str) -> bool:

        """Helper to check answer quality."""
        # Quick check: explicit "not found" = not adequate
        answer_lower = answer.lower()
        if any(phrase in answer_lower for phrase in [
            "could not find", "don't have", "cannot find",
            "no information", "not available"
        ]):
            return False
            
        return await self.quality_evaluator.is_complete(question, answer)

    async def _generate_not_found_response(self, query: str, nodes: list, system_prompt: str) -> str:
        """Generate a helpful 'not found' response that summarizes available topics."""
        from llama_index.core import Settings
        from llama_index.core.llms import ChatMessage, MessageRole
        
        try:
            # Extract topics from retrieved nodes (even if low relevance)
            topics = []
            if nodes:
                for node in nodes[:6]:  # Top 6 nodes
                    doc_name = node.metadata.get('original_file_name', 'Document')
                    # Get first 100 chars as topic hint
                    text_preview = node.text[:200].replace('\n', ' ').strip()
                    topics.append(f"- {doc_name}: {text_preview}...")
            
            topics_str = "\n".join(topics) if topics else "No document topics available"
            
            # Generate helpful response using LLM
            prompt = f"""The user asked: "{query}"

I couldn't find specific information about this in the documents. However, based on the documents I have access to, here are the topics I CAN help with:

{topics_str}

Please generate a helpful response that:
1. Politely explains the information wasn't found
2. Briefly summarizes what topics ARE available based on the previews above
3. Suggests 2-3 related questions the user could ask instead

Keep the response concise, friendly, and helpful. Use markdown formatting with emojis."""

            messages = [
                ChatMessage(role=MessageRole.SYSTEM, content="You are a helpful assistant. When information isn't found, help users discover what IS available."),
                ChatMessage(role=MessageRole.USER, content=prompt)
            ]
            
            llm = Settings.llm
            response = await llm.achat(messages)
            return response.message.content
            
        except Exception as e:
            logger.warning(f"[WORKFLOW] Failed to generate helpful 'not found' response: {e}")
            # Fallback to static message
            return """📋 **Information Not Found**

I couldn't find information related to your query in the available documents.

**What you can try:**
- Rephrase your question with different keywords
- Ask about company policies, procedures, or HR-related topics
- Check if the relevant documents have been uploaded

Is there something else I can help you find?"""

    async def _classify_intent(self, user_input: str, chat_history: list) -> str:
        """
        Use LLM to classify the intent of user input.
        Returns one of: GREETING, PERSONAL_INFO, META_QUESTION, DOCUMENT_QUERY
        """
        from llama_index.core import Settings
        from llama_index.core.llms import ChatMessage, MessageRole
        
        prompt = f"""Classify the following user input into ONE of these categories:

1. GREETING - Simple greetings like "hi", "hello", "how are you", "thank you", "bye"
2. PERSONAL_INFO - User sharing personal information like "my name is X", "I work at Y", "I'm from Z"
3. META_QUESTION - Questions about the conversation itself like "what did I ask", "what is my name", "what do you know about me"
4. DOCUMENT_QUERY - Any question or request that should search documents, like "what is the leave policy", "list of policies", facts/information lookup

User input: "{user_input}"

Respond with ONLY the category name (GREETING, PERSONAL_INFO, META_QUESTION, or DOCUMENT_QUERY). Nothing else."""

        try:
            messages = [
                ChatMessage(role=MessageRole.SYSTEM, content="You are an intent classifier. Respond with only the category name."),
                ChatMessage(role=MessageRole.USER, content=prompt)
            ]
            
            llm = Settings.llm
            response = await llm.achat(messages)
            intent = response.message.content.strip().upper()
            
            # Validate response
            valid_intents = ["GREETING", "PERSONAL_INFO", "META_QUESTION", "DOCUMENT_QUERY"]
            if intent not in valid_intents:
                # Default to document query if unclear
                logger.warning(f"[WORKFLOW] Unknown intent '{intent}', defaulting to DOCUMENT_QUERY")
                return "DOCUMENT_QUERY"
            
            return intent
            
        except Exception as e:
            logger.warning(f"[WORKFLOW] Intent classification failed: {e}")
            # Default to document query on error
            return "DOCUMENT_QUERY"

    async def _generate_memory_response(self, question: str, memory_context: str) -> str:
        """
        Use LLM to generate a natural response about what it knows about the user.
        """
        from llama_index.core import Settings
        from llama_index.core.llms import ChatMessage, MessageRole
        
        prompt = f"""The user is asking about information they previously shared with you.

User's question: "{question}"

Information from memory and conversation history:
{memory_context if memory_context else "No personal information has been shared yet."}

Based on this context, respond naturally to the user's question. 
- If you have information, summarize what you know in a friendly way
- If no relevant information exists, politely explain you don't have that information yet and suggest they share it
- Keep the response concise and conversational
- Use markdown formatting for readability"""

        try:
            messages = [
                ChatMessage(role=MessageRole.SYSTEM, content="You are a helpful AI assistant with memory capabilities. Answer questions about what you remember about the user based on the provided context."),
                ChatMessage(role=MessageRole.USER, content=prompt)
            ]
            
            llm = Settings.llm
            response = await llm.achat(messages)
            return response.message.content
            
        except Exception as e:
            logger.warning(f"[WORKFLOW] Failed to generate memory response: {e}")
            return """🤔 I had trouble accessing my memory. Could you please repeat what you'd like to know?"""
