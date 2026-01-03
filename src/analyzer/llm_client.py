"""LLM client using llama.cpp Python bindings."""

import logging
from pathlib import Path
from typing import Optional

from llama_cpp import Llama

logger = logging.getLogger(__name__)


class LLMClient:
    """Client for local LLM inference using llama.cpp."""

    def __init__(
        self,
        model_path: str,
        temperature: float = 0.3,
        max_tokens: int = 300,
        n_ctx: int = 2048,
        n_threads: int = 4,
    ):
        """
        Initialize LLM client.

        Args:
            model_path: Path to GGUF model file
            temperature: Sampling temperature (0.0 to 1.0)
            max_tokens: Maximum tokens to generate
            n_ctx: Context window size
            n_threads: Number of CPU threads to use
        """
        self.model_path = model_path
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.n_ctx = n_ctx
        self.n_threads = n_threads
        self.llm: Optional[Llama] = None

        self._load_model()

    def _load_model(self) -> None:
        """Load the LLM model."""
        model_file = Path(self.model_path)

        if not model_file.exists():
            raise FileNotFoundError(
                f"Model file not found: {self.model_path}\n"
                f"Please download a GGUF model file. Recommended:\n"
                f"  - llama-2-7b-chat.Q4_K_M.gguf\n"
                f"  - mistral-7b-instruct-v0.2.Q4_K_M.gguf\n"
                f"Download from: https://huggingface.co/TheBloke"
            )

        try:
            logger.info(f"Loading LLM model from {self.model_path}...")
            self.llm = Llama(
                model_path=self.model_path,
                n_ctx=self.n_ctx,
                n_threads=self.n_threads,
                verbose=False,
            )
            logger.info("LLM model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load LLM model: {e}")
            raise

    def generate(self, prompt: str) -> str:
        """
        Generate text from prompt.

        Args:
            prompt: Input prompt

        Returns:
            Generated text
        """
        if not self.llm:
            raise RuntimeError("LLM model not loaded")

        try:
            logger.debug(f"Generating response for prompt (length: {len(prompt)} chars)")

            response = self.llm(
                prompt,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                stop=["</s>", "Human:", "User:"],  # Stop sequences
                echo=False,
            )

            # Extract generated text
            generated_text = response["choices"][0]["text"].strip()
            logger.debug(f"Generated response (length: {len(generated_text)} chars)")

            return generated_text

        except Exception as e:
            logger.error(f"Error generating LLM response: {e}", exc_info=True)
            raise

    def close(self) -> None:
        """Release model resources."""
        if self.llm:
            del self.llm
            self.llm = None
            logger.info("LLM model resources released")
