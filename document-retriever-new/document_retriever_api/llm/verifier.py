import json
import threading
from typing import Dict, Any, Optional
from document_retriever_api.llm.prompt_loader import PromptLoader
from document_retriever_api.llm.llm_factory import LLMFactory
from document_retriever_api.core.config import settings

from document_retriever_api.core.logging import get_logger
import re

# Set up logging
logger = get_logger(__name__)

_prompt_loader_local = threading.local()

class VerificationResult:
    """Result of verification process with structured output."""
    def __init__(self, is_grounded: bool, reasoning: str, verdict: str, confidence_score: int):
        self.is_grounded = is_grounded
        self.reasoning = reasoning
        self.verdict = verdict
        self.confidence_score = confidence_score
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "is_grounded": self.is_grounded,
            "reasoning": self.reasoning,
            "verdict": self.verdict,
            "confidence_score": self.confidence_score
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'VerificationResult':
        """Create from dictionary representation."""
        return cls(
            is_grounded=data.get("is_grounded", False),
            reasoning=data.get("reasoning", ""),
            verdict=data.get("verdict", "NOT_SUPPORTED"),
            confidence_score=data.get("confidence_score", 0)
        )

class Verifier:
    """
    Verifies if a generated answer is grounded in the provided context using LLMFactory.
    """
    def __init__(self, llm_factory: LLMFactory = LLMFactory(), llm_model: str = 'gemini-2.0-flash-lite'):
        self.llm_factory = llm_factory
        self.llm_model = llm_model
        self.prompt_name = "verifier"
        logger.info(f"Initialized Verifier with model '{self.llm_model}'.")

    def _get_client(self):
        """Get client from LLMFactory."""
        return self.llm_factory.create_default_client()

    def _get_prompt_loader(self) -> PromptLoader:
        """Get thread-local prompt loader."""
        if not hasattr(_prompt_loader_local, 'loader'):
            _prompt_loader_local.loader = PromptLoader(settings.prompt_dir)
        return _prompt_loader_local.loader

    def _generate_verification(self, query: str, context: str, answer: str) -> VerificationResult:
        """Generates verification result using structured prompt."""
        try:
            client = self._get_client()
            
            # Truncate context to avoid huge prompts (keep first 4000 chars)
            truncated_context = context[:4000]
            
            full_prompt = self._get_prompt_loader().format_prompt(
                self.prompt_name, 
                query=query, 
                context=truncated_context, 
                answer=answer
            )
            schema = self._get_prompt_loader().get_output_schema(self.prompt_name)
            
            response = LLMFactory.generate_text(
                prompt=full_prompt,
                client=client,
                model=self.llm_model,
                temperature=0.0,
            )
            
            # Clean the response
            cleaned_response = response.strip()
            
            # Remove any chain-of-thought markers
            cleaned_response = re.sub(r'<think[^>]*>.*?</think>', '', cleaned_response, flags=re.IGNORECASE | re.DOTALL)
            cleaned_response = re.sub(r'<assistant[^>]*>|</assistant>', '', cleaned_response, flags=re.IGNORECASE)
            
            # Extract JSON from response if it's wrapped in other text
            json_match = re.search(r'\{.*\}', cleaned_response, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
            else:
                json_str = cleaned_response
            
            # Parse JSON response
            try:
                data = json.loads(json_str)
                return VerificationResult.from_dict(data)
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON response: {e}")
                logger.error(f"Raw response: {json_str}")
                return VerificationResult(
                    is_grounded=False,
                    reasoning="Failed to parse verification response",
                    verdict="NOT_SUPPORTED",
                    confidence_score=0
                )

        except Exception as e:
            logger.error(f"LLM invocation failed during verification: {e}", exc_info=True)
            return VerificationResult(
                is_grounded=False,
                reasoning=f"Verification failed: {str(e)}",
                verdict="NOT_SUPPORTED",
                confidence_score=0
            )

    def verify(self, query: str, context: str, answer: str) -> VerificationResult:
        """
        Verify if the answer is grounded in the provided context.
        
        Args:
            query: The original query
            context: The context to verify against
            answer: The answer to verify
            
        Returns:
            VerificationResult with verification details
        """
        if not query or not context or not answer:
            logger.warning("Empty query, context, or answer provided for verification")
            return VerificationResult(
                is_grounded=False,
                reasoning="Empty input provided",
                verdict="NOT_SUPPORTED",
                confidence_score=0
            )
        
        logger.info(f"Verifying answer against context (query length: {len(query)}, context length: {len(context)}, answer length: {len(answer)})")
        
        return self._generate_verification(query, context, answer)

    # --- Async wrapper for backward compatibility ------------------------------------------------
    async def verify_async(self, query: str, context: str, answer: str) -> VerificationResult:
        """Async variant for backward compatibility - delegates to synchronous verify method."""
        return self.verify(query, context, answer)
