import os
import json
import logging
import time
import asyncio
from typing import Optional, Dict, Any, Callable, AsyncGenerator, Type, Union, List, Literal
from google.genai import Client, types
from google.genai.types import GoogleSearch, Tool
from pydantic import BaseModel
from document_retriever_api.core.config import settings
from document_retriever_api.core.logging import get_logger

logger = get_logger(__name__)

# Set Google credentials
if settings.gcp_credentials_path:
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = settings.gcp_credentials_path


class LLMFactory:
    """Factory for creating LLM clients with consistent configuration."""
    
    @staticmethod
    def create_genai_client(
        api_key: Optional[str] = None,
        project: Optional[str] = None,
        location: Optional[str] = None,
        vertexai: bool = True
    ) -> Client:
        """
        Create a genai client with the specified configuration.
        
        Args:
            project: GCP project ID (defaults to settings.gcp_project)
            location: GCP location (defaults to settings.gcp_location)
            vertexai: Whether to use Vertex AI (defaults to True)
            
        Returns:
            Configured genai Client instance
        """
        api_key = api_key or settings.gemini_api_key
        # Use settings values as defaults if not provided
        project = project or settings.gcp_project
        location = location or settings.gcp_location

        if api_key:
            client = Client(
                api_key=api_key,
                vertexai=False,
            )
            logger.info(f"Creating genai client for api_key: {api_key}")
        elif project and location:
            client = Client(
                vertexai=vertexai,
                project=project,
                location=location,
            )
            logger.info(f"Creating genai client for project: {project}, location: {location}")
        else:
            raise ValueError("Either api_key or project and location must be provided")
                        
        return client
    
    @staticmethod
    def get_default_llm_config() -> dict:
        """
        Get default LLM configuration from settings.
        
        Returns:
            Dictionary with default LLM configuration
        """
        return {
            "model": settings.llm_default_model,
            "temperature": settings.llm_default_temperature,
            "top_p": settings.llm_default_top_p,
            "top_k": settings.llm_default_top_k,
            "max_output_tokens": settings.llm_default_max_output_tokens,
        }
    
    @staticmethod
    def create_default_client() -> Client:
        """
        Create a genai client with default configuration from settings.
        
        Returns:
            Configured genai Client instance with default settings
        """
        return LLMFactory.create_genai_client()
    
    @staticmethod
    def _parse_structured_response(json_text: str, schema: Union[Type[BaseModel], list[Type[BaseModel]]]) -> Union[BaseModel, List[BaseModel], Dict[str, Any]]:
        """Parse structured response based on schema"""
        try:
            # Parse JSON
            data = json.loads(json_text)
            
            if schema is None:
                return data
            
            # Handle list schema
            if hasattr(schema, '__origin__') and schema.__origin__ is list:
                # Extract the actual model type from list[ModelType]
                model_type = schema.__args__[0]
                if isinstance(data, list):
                    return [model_type(**item) if isinstance(item, dict) else item for item in data]
                else:
                    raise ValueError(f"Expected list but got {type(data)}")
            
            # Handle single model schema
            elif isinstance(schema, type) and issubclass(schema, BaseModel):
                if isinstance(data, dict):
                    return schema(**data)
                else:
                    return schema(data)
            
            return data
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            raise ValueError(f"Invalid JSON response: {e}")
        except Exception as e:
            logger.error(f"Failed to parse structured response: {e}")
            raise
    
    @staticmethod
    def count_tokens(
        client: Client,
        model: str,
        input_text: Union[str, List],
        response_text: Union[str, BaseModel, List[BaseModel], Dict[str, Any], None]
    ) -> Dict[str, int]:
        """
        Count input and output tokens for a given input and response.
        
        Args:
            client: GenAI client instance
            model: Model name to use for token counting
            input_text: The input text/content to count tokens for
            response_text: The response text/content to count tokens for (can be string, dict, BaseModel, etc.)
            
        Returns:
            Dictionary with 'input_tokens' and 'output_tokens' counts
        """
        try:
            # Count input tokens
            input_tokens_response = client.models.count_tokens(
                model=model,
                contents=input_text
            )
            input_tokens = input_tokens_response.total_tokens
            
            # Handle different response types for output token counting
            if response_text is None:
                output_tokens = 0
            else:
                # Convert response to string for token counting
                if isinstance(response_text, (BaseModel, dict, list)):
                    # Convert structured data to JSON string
                    response_str = json.dumps(response_text, default=str, ensure_ascii=False)
                else:
                    # Assume it's already a string or can be converted to string
                    response_str = str(response_text)
                
                # Count output tokens
                output_tokens_response = client.models.count_tokens(
                    model=model,
                    contents=response_str
                )
                output_tokens = output_tokens_response.total_tokens
            
            logger.info(f"Token count - Input: {input_tokens}, Output: {output_tokens}")
            
            return {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens
            }
            
        except Exception as e:
            logger.error(f"Error counting tokens: {e}")
            raise

    @staticmethod
    def generate_content(
        client: Client,
        model: str,
        contents: Union[str, List],
        schema: Optional[Union[Type[BaseModel], list[Type[BaseModel]]]] = None,
        temperature: float = 0.0,
        top_p: float = 0.8,
        top_k: int = 40,
        max_output_tokens: int = 8192,
        **kwargs
    ) -> Union[str, BaseModel, List[BaseModel]]:
        """
        Generate content with optional structured output support.
        
        Args:
            client: GenAI client instance
            model: Model name
            contents: Input content (string or list)
            schema: Optional Pydantic schema for structured output
            temperature: Generation temperature
            top_p: Top-p parameter
            top_k: Top-k parameter
            max_output_tokens: Maximum output tokens
            **kwargs: Additional parameters
            
        Returns:
            Generated content (string or structured data)
        """
        logger.info(f"Generating content with model: {model}, schema: {schema}, temperature: {temperature}, top_p: {top_p}, top_k: {top_k}, max_output_tokens: {max_output_tokens}")
        try:
            if schema:
                # Configure for structured output
                config = types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=temperature,
                    top_p=top_p,
                    top_k=top_k,
                    max_output_tokens=max_output_tokens,
                )
                
                
                # Make the API call for structured output
                response = client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=config,
                    **kwargs
                )
                
                # Parse the structured response
                if response.candidates and response.candidates[0].content:
                    try:
                        structured_data = LLMFactory._parse_structured_response(response.text, schema)
                        return structured_data
                    except Exception as parse_error:
                        logger.error(f"Failed to parse structured response: {parse_error}")
                        # Fallback to text-only response
                        return response.text
                else:
                    logger.warning("Structured generation returned empty response")
                    return None
                    
            else:
                # Configure for text-only output
                config = types.GenerateContentConfig(
                    temperature=temperature,
                    top_p=top_p,
                    top_k=top_k,
                    max_output_tokens=max_output_tokens,
                )
                
                # Make the API call for text output
                response = client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=config,
                    **kwargs
                )
                
                # Return text response
                if response.candidates and response.candidates[0].content:
                    return response.text
                else:
                    logger.warning("Text generation returned empty response")
                    return ""
                
        except Exception as e:
            logger.error(f"Error generating content: {e}")
            raise


# Convenience function for quick access
def get_genai_client(
    api_key: Optional[str] = None,
    project: Optional[str] = None,
    location: Optional[str] = None,
    vertexai: bool = True
) -> Client:
    """
    Convenience function to get a genai client.
    
    Args:
        project: GCP project ID (defaults to settings.gcp_project)
        location: GCP location (defaults to settings.gcp_location)
        vertexai: Whether to use Vertex AI (defaults to True)
        
    Returns:
        Configured genai Client instance
    """
    return LLMFactory.create_genai_client(api_key, project, location, vertexai)
