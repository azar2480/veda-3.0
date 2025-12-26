"""
LlamaIndex Agent Workflow using the new Workflow API
Uses Qdrant with dense + sparse vectors and cross-encoder reranking
Includes intelligent completeness checking and auto-refinement via re-query
"""

from llama_index.core import VectorStoreIndex, Settings, StorageContext
from llama_index.core.workflow import (
    Workflow,
    StartEvent,
    StopEvent,
    step,
    Event,
    Context
)
from llama_index.llms.openai import OpenAI
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.core.retrievers import VectorIndexRetriever
from llama_index.core.query_engine import RetrieverQueryEngine
from llama_index.core.postprocessor import SentenceTransformerRerank
from llama_index.core.vector_stores.types import VectorStoreQueryMode
from qdrant_client import QdrantClient
from typing import Optional, List
import os
import json





from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.llms import ChatMessage, MessageRole
from sentence_transformers import SparseEncoder

import config

#from llama_index.core.agent import FunctionAgent
from llama_index.core.tools import QueryEngineTool

COLLECTION_NAME = "antra_documents_001_project_63"


from llama_index.embeddings.fastembed import FastEmbedEmbedding
from llama_index.embeddings.huggingface import HuggingFaceEmbedding

dense_embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-small-en-v1.5",device="cuda")
sparse_embed_model = SparseEncoder(model_name_or_path="naver/splade-cocondenser-ensembledistil")


os.environ["OPENAI_API_KEY"] = os.getenv('OPENAI_API_KEY')

#Settings.llm = OpenAI(model="gpt-4-turbo", api_key=os.environ["OPENAI_API_KEY"], temperature=0)
Settings.llm = OpenAI(
    model=config.GPT_Model,
    api_key=os.environ["OPENAI_API_KEY"], 
    temperature=0,
    max_tokens=1000 # Set a max output limit, e.g., 1000 tokens
)
Settings.embed_model = dense_embed_model
Settings.sparse_embed_model = sparse_embed_model
Settings.embed_batch_size = 64
Settings.sparse_embed_batch_size = 64

from llama_index.core.indices.query.query_transform.base import (
        #LLMQueryTransform,
        HyDEQueryTransform
        
        )
from llama_index.core.query_engine import TransformQueryEngine
       

hyde = HyDEQueryTransform(include_original=True)
def huggingface_login():
    """Logs into Hugging Face Hub using an API key."""
    login(token=os.getenv('HUGGINGFACE_TOKEN'))
    print("Successfully logged into Hugging Face Hub.")

# Global cache for project-specific indexes

# Custom events for workflow
class QueryEvent(Event):
    """Event to trigger query engine search"""
    query: str

class ResponseEvent(Event):
    """Event containing query engine response"""
    response: str
    source_nodes: Optional[List] = None

class CompletenessCheckEvent(Event):
    """Event for completeness validation"""
    response: str
    is_complete: bool
    missing_aspects: Optional[List[str]] = None
    confidence_score: float = 0.0

class CompleteResponseEvent(Event):
    """Event when response is complete"""
    response: str
    source_nodes: Optional[List] = None

class NeedsRefinementEvent(Event):
    """Event when response needs refinement"""
    response: str
    missing_aspects: List[str]
    source_nodes: Optional[List] = None

class AgentWorkflow(Workflow):
    """
    Custom Agent Workflow with Query Engine and Completeness Checking
    
    Steps:
    1. Receive user query
    2. Query vector store (hybrid search)
    3. Check completeness
    4. Refine via re-query if incomplete (up to max_retries)
    5. Return formatted results
    """
    
    def __init__(self, max_retries: int = 2, **kwargs):
        super().__init__(**kwargs)
        self.query_engine = None
        self.max_retries = max_retries
        self.llm = Settings.llm
        self.qdrant_client = None
        self.collection_name =COLLECTION_NAME
        self.memory = ChatMemoryBuffer.from_defaults(token_limit=2000)
    
    def setup_qdrant_client(
        self, 
        url: str = "http://localhost:6333",
        api_key: Optional[str] = None,
        collection_name: str = COLLECTION_NAME
    ):
        """Initialize Qdrant client"""
        self.collection_name = collection_name
        self.qdrant_client = QdrantClient(
            url=url,
            api_key=api_key
        )
        print(f"✅ Connected to Qdrant at {url}")
    
    def setup_query_engine(
        self,
        enable_hybrid_search: bool = True,
        dense_top_k: int = 30,
        sparse_top_k: int = 30,
        rerank_top_n: int = 6,
        rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    ):
        """
        Initialize query engine with Qdrant vector store
        Uses dense + sparse retrieval with cross-encoder reranking
        """
        if self.qdrant_client is None:
            raise ValueError("Qdrant client not initialized.")
        
        print(f"🔧 Setting up query engine with hybrid search...")
        print(f"   Dense top_k: {dense_top_k}")
        print(f"   Sparse top_k: {sparse_top_k}")
        print(f"   Rerank to: {rerank_top_n}")
        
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
        
        query_mode = VectorStoreQueryMode.HYBRID if enable_hybrid_search else VectorStoreQueryMode.DEFAULT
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


        

        # 2️⃣ Create the HyDE transform (adds semantic richness)
        

       
        
        self.query_engine = RetrieverQueryEngine.from_args(
            retriever=retriever,
            node_postprocessors=[reranker],
            response_mode="compact",
            query_transform=hyde   # ✅ inject here
        )

        
        
        print(f"✅ Query engine configured with hybrid search + reranking")
    
    @step
    async def prepare_query(self, ctx: Context, ev: StartEvent) -> QueryEvent:
        """
        First step: Prepare and validate query
        """
        query = ev.get("query")
        await ctx.store.set("original_query", query)
        # Get memory for context
        memory_messages = self.memory.get()
        memory_str = "\n".join([msg.content for msg in memory_messages]) if memory_messages else ""

        # Step 1: Ask LLM to resolve ambiguous references (e.g., numbers)
        reference_prompt = f"""
You are an expert assistant. Given the following conversation history and the user's latest question, resolve any ambiguous references (such as numbers or pronouns) in the question. If the question refers to a numbered item in the previous list, state clearly what it refers to. If not, just repeat the question.

Conversation history:
{memory_str}

User's latest question:
{query}

Return ONLY the clarified question, no explanation.
"""
        clarified_response = await self.llm.acomplete(reference_prompt)
        clarified_query = str(clarified_response).strip()

        # Step 2: Use clarified query to generate enhanced query for retrieval
        llm_prompt = f"""
You are an expert assistant helping to improve search queries for a retrieval-augmented generation system.
Given the following conversation history and the clarified user question, generate a focused, context-rich query for the retrieval engine that best addresses the user's intent. Use only relevant context from the history, and clarify ambiguous references if needed.

Conversation history:
{memory_str}

Clarified user question:
{clarified_query}

Return ONLY the improved query, no explanation.
"""
        llm_response = await self.llm.acomplete(llm_prompt)
        enhanced_query = str(llm_response).strip()
        print(f"� Enhanced query sent to engine: {enhanced_query}")
        print(f"�📝 Processing query: {query}")
        return QueryEvent(query=enhanced_query)
    
    @step
    async def execute_query(self, ctx: Context, ev: QueryEvent) -> ResponseEvent:
        """
        Second step: Execute query against engine
        """
        if self.query_engine is None:
            raise ValueError("Query engine not initialized.")
        
        print(f"🔍 Searching documents with hybrid search...")
        #response = self.query_engine.query(ev.query)

        hyde_query_engine = TransformQueryEngine(self.query_engine, hyde)
        response = hyde_query_engine.query(ev.query)

        query_bundle = hyde(ev.query)
        hyde_doc = query_bundle.embedding_strs[0]
        print(f"🧪 HyDE transformed query: {hyde_doc}")

        source_nodes = response.source_nodes if hasattr(response, 'source_nodes') and response.source_nodes else []
        print(f"✅ Found relevant information")
        
           

        return ResponseEvent(
            response=str(response),
            source_nodes=source_nodes
        )
    
    @step
    async def check_completeness(self, ctx: Context, ev: ResponseEvent) -> CompleteResponseEvent | NeedsRefinementEvent:
        """
        Third step: Intelligent completeness checking
        """
        original_query = await ctx.store.get("original_query")
        response_text = ev.response
        
        print(f"🧠 Checking answer completeness...")
        
        completeness_prompt = f"""
You are an expert at evaluating answer completeness. Analyze if the following answer fully addresses the query.

Query: {original_query}

Answer: {response_text}

Evaluate based on these criteria:
1. Does it directly answer the main question?
2. Are all parts of a multi-part question addressed?
3. Is sufficient detail provided?
4. Are there obvious gaps or missing information?
5. Is the answer coherent and well-structured?

Respond in this exact JSON format:
{{
    "is_complete": true/false,
    "confidence_score": 0.0-1.0,
    "missing_aspects": ["aspect1", "aspect2"] or [],
    "reasoning": "brief explanation"
}}
"""
        
        llm_response = await self.llm.acomplete(completeness_prompt)
        
        try:
            response_text = str(llm_response).strip()
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0].strip()
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0].strip()
            
            evaluation = json.loads(response_text)
            is_complete = evaluation.get("is_complete", False)
            confidence = evaluation.get("confidence_score", 0.0)
            missing = evaluation.get("missing_aspects", [])
            reasoning = evaluation.get("reasoning", "")
            
            await ctx.store.set("evaluation_reasoning", reasoning)
            await ctx.store.set("response_text", ev.response)
            await ctx.store.set("source_nodes", ev.source_nodes or [])
            
            if is_complete:
                print(f"✅ Answer is complete (confidence: {confidence:.2f})")
                return CompleteResponseEvent(
                    response=ev.response,
                    source_nodes=ev.source_nodes
                )
            else:
                print(f"⚠️ Answer incomplete (confidence: {confidence:.2f})")
                print(f"   Missing: {', '.join(missing)}")
                return NeedsRefinementEvent(
                    response=ev.response,
                    missing_aspects=missing,
                    source_nodes=ev.source_nodes or []
                )
            
        except Exception as e:
            print(f"⚠️ Error parsing completeness check: {e}")
            return CompleteResponseEvent(
                response=ev.response,
                source_nodes=ev.source_nodes
            )
    
    @step
    async def refine_answer(self, ctx: Context, ev: NeedsRefinementEvent) -> ResponseEvent | CompleteResponseEvent:
        """
        Fourth step: Refine via targeted re-query
        """
        retry_count = await ctx.store.get("retry_count", 0)
        
        if retry_count >= self.max_retries:
            print(f"🛑 Max retries ({self.max_retries}) reached. Using current response.")
            response_text = await ctx.store.get("response_text")
            source_nodes = await ctx.store.get("source_nodes")
            return CompleteResponseEvent(response=response_text, source_nodes=source_nodes)
        
        print(f"🔄 Refining via targeted re-query (attempt {retry_count + 1}/{self.max_retries})...")
        await ctx.store.set("retry_count", retry_count + 1)
        
        original_query = await ctx.get("original_query")
        current_response = ev.response
        missing_aspects = ev.missing_aspects or []
        
        # Auto-generate refined query
        refined_query = f"""
Original query: {original_query}

Focus ONLY on these missing aspects: {', '.join(missing_aspects)}

Provide concise, document-based details to fill these gaps. Use hybrid search for precise retrieval.
"""
        
        # Execute re-query
        refined_response_obj = self.query_engine.query(refined_query)
        additional_info = str(refined_response_obj)
        new_source_nodes = refined_response_obj.source_nodes if hasattr(refined_response_obj, 'source_nodes') and refined_response_obj.source_nodes else []
        
        # Merge sources (simplified; dedupe by ID in production)
        existing_sources = await ctx.get("source_nodes", default=[])
        merged_sources = existing_sources + (new_source_nodes or [])
        await ctx.set("source_nodes", merged_sources)
        
        # LLM-merge for coherence
        merge_prompt = f"""
Original response: {current_response}

Additional info on gaps: {additional_info}

Merge into a single, coherent refined response. Expand only on gaps; keep concise and non-repetitive.
"""
        merged_response = await self.llm.acomplete(merge_prompt)
        combined_response = str(merged_response)
        
        print(f"✅ Merged refinement: Added ~{len(additional_info)} chars from new retrieval")
        
        return ResponseEvent(response=combined_response)
    
    @step
    async def format_response(self, ctx: Context, ev: CompleteResponseEvent) -> StopEvent:
        """
        Final step: Format and return response
        """
        original_query = await ctx.get("original_query")
        evaluation_reasoning = await ctx.get("evaluation_reasoning", default="Not evaluated")
        retry_count = await ctx.get("retry_count", default=0)
        
        formatted_response = {
            "query": original_query,
            "answer": ev.response,
            "sources": [],
            "completeness_check": {
                "reasoning": evaluation_reasoning,
                "refinement_attempts": retry_count
            }
        }
        
        if ev.source_nodes:
            for i, node in enumerate(ev.source_nodes):
                formatted_response["sources"].append({
                    "index": i + 1,
                    "score": node.score if hasattr(node, 'score') else None,
                    "text_preview": node.text[:200] + "..." if len(node.text) > 200 else node.text
                })
        
        print(f"📤 Response ready (refined {retry_count} times)")
        
        # Update memory
        self.memory.put(ChatMessage(role=MessageRole.USER, content=original_query))
        self.memory.put(ChatMessage(role=MessageRole.ASSISTANT, content=ev.response))
        
        return StopEvent(result=formatted_response)

async def main():
    """Run the agent workflow with Qdrant hybrid search"""
    workflow = AgentWorkflow(timeout=120, verbose=True, max_retries=2)
    
    workflow.setup_qdrant_client(
        url="http://localhost:6333",
        api_key=None,
        collection_name=COLLECTION_NAME
    )
    
    workflow.setup_query_engine(
        enable_hybrid_search=True,
        dense_top_k=30,
        sparse_top_k=30,
        rerank_top_n=6,
        rerank_model="cross-encoder/ms-marco-MiniLM-L-6-v2"
    )
    
    print("\n" + "="*60)
    print("QDRANT HYBRID SEARCH WORKFLOW WITH COMPLETENESS CHECKING")
    print("="*60 + "\n")
    
    while True:
        try:
            query = input("Ask a question (or 'exit' to quit): ")
            if query.lower() in ['exit', 'quit']:
                break
        except EOFError:
            break
        
        print(f"\n{'='*60}")
        print(f"Query: {query}")
        print('='*60)
        
        result = await workflow.run(query=query)
        
        print(f"\n📊 Answer: {result['answer']}\n")
        completeness = result['completeness_check']
        print(f"🔍 Completeness Check:")
        print(f"   Reasoning: {completeness['reasoning']}")
        print(f"   Refinements: {completeness['refinement_attempts']}\n")
        
        if result['sources']:
            print("📚 Sources (after reranking):")
            for source in result['sources']:
                score_str = f"{source['score']:.3f}" if source['score'] is not None else 'N/A'
                print(f"  - Source {source['index']} (score: {score_str})")
                print(f"    {source['text_preview']}\n")

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())