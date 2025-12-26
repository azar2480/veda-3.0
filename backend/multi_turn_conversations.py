from openai.types.chat import ChatCompletionMessageParam, ChatCompletionSystemMessageParam, \
    ChatCompletionUserMessageParam, ChatCompletionAssistantMessageParam

import chunk_operations
import config
from config import openai_client
import  database as db
def get_context_with_history(entry_id: int, top: int, agent_prompt: str, reranked_results, semantic_query: str):
    chat_history = []
    print(1)
    chat_history.append(ChatCompletionSystemMessageParam(role="system", content=agent_prompt))
    print(2)
    entries = db.fetch_curr_entry_chat_history(entry_id, top)
    print(3)
    combined_context = chunk_operations.format_chunks_for_gpt(reranked_results, entries )
    print(4)
    for entry in entries.values():  # ✅ Use .values() to access the actual entry dicts
        chat_history.append(ChatCompletionUserMessageParam(
            role="user",
            content=f"""Context:\n{entry["combine_chunks"]}\nQuery: {entry["query_text"]}"""
        ))
        chat_history.append(ChatCompletionAssistantMessageParam(
            role="assistant",
            content=entry["response"]
        ))

    chat_history.append(ChatCompletionUserMessageParam(
        role="user",
        content=f"Context:\n{combined_context}\nQuery: {semantic_query}"
    ))
    print(5)
    #print(f"chat_history = {chat_history}")
    return chat_history

