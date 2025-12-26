"""
Long-Term Memory Utilities

Uses LlamaIndex's native Memory class with VectorMemoryBlock for user-specific,
project-scoped long-term memory storage in Qdrant.
"""

import logging
from typing import Optional
import json
import os
from llama_index.core.memory import Memory, VectorMemoryBlock, FactExtractionMemoryBlock
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.core import Settings
from qdrant_client.http.models import Filter, FieldCondition, MatchValue
from qdrant_client import QdrantClient

import config

logger = logging.getLogger(__name__)

# Qdrant client (shared with document storage)
client = QdrantClient(host=config.QDRANT_HOST, port=config.QDRANT_PORT)

# Directory to store fact files
FACTS_DIR = "memory_store/facts"
os.makedirs(FACTS_DIR, exist_ok=True)

class PersistentFactExtractionMemoryBlock(FactExtractionMemoryBlock):
    """
    Subclass of FactExtractionMemoryBlock that persists derived facts to disk.
    """
    file_path: Optional[str] = None

    def __init__(self, user_id: int, project_id: int, *args, **kwargs):
        # We need to set file_path after super().__init__ or handle it carefully with Pydantic
        super().__init__(*args, **kwargs)
        self.file_path = os.path.join(FACTS_DIR, f"facts_user_{user_id}_project_{project_id}.json")
        self._load_facts()
        
    def _load_facts(self):
        """Load facts from JSON file if exists"""
        try:
            if os.path.exists(self.file_path):
                with open(self.file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        self.facts = data
                        logger.info(f"[MEMORY] Loaded {len(self.facts)} facts from {self.file_path}")
        except Exception as e:
            logger.warning(f"[MEMORY] Failed to load facts: {e}")
            
    def put(self, messages):
        """Override put to save facts after extraction"""
        # Call original put which triggers fact extraction
        super().put(messages)
        # Save updated facts
        self._save_facts()
        
    def _save_facts(self):
        """Save facts to JSON file"""
        try:
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(self.facts, f, indent=2)
            logger.debug(f"[MEMORY] Saved {len(self.facts)} facts to disk")
        except Exception as e:
            logger.warning(f"[MEMORY] Failed to save facts: {e}")

def create_user_memory(user_id: int, project_id: int) -> Memory:
    """
    Create LlamaIndex Memory with short-term + long-term (project-scoped).
    """
    
    if not config.MEMORY_ENABLED:
        logger.info(f"[MEMORY] Long-term memory disabled, using short-term only")
        return Memory(
            chat_history_limit=30,
            token_limit=config.HISTORY_TOKEN_LIMIT
        )
    
    try:
        collection_name = f"{config.MEMORY_COLLECTION_PREFIX}{user_id}"
        
        # Check if collection exists (will be auto-created by store)
        
        # === Memory Blocks ===
        memory_blocks = []
        
        # 1. Fact Extraction Memory Block - Automatically extracts facts
        try:
            # Use our Persistent subclass
            facts_block = PersistentFactExtractionMemoryBlock(
                user_id=user_id,
                project_id=project_id,
                name="user_facts",
                llm=Settings.llm,
                max_facts=20,
                priority=0
            )
            memory_blocks.append(facts_block)
            logger.info("[MEMORY] PersistentFactExtractionMemoryBlock initialized")
        except Exception as e:
            logger.warning(f"[MEMORY] Failed to init FactExtractionMemoryBlock: {e}")
        
        # 2. Vector Memory Block - For conversation history search
        try:
            memory_vector_store = QdrantVectorStore(
                client=client,
                collection_name=collection_name,
                enable_hybrid=True
            )
            
            vector_memory = VectorMemoryBlock(
                name="conversation_history",
                vector_store=memory_vector_store,
                embed_model=Settings.embed_model,
                similarity_top_k=config.MEMORY_RETRIEVAL_TOP_K,
                priority=1
            )
            memory_blocks.append(vector_memory)
            logger.info("[MEMORY] VectorMemoryBlock initialized")
        except Exception as e:
            logger.warning(f"[MEMORY] Failed to init VectorMemoryBlock: {e}")
        
        # Combined memory: short-term + long-term blocks
        memory = Memory.from_defaults(
            session_id=f"user_{user_id}_project_{project_id}",
            memory_blocks=memory_blocks if memory_blocks else None,
            token_limit=config.HISTORY_TOKEN_LIMIT,
            insert_method="system"
        )
        
        return memory
        
    except Exception as e:
        logger.error(f"[MEMORY] Error creating user memory: {e}")
        return Memory(
            token_limit=config.HISTORY_TOKEN_LIMIT
        )

def clear_user_memory(user_id: int, project_id: Optional[int] = None) -> bool:
    """
    Clear user's memory (optionally filtered by project).
    Also clears persistent fact files.
    """
    try:
        collection_name = f"{config.MEMORY_COLLECTION_PREFIX}{user_id}"
        
        # Clear vector memory
        if project_id is not None:
            # Delete only project-specific memories
            client.delete(
                collection_name=collection_name,
                points_selector=Filter(
                    must=[FieldCondition(
                        key="project_id",
                        match=MatchValue(value=project_id)
                    )]
                )
            )
            
            # Clear fact file for this project
            fact_file = os.path.join(FACTS_DIR, f"facts_user_{user_id}_project_{project_id}.json")
            if os.path.exists(fact_file):
                os.remove(fact_file)
                
            logger.info(f"[MEMORY] Cleared memories for user_id={user_id}, project_id={project_id}")
        else:
            # Delete entire collection
            client.delete_collection(collection_name)
            
            # Clear all fact files for this user
            for filename in os.listdir(FACTS_DIR):
                if filename.startswith(f"facts_user_{user_id}_"):
                    os.remove(os.path.join(FACTS_DIR, filename))
                    
            logger.info(f"[MEMORY] Cleared all memories for user_id={user_id}")
        
        return True
        
    except Exception as e:
        logger.error(f"[MEMORY] Error clearing user memory: {e}")
        return False
