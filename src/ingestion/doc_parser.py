"""
Document parser for Markdown, ReStructuredText, and text files.
Converts markup to plain text for embedding.
"""

import re
from pathlib import Path
from typing import Dict, Optional
import markdown
from docutils.core import publish_string
from docutils.writers import html5_polyglot
import yaml
import json

from src.utils.logger import setup_logger

logger = setup_logger(__name__)


class DocParser:
    """Parse various document formats to plain text."""
    
    def __init__(self):
        """Initialize document parser."""
        self.markdown_parser = markdown.Markdown(extensions=['extra', 'codehilite'])
        # Add CloudFormation YAML tag constructors
        self._setup_yaml_constructors()
    
    def _setup_yaml_constructors(self):
        """Setup YAML constructors for CloudFormation and other special tags."""
        # Handle CloudFormation intrinsic functions
        def cloudformation_constructor(loader, tag_suffix, node):
            # Return the tag and value as a string representation
            if isinstance(node, yaml.ScalarNode):
                return f"{tag_suffix} {loader.construct_scalar(node)}"
            elif isinstance(node, yaml.SequenceNode):
                return f"{tag_suffix} {loader.construct_sequence(node)}"
            elif isinstance(node, yaml.MappingNode):
                return f"{tag_suffix} {loader.construct_mapping(node)}"
            return f"{tag_suffix}"
        
        # Register multi-constructor for all ! tags
        yaml.SafeLoader.add_multi_constructor('!', cloudformation_constructor)
    
    def parse(self, content: str, file_path: str) -> str:
        """
        Parse document based on file extension.
        
        Args:
            content: Raw file content
            file_path: File path (used to determine format)
        
        Returns:
            Parsed plain text content
        """
        extension = Path(file_path).suffix.lower()
        
        try:
            if extension == '.md':
                return self.parse_markdown(content)
            elif extension == '.rst':
                return self.parse_rst(content)
            elif extension in ['.yaml', '.yml']:
                return self.parse_yaml(content)
            elif extension == '.json':
                return self.parse_json(content)
            elif extension == '.txt':
                return content  # Plain text, no parsing needed
            else:
                logger.warning(f"Unsupported file type: {extension}, treating as plain text")
                return content
        
        except Exception as e:
            logger.error(f"Error parsing {file_path}: {e}")
            # Fall back to raw content
            return content
    
    def parse_markdown(self, content: str) -> str:
        """
        Parse Markdown to plain text.
        
        Removes markdown formatting while preserving content structure.
        
        Args:
            content: Markdown content
        
        Returns:
            Plain text
        """
        try:
            # Convert to HTML first
            html = self.markdown_parser.convert(content)
            
            # Strip HTML tags
            text = re.sub(r'<[^>]+>', '', html)
            
            # Decode HTML entities
            text = text.replace('&lt;', '<')
            text = text.replace('&gt;', '>')
            text = text.replace('&amp;', '&')
            text = text.replace('&quot;', '"')
            text = text.replace('&#39;', "'")
            
            # Clean up extra whitespace
            text = re.sub(r'\n\s*\n', '\n\n', text)
            text = text.strip()
            
            # Reset parser state for next use
            self.markdown_parser.reset()
            
            return text
        
        except Exception as e:
            logger.error(f"Error parsing markdown: {e}")
            # Fall back to simple regex-based parsing
            return self._simple_markdown_parse(content)
    
    def _simple_markdown_parse(self, content: str) -> str:
        """Simple fallback markdown parser using regex."""
        text = content
        
        # Remove code blocks
        text = re.sub(r'```[\s\S]*?```', '', text)
        text = re.sub(r'`[^`]+`', '', text)
        
        # Remove links but keep text
        text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
        
        # Remove images
        text = re.sub(r'!\[([^\]]*)\]\([^\)]+\)', '', text)
        
        # Remove headers markers
        text = re.sub(r'^#+\s+', '', text, flags=re.MULTILINE)
        
        # Remove bold/italic markers
        text = re.sub(r'\*\*([^\*]+)\*\*', r'\1', text)
        text = re.sub(r'\*([^\*]+)\*', r'\1', text)
        text = re.sub(r'__([^_]+)__', r'\1', text)
        text = re.sub(r'_([^_]+)_', r'\1', text)
        
        # Remove list markers
        text = re.sub(r'^\s*[-*+]\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'^\s*\d+\.\s+', '', text, flags=re.MULTILINE)
        
        # Clean up whitespace
        text = re.sub(r'\n\s*\n', '\n\n', text)
        text = text.strip()
        
        return text
    
    def parse_rst(self, content: str) -> str:
        """
        Parse ReStructuredText to plain text.
        
        Args:
            content: RST content
        
        Returns:
            Plain text
        """
        try:
            # Convert RST to HTML
            html = publish_string(
                source=content,
                writer=html5_polyglot.Writer(),
                settings_overrides={'report_level': 5}  # Suppress warnings
            ).decode('utf-8')
            
            # Strip HTML tags
            text = re.sub(r'<[^>]+>', '', html)
            
            # Decode HTML entities
            text = text.replace('&lt;', '<')
            text = text.replace('&gt;', '>')
            text = text.replace('&amp;', '&')
            text = text.replace('&quot;', '"')
            
            # Clean up extra whitespace
            text = re.sub(r'\n\s*\n', '\n\n', text)
            text = text.strip()
            
            return text
        
        except Exception as e:
            logger.error(f"Error parsing RST: {e}")
            # Fall back to raw content
            return content
    
    def parse_yaml(self, content: str) -> str:
        """
        Parse YAML and extract meaningful text.
        
        Extracts comments, descriptions, and string values.
        
        Args:
            content: YAML content
        
        Returns:
            Extracted text
        """
        try:
            # Extract comments (lines starting with #)
            comments = re.findall(r'#\s*(.+)', content)
            
            # Parse YAML structure
            data = yaml.safe_load(content)
            
            # Extract string values and descriptions
            text_parts = comments.copy()
            
            if data:
                text_parts.extend(self._extract_yaml_strings(data))
            
            return '\n'.join(text_parts)
        
        except Exception as e:
            logger.error(f"Error parsing YAML: {e}")
            # Fall back to extracting comments only
            comments = re.findall(r'#\s*(.+)', content)
            return '\n'.join(comments) if comments else content
    
    def _extract_yaml_strings(self, data, prefix: str = "") -> list:
        """Recursively extract string values from YAML data."""
        strings = []
        
        if isinstance(data, dict):
            for key, value in data.items():
                # Add key if it looks like a description field
                if 'description' in key.lower() or 'doc' in key.lower() or 'help' in key.lower():
                    if isinstance(value, str):
                        strings.append(f"{key}: {value}")
                
                # Recurse into nested structures
                if isinstance(value, (dict, list)):
                    strings.extend(self._extract_yaml_strings(value, f"{prefix}{key}."))
                elif isinstance(value, str) and len(value) > 10:
                    # Only include longer strings (likely to be descriptive)
                    strings.append(value)
        
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, (dict, list)):
                    strings.extend(self._extract_yaml_strings(item, prefix))
                elif isinstance(item, str) and len(item) > 10:
                    strings.append(item)
        
        return strings
    
    def parse_json(self, content: str) -> str:
        """
        Parse JSON and extract meaningful text.
        
        Similar to YAML parsing, extracts descriptions and string values.
        
        Args:
            content: JSON content
        
        Returns:
            Extracted text
        """
        try:
            data = json.loads(content)
            text_parts = self._extract_json_strings(data)
            return '\n'.join(text_parts)
        
        except Exception as e:
            logger.error(f"Error parsing JSON: {e}")
            return content
    
    def _extract_json_strings(self, data, prefix: str = "") -> list:
        """Recursively extract string values from JSON data."""
        strings = []
        
        if isinstance(data, dict):
            for key, value in data.items():
                # Add key if it looks like a description field
                if 'description' in key.lower() or 'doc' in key.lower() or 'help' in key.lower() or 'comment' in key.lower():
                    if isinstance(value, str):
                        strings.append(f"{key}: {value}")
                
                # Recurse into nested structures
                if isinstance(value, (dict, list)):
                    strings.extend(self._extract_json_strings(value, f"{prefix}{key}."))
                elif isinstance(value, str) and len(value) > 10:
                    strings.append(value)
        
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, (dict, list)):
                    strings.extend(self._extract_json_strings(item, prefix))
                elif isinstance(item, str) and len(item) > 10:
                    strings.append(item)
        
        return strings
    
    def clean_text(self, text: str) -> str:
        """
        Additional text cleaning.
        
        Args:
            text: Text to clean
        
        Returns:
            Cleaned text
        """
        # Remove excessive whitespace
        text = re.sub(r' +', ' ', text)
        text = re.sub(r'\n\s*\n\s*\n+', '\n\n', text)
        
        # Remove very short lines (likely artifacts)
        lines = text.split('\n')
        lines = [line for line in lines if len(line.strip()) > 2 or line.strip() == '']
        
        return '\n'.join(lines).strip()
