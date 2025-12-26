
import asyncio
import os
import logging
from llama_index.core import Settings
from llama_index.llms.openai import OpenAI
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core.llms import ChatMessage
import sys

# Add current directory to path
sys.path.append(os.getcwd())

import config
from memory_utils import create_user_memory

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_memory_extraction():
    # Setup Settings (mimic llama_service.py)
    os.environ["OPENAI_API_KEY"] = config.GPT_API_KEY
    Settings.llm = OpenAI(model=config.GPT_Model, api_key=os.environ["OPENAI_API_KEY"])
    Settings.embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-small-en-v1.5")
    
    user_id = 1
    project_id = 72
    
    print(f"--- Testing Memory Creation for user={user_id}, project={project_id} ---")
    memory = create_user_memory(user_id, project_id)
    
    # Simulate a conversation where the user shares information
    messages = [
        ChatMessage(role="user", content="Hi, my name is Admin and I am a software engineer."),
        ChatMessage(role="assistant", content="Hello Admin! Nice to meet you. How can I help you today?")
    ]
    
    print("\n--- Putting messages into memory ---")
    memory.put(messages[0])
    memory.put(messages[1])
    
    # Wait a bit for async tasks if any
    await asyncio.sleep(2)
    
    # Check if facts were extracted
    facts_file = f"memory_store/facts/facts_user_{user_id}_project_{project_id}.json"
    if os.path.exists(facts_file):
        with open(facts_file, "r") as f:
            print(f"\n--- Extracted Facts from {facts_file} ---")
            print(f.read())
    else:
        print(f"\n--- Facts file NOT found: {facts_file} ---")
        
    # Test retrieval
    print("\n--- Testing Retrieval (Meta Question) ---")
    results = memory.get("what do you know about me?")
    for msg in results:
        print(f"Retrieved: {msg.role}: {msg.content}")

if __name__ == "__main__":
    asyncio.run(test_memory_extraction())
