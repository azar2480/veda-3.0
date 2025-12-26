"""
LangGraph Agent with Qdrant Hybrid Search
Converts LlamaIndex Workflow to LangGraph with:
- Dense + sparse vectors with cross-encoder reranking
- Intelligent completeness checking and auto-refinement
- Conversational memory
"""

from typing import TypedDict, List, Optional, Annotated
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langchain_core.prompts import ChatPromptTemplate
from llama_index.core import VectorStoreIndex, Settings, StorageContext
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.core.retrievers import VectorIndexRetriever
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.core.postprocessor import SentenceTransformerRerank
from llama_index.core.vector_stores.types import VectorStoreQueryMode
from qdrant_client import QdrantClient
from sentence_transformers import SparseEncoder
import json
import os
import operator
import tiktoken

# Configuration
COLLECTION_NAME = "antra_documents_001_project_63"
os.environ["OPENAI_API_KEY"] = os.getenv('OPENAI_API_KEY')  # Replace with your key

# Initialize embeddings
dense_embed_model = HuggingFaceEmbedding(
    model_name="BAAI/bge-small-en-v1.5",
    device="cuda"
)
sparse_embed_model = SparseEncoder(
    model_name_or_path="naver/splade-cocondenser-ensembledistil"
)

Settings.embed_model = dense_embed_model
Settings.sparse_embed_model = sparse_embed_model
Settings.embed_batch_size = 64
Settings.sparse_embed_batch_size = 64


# Define the state schema
class AgentState(TypedDict):
    """State for the RAG agent"""
    messages: Annotated[List[BaseMessage], operator.add]
    original_query: str
    enhanced_query: str
    response_text: str
    source_nodes: List
    is_complete: bool
    missing_aspects: List[str]
    confidence_score: float
    evaluation_reasoning: str
    retry_count: int
    max_retries: int


class LangGraphRAGAgent:
    """
    LangGraph-based RAG Agent with completeness checking
    
    Graph Flow:
    1. prepare_query -> enhance query with conversation context
    2. execute_query -> retrieve from Qdrant
    3. check_completeness -> evaluate answer quality
    4. conditional_edge -> complete or refine
    5. refine_answer -> targeted re-query (if needed)
    6. format_response -> final output
    """
    
    def __init__(
        self,
        qdrant_url: str = "http://localhost:6333",
        qdrant_api_key: Optional[str] = None,
        collection_name: str = COLLECTION_NAME,
        max_retries: int = 2,
        model_name: str = "gpt-4o-mini",
        temperature: float = 0,
        max_tokens: int = 1000
    ):
        self.max_retries = max_retries
        self.collection_name = collection_name
        
        # Initialize LLM
        self.llm = ChatOpenAI(
            model=model_name,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        # Initialize token encoder for history trimming
        self.encoding = tiktoken.encoding_for_model(model_name)
        self.max_history_tokens = 8000  # Max tokens for conversation history in prompts
        
        # Setup Qdrant
        self.qdrant_client = QdrantClient(url=qdrant_url, api_key=qdrant_api_key)
        self.query_engine = None
        
        # Setup query engine
        self._setup_query_engine()
        
        # Build graph
        self.graph = self._build_graph()
        
        print(f"✅ LangGraph RAG Agent initialized")
        print(f"   Collection: {collection_name}")
        print(f"   Max retries: {max_retries}")
    
    def _setup_query_engine(
        self,
        enable_hybrid_search: bool = True,
        dense_top_k: int = 30,
        sparse_top_k: int = 30,
        rerank_top_n: int = 6,
        rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    ):
        """Initialize query engine with hybrid search"""
        print(f"🔧 Setting up query engine with hybrid search...")
        
        vector_store = QdrantVectorStore(
            client=self.qdrant_client,
            collection_name=self.collection_name,
            enable_hybrid=enable_hybrid_search,
            batch_size=20
        )
        
        storage_context = StorageContext.from_defaults(vector_store=vector_store)
        
        index = VectorStoreIndex.from_vector_store(
            vector_store=vector_store,
            storage_context=storage_context
        )
        
        query_mode = (VectorStoreQueryMode.HYBRID if enable_hybrid_search 
                     else VectorStoreQueryMode.DEFAULT)
        
        retriever = VectorIndexRetriever(
            index=index,
            similarity_top_k=dense_top_k,
            sparse_top_k=sparse_top_k if enable_hybrid_search else None,
            vector_store_query_mode=query_mode,
            alpha=0.5 if enable_hybrid_search else None
        )
        
        reranker = SentenceTransformerRerank(
            model=rerank_model,
            top_n=rerank_top_n
        )
        
        self.query_engine = RetrieverQueryEngine.from_args(
            retriever=retriever,
            node_postprocessors=[reranker],
            response_mode="compact"
        )
        
        print(f"✅ Query engine configured")
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow"""
        workflow = StateGraph(AgentState)
        
        # Add nodes
        workflow.add_node("prepare_query", self.prepare_query)
        workflow.add_node("execute_query", self.execute_query)
        workflow.add_node("check_completeness", self.check_completeness)
        workflow.add_node("refine_answer", self.refine_answer)
        workflow.add_node("format_response", self.format_response)
        
        # Add edges
        workflow.set_entry_point("prepare_query")
        workflow.add_edge("prepare_query", "execute_query")
        workflow.add_edge("execute_query", "check_completeness")
        
        # Conditional edge based on completeness
        workflow.add_conditional_edges(
            "check_completeness",
            self.route_after_completeness,
            {
                "complete": "format_response",
                "refine": "refine_answer"
            }
        )
        
        # After refinement, check again
        workflow.add_edge("refine_answer", "check_completeness")
        workflow.add_edge("format_response", END)
        
        return workflow.compile(checkpointer=MemorySaver())
    
    def prepare_query(self, state: AgentState) -> AgentState:
        """Node 1: Prepare and enhance query with conversation context"""
        print(f"📝 Preparing query...")
        
        # Get conversation history
        messages = state.get("messages", [])
        user_message = messages[-1].content if messages else ""
        
        # Build conversation context (trim to token limit)
        history_messages = messages[:-1]  # all previous messages
        history_parts = []
        current_tokens = 0
        for m in reversed(history_messages):  # start from most recent
            part = f"{'User' if isinstance(m, HumanMessage) else 'Assistant'}: {m.content}"
            part_tokens = len(self.encoding.encode(part))
            if current_tokens + part_tokens > self.max_history_tokens:
                break
            history_parts.insert(0, part)
            current_tokens += part_tokens
        history_context = "\n".join(history_parts)
        
        # Step 1: Resolve ambiguous references
        reference_prompt = ChatPromptTemplate.from_template("""
You are an expert assistant. Given the conversation history and the user's latest question, 
resolve any ambiguous references (such as numbers or pronouns). If the question refers to 
a numbered item in the previous list, state clearly what it refers to.

Conversation history:
{history}

User's latest question:
{question}

Return ONLY the clarified question, no explanation.
""")
        
        clarified = self.llm.invoke(
            reference_prompt.format(history=history_context, question=user_message)
        ).content
        
        # Step 2: Enhance query for retrieval
        enhancement_prompt = ChatPromptTemplate.from_template("""
You are an expert assistant helping to improve search queries for a retrieval system.
Generate a focused, context-rich query that best addresses the user's intent.

Conversation history:
{history}

Clarified question:
{question}

Return ONLY the improved query, no explanation.
""")
        
        enhanced_query = self.llm.invoke(
            enhancement_prompt.format(history=history_context, question=clarified)
        ).content
        
        print(f"🔍 Enhanced query: {enhanced_query}")
        
        return {
            **state,
            "original_query": user_message,
            "enhanced_query": enhanced_query,
            "retry_count": 0,
            "max_retries": self.max_retries
        }
    
    def execute_query(self, state: AgentState) -> AgentState:
        """Node 2: Execute query against Qdrant"""
        print(f"🔍 Searching documents...")
        
        query = state["enhanced_query"]
        response = self.query_engine.query(query)
        
        source_nodes = (response.source_nodes 
                       if hasattr(response, 'source_nodes') 
                       else [])
        
        # Convert numpy floats to Python floats for serialization
        for node in source_nodes:
            if hasattr(node, 'score') and node.score is not None:
                node.score = float(node.score)
        
        print(f"✅ Found {len(source_nodes)} relevant documents")
        
        return {
            **state,
            "response_text": str(response),
            "source_nodes": source_nodes
        }
    
    def check_completeness(self, state: AgentState) -> AgentState:
        """Node 3: Check if answer is complete"""
        print(f"🧠 Checking answer completeness...")
        
        completeness_prompt = ChatPromptTemplate.from_template("""
You are an expert at evaluating answer completeness. Analyze if the answer fully addresses the query.

Query: {query}

Answer: {answer}

Evaluate based on:
1. Does it directly answer the main question?
2. Are all parts of a multi-part question addressed?
3. Is sufficient detail provided?
4. Are there obvious gaps?

Respond in JSON format:
{{
    "is_complete": true/false,
    "confidence_score": 0.0-1.0,
    "missing_aspects": ["aspect1", "aspect2"] or [],
    "reasoning": "brief explanation"
}}
""")
        
        evaluation_response = self.llm.invoke(
            completeness_prompt.format(
                query=state["original_query"],
                answer=state["response_text"]
            )
        ).content
        
        # Parse JSON response
        try:
            # Clean markdown code blocks if present
            response_text = evaluation_response.strip()
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0]
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0]
            
            evaluation = json.loads(response_text.strip())
            
            is_complete = evaluation.get("is_complete", False)
            confidence = evaluation.get("confidence_score", 0.0)
            missing = evaluation.get("missing_aspects", [])
            reasoning = evaluation.get("reasoning", "")
            
            if is_complete:
                print(f"✅ Answer is complete (confidence: {confidence:.2f})")
            else:
                print(f"⚠️ Answer incomplete (confidence: {confidence:.2f})")
                print(f"   Missing: {', '.join(missing)}")
            
            return {
                **state,
                "is_complete": is_complete,
                "confidence_score": confidence,
                "missing_aspects": missing,
                "evaluation_reasoning": reasoning
            }
            
        except Exception as e:
            print(f"⚠️ Error parsing completeness check: {e}")
            # Default to complete if parsing fails
            return {
                **state,
                "is_complete": True,
                "confidence_score": 0.5,
                "missing_aspects": [],
                "evaluation_reasoning": "Parsing error, accepting response"
            }
    
    def route_after_completeness(self, state: AgentState) -> str:
        """Conditional routing based on completeness"""
        retry_count = state.get("retry_count", 0)
        max_retries = state.get("max_retries", 2)
        
        # If complete or max retries reached, format response
        if state["is_complete"] or retry_count >= max_retries:
            if retry_count >= max_retries:
                print(f"🛑 Max retries reached")
            return "complete"
        
        # Otherwise, refine
        return "refine"
    
    def refine_answer(self, state: AgentState) -> AgentState:
        """Node 4: Refine via targeted re-query"""
        retry_count = state["retry_count"]
        print(f"🔄 Refining (attempt {retry_count + 1}/{state['max_retries']})...")
        
        # Generate refined query focusing on missing aspects
        missing_aspects = state["missing_aspects"]
        refined_query = f"""
Original query: {state['original_query']}

Focus ONLY on these missing aspects: {', '.join(missing_aspects)}

Provide concise, document-based details to fill these gaps.
"""
        print(f"🔄 {refined_query}")
        # Execute re-query
        refined_response = self.query_engine.query(refined_query)
        additional_info = str(refined_response)
        new_sources = (refined_response.source_nodes 
                      if hasattr(refined_response, 'source_nodes') 
                      else [])
        
        # Convert numpy floats to Python floats for serialization
        for node in new_sources:
            if hasattr(node, 'score') and node.score is not None:
                node.score = float(node.score)
        
        # Merge responses using LLM
        merge_prompt = ChatPromptTemplate.from_template("""
Original response: {original}

Additional information on gaps: {additional}

Merge into a single, coherent response. Expand only on gaps; keep concise.
""")
        
        merged = self.llm.invoke(
            merge_prompt.format(
                original=state["response_text"],
                additional=additional_info
            )
        ).content
        
        # Merge source nodes
        all_sources = state["source_nodes"] + new_sources
        
        print(f"✅ Refinement completed")
        
        return {
            **state,
            "response_text": merged,
            "source_nodes": all_sources,
            "retry_count": retry_count + 1
        }
    
    def format_response(self, state: AgentState) -> AgentState:
        """Node 5: Format final response"""
        print(f"📤 Formatting response...")
        
        # Add assistant message to conversation
        messages = state.get("messages", [])
        messages.append(AIMessage(content=state["response_text"]))
        
        # Trim messages to last 20 to prevent context bloat
        messages = messages[-20:]
        
        return {
            **state,
            "messages": messages
        }
    
    def query(self, user_input: str, thread_id: str = "default") -> dict:
        """
        Execute a query through the graph
        
        Args:
            user_input: User's question
            thread_id: Conversation thread identifier
            
        Returns:
            Dictionary with answer, sources, and metadata
        """
        # Create initial state
        initial_state = {
            "messages": [HumanMessage(content=user_input)],
            "original_query": "",
            "enhanced_query": "",
            "response_text": "",
            "source_nodes": [],
            "is_complete": False,
            "missing_aspects": [],
            "confidence_score": 0.0,
            "evaluation_reasoning": "",
            "retry_count": 0,
            "max_retries": self.max_retries
        }
        
        # Run the graph
        config = {"configurable": {"thread_id": thread_id}}
        final_state = self.graph.invoke(initial_state, config)
        
        # Format output
        sources = []
        for i, node in enumerate(final_state.get("source_nodes", [])):
            sources.append({
                "index": i + 1,
                "score": float(node.score) if hasattr(node, 'score') and node.score is not None else None,
                "text_preview": (node.text[:200] + "..." 
                               if len(node.text) > 200 
                               else node.text)
            })
        
        return {
            "query": final_state["original_query"],
            "answer": final_state["response_text"],
            "sources": sources,
            "completeness_check": {
                "is_complete": final_state["is_complete"],
                "confidence": final_state["confidence_score"],
                "reasoning": final_state["evaluation_reasoning"],
                "refinement_attempts": final_state["retry_count"]
            }
        }


def main():
    """Run interactive demo"""
    agent = LangGraphRAGAgent(
        qdrant_url="http://localhost:6333",
        collection_name=COLLECTION_NAME,
        max_retries=2
    )
    
    print("\n" + "="*60)
    print("LANGGRAPH RAG AGENT WITH HYBRID SEARCH")
    print("="*60 + "\n")
    
    thread_id = "demo_session"
    
    while True:
        try:
            query = input("\nAsk a question (or 'exit' to quit): ")
            if query.lower() in ['exit', 'quit']:
                break
        except EOFError:
            break
        
        print(f"\n{'='*60}")
        print(f"Query: {query}")
        print('='*60)
        
        result = agent.query(query, thread_id=thread_id)
        
        print(f"\n📊 Answer:\n{result['answer']}\n")
        
        completeness = result['completeness_check']
        print(f"🔍 Completeness Check:")
        print(f"   Complete: {completeness['is_complete']}")
        print(f"   Confidence: {completeness['confidence']:.2f}")
        print(f"   Reasoning: {completeness['reasoning']}")
        print(f"   Refinements: {completeness['refinement_attempts']}\n")
        
        if result['sources']:
            print("📚 Sources (top ranked):")
            for source in result['sources'][:5]:  # Show top 5
                score_str = (f"{source['score']:.3f}" 
                           if source['score'] is not None 
                           else 'N/A')
                print(f"  - Source {source['index']} (score: {score_str})")
                print(f"    {source['text_preview']}\n")


if __name__ == "__main__":
    main()