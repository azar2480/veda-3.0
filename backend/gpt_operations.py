import re
from datetime import datetime
import  logger

import openai
from openai import OpenAI
from openai.types.chat import ChatCompletionMessageParam, ChatCompletionSystemMessageParam, \
    ChatCompletionUserMessageParam, ChatCompletion
from tabulate import tabulate

import config
import multi_turn_conversations
from Models.models import SearchResponse
from chunk_operations import format_chunks_for_gpt

openai_client = OpenAI(api_key=config.GPT_API_KEY)  # Replace securely


def system_message(content: str):
    return ChatCompletionSystemMessageParam(
        content=content,
        role="system"
    )

def user_message(content: str):
    return ChatCompletionUserMessageParam(
        content=content,
        role="user"
    )

from openai.types.chat import ChatCompletionMessageParam

def get_expanded_query_and_title(user_query, doc_description):

    chat_messages: list[ChatCompletionMessageParam] = [
        system_message(

            """
            
            You are an assistant that rewrites user queries to be clear, specific, and semantically aligned with relevant documents. 
            Your goal is to preserve the user’s intent while expanding the query to include all essential terms explicitly mentioned or reasonably implied by the user, without introducing unrelated concepts.
        
            Instructions:
            1. Rewrite the user query using professional grammar, expanding it only with concepts that are standard, directly relevant, or clearly implied.
            2. Do NOT include topics or keywords that were not mentioned or reasonably inferred from the user’s input, even if they are commonly associated.
            3. On the second line, generate a concise, professional chat title (no extra formatting or labels).            
            
            Output format:
            - Line 1: Expanded version of the user’s query, professionally reworded and semantically optimized.
            - Line 2: Professional chat title
            """
            # "You are an assistant that helps rewrite user queries to make them more clear, specific, "
            # "and semantically aligned with relevant documents. Use professional grammar and include keywords or phrases "
            # "related to the provided user description to optimize the query for vector-based search.\n\n"
            # "Instructions:\n"
            # "1. Rewrite the user query in an expanded form that is contextually must matched by the user description.\n"
            # "2. On the second line, generate a short, professional chat title.\n\n"
            # "Always output:\n"
            # "- Line 1: Expanded query\n"
            # "- Line 2: Chat Title (no extra text)"
        ),
        user_message(f"Query: {user_query} : Description: {doc_description}")
    ]

    # Call OpenAI
    completion = openai_client.chat.completions.create(
        model=config.GPT_Model,
        messages=chat_messages,
        temperature=0.5,
        max_tokens=300,
        n=1,
    )

    # ✅ Use dot notation for SDK v1+
    content = completion.choices[0].message.content.strip()
    lines = content.split("\n")

    if len(lines) >= 2:
        question = "\n".join(lines[:-1]).strip()
        title = lines[-1].strip()
    else:
        question = content
        title = content

    usage = completion.usage

    return SearchResponse(
        FineTuneQuery=question,
        query=user_query,
        chatSessionName=title,
        queryTokens=usage.total_tokens,
        QueryCompletionTokens = usage.completion_tokens,
        QueryPromptTokens= usage.prompt_tokens_tokens
    )



def fine_tune_answer(entry_id, reranked_results, semantic_query:str, results:list, analysis_summary:list, agent_prompt:str):
    print("fine_tune_answer called")
    #logger.print_start_time("fine_tune_answer")
    #print(f"agent_prompt ={agent_prompt}")
    #print(f"combined_context ={combined_context}")
    #print(f"semantic_query ={semantic_query}")
    # Prepare messages for GPT
    # chat_messages: list[ChatCompletionMessageParam] = [
    #     system_message(agent_prompt),
    #     user_message(f"Context:\n{combined_context}.\nQuery : {semantic_query}")
    # ]
    chat_messages = []
    if not reranked_results:
        print("with history sent")
        chat_messages = multi_turn_conversations.get_context_with_history(entry_id, 5, agent_prompt, reranked_results, semantic_query)
        print ("History Done")
    else:
        print("No history")
        combine_result = format_chunks_for_gpt(reranked_results, [] )
        chat_messages: list[ChatCompletionMessageParam] = [
            system_message(agent_prompt),
            user_message(f"Context:\n{combine_result}.\nQuery : {semantic_query}")
        ]
    #print(f"chat_messages = {chat_messages}")
    # Call OpenAI
    completion = openai_client.chat.completions.create(
        model=config.GPT_Model,
        messages=chat_messages,
        temperature=0.5
    )

    # Your GPT response
    gpt_response = completion.choices[0].message.content
    usage = completion.usage
    avg_score = 0
    if results:
        avg_score = calculate_avg_score(results)
    #logger.print_end_time("fine_tune_answer")
    print(f"analysis_summary {analysis_summary}")
    return SearchResponse(
        ResponseScore=avg_score,
        Response=gpt_response,
        answerTokens= usage.total_tokens,
        AnswerPromptTokens=usage.prompt_tokens,
        AnswerCompletionTokens=usage.completion_tokens,
        AnalysisSummary = ''.join(analysis_summary)
    )


def calculate_total_token(completion:ChatCompletion):
    logger.print_start_time("calculate_total_token")
    # calculate cost
    usage = completion.usage
    prompt_tokens = usage.prompt_tokens
    print(f"prompt_tokens = {prompt_tokens}")
    completion_tokens = usage.completion_tokens
    print(f"completion_tokens = {completion_tokens}")
    total_tokens = usage.total_tokens
    print(f"total token = {total_tokens}")
    logger.print_end_time("calculate_total_token")
    return  total_tokens


def calculate_avg_score(results:list):
    logger.print_start_time("calculate_avg_score")
    total_results: int = 0
    total_score: float = 0
    avg_score: float = 0

    for point, score in results:
        total_results += 1
        total_score += round(score, 4)
    logger.print_end_time("calculate_avg_score")
    return total_score / total_results

