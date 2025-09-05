from typing import Optional, Dict, Any
from abc import ABC, abstractmethod
import json
from document_retriever_api.llm.prompt_loader import PromptLoader
from document_retriever_api.core.config import settings

# Global prompt loader instance
_prompt_loader = PromptLoader(settings.prompt_dir)


class ProcessingTask(ABC):
    """Base class for document processing tasks using PromptLoader."""
    
    def __init__(
        self,
        name: str,
        prompt_args: Optional[Dict[str, Any]] = None,
        model: str = "gemini-2.5-flash",
        temperature: float = 0.0,
        max_output_tokens: int = 8192,
        **kwargs
    ):
        self.name = name
        self.prompt_args = prompt_args or {}
        self.model = model
        self.temperature = temperature
        self.max_output_tokens = max_output_tokens
        self.additional_params = kwargs
    
    def get_prompt(self, **context) -> str:
        """Get the formatted prompt with context variables using PromptLoader."""
        try:
            return _prompt_loader.format_prompt(self.name, **context)
        except Exception as e:
            raise ValueError(f"Failed to format prompt '{self.name}' with context: {e}")
    
    def get_prompt_for_processing(self) -> str:
        """
        Get the prompt formatted with the task's prompt_args.
        """
        return self.get_prompt(**self.prompt_args)
    
    @property
    def is_structured(self) -> bool:
        """Check if this task produces structured output."""
        prompt_info = _prompt_loader.get_prompt(self.name)
        return prompt_info.get("structured_output", False) if prompt_info else False
    
    def get_output_schema(self) -> Optional[Dict[str, Any]]:
        """Get the output schema for structured output tasks."""
        return _prompt_loader.get_output_schema(self.name)
    
    def get_processing_params(self) -> Dict[str, Any]:
        """Get processing parameters for the document processor."""
        params = {
            "structured_output": self.is_structured,
            "model": self.model,
            "temperature": self.temperature,
            "max_output_tokens": self.max_output_tokens,
            **self.additional_params
        }
        return params


def create_task(
    name: str,
    prompt_args: Optional[Dict[str, Any]] = None,
    model: str = "gemini-2.5-flash",
    **kwargs
) -> ProcessingTask:
    """Create a custom processing task."""
    return ProcessingTask(
        name=name,
        prompt_args=prompt_args,
        model=model,
        **kwargs
    )
