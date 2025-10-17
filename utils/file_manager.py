"""
File Manager Utility
Handles file upload, storage, and retrieval operations
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any
import aiofiles
from fastapi import UploadFile

logger = logging.getLogger(__name__)

class FileManager:
    """
    Utility class for file management operations
    
    Features:
    - File upload handling
    - JSON file loading and parsing
    - Text file operations
    - Directory management
    - File validation
    """
    
    def __init__(self):
        self.allowed_extensions = {
            'json': ['.json'],
            'text': ['.txt', '.md', '.doc', '.docx'],
            'collection': ['.json']
        }
    
    async def save_uploaded_file(
        self, 
        upload_file: UploadFile, 
        directory: str, 
        filename: str
    ) -> str:
        """
        Save uploaded file to specified directory
        
        Args:
            upload_file: FastAPI UploadFile object
            directory: Target directory
            filename: Target filename
            
        Returns:
            Full path to saved file
        """
        
        try:
            # Create directory if it doesn't exist
            Path(directory).mkdir(parents=True, exist_ok=True)
            
            # Prepare file path
            file_path = Path(directory) / filename
            
            # Read and save file content
            content = await upload_file.read()
            
            async with aiofiles.open(file_path, 'wb') as f:
                await f.write(content)
            
            logger.info(f"File saved: {file_path}")
            return str(file_path)
            
        except Exception as e:
            logger.error(f"Error saving file {filename}: {str(e)}")
            raise
    
    async def load_json_file(self, file_path: str) -> Dict[str, Any]:
        """
        Load and parse JSON file
        
        Args:
            file_path: Path to JSON file
            
        Returns:
            Parsed JSON data as dictionary
        """
        
        try:
            async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
                content = await f.read()
                
            data = json.loads(content)
            logger.info(f"JSON file loaded: {file_path}")
            return data
            
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in file {file_path}: {str(e)}")
            raise ValueError(f"Invalid JSON format: {str(e)}")
        except Exception as e:
            logger.error(f"Error loading JSON file {file_path}: {str(e)}")
            raise
    
    async def load_text_file(self, file_path: str) -> str:
        """
        Load text file content with encoding detection and fallback
        
        Args:
            file_path: Path to text file
            
        Returns:
            File content as string
        """
        
        # Check if this is a PDF file by reading first few bytes
        try:
            async with aiofiles.open(file_path, 'rb') as f:
                first_bytes = await f.read(10)
            
            if first_bytes.startswith(b'%PDF-'):
                logger.warning(f"File {file_path} appears to be a PDF. Consider using a PDF parser for better text extraction.")
                # For now, we'll still try to read it as text, but warn the user
        except Exception:
            pass  # Continue with normal text reading if header check fails
        
        # List of encodings to try in order
        encodings = ['utf-8', 'utf-8-sig', 'windows-1252', 'latin-1', 'cp1252']
        
        for encoding in encodings:
            try:
                async with aiofiles.open(file_path, 'r', encoding=encoding) as f:
                    content = await f.read()
                    
                logger.info(f"Text file loaded with {encoding} encoding: {file_path}")
                return content
                
            except UnicodeDecodeError:
                logger.warning(f"Failed to decode {file_path} with {encoding} encoding, trying next...")
                continue
            except Exception as e:
                logger.error(f"Error loading text file {file_path} with {encoding}: {str(e)}")
                raise
        
        # If all encodings fail, try reading as binary and decode with errors='replace'
        try:
            async with aiofiles.open(file_path, 'rb') as f:
                binary_content = await f.read()
            
            # Decode with error replacement
            content = binary_content.decode('utf-8', errors='replace')
            logger.warning(f"Text file loaded with error replacement: {file_path}")
            return content
            
        except Exception as e:
            logger.error(f"Failed to load text file {file_path} with all encoding attempts: {str(e)}")
            raise ValueError(f"Unable to decode text file {file_path} with any supported encoding: {str(e)}")
    
    def validate_postman_collection(self, data: Dict[str, Any]) -> bool:
        """
        Validate that JSON data represents a valid Postman collection
        
        Args:
            data: JSON data to validate
            
        Returns:
            True if valid Postman collection, False otherwise
        """
        
        try:
            # Check required fields for Postman collection
            required_fields = ['info', 'item']
            
            for field in required_fields:
                if field not in data:
                    logger.error(f"Missing required field '{field}' in collection")
                    return False
            
            # Validate info section
            if not isinstance(data['info'], dict) or 'name' not in data['info']:
                logger.error("Invalid 'info' section in collection")
                return False
            
            # Validate items section
            if not isinstance(data['item'], list):
                logger.error("Invalid 'item' section in collection")
                return False
            
            logger.info("Postman collection validation successful")
            return True
            
        except Exception as e:
            logger.error(f"Error validating Postman collection: {str(e)}")
            return False