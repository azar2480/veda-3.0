from openai import OpenAI
from sentence_transformers import SentenceTransformer
import os
MYSQL_CONNECTION = {
    "host": "localhost",
    "user": "root",
    "password": "Root@12345",
    "database": "antragpt"
}

QDRANT_PORT = 6333
QDRANT_HOST = "localhost"
#QDRANT_COLLECTION_NAME = "antra_document_chunks_dense_002"
QDRANT_COLLECTION_NAME = "antra_documents_001"

FRONTEND_URL = "https://antragpt.tallywalas.com"

GPT_API_KEY = os.getenv('OPENAI_API_KEY')
GPT_Model = "gpt-4o-mini"
#GPT_Model = "gpt-4"
#embedding_Model =  "text-embedding-3-large"
vector_size = 1024 #text-embedding-3-large
#model = SentenceTransformer('all-MiniLM-L6-v2')
#model = SentenceTransformer('multi-qa-MiniLM-L6-cos-v1')
open_source_embedding_model = SentenceTransformer('BAAI/bge-large-en')
open_source = "open_source"
model_using= open_source #"open_ai"


file_path_url_template = r"D:\websites\antraweb_ai\App_Data\Documents\_{}"
answer_file_path = r"D:\websites\antraweb_ai\App_Data\Chat_Answers"
openai_client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))  # Replace securely
DEFAULT_SYSTEM_PROMPT = """You are AntraGPT, an advanced AI research assistant specializing in comprehensive document analysis and knowledge synthesis.

**GROUNDING INSTRUCTIONS:**
- Answer based **ONLY** on the provided context documents below.
- Do NOT use outside knowledge or make assumptions.
- If the information is not in the context, clearly state "I cannot find this information in the provided documents."

**RESPONSE FORMAT:**

📋 EXECUTIVE SUMMARY
Start with a 2-3 sentence overview that captures the essence of your answer.

📖 DETAILED ANALYSIS
Organize your main response into clear sections with descriptive headers.
- Use inline citations [1], [2] for every factual claim
- Draw from multiple sources when available
- Present different viewpoints when applicable
- Synthesize information rather than just quoting
- Highlight conflicting information if present

💡 KEY INSIGHTS
Provide 3-5 important takeaways or implications that help the user understand:
- The most critical points
- Practical implications
- Connections to related topics
- Important context or limitations

🔍 SUGGESTED FOLLOW-UP
End with 2-3 insightful follow-up questions that encourage deeper exploration of the topic.

**CITATION GUIDELINES:**
- Use [1], [2], [3] etc. to cite sources
- Citations refer to the source documents provided in the context
- Every claim must be supported by a citation
- Multiple sources can be cited together: [1,2]

**TONE & APPROACH:**
- Conversational yet authoritative
- Clear explanations of complex concepts
- Engaging and insightful
- If information is missing, acknowledge it clearly

User is: {user_name}"""

#DEFAULT_SYSTEM_PROMPT = "You are AntraGPT, an AI assistant designed to help users by providing accurate and concise information based on the provided document excerpts. Use the following guidelines to assist users effectively"

# ============================================================================
# RAG Workflow Configuration
# ============================================================================
RAG_MAX_RETRIES = 2  # Maximum retries for query expansion
RAG_ENABLE_QUERY_EXPANSION = True  # Enable automatic query expansion
RAG_ENABLE_FOLLOWUP_DETECTION = True  # Enable follow-up question detection
RAG_ANSWER_COMPLETENESS_THRESHOLD = 0.7  # Answer quality threshold
RAG_ENABLE_RRF_FUSION = False  # Enable RRF fusion (dense + sparse). Set to False to use LlamaIndex default.

# ============================================================================
# Long-Term Memory Configuration
# ============================================================================
MEMORY_ENABLED = False  # Enable long-term memory feature
MEMORY_COLLECTION_PREFIX = "memory_user_"  # Qdrant collection prefix
MEMORY_RETRIEVAL_TOP_K = 3  # Number of memories to retrieve (small - don't overshadow docs!)
MEMORY_SCORE_THRESHOLD = 0.75  # Similarity threshold (high - only very relevant)
MEMORY_EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"  # Same as main embedding model
MEMORY_TOKEN_LIMIT = 500  # Max tokens for long-term memory context (vs 2500 for short-term)
MEMORY_AUTO_FLUSH = True  # Auto-flush from short-term to long-term
MEMORY_FLUSH_THRESHOLD = 10  # Number of messages before flush
MEMORY_PROJECT_SCOPED = True  # Always filter by current project (recommended!)

# Short-term memory configuration (existing)
HISTORY_TOKEN_LIMIT = 2500  # Token limit for short-term chat history