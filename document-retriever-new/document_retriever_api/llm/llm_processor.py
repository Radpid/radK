import json
import threading
import re
from typing import Dict, Any, Optional, Union, Type, List
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from document_retriever_api.llm.prompt_loader import PromptLoader
from document_retriever_api.llm.llm_factory import LLMFactory
from document_retriever_api.core.config import settings
from document_retriever_api.core.logging import get_logger

logger = get_logger(__name__)

# Thread-local storage for prompt loader
_prompt_loader_local = threading.local()


class LLMProcessor:
    """
    General-purpose LLM processor that can handle both structured and unstructured outputs.
    Thread-safe for parallel execution and batch processing.
    """
    
    def __init__(
        self, 
        llm_factory: Optional[LLMFactory] = None,
        default_model: str = 'gemini-2.0-flash-lite',
        default_temperature: float = 0.0,
        max_workers: int = 10
    ):
        """
        Initialize the LLM processor.
        
        Args:
            llm_factory: LLMFactory instance (creates default if None)
            default_model: Default model to use
            default_temperature: Default temperature for generation
            max_workers: Maximum number of parallel workers
        """
        self.llm_factory = llm_factory or LLMFactory()
        self.default_model = default_model
        self.default_temperature = default_temperature
        self.max_workers = max_workers
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        
        logger.info(f"Initialized LLMProcessor with model '{self.default_model}' and {max_workers} workers")

    def _get_client(self):
        """Get client from LLMFactory."""
        return self.llm_factory.create_default_client()

    def _get_prompt_loader(self) -> PromptLoader:
        """Get thread-local prompt loader."""
        if not hasattr(_prompt_loader_local, 'loader'):
            _prompt_loader_local.loader = PromptLoader(settings.prompt_dir)
        return _prompt_loader_local.loader

    def _clean_response(self, response: str) -> str:
        """Clean response by removing common LLM artifacts."""
        if not response:
            return ""
        
        # Remove chain-of-thought markers
        cleaned = re.sub(r'<think[^>]*>.*?</think>', '', response, flags=re.IGNORECASE | re.DOTALL)
        cleaned = re.sub(r'<assistant[^>]*>|</assistant>', '', cleaned, flags=re.IGNORECASE)
        
        return cleaned.strip()

    def _extract_json(self, response: str) -> Optional[str]:
        """Extract JSON from response if it's wrapped in other text."""
        if not response:
            return None
        
        # Look for JSON object in the response
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            return json_match.group(0)
        return None

    def process_single(
        self,
        prompt_name: str,
        prompt_args: Dict[str, Any],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_output_tokens: Optional[int] = None,
        structured_output: bool = False,
        output_schema: Optional[Union[Type, List[Type]]] = None,
        **kwargs
    ) -> Union[str, Dict[str, Any], Any]:
        """
        Process a single prompt with optional structured output.
        
        Args:
            prompt_name: Name of the prompt to use
            prompt_args: Arguments to format the prompt with
            model: Model to use (defaults to instance default)
            temperature: Generation temperature (defaults to instance default)
            max_output_tokens: Maximum output tokens
            structured_output: Whether to expect structured output
            output_schema: Pydantic schema for structured output
            **kwargs: Additional parameters for LLM generation
            
        Returns:
            Generated content (string or structured data)
        """
        try:
            # Get parameters with defaults
            final_model = model or self.default_model
            final_temperature = temperature if temperature is not None else self.default_temperature
            
            # Get prompt loader and format prompt
            prompt_loader = self._get_prompt_loader()
            prompt_info = prompt_loader.get_prompt(prompt_name)
            
            if not prompt_info:
                raise ValueError(f"Prompt '{prompt_name}' not found")
            
            # Check if prompt supports structured output
            if structured_output and not prompt_info.get("structured_output", False):
                logger.warning(f"Prompt '{prompt_name}' doesn't have structured_output enabled")
            
            # Format the prompt
            formatted_prompt = prompt_loader.format_prompt(prompt_name, **prompt_args)
            
            # Get output schema if not provided
            if structured_output and not output_schema:
                output_schema = prompt_loader.get_output_schema(prompt_name)
            
            # Get client and generate content
            client = self._get_client()
            
            if structured_output and output_schema:
                # Use structured generation
                response = LLMFactory.generate_content(
                    client=client,
                    model=final_model,
                    contents=formatted_prompt,
                    schema=output_schema,
                    temperature=final_temperature,
                    max_output_tokens=max_output_tokens,
                    **kwargs
                )
                return response
            else:
                # Use text generation
                response = LLMFactory.generate_content(
                    client=client,
                    model=final_model,
                    contents=formatted_prompt,
                    schema=None,
                    temperature=final_temperature,
                    max_output_tokens=max_output_tokens,
                    **kwargs
                )
                
                # Clean the response
                cleaned_response = self._clean_response(response)
                return cleaned_response
                
        except Exception as e:
            logger.error(f"Failed to process prompt '{prompt_name}': {e}", exc_info=True)
            raise

    def process_batch(
        self,
        tasks: List[Dict[str, Any]],
        structured_output: bool = False,
        **kwargs
    ) -> List[Union[str, Dict[str, Any], Any]]:
        """
        Process multiple prompts in parallel.
        
        Args:
            tasks: List of task dictionaries, each containing:
                - prompt_name: Name of the prompt
                - prompt_args: Arguments for the prompt
                - model: Optional model override
                - temperature: Optional temperature override
                - max_output_tokens: Optional max tokens override
            structured_output: Whether to expect structured output
            **kwargs: Additional parameters for all tasks
            
        Returns:
            List of results in the same order as tasks
        """
        if not tasks:
            return []
        
        logger.info(f"Processing {len(tasks)} tasks in parallel")
        
        # Submit all tasks to executor
        future_to_index = {}
        for i, task in enumerate(tasks):
            future = self.executor.submit(
                self.process_single,
                prompt_name=task['prompt_name'],
                prompt_args=task['prompt_args'],
                model=task.get('model'),
                temperature=task.get('temperature'),
                max_output_tokens=task.get('max_output_tokens'),
                structured_output=structured_output,
                **kwargs
            )
            future_to_index[future] = i
        
        # Collect results in order
        results = [None] * len(tasks)
        for future in as_completed(future_to_index):
            index = future_to_index[future]
            try:
                result = future.result()
                results[index] = result
            except Exception as e:
                logger.error(f"Task {index} failed: {e}")
                results[index] = None
        
        return results

    def process_with_fallback(
        self,
        prompt_name: str,
        prompt_args: Dict[str, Any],
        primary_model: str,
        fallback_model: str,
        **kwargs
    ) -> Union[str, Dict[str, Any], Any]:
        """
        Process a prompt with a fallback model if the primary fails.
        
        Args:
            prompt_name: Name of the prompt to use
            prompt_args: Arguments to format the prompt with
            primary_model: Primary model to try first
            fallback_model: Fallback model if primary fails
            **kwargs: Additional parameters
            
        Returns:
            Generated content from primary or fallback model
        """
        try:
            # Try primary model first
            return self.process_single(
                prompt_name=prompt_name,
                prompt_args=prompt_args,
                model=primary_model,
                **kwargs
            )
        except Exception as e:
            logger.warning(f"Primary model '{primary_model}' failed, trying fallback '{fallback_model}': {e}")
            try:
                return self.process_single(
                    prompt_name=prompt_name,
                    prompt_args=prompt_args,
                    model=fallback_model,
                    **kwargs
                )
            except Exception as fallback_error:
                logger.error(f"Both primary and fallback models failed: {fallback_error}")
                raise

    def close(self):
        """Close the executor and free resources."""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=True)
            logger.info("LLMProcessor executor shutdown")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


# Convenience function for quick processing
def process_prompt(
    prompt_name: str,
    prompt_args: Dict[str, Any],
    model: Optional[str] = None,
    structured_output: bool = False,
    **kwargs
) -> Union[str, Dict[str, Any], Any]:
    """
    Quick function to process a single prompt.
    
    Args:
        prompt_name: Name of the prompt to use
        prompt_args: Arguments to format the prompt with
        model: Model to use
        structured_output: Whether to expect structured output
        **kwargs: Additional parameters
        
    Returns:
        Generated content
    """
    with LLMProcessor() as processor:
        return processor.process_single(
            prompt_name=prompt_name,
            prompt_args=prompt_args,
            model=model,
            structured_output=structured_output,
            **kwargs
        )


