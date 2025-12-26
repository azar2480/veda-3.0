import textwrap
from llama_index.core import Settings

class LISummary:
    def __init__(self, 
                 min_chars=1000, max_chars=1500, 
                 chunk_size=5000, chunk_target=700):
        self.min_chars = min_chars
        self.max_chars = max_chars
        self.chunk_size = chunk_size
        self.chunk_target = chunk_target

    def _chunk_text(self, text: str) -> list[str]:
        """Split text into manageable chunks by character length."""
        return textwrap.wrap(text, self.chunk_size)

    def _summarize_text(self, text: str, 
                        min_chars: int = None, 
                        max_chars: int = None) -> str:
        """Summarize text into a target character range using GPT."""
        if min_chars is None:
            min_chars = self.chunk_target - 100
        if max_chars is None:
            max_chars = self.chunk_target

        summary_prompt = (
            f"Summarize the following text in {min_chars}–{max_chars} characters. "
            f"Focus on key ideas, essential details, and clarity. "
            f"Avoid repetition and filler:\n\n{text}"
        )
        response = Settings.llm.complete(
            prompt=summary_prompt,
            max_tokens=max_chars // 2
        )
        return str(response).strip()

    def summarize(self, text: str) -> str:
        """
        Generate a recursive summary that lands between min_chars and max_chars.
        """
        # Step 1: Chunk if too large
        if len(text) > self.chunk_size:
            print(f"[LISummary] Splitting large text ({len(text)} chars) into chunks...")
            chunks = self._chunk_text(text)
            chunk_summaries = [self._summarize_text(c) for c in chunks]
            text = "\n".join(chunk_summaries)
            print(f"[LISummary] Combined chunk summaries length: {len(text)} chars")

        # Step 2: Recursively shorten if way over max size
        while len(text) > self.max_chars * 2:
            print(f"[LISummary] Current summary length: {len(text)} chars, summarizing further...")
            text = self._summarize_text(text)

        # Step 3: Final adjustment into target range
        if len(text) < self.min_chars or len(text) > self.max_chars:
            print(f"[LISummary] Adjusting to {self.min_chars}-{self.max_chars} chars (current {len(text)} chars)")
            text = self._summarize_text(text, min_chars=self.min_chars, max_chars=self.max_chars)

        print(f"[LISummary] Final summary length: {len(text)} chars")
        return text

# Example usage
# summarizer = LISummary(model="gpt-4.0-mini")
# final_summary = summarizer.summarize(document_text)
# print(f"[LISummary] Final summary length: {len(final_summary)} chars")
