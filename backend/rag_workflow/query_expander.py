"""
Query Expander

Expands queries when initial retrieval doesn't yield good results.
"""

import logging
from llama_index.core import Settings

import config

logger = logging.getLogger(__name__)


class QueryExpander:
    """Expands and reformulates queries for better retrieval."""
    
    def __init__(self, llm=None):
        self.llm = llm or Settings.llm
    
    async def   expand_query(self, original_query: str, previous_answer: str = None, retry_count: int = 0) -> str:
        """
        Expand query to be more specific and retrieval-friendly.
        
        Args:
            original_query: Original user question
            previous_answer: Previous answer that was incomplete (if any)
            retry_count: Current retry attempt number
            
        Returns:
            Expanded query string
        """
        
        if not config.RAG_ENABLE_QUERY_EXPANSION:
            return original_query
        
        try:
            # Build expansion prompt based on retry count
            if retry_count == 0:
                # First retry: Add more context and specificity
                prompt = f"""Expand this question to be more specific and detailed for better document search.
Add relevant context, clarify ambiguous terms, and make it more concrete.

Do not include the organization name 'Antraweb' or 'Antraweb Technologies' or similar variants in the expanded question, as the documents are already contextualized to the organization and including it may affect retrieval accuracy with dense embeddings.

Original Question: {original_query}

Expanded Question (be specific and detailed):"""
            
            else:
                # Second retry: Try completely different angle
                prompt = f"""The previous question didn't find good results. Rephrase it completely differently.
Try alternative terminology, break it into parts, or ask from a different angle.

Do not include the organization name 'Antraweb' or 'Antraweb Technologies' or similar variants in the rephrased question, as the documents are already contextualized to the organization and including it may affect retrieval accuracy with dense embeddings.

Original Question: {original_query}
Previous Answer: {previous_answer if previous_answer else 'No relevant information found'}

Rephrased Question (try different approach):"""
            
            response = await self.llm.acomplete(prompt)
            expanded = response.text.strip()
            
            # Basic validation
            if len(expanded) < 5:
                logger.warning(f"[EXPANDER] Expanded query too short, using original")
                return original_query
            
            if len(expanded) > 500:
                logger.warning(f"[EXPANDER] Expanded query too long, truncating")
                expanded = expanded[:500]
            
            logger.info(f"[EXPANDER] Retry {retry_count}: '{original_query}' -> '{expanded}'")
            return expanded
            
        except Exception as e:
            logger.error(f"[EXPANDER] Error expanding query: {e}")
            return original_query
    
    async def expand_with_examples(self, original_query: str) -> list[str]:
        """
        Generate multiple query variations for multi-query retrieval.
        
        Args:
            original_query: Original question
            
        Returns:
            List of query variations
        """
        
        try:
            prompt = f"""Generate 2 alternative phrasings of this question that mean the same thing.
Use different words and structures but maintain the same meaning.

Do not include the organization name 'Antraweb' or 'Antraweb Technologies' or similar variants in the alternative phrasings, as the documents are already contextualized to the organization and including it may affect retrieval accuracy with dense embeddings.

Original: {original_query}

Alternative 1:
Alternative 2:"""

            response = await self.llm.acomplete(prompt)
            
            # Parse alternatives
            lines = [line.strip() for line in response.text.split('\n') if line.strip()]
            alternatives = []
            
            for line in lines:
                # Remove "Alternative N:" prefix if present
                clean = line.split(':', 1)[-1].strip()
                if len(clean) > 5:
                    alternatives.append(clean)
            
            # Always include original
            queries = [original_query] + alternatives[:2]
            
            logger.info(f"[EXPANDER] Generated {len(queries)} query variations")
            return queries
            
        except Exception as e:
            logger.error(f"[EXPANDER] Error generating variations: {e}")
            return [original_query]
