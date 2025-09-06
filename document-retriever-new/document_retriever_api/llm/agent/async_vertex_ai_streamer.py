from typing import Optional, Dict, Any, Callable, AsyncGenerator, Type, Union, List
import re
import logging
import time
import asyncio
import json
from google.genai import types
from google.genai.types import GoogleSearch, Tool
from pydantic import BaseModel
from document_retriever_api.llm.llm_factory import LLMFactory
from document_retriever_api.core.config import settings
from document_retriever_api.core.logging import get_logger

logger = get_logger(__name__)




class VertexAIStreamingHandler:
    def __init__(self, show_thinking_headers_only: bool = False, thinking_budget: Optional[int] = None):
        self.thoughts = ""
        self.answer = ""
        self.client = LLMFactory.create_genai_client()
        self.raw_stream = []
        self.thought_sections = []
        self.answer_sections = []
        self.show_thinking_headers_only = show_thinking_headers_only
        self.thinking_budget = thinking_budget
        self.current_thinking_length = 0
        
    def on_thought_chunk(self, chunk: str):
        """Handle thinking process chunks"""
        # Check budget
        if self.thinking_budget and self.current_thinking_length >= self.thinking_budget:
            return  # Skip if budget exceeded
        
        self.thoughts += chunk
        self.thought_sections.append(chunk)
        self.current_thinking_length += len(chunk)
        
    def on_answer_chunk(self, chunk: str):
        """Handle final answer chunks"""
        self.answer += chunk
        self.answer_sections.append(chunk)
        
    def _extract_thinking_headers(self, text: str) -> str:
        """Extract only headers/summaries from thinking process"""
        # Split into lines and look for headers
        lines = text.split('\n')
        headers = []
        
        for line in lines:
            line = line.strip()
            # Look for lines that might be headers (numbered, bulleted, or short summaries)
            if (re.match(r'^\d+\.', line) or  # Numbered items
                re.match(r'^[-*•]\s', line) or  # Bullet points
                re.match(r'^[A-Z][^.!?]*:$', line) or  # Lines ending with colon
                re.match(r'^[A-Z][^.!?]*\?$', line) or  # Questions
                len(line) < 100 and line and not line.endswith('.') or  # Short lines that aren't complete sentences
                re.match(r'^(Analyzing|Considering|Evaluating|Reviewing|Examining)', line, re.IGNORECASE)):  # Action words
                headers.append(line)
        
        return '\n'.join(headers) if headers else "No clear headers found in thinking process"
        
    def on_complete(self):
        """Called when streaming is complete"""
        # Post-process to clean up any remaining markers
        cleaned_thoughts = self._clean_response_markers(self.thoughts)
        cleaned_answer = self._clean_response_markers(self.answer)
        
        # Extract headers if requested
        if self.show_thinking_headers_only:
            thinking_display = self._extract_thinking_headers(cleaned_thoughts)
        else:
            thinking_display = cleaned_thoughts
        
        return {
            'thinking_process': cleaned_thoughts.strip(),
            'thinking_headers': self._extract_thinking_headers(cleaned_thoughts),
            'thinking_display': thinking_display.strip(),
            'final_result': cleaned_answer.strip(),
            'full_response': (cleaned_thoughts + cleaned_answer).strip(),
            'raw_thought_sections': self.thought_sections,
            'raw_answer_sections': self.answer_sections,
            'thinking_budget_used': self.current_thinking_length,
            'thinking_budget_limit': self.thinking_budget
        }
    
    def _clean_response_markers(self, text: str) -> str:
        """Remove response markers that might be embedded in the text"""
        # Common markers that might appear in the model's output
        markers_to_remove = [
            r'\[ANSWER\]',
            r'\[THOUGHT\]',
            r'\[RESPONSE\]',
            r'\[FINAL\]',
            r'\[RESULT\]',
            r'\[CONCLUSION\]',
            r'\[SUMMARY\]'
        ]
        
        cleaned_text = text
        for marker in markers_to_remove:
            cleaned_text = re.sub(marker, '', cleaned_text, flags=re.IGNORECASE)
        
        return cleaned_text.strip()


class AsyncVertexAIStreamer:
    """Async streaming class for FastAPI SSE with cancellation support"""
    
    def __init__(self, 
                 model: str = "gemini-2.5-pro",
                 show_thinking_headers_only: bool = False, 
                 thinking_budget: Optional[int] = None,
                 chunk_handler: Optional[Callable[[str, str], None]] = None,
                 loop: Optional[asyncio.AbstractEventLoop] = None,
                 enable_thinking: bool = True,
                 response_mime_type: Optional[str] = None,
                 response_schema: Optional[Union[Type[BaseModel], list[Type[BaseModel]]]] = None,
                 enable_google_search: bool = False):
        self.model = model
        self.show_thinking_headers_only = show_thinking_headers_only
        self.thinking_budget = thinking_budget
        self.chunk_handler = chunk_handler
        self.client = LLMFactory.create_genai_client()
        self._cancelled = False
        self._task = None
        self._loop = loop  # Store loop for explicit use if provided
        self.enable_thinking = enable_thinking
        self.response_mime_type = response_mime_type
        self.response_schema = response_schema
        self.enable_google_search = enable_google_search
        
        # Auto-disable thinking for models that don't support it well
        if model == "gemini-2.5-flash" and enable_thinking:
            logger.info("Note: gemini-2.5-flash has limited thinking support. Consider setting enable_thinking=False for better performance.")
        
    def cancel(self):
        """Cancel the ongoing streaming operation"""
        self._cancelled = True
        if self._task and not self._task.done():
            self._task.cancel()
    
    def is_cancelled(self) -> bool:
        """Check if the operation has been cancelled"""
        return self._cancelled
    
    def _is_header_line(self, line: str) -> bool:
        """Check if a line matches header patterns"""
        line = line.strip()
        if not line:
            return False
        return (re.match(r'^\d+\.', line) or  # Numbered items
                re.match(r'^[-*•]\s', line) or  # Bullet points
                re.match(r'^[A-Z][^.!?]*:$', line) or  # Lines ending with colon
                re.match(r'^[A-Z][^.!?]*\?$', line) or  # Questions
                len(line) < 100 and line and not line.endswith('.') or  # Short lines that aren't complete sentences
                re.match(r'^(Analyzing|Considering|Evaluating|Reviewing|Examining)', line, re.IGNORECASE))  # Action words
    
    def _convert_schema_to_google_format(self, schema: Union[Type[BaseModel], list[Type[BaseModel]]]) -> Any:
        """Convert Pydantic schema to Google API format"""
        try:
            # Handle list schema
            if hasattr(schema, '__origin__') and schema.__origin__ is list:
                # Extract the actual model type from list[ModelType]
                model_type = schema.__args__[0]
                if issubclass(model_type, BaseModel):
                    # Convert to array schema
                    return {
                        "type": "array",
                        "items": model_type.model_json_schema()
                    }
                else:
                    raise ValueError(f"List schema must contain a Pydantic model, got {model_type}")
            
            # Handle single model schema
            elif isinstance(schema, type) and issubclass(schema, BaseModel):
                return schema.model_json_schema()
            
            # Handle raw dict schema (already in correct format)
            elif isinstance(schema, dict):
                return schema
            
            else:
                raise ValueError(f"Unsupported schema type: {type(schema)}. Must be a Pydantic model, list[PydanticModel], or dict")
                
        except Exception as e:
            logger.error(f"Failed to convert schema: {e}")
            raise ValueError(f"Schema conversion failed: {e}")
    
    def _parse_structured_response(self, json_text: str) -> Union[BaseModel, List[BaseModel], Dict[str, Any]]:
        """Parse structured response based on schema"""
        try:
            # Parse JSON
            data = json.loads(json_text)
            
            if self.response_schema is None:
                return data
            
            # Handle list schema
            if hasattr(self.response_schema, '__origin__') and self.response_schema.__origin__ is list:
                # Extract the actual model type from list[ModelType]
                model_type = self.response_schema.__args__[0]
                if isinstance(data, list):
                    return [model_type(**item) if isinstance(item, dict) else item for item in data]
                else:
                    raise ValueError(f"Expected list but got {type(data)}")
            
            # Handle single model schema
            elif isinstance(self.response_schema, type) and issubclass(self.response_schema, BaseModel):
                if isinstance(data, dict):
                    return self.response_schema(**data)
                else:
                    return self.response_schema(data)
            
            return data
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            raise ValueError(f"Invalid JSON response: {e}")
        except Exception as e:
            logger.error(f"Failed to parse structured response: {e}")
            raise
    
    async def stream_response(self, prompt: Union[str, List]) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream response asynchronously with cancellation support"""
        self._cancelled = False
        thinking_buffer = ""
        current_thinking_length = 0
        
        # For structured output, we need to accumulate the complete response
        if self.response_mime_type == "application/json":
            json_buffer = ""
            is_structured_output = True
            accumulated_items = []  # Store all items for final complete list
        else:
            is_structured_output = False
        
        try:
            # Use provided loop or get the running loop
            # This is the modern, safe approach for FastAPI applications
            loop = self._loop or asyncio.get_running_loop()
            
            # Configure thinking based on model and user preference
            if self.enable_thinking:
                config = types.GenerateContentConfig(
                    thinking_config=types.ThinkingConfig(
                        include_thoughts=True
                    )
                )
            else:
                # Disable thinking for models like gemini-2.5-flash
                config = types.GenerateContentConfig()
            
            # Add Google Search tool if enabled
            if self.enable_google_search:
                config.tools = [Tool(google_search=GoogleSearch())]
                logger.info("Google Search tool enabled for this request")
            
            # Add structured output configuration if provided
            if self.response_mime_type and self.response_schema:
                config.response_mime_type = self.response_mime_type
                config.response_schema = self._convert_schema_to_google_format(self.response_schema)
                if self.enable_thinking:
                    logger.info("Both thinking and structured output enabled - this may or may not be supported by the API")
            
            # Send initial chunk to establish connection
            yield {"type": "stream_start", "message": "Starting stream", "timestamp": time.time()}
            
            for chunk in await loop.run_in_executor(
                None, 
                lambda: self.client.models.generate_content_stream(
                    model=self.model,
                    contents=prompt,
                    config=config
                )
            ):
                # Check for cancellation
                if self._cancelled:
                    yield {"type": "cancelled", "message": "Streaming cancelled by user"}
                    return
                
                for part in chunk.candidates[0].content.parts:
                    if not part.text:
                        continue
                    elif part.thought and self.enable_thinking:
                        # This is a thinking process chunk (only if thinking is enabled)
                        if self.thinking_budget and current_thinking_length >= self.thinking_budget:
                            continue  # Skip if budget exceeded
                        
                        current_thinking_length += len(part.text)
                        
                        if self.show_thinking_headers_only:
                            # Accumulate thinking content in buffer
                            thinking_buffer += part.text
                            
                            # Check if we have complete lines to process for headers
                            if '\n' in thinking_buffer:
                                lines = thinking_buffer.split('\n')
                                # Keep the last line in buffer (might be incomplete)
                                thinking_buffer = lines[-1]
                                
                                # Process complete lines for headers
                                for line in lines[:-1]:
                                    if self._is_header_line(line):
                                        chunk_data = {
                                            "type": "thinking_header",
                                            "content": line.strip(),
                                            "timestamp": time.time()
                                        }
                                        yield chunk_data
                                        if self.chunk_handler:
                                            self.chunk_handler("thinking_header", line.strip())
                        else:
                            # Normal mode - show all thinking content
                            chunk_data = {
                                "type": "thinking",
                                "content": part.text,
                                "timestamp": time.time()
                            }
                            yield chunk_data
                            if self.chunk_handler:
                                self.chunk_handler("thinking", part.text)
                    else:
                        # This is a final answer chunk (or all content if thinking is disabled)
                        # If we're in headers-only mode and have remaining thinking buffer, process it first
                        if self.enable_thinking and self.show_thinking_headers_only and thinking_buffer.strip():
                            if self._is_header_line(thinking_buffer):
                                chunk_data = {
                                    "type": "thinking_header",
                                    "content": thinking_buffer.strip(),
                                    "timestamp": time.time()
                                }
                                yield chunk_data
                                if self.chunk_handler:
                                    self.chunk_handler("thinking_header", thinking_buffer.strip())
                            thinking_buffer = ""
                        
                        if is_structured_output:
                            # For structured output, accumulate JSON and parse when complete
                            json_buffer += part.text
                            
                            # Try to parse the accumulated JSON
                            try:
                                parsed_data = self._parse_structured_response(json_buffer)
                                
                                # If it's a list, yield each item separately
                                if isinstance(parsed_data, list):
                                    for item in parsed_data:
                                        # Convert Pydantic object to dict for JSON serialization
                                        if hasattr(item, 'model_dump'):
                                            item_dict = item.model_dump()
                                        elif hasattr(item, 'dict'):
                                            item_dict = item.dict()
                                        else:
                                            item_dict = item
                                        
                                        # Store item for final complete list
                                        accumulated_items.append(item_dict)
                                        
                                        chunk_data = {
                                            "type": "structured_item",
                                            "content": item_dict,
                                            "timestamp": time.time()
                                        }
                                        yield chunk_data
                                        if self.chunk_handler:
                                            self.chunk_handler("structured_item", item_dict)
                                else:
                                    # Single object
                                    # Convert Pydantic object to dict for JSON serialization
                                    if hasattr(parsed_data, 'model_dump'):
                                        parsed_dict = parsed_data.model_dump()
                                    elif hasattr(parsed_data, 'dict'):
                                        parsed_dict = parsed_data.dict()
                                    else:
                                        parsed_dict = parsed_data
                                    
                                    # Store single object for final complete list
                                    accumulated_items.append(parsed_dict)
                                    
                                    chunk_data = {
                                        "type": "structured_object",
                                        "content": parsed_dict,
                                        "timestamp": time.time()
                                    }
                                    yield chunk_data
                                    if self.chunk_handler:
                                        self.chunk_handler("structured_object", parsed_dict)
                                
                                # Clear buffer after successful parsing
                                json_buffer = ""
                                
                            except (ValueError, json.JSONDecodeError):
                                # JSON is incomplete, continue accumulating
                                continue
                        else:
                            # Normal text streaming
                            chunk_data = {
                                "type": "answer",
                                "content": part.text,
                                "timestamp": time.time()
                            }
                            yield chunk_data
                            if self.chunk_handler:
                                self.chunk_handler("answer", part.text)
                
                # Remove the delay that might cause buffering
                await asyncio.sleep(0.01)
                
        except asyncio.CancelledError:
            yield {"type": "cancelled", "message": "Streaming cancelled"}
            return
        except Exception as e:
            logger.error(f"Error during streaming: {e}")
            yield {"type": "error", "message": str(e)}
            return
        
        # For structured output, also send the complete accumulated list
        if is_structured_output and accumulated_items:
            complete_list_data = {
                "type": "structured_complete_list",
                "content": accumulated_items,
                "timestamp": time.time()
            }
            yield complete_list_data
            if self.chunk_handler:
                self.chunk_handler("structured_complete_list", accumulated_items)
        
        # Send completion signal
        yield {"type": "complete", "message": "Streaming completed"}
    
    async def generate_structured_response(self, prompt: Union[str, List]) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
        """Generate structured response without streaming (recommended for structured output)"""
        if not self.response_mime_type or not self.response_schema:
            raise ValueError("response_mime_type and response_schema must be set for structured output")
        
        try:
            # Use provided loop or get the running loop
            loop = self._loop or asyncio.get_running_loop()
            
            # Configure for structured output
            config = types.GenerateContentConfig(
                response_mime_type=self.response_mime_type,
                response_schema=self._convert_schema_to_google_format(self.response_schema)
            )
            
            # Add Google Search tool if enabled
            if self.enable_google_search:
                config.tools = [Tool(google_search=GoogleSearch())]
                logger.info("Google Search tool enabled for structured response")
            
            # Add thinking configuration if enabled
            if self.enable_thinking:
                config.thinking_config = types.ThinkingConfig(
                    include_thoughts=True
                )
                logger.info("Thinking enabled for structured output - this may or may not be supported by the API")
            
            # Generate content without streaming for structured output
            response = await loop.run_in_executor(
                None,
                lambda: self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=config
                )
            )
            
            # Parse the response
            json_text = response.text
            parsed_data = self._parse_structured_response(json_text)
            
            # Convert Pydantic objects to dictionaries for JSON serialization
            if isinstance(parsed_data, list):
                result = []
                for item in parsed_data:
                    if hasattr(item, 'model_dump'):
                        result.append(item.model_dump())
                    elif hasattr(item, 'dict'):
                        result.append(item.dict())
                    else:
                        result.append(item)
                return result
            else:
                if hasattr(parsed_data, 'model_dump'):
                    return parsed_data.model_dump()
                elif hasattr(parsed_data, 'dict'):
                    return parsed_data.dict()
                else:
                    return parsed_data
            
        except Exception as e:
            logger.error(f"Error in generate_structured_response: {e}")
            raise
    
    async def generate_with_results(self, prompt: Union[str, List]) -> Dict[str, Any]:
        """Generate response and return final results"""
        handler = VertexAIStreamingHandler(self.show_thinking_headers_only, self.thinking_budget)
        
        try:
            async for chunk in self.stream_response(prompt):
                if chunk["type"] == "thinking":
                    handler.on_thought_chunk(chunk["content"])
                elif chunk["type"] == "answer":
                    handler.on_answer_chunk(chunk["content"])
                elif chunk["type"] in ["cancelled", "error"]:
                    return {"error": chunk["message"]}
            
            return handler.on_complete()
            
        except Exception as e:
            logger.error(f"Error in generate_with_results: {e}")
            return {"error": str(e)}

    async def transcribe_audio(self, audio_content: bytes, mime_type: str, prompt: str = None) -> str:
        """
        Transcribe audio using Gemini 2.5 Flash with diarization.
        
        Args:
            audio_content (bytes): Raw audio bytes
            mime_type (str): MIME type of the audio (e.g., 'audio/wav', 'audio/mp3')
            prompt (str): Optional custom prompt for transcription
            
        Returns:
            str: Transcription text with diarization
        """
        try:
            # Use provided loop or get the running loop
            loop = self._loop or asyncio.get_running_loop()
            
            # Default prompt for diarization if none provided
            if not prompt:
                prompt = (
                    "Please transcribe this audio file with speaker diarization.\n\n"
                    "For each speaker, provide:\n"
                    "1. Speaker identification (Speaker 1, Speaker 2, etc.)\n"
                    "2. The exact words they spoke\n"
                    "3. Timestamps if available\n\n"
                    "Format the output as a conversation with clear speaker labels.\n"
                    "If you detect multiple speakers, clearly separate their dialogue."
                )
            
            from google.genai import types
            
            # Create content with audio using types.Part.from_bytes
            content = [
                prompt,
                types.Part.from_bytes(
                    data=audio_content,
                    mime_type=mime_type
                )
            ]
            
            # Generate transcription using the client directly
            response = await loop.run_in_executor(
                None,
                lambda: self.client.models.generate_content(
                    model=self.model,
                    contents=content
                )
            )
            
            return response.text
            
        except Exception as e:
            logger.error(f"Error in transcribe_audio: {e}")
            raise ValueError(f"Audio transcription failed: {str(e)}")

    async def generate_audio_transcription_structured(self, audio_content: bytes, mime_type: str, prompt: str) -> dict:
        """
        Generate structured audio transcription using the existing generate_structured_response method.
        
        Args:
            audio_content (bytes): Raw audio bytes
            mime_type (str): MIME type of the audio (e.g., 'audio/wav', 'audio/mp3')
            prompt (str): Prompt for transcription
            
        Returns:
            dict: Structured transcription result with speaker segments
        """
        try:
            from google.genai import types
            
            # Create content with audio using types.Part.from_bytes
            content = [
                prompt,
                types.Part.from_bytes(
                    data=audio_content,
                    mime_type=mime_type
                )
            ]
            
            # Use the existing generate_structured_response method
            result = await self.generate_structured_response(content)
            return result
            
        except Exception as e:
            logger.error(f"Error in generate_audio_transcription_structured: {e}")
            raise ValueError(f"Structured audio transcription failed: {str(e)}")
