import os
import re
import yaml
from typing import Dict, List, Optional, Any
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

class PromptLoader:
    """
    Loads radiology prompts from text files in a prompts subfolder.
    Supports LangChain-style prompt templates with required arguments.
    Supports YAML front matter for structured output configuration.
    """
    
    def __init__(self, prompts_dir: str = "prompts"):
        """
        Initialize the prompt loader.
        
        Args:
            prompts_dir: Directory containing prompt text files
        """
        self.prompts_dir = Path(prompts_dir)
        self.prompts: Dict[str, Dict[str, Any]] = {}
        self._load_prompts()
    
    def _load_prompts(self):
        """Load all prompt files from the prompts directory"""
        if not self.prompts_dir.exists():
            logger.warning(f"Prompts directory {self.prompts_dir} does not exist")
            return
        
        for prompt_file in self.prompts_dir.glob("*.txt"):
            try:
                self._load_prompt_file(prompt_file)
            except Exception as e:
                logger.error(f"Failed to load prompt file {prompt_file}: {e}")
    
    def _parse_yaml_front_matter(self, content: str) -> tuple[Optional[Dict[str, Any]], str]:
        """
        Parse YAML front matter from the beginning of a file.
        
        Args:
            content: File content
            
        Returns:
            Tuple of (metadata_dict, content_without_metadata)
        """
        content = content.strip()
        
        # Check if file starts with YAML front matter
        if not content.startswith('---'):
            return None, content
        
        # Find the end of YAML front matter
        lines = content.split('\n')
        if len(lines) < 2:
            return None, content
        
        # Look for the second '---' marker
        yaml_end = -1
        for i, line in enumerate(lines[1:], 1):
            if line.strip() == '---':
                yaml_end = i
                break
        
        if yaml_end == -1:
            return None, content
        
        # Extract YAML content
        yaml_content = '\n'.join(lines[1:yaml_end])
        remaining_content = '\n'.join(lines[yaml_end + 1:])
        
        try:
            metadata = yaml.safe_load(yaml_content)
            return metadata, remaining_content.strip()
        except yaml.YAMLError as e:
            logger.warning(f"Failed to parse YAML front matter: {e}")
            return None, content
    
    def _load_prompt_file(self, prompt_file: Path):
        """Load a single prompt file and extract template and arguments"""
        prompt_name = prompt_file.stem  # filename without extension
        
        with open(prompt_file, 'r', encoding='utf-8') as f:
            content = f.read().strip()
        
        # Parse YAML front matter if present
        metadata, template_content = self._parse_yaml_front_matter(content)
        
        # Extract required arguments from the template
        # Look for \{variable_name\} patterns (escaped arguments)
        # Use non-greedy matching and capture only the argument name
        required_args = re.findall(r'\\\{([^}\s]+)\\\}', template_content)
        
        # Remove duplicates while preserving order
        required_args = list(dict.fromkeys(required_args))
        
        prompt_info = {
            "template": template_content,
            "required_args": required_args,
            "file_path": str(prompt_file)
        }
        
        # Add structured output configuration if present
        if metadata:
            if "model_name" in metadata:
                prompt_info["model_name"] = metadata["model_name"]
            if "structured_output" in metadata:
                prompt_info["structured_output"] = metadata["structured_output"]
            if "output_type" in metadata:
                prompt_info["output_type"] = metadata["output_type"]
            if "output_schema" in metadata:
                prompt_info["output_schema"] = metadata["output_schema"]
            if "description" in metadata:
                prompt_info["description"] = metadata["description"]
            if "tags" in metadata:
                prompt_info["tags"] = metadata["tags"]
        
        self.prompts[prompt_name] = prompt_info
        
        logger.info(f"Loaded prompt '{prompt_name}' with {len(required_args)} required arguments")
        if metadata and metadata.get("structured_output"):
            logger.info(f"  - Structured output enabled: {metadata.get('output_type', 'unknown')}")
    
    def get_prompt(self, prompt_name: str) -> Optional[Dict[str, Any]]:
        """
        Get a prompt by name.
        
        Args:
            prompt_name: Name of the prompt (filename without .txt)
            
        Returns:
            Dict containing template and required_args, or None if not found
        """
        return self.prompts.get(prompt_name)
    
    def get_all_prompts(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all loaded prompts.
        
        Returns:
            Dict of all prompts with their templates and required arguments
        """
        return self.prompts.copy()
    
    def get_structured_prompts(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all prompts that require structured output.
        
        Returns:
            Dict of prompts with structured output configuration
        """
        return {
            name: info for name, info in self.prompts.items() 
            if info.get("structured_output", False)
        }
    
    def format_prompt(self, prompt_name: str, **kwargs) -> str:
        """
        Format a prompt template with the provided arguments.
        
        Args:
            prompt_name: Name of the prompt to format
            **kwargs: Arguments to substitute in the template
            
        Returns:
            Formatted prompt string
            
        Raises:
            ValueError: If prompt not found or missing required arguments
        """
        prompt_info = self.get_prompt(prompt_name)
        if not prompt_info:
            raise ValueError(f"Prompt '{prompt_name}' not found")
        
        template = prompt_info["template"]
        required_args = prompt_info["required_args"]
        
        # Check for missing required arguments
        missing_args = [arg for arg in required_args if arg not in kwargs]
        if missing_args:
            raise ValueError(f"Missing required arguments for prompt '{prompt_name}': {missing_args}")
        
        # Use custom replacement instead of format() to avoid issues with braces in content
        result = template
        for arg in required_args:
            if arg in kwargs:
                # Replace \{arg\} with the actual value
                old_pattern = f'\\{{{arg}\\}}'
                new_value = str(kwargs[arg])
                result = result.replace(old_pattern, new_value)
        
        return result
    
    def get_output_schema(self, prompt_name: str) -> Optional[Dict[str, Any]]:
        """
        Get the output schema for a prompt if it requires structured output.
        
        Args:
            prompt_name: Name of the prompt
            
        Returns:
            Output schema dict or None if not structured output
        """
        prompt_info = self.get_prompt(prompt_name)
        if not prompt_info or not prompt_info.get("structured_output"):
            return None
        
        schema_str = prompt_info.get("output_schema")
        if not schema_str:
            return None
        
        try:
            return yaml.safe_load(schema_str)
        except yaml.YAMLError as e:
            logger.error(f"Failed to parse output schema for '{prompt_name}': {e}")
            return None
    
    def reload_prompts(self):
        """Reload all prompts from the prompts directory"""
        self.prompts.clear()
        self._load_prompts()
    
    def add_prompt(self, prompt_name: str, template: str, structured_output: bool = False, 
                  output_type: Optional[str] = None, output_schema: Optional[str] = None):
        """
        Add a prompt programmatically.
        
        Args:
            prompt_name: Name of the prompt
            template: Template string with \{variable\} placeholders (escaped)
            structured_output: Whether this prompt requires structured output
            output_type: Type identifier for structured output
            output_schema: JSON schema string for structured output
        """
        required_args = re.findall(r'\\\{([^}\s]+)\\\}', template)
        required_args = list(dict.fromkeys(required_args))
        
        prompt_info = {
            "template": template,
            "required_args": required_args,
            "file_path": "programmatic"
        }
        
        if structured_output:
            prompt_info["structured_output"] = True
            if output_type:
                prompt_info["output_type"] = output_type
            if output_schema:
                prompt_info["output_schema"] = output_schema
        
        self.prompts[prompt_name] = prompt_info
    
    def list_prompts(self) -> List[str]:
        """
        Get a list of all available prompt names.
        
        Returns:
            List of prompt names
        """
        return list(self.prompts.keys())
    
    def list_structured_prompts(self) -> List[str]:
        """
        Get a list of prompts that require structured output.
        
        Returns:
            List of structured prompt names
        """
        return [
            name for name, info in self.prompts.items() 
            if info.get("structured_output", False)
        ]
    
    def get_prompt_info(self, prompt_name: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about a prompt.
        
        Args:
            prompt_name: Name of the prompt
            
        Returns:
            Dict with template, required_args, and file_path, or None if not found
        """
        return self.get_prompt(prompt_name) 