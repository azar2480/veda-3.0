"""
RAG Workflow Evaluators

Contains classes for:
- Follow-up detection
- Answer quality evaluation
"""

import logging
import re
from typing import List
from llama_index.core.llms import ChatMessage, MessageRole
from llama_index.core import Settings

import config

logger = logging.getLogger(__name__)


class FollowUpDetector:
    """Detects if a question is a follow-up to previous conversation."""
    
    def __init__(self, llm=None):
        self.llm = llm or Settings.llm
    
    async def is_followup(self, question: str, chat_history: List[ChatMessage], system_context: str = "") -> bool:
        """
        Determine if question is a follow-up based on chat history.
        
        Args:
            question: Current user question
            chat_history: List of previous ChatMessage objects
            system_context: Optional system prompt context for persona-aware detection
            
        Returns:
            True if follow-up, False if standalone
        """
        
        if not config.RAG_ENABLE_FOLLOWUP_DETECTION:
            return False
        
        # No history = not a follow-up
        if not chat_history or len(chat_history) == 0:
            return False
        
        # Quick heuristic check first (pronouns, references)
        if self._has_followup_indicators(question):
            logger.info(f"[FOLLOWUP] Detected via heuristics: '{question}'")
            return True
        
        # LLM-based detection for ambiguous cases
        try:
            history_str = self._format_history(chat_history[-6:])  # Last 3 turns
            
            prompt = f"""Given the conversation history and new question, determine if this is a follow-up question.

A follow-up question:
- References previous topics without re-stating them
- Uses pronouns (it, that, them, they) referring to earlier discussion
- Asks for clarification or expansion on previous topics
- Continues a line of questioning

Conversation History:
{history_str}

New Question: {question}

Is this a follow-up question? Answer ONLY 'YES' or 'NO'."""

            response = await self.llm.acomplete(prompt)
            result = "YES" in response.text.upper()
            
            logger.info(f"[FOLLOWUP] LLM detection result: {result} for '{question}'")
            return result
            
        except Exception as e:
            logger.error(f"[FOLLOWUP] Error in detection: {e}")
            # Fallback to heuristic
            return self._has_followup_indicators(question)
    
    def _has_followup_indicators(self, question: str) -> bool:
        """Quick heuristic check for follow-up indicators."""
        question_lower = question.lower()
        
        # Check for pronouns and references
        followup_patterns = [
            r'\bit\b', r'\bthat\b', r'\bthis\b', r'\bthey\b', r'\bthem\b',
            r'\bhe\b', r'\bshe\b', r'\bhis\b', r'\bher\b',
            r'^what about', r'^how about', r'^and ', r'^also',
            r'^can i', r'^do i', r'^should i',
            r'\bmore\b', r'\bagain\b', r'\btoo\b', r'\balso\b'
        ]
        
        for pattern in followup_patterns:
            if re.search(pattern, question_lower):
                return True
        
        # Very short questions often need context
        if len(question.split()) <= 3:
            return True
        
        return False
    
    def _format_history(self, messages: List[ChatMessage]) -> str:
        """Format chat history for prompt."""
        formatted = []
        for msg in messages:
            role = "User" if msg.role == MessageRole.USER else "Assistant"
            # Truncate long messages
            content = msg.content[:200] + "..." if len(msg.content) > 200 else msg.content
            formatted.append(f"{role}: {content}")
        return "\n".join(formatted)
    
    async def condense_question(self, question: str, chat_history: List[ChatMessage]) -> str:
        """
        Condense follow-up question with context to make it standalone.
        
        Args:
            question: Follow-up question
            chat_history: Previous conversation
            
        Returns:
            Standalone condensed question
        """
        
        if not chat_history or len(chat_history) == 0:
            return question
        
        try:
            history_str = self._format_history(chat_history[-6:])
            
            prompt = f"""Given the conversation history and a follow-up question, rewrite the question to be standalone.
Include all necessary context from the history so the question can be understood without it.

DO NOT answer the question, just rewrite it to be clear and standalone.
When formulating the standalone question, do not include the organization name 'Antraweb' or 'Antraweb Technologies' or similar variants, as the documents are already contextualized to the organization and including it may affect retrieval accuracy with dense embeddings.

Conversation History:
{history_str}

Follow-Up Question: {question}

Standalone Question:"""

            response = await self.llm.acomplete(prompt)
            condensed = response.text.strip()
            
            # Basic validation
            if len(condensed) < 5 or len(condensed) > 500:
                logger.warning(f"[FOLLOWUP] Condensed question seems invalid, using original")
                return question
            
            logger.info(f"[FOLLOWUP] Condensed: '{question}' -> '{condensed}'")
            return condensed
            
        except Exception as e:
            logger.error(f"[FOLLOWUP] Error condensing question: {e}")
            return question


class AnswerQualityEvaluator:
    """Evaluates if an answer adequately addresses the question."""
    
    def __init__(self, llm=None):
        self.llm = llm or Settings.llm
    
    async def is_complete(self, question: str, answer: str, threshold: float = None) -> bool:
        """
        Evaluate if answer is complete and addresses the question.
        
        Args:
            question: Original question
            answer: Generated answer
            threshold: Quality threshold (0-1)
            
        Returns:
            True if answer is adequate, False if needs expansion
        """
        
        threshold = threshold or config.RAG_ANSWER_COMPLETENESS_THRESHOLD
        
        # Quick checks first
        if self._is_obviously_incomplete(answer):
            logger.info(f"[QUALITY] Answer obviously incomplete")
            return False
        
        if self._is_obviously_complete(answer):
            logger.info(f"[QUALITY] Answer obviously complete")
            return True
        
        # LLM-based evaluation
        try:
            prompt = f"""Evaluate if the answer adequately addresses the question.

Question: {question}

Answer: {answer}

Does the answer:
1. Directly address the question asked?
2. Provide specific, relevant information?
3. Seem complete (not cut off or missing key parts)?

Answer ONLY 'YES' if the answer is adequate, or 'NO' if it needs improvement."""

            response = await self.llm.acomplete(prompt)
            result = "YES" in response.text.upper()
            
            logger.info(f"[QUALITY] Evaluation result: {result}")
            return result
            
        except Exception as e:
            logger.error(f"[QUALITY] Error in evaluation: {e}")
            # Conservative: assume complete to avoid infinite retries
            return True
    
    def _is_obviously_incomplete(self, answer: str) -> bool:
        """Quick check for obviously incomplete answers."""
        answer_lower = answer.lower()
        
        # Check for explicit "not found" messages
        incomplete_indicators = [
            "i could not find", "i don't have", "i cannot find",
            "no information", "not available", "i'm unable to",
            "i don't know", "unclear", "insufficient information"
        ]
        
        for indicator in incomplete_indicators:
            if indicator in answer_lower:
                return True
        
        # Very short answers (< 20 words) might be incomplete
        if len(answer.split()) < 20:
            return True
        
        return False
    
    def _is_obviously_complete(self, answer: str) -> bool:
        """Quick check for obviously complete answers."""
        
        # Has good length
        word_count = len(answer.split())
        if word_count < 30:
            return False
        
        # Has multiple sentences
        sentence_count = len([s for s in answer.split('.') if s.strip()])
        if sentence_count < 2:
            return False
        
        # Has source citations (indicates grounding in documents)
        if '[1]' in answer or '[2]' in answer or 'source' in answer.lower():
            return True
        
        return word_count >= 50  # Decent length answer
