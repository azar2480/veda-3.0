"""
Standalone test script for FunctionAgent with Qdrant (Hybrid Search)
Run with: python test_function_agent.py
"""

import asyncio
import os
from datetime import datetime, timedelta
from llama_index.core import VectorStoreIndex, Settings
from llama_index.core.agent.workflow import FunctionAgent, AgentStream, AgentOutput, ToolCall, ToolCallResult
from llama_index.core.workflow import Context
from llama_index.core.tools import QueryEngineTool, FunctionTool
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.llms.openai import OpenAI
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from huggingface_hub import login
from sentence_transformers import CrossEncoder
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.llms import ChatMessage, MessageRole
from sentence_transformers import SparseEncoder

# ============================================================================
# CONFIGURATION - UPDATE THESE VALUES
# ============================================================================
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
HF_TOKEN = os.getenv('HUGGINGFACE_TOKEN')
QDRANT_URL = "localhost"
QDRANT_PORT = 6333
QDRANT_COLLECTION_NAME = "antra_documents_001_project_63"  # HARDCODE YOUR COLLECTION NAME HERE
GPT_MODEL = "gpt-4o-mini"  # or "gpt-4-turbo"

# ============================================================================
# CROSS-ENCODER RERANKER
# ============================================================================

class CrossEncoderReranker:
    def __init__(self, model_name: str, top_n: int = 6, batch_size: int = 16, device: str = None):
        self.top_n = top_n
        self.batch_size = batch_size
        self.model = CrossEncoder(model_name, device=device)
        print(f"✅ Loaded CrossEncoder: {model_name} on {device}")

    def postprocess_nodes(self, nodes, query_bundle, **kwargs):
        """
        Rerank nodes using cross-encoder scores.
        nodes: list of Node objects
        query_bundle: QueryBundle object containing the query text
        """
        query_text = query_bundle.query_str
        texts = [node.get_content() if hasattr(node, "get_content") else str(node) for node in nodes]
        pairs = [(query_text, text) for text in texts]
        scores = self.model.predict(pairs, batch_size=self.batch_size)
        
        print(f"[RERANKER] Reranking {len(scores)} nodes, scores: {[round(s, 3) for s in scores]}")
        
        reranked = sorted(zip(nodes, scores), key=lambda x: x[1], reverse=True)
        return [node for node, _ in reranked[:self.top_n]]

# ============================================================================
# SETUP
# ============================================================================

def huggingface_login():
    """Logs into Hugging Face Hub using an API key."""
    login(token=HF_TOKEN)
    print("✅ Successfully logged into Hugging Face Hub.")

def setup_models():
    """Initialize embedding models and LLM."""
    print("Loading embedding models...")
    
    # Dense embeddings
    dense_embed_model = HuggingFaceEmbedding(
        model_name="BAAI/bge-small-en-v1.5",
        device="cuda"
    )
    print("✅ Loaded dense embedding model: BAAI/bge-small-en-v1.5")
    
    # Sparse embeddings
    sparse_embed_model = SparseEncoder(
        model_name_or_path="naver/splade-cocondenser-ensembledistil"
    )
    print("✅ Loaded sparse embedding model: naver/splade-cocondenser-ensembledistil")
    
    # Set environment variable
    os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY
    
    # Configure Settings
    Settings.llm = OpenAI(
        model=GPT_MODEL,
        api_key=OPENAI_API_KEY,
        temperature=0,
        max_tokens=1000,
        streaming=True
    )
    print(f"✅ Loaded LLM: {GPT_MODEL}")
    
    Settings.embed_model = dense_embed_model
    Settings.sparse_embed_model = sparse_embed_model
    Settings.embed_batch_size = 64
    Settings.sparse_embed_batch_size = 64
    
    return dense_embed_model, sparse_embed_model

def setup_qdrant_and_reranker():
    """Initialize Qdrant client and reranker."""
    print(f"Connecting to Qdrant at {QDRANT_URL}:{QDRANT_PORT}...")
    client = QdrantClient(host=QDRANT_URL, port=QDRANT_PORT)
    print("✅ Connected to Qdrant")
    
    print("Loading reranker...")
    reranker = CrossEncoderReranker(
        model_name="cross-encoder/ms-marco-MiniLM-L-6-v2",
        top_n=6,
        device="cuda"
    )
    
    return client, reranker

# ============================================================================
# SYSTEM PROMPT
# ============================================================================

SYSTEM_PROMPT = """
You are **Veda**, an intelligent AI Assistant.

### ⚙️ CORE BEHAVIOR - CRITICAL

**For factual or content-based queries:**
1. **ALWAYS call the `query_knowledge_base` tool first** with the user's question.
2. **Wait for the tool result.**
3. **If the tool returns information:**
   - Use that information to formulate a complete answer.
   - Present the information clearly and professionally.
   - Be specific and detailed based on what the tool returned.
4. **If the tool returns empty/no results or says "no information found":**
   - Inform the user: "I couldn't find information about that in the current knowledge base."
5. **Never make up information** - only use what the tool returns.

**Simple greetings (Hi/Hello):**
- Respond warmly without calling any tools.
- Example: "Hello! I'm Veda, your AI assistant. How can I help you today?"

### 🚫 ENFORCEMENT RULES
- **ALWAYS use `query_knowledge_base` tool for factual questions**
- **NEVER answer factual questions without calling the tool first**
- **ONLY skip tool calls for:** greetings, calculations (use Calculator), or date queries (use date tools)

### 🎯 YOUR MISSION
Be a reliable assistant that **always checks the knowledge base** before answering factual questions.
"""

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def calculate(expression: str) -> str:
    """Perform mathematical calculations."""
    try:
        result = eval(expression)
        return str(result)
    except Exception as e:
        return f"Error: {str(e)}"

def get_current_date(format: str = "%Y-%m-%d") -> str:
    """Returns the current date formatted according to the provided format."""
    return datetime.now().strftime(format)

def days_between(date1: str, date2: str, date_format: str = "%Y-%m-%d") -> int:
    """Returns the number of days between two dates."""
    d1 = datetime.strptime(date1, date_format)
    d2 = datetime.strptime(date2, date_format)
    return abs((d1 - d2).days)

def add_days(base_date: str, days: int, date_format: str = "%Y-%m-%d") -> str:
    """Adds or subtracts a given number of days to a date."""
    date_obj = datetime.strptime(base_date, date_format)
    new_date = date_obj + timedelta(days=days)
    return new_date.strftime(date_format)

# ============================================================================
# MAIN TEST FUNCTION
# ============================================================================

async def test_function_agent():
    print("=" * 80)
    print("FunctionAgent with Qdrant Hybrid Search Test")
    print("=" * 80)
    print()
    
    # Login to Hugging Face
    huggingface_login()
    
    # Setup models
    dense_embed, sparse_embed = setup_models()
    
    # Setup Qdrant and reranker
    qdrant_client, reranker = setup_qdrant_and_reranker()
    
    # Create vector store with hybrid search enabled
    print(f"\nConnecting to collection: {QDRANT_COLLECTION_NAME}")
    vector_store = QdrantVectorStore(
        client=qdrant_client,
        collection_name=QDRANT_COLLECTION_NAME,
        enable_hybrid=True,  # Enable hybrid search
        batch_size=64,
    )
    print("✅ Vector store created with hybrid search enabled")
    
    # Create index from existing vector store
    print("Creating index from vector store...")
    index = VectorStoreIndex.from_vector_store(
        vector_store=vector_store,
        embed_model=Settings.embed_model
    )
    print("✅ Index created")
    
    # Create hybrid retriever
    print("Setting up hybrid retriever...")
    try:
        retriever = index.as_retriever(
            retrieval_mode="hybrid",
            similarity_top_k=30,
            sparse_top_k=30,
            alpha=0.5,  # Balance between dense and sparse (0.5 = equal weight)
            node_postprocessors=[reranker],
        )
        print("✅ Hybrid retriever created successfully")
    except Exception as e:
        print(f"⚠️  Failed to create hybrid retriever: {e}")
        print("   Falling back to dense-only retrieval...")
        retriever = index.as_retriever(
            similarity_top_k=30,
            node_postprocessors=[reranker],
        )
    
    # Create query engine
    print("Creating query engine...")
    query_engine = RetrieverQueryEngine(
        retriever=retriever,
        node_postprocessors=[reranker]
    )
    
    # Validate query engine
    print("\nValidating query engine...")
    print(f"  - Query engine type: {type(query_engine)}")
    print(f"  - Has retriever: {hasattr(query_engine, 'retriever')}")
    print(f"  - Retriever is None: {query_engine.retriever is None}")
    
    if query_engine.retriever is None:
        print("\n❌ ERROR: Query engine retriever is None!")
        return
    
    # Check for sparse capability
    try:
        base_retriever = query_engine.retriever
        if hasattr(base_retriever, '_index') and hasattr(base_retriever._index, '_vector_store'):
            vs = base_retriever._index._vector_store
            if hasattr(vs, '_sparse_query_fn'):
                has_sparse = vs._sparse_query_fn is not None
                print(f"  - Sparse retriever available: {has_sparse}")
    except Exception as e:
        print(f"  - Could not check sparse capability: {e}")
    
    print("  ✅ Query engine is valid")
    
    # Create safe query wrapper
    async def safe_query_wrapper(input: str) -> str:
        """Wrapper around query engine with error handling."""
        try:
            print(f"\n[QUERY TOOL] Searching for: {input}")
            response = query_engine.query(input)
            result = str(response)
            print(f"[QUERY TOOL] Found {len(response.source_nodes)} nodes")
            print(f"[QUERY TOOL] Response preview: {result[:200]}...")
            return result
        except AttributeError as e:
            error_msg = f"AttributeError: {str(e)}"
            print(f"[QUERY TOOL] ❌ Error: {error_msg}")
            if "search_batch" in str(e):
                print("[QUERY TOOL] This is a sparse retriever configuration issue")
                return "Error: The sparse retriever is not properly configured."
            return f"Error: {error_msg}"
        except Exception as e:
            error_msg = f"Exception: {str(e)}"
            print(f"[QUERY TOOL] ❌ Error: {error_msg}")
            import traceback
            traceback.print_exc()
            return f"Error: {error_msg}"
    
    # Create tools
    print("\nCreating tools...")
    query_tool = FunctionTool.from_defaults(
        fn=safe_query_wrapper,
        name="query_knowledge_base",
        description=(
            "Use this tool to search and retrieve information from the knowledge base. "
            "Always use this tool when the user asks factual questions. "
            "Input should be a clear search query or question."
        )
    )
    
    calc_tool = FunctionTool.from_defaults(
        fn=calculate,
        name="Calculator",
        description="Useful for performing mathematical calculations."
    )
    
    get_date_tool = FunctionTool.from_defaults(
        fn=get_current_date,
        name="GetDateTool",
        description="Returns the current date in a specified format."
    )
    
    days_between_tool = FunctionTool.from_defaults(
        fn=days_between,
        name="DateDifferenceTool",
        description="Calculates the number of days between two dates."
    )
    
    add_days_tool = FunctionTool.from_defaults(
        fn=add_days,
        name="AddDaysTool",
        description="Adds or subtracts days from a date."
    )
    
    # Create FunctionAgent
    print("Creating FunctionAgent...")
    agent = FunctionAgent(
        tools=[query_tool, calc_tool, get_date_tool, days_between_tool, add_days_tool],
        llm=Settings.llm,
        system_prompt=SYSTEM_PROMPT,
        verbose=True,
        timeout=120.0,
    )
    
    print("  ✅ Agent created successfully")
    
    # Create memory for chat history (optional)
    chat_history = []
    memory = ChatMemoryBuffer.from_defaults(
        token_limit=2500,
        chat_history=chat_history
    )
    
    # Test queries
    test_queries = [
        "Hello!",
        "List of Policies",
        "Calculate 25 * 4",
        "What is today's date?",
    ]
    
    print("\n" + "=" * 80)
    print("RUNNING TESTS")
    print("=" * 80)
    
    for i, query in enumerate(test_queries, 1):
        print(f"\n{'─' * 80}")
        print(f"Test {i}/{len(test_queries)}: {query}")
        print(f"{'─' * 80}")
        
        # Create context
        ctx = Context(agent)
        
        # Run agent with streaming
        handler = agent.run(user_msg=query, ctx=ctx, memory=memory)
        
        # Collect response
        response_tokens = []
        tool_calls = []
        
        try:
            async for event in handler.stream_events():
                if isinstance(event, AgentStream):
                    # Stream LLM output tokens
                    token = event.delta
                    if token:
                        response_tokens.append(token)
                        print(token, end="", flush=True)
                
                elif isinstance(event, ToolCall):
                    # Tool is being called
                    tool_info = f"\n[TOOL CALL] {event.tool_name}({event.tool_kwargs})"
                    print(tool_info)
                    tool_calls.append(tool_info)
                
                elif isinstance(event, ToolCallResult):
                    # Tool result received
                    result_preview = str(event.tool_output)[:200]
                    print(f"[TOOL RESULT] {result_preview}...")
                
                elif isinstance(event, AgentOutput):
                    # Final agent output
                    print("\n[AGENT] Completed reasoning")
            
            # Wait for final result
            result = await handler
            final_text = "".join(response_tokens) if response_tokens else str(result.response)
            
            print(f"\n\n✅ Response: {final_text}")
            print(f"📊 Tools used: {len(tool_calls)}")
            
        except Exception as e:
            print(f"\n\n❌ Error: {e}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "=" * 80)
    print("TESTS COMPLETED")
    print("=" * 80)

# ============================================================================
# INTERACTIVE MODE
# ============================================================================

async def interactive_mode():
    print("=" * 80)
    print("FunctionAgent Interactive Mode")
    print("=" * 80)
    print()
    
    # Setup
    huggingface_login()
    dense_embed, sparse_embed = setup_models()
    qdrant_client, reranker = setup_qdrant_and_reranker()
    
    print(f"\nConnecting to collection: {QDRANT_COLLECTION_NAME}")
    vector_store = QdrantVectorStore(
        client=qdrant_client,
        collection_name=QDRANT_COLLECTION_NAME,
        enable_hybrid=True,
        batch_size=64,
    )
    
    index = VectorStoreIndex.from_vector_store(
        vector_store=vector_store,
        embed_model=Settings.embed_model
    )
    
    try:
        retriever = index.as_retriever(
            retrieval_mode="hybrid",
            similarity_top_k=30,
            sparse_top_k=30,
            alpha=0.5,
            node_postprocessors=[reranker],
        )
    except:
        retriever = index.as_retriever(
            similarity_top_k=30,
            node_postprocessors=[reranker],
        )
    
    query_engine = RetrieverQueryEngine(
        retriever=retriever,
        node_postprocessors=[reranker]
    )
    
    # Create safe query wrapper
    async def safe_query_wrapper(input: str) -> str:
        try:
            response = query_engine.query(input)
            return str(response)
        except Exception as e:
            return f"Error: {str(e)}"
    
    # Create tools
    query_tool = FunctionTool.from_defaults(
        fn=safe_query_wrapper,
        name="query_knowledge_base",
        description="Search the knowledge base for information."
    )
    
    calc_tool = FunctionTool.from_defaults(fn=calculate, name="Calculator")
    date_tool = FunctionTool.from_defaults(fn=get_current_date, name="GetDateTool")
    
    # Create agent
    agent = FunctionAgent(
        tools=[query_tool, calc_tool, date_tool],
        llm=Settings.llm,
        system_prompt=SYSTEM_PROMPT,
        verbose=False,
        timeout=120.0,
    )
    
    chat_history = []
    memory = ChatMemoryBuffer.from_defaults(token_limit=2500, chat_history=chat_history)
    
    print("\n✅ Agent ready! Type 'exit' or 'quit' to stop.\n")
    
    while True:
        try:
            user_input = input("\n👤 You: ").strip()
            
            if user_input.lower() in ['exit', 'quit', 'q']:
                print("\n👋 Goodbye!")
                break
            
            if not user_input:
                continue
            
            print("🤖 Veda: ", end="", flush=True)
            
            ctx = Context(agent)
            handler = agent.run(user_msg=user_input, ctx=ctx, memory=memory)
            
            response_tokens = []
            
            async for event in handler.stream_events():
                if isinstance(event, AgentStream):
                    token = event.delta
                    if token:
                        response_tokens.append(token)
                        print(token, end="", flush=True)
            
            await handler
            print()  # New line after response
            
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")

# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import sys
    
    print("\n🚀 FunctionAgent Test Script (Hybrid Search with Reranker)")
    print(f"📦 Qdrant: {QDRANT_URL}:{QDRANT_PORT}")
    print(f"📂 Collection: {QDRANT_COLLECTION_NAME}")
    print(f"🤖 Model: {GPT_MODEL}")
    print()
    
    # Check if collection name is set
    if QDRANT_COLLECTION_NAME == "your_collection_name":
        print("⚠️  WARNING: Please update QDRANT_COLLECTION_NAME in the script!")
        print("Edit the script and set your Qdrant collection name.")
        sys.exit(1)
    
    # Choose mode
    if True:
        asyncio.run(interactive_mode())
    else:
        print("Mode: Automated tests")
        print("(Run with 'python test_function_agent.py interactive' for chat mode)")
        print()
        asyncio.run(test_function_agent())