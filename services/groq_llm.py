"""
Groq AI Language Model Wrapper
Custom LangChain-compatible wrapper for Groq AI API with Llama models
"""

import os
import json
import asyncio
from typing import Dict, List, Any, Optional, AsyncIterator
import httpx
from langchain_core.language_models.base import BaseLanguageModel
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_core.outputs import LLMResult, Generation
from langchain_core.callbacks import CallbackManagerForLLMRun

class GroqAI(BaseLanguageModel):
    """
    Groq AI Language Model wrapper for LangChain
    
    Integrates Groq AI with Llama models for use in LangGraph workflows
    Available Llama models:
    - llama3-8b-8192: Fast, good for general tasks
    - llama3-70b-8192: More powerful, better reasoning
    - mixtral-8x7b-32768: Good for complex analysis
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "llama3-8b-8192",
        temperature: float = 0.1,
        max_tokens: int = 4000,
        **kwargs
    ):
        super().__init__(**kwargs)
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.base_url = "https://api.groq.com/openai/v1"
        
        if not self.api_key:
            raise ValueError("Groq API key not found. Set GROQ_API_KEY environment variable.")
    
    @property
    def _llm_type(self) -> str:
        return "groq"
    
    def _call(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> str:
        """Synchronous call to Groq API"""
        # Convert to async and run
        return asyncio.run(self._acall(messages, stop, run_manager, **kwargs))
    
    async def _acall(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> str:
        """Asynchronous call to Groq API"""
        
        # Convert LangChain messages to Groq format
        groq_messages = []
        for msg in messages:
            if isinstance(msg, SystemMessage):
                groq_messages.append({"role": "system", "content": msg.content})
            elif isinstance(msg, HumanMessage):
                groq_messages.append({"role": "user", "content": msg.content})
            elif isinstance(msg, AIMessage):
                groq_messages.append({"role": "assistant", "content": msg.content})
        
        # Prepare request payload
        payload = {
            "messages": groq_messages,
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": False
        }
        
        # Add stop sequences if provided
        if stop:
            payload["stop"] = stop
        
        # Add any additional parameters
        payload.update(kwargs)
        
        # Make API request
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    json=payload,
                    headers=headers
                )
                response.raise_for_status()
                
                result = response.json()
                
                # Extract response content
                if "choices" in result and len(result["choices"]) > 0:
                    return result["choices"][0]["message"]["content"]
                else:
                    raise ValueError(f"Invalid response format from Groq API: {result}")
                    
            except httpx.HTTPStatusError as e:
                error_detail = ""
                try:
                    error_data = e.response.json()
                    error_detail = error_data.get("error", {}).get("message", str(e))
                except:
                    error_detail = str(e)
                
                raise Exception(f"Groq API error ({e.response.status_code}): {error_detail}")
            except Exception as e:
                raise Exception(f"Groq API request failed: {str(e)}")
    
    async def ainvoke(self, input_data, **kwargs):
        """LangChain async invoke method"""
        if isinstance(input_data, list):
            # List of messages
            return await self._acall(input_data, **kwargs)
        elif isinstance(input_data, str):
            # String input - convert to HumanMessage
            messages = [HumanMessage(content=input_data)]
            return await self._acall(messages, **kwargs)
        else:
            # Assume it's a formatted prompt
            return await self._acall(input_data.format_messages(), **kwargs)
    
    def invoke(self, input_data, **kwargs):
        """LangChain sync invoke method"""
        return asyncio.run(self.ainvoke(input_data, **kwargs))
    
    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> LLMResult:
        """Generate method for LangChain compatibility"""
        
        response_text = self._call(messages, stop, run_manager, **kwargs)
        generation = Generation(text=response_text)
        
        return LLMResult(generations=[[generation]])
    
    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs
    ) -> LLMResult:
        """Async generate method for LangChain compatibility"""
        
        response_text = await self._acall(messages, stop, run_manager, **kwargs)
        generation = Generation(text=response_text)
        
        return LLMResult(generations=[[generation]])
    
    def get_token_count(self, text: str) -> int:
        """Estimate token count (rough approximation)"""
        # Rough estimation: ~4 characters per token for English text
        return len(text) // 4
    
    def check_api_key(self) -> bool:
        """Test if API key is valid"""
        try:
            # Simple test call
            test_messages = [HumanMessage(content="Hello")]
            result = self._call(test_messages)
            return len(result) > 0
        except Exception:
            return False

class GroqAIAsync:
    """
    Standalone async Groq AI client for direct usage with Llama models
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "llama3-8b-8192",
        temperature: float = 0.1,
        max_tokens: int = 4000
    ):
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.base_url = "https://api.groq.com/openai/v1"
        
        if not self.api_key:
            raise ValueError("Groq API key not found. Set GROQ_API_KEY environment variable.")
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> str:
        """Direct chat completion call"""
        
        payload = {
            "messages": messages,
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": False
        }
        payload.update(kwargs)
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                json=payload,
                headers=headers
            )
            response.raise_for_status()
            
            result = response.json()
            return result["choices"][0]["message"]["content"]
    
    async def analyze_collection(
        self,
        collection_summary: str,
        frd_content: str
    ) -> Dict[str, Any]:
        """Analyze collection for module identification using Llama"""
        
        messages = [
            {
                "role": "system",
                "content": """You are an expert API testing architect. Analyze Postman collections and identify logical integration modules.

Respond with JSON containing modules with:
- module_name: descriptive name
- description: what this module does  
- requests: list of request names
- business_logic: explanation of business purpose
- test_scenarios: list of test scenarios

Focus on practical integration testing needs."""
            },
            {
                "role": "user", 
                "content": f"""Collection Summary:
{collection_summary}

FRD Content:
{frd_content[:2000]}...

Identify integration modules and return JSON array. Be practical and group related APIs together."""
            }
        ]
        
        response = await self.chat_completion(messages)
        
        try:
            # Try to parse JSON from response
            import re
            json_match = re.search(r'\[.*\]', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                # Try to find JSON object array
                json_match = re.search(r'\{.*\}', response, re.DOTALL)
                if json_match:
                    parsed = json.loads(json_match.group())
                    return [parsed] if not isinstance(parsed, list) else parsed
                else:
                    # Fallback parsing
                    return json.loads(response)
        except json.JSONDecodeError:
            # Return structured fallback
            return [{
                "module_name": "general",
                "description": "General API functionality",
                "requests": [],
                "business_logic": "Mixed API operations",
                "test_scenarios": ["Basic functionality test"]
            }]
    
    async def detect_dependencies(
        self,
        requests_data: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect dependencies between requests using Llama's reasoning"""
        
        messages = [
            {
                "role": "system",
                "content": """Analyze API requests to identify dependencies where one request's response data is used as input to another request.

Look for patterns like:
- Authentication tokens passed to subsequent requests
- IDs from create operations used in update/delete operations
- User data from login used in profile requests

Respond with JSON array of dependencies containing:
- source_request: name of request that provides data
- target_request: name of request that uses the data
- data_flow: description of what data flows between them
- extraction_script: JavaScript code to extract data
- validation_script: JavaScript code to validate data"""
            },
            {
                "role": "user",
                "content": f"""Analyze these requests for dependencies:
{json.dumps(requests_data[:15], indent=2)}  

Focus on realistic API integration patterns. Return JSON array of dependencies."""
            }
        ]
        
        response = await self.chat_completion(messages)
        
        try:
            import re
            json_match = re.search(r'\[.*\]', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                return json.loads(response)
        except json.JSONDecodeError:
            return []
    
    async def generate_test_script(
        self,
        module_name: str,
        module_requests: List[str],
        dependencies: List[Dict[str, Any]],
        business_logic: str = ""
    ) -> str:
        """Generate intelligent test script for module using Llama"""
        
        messages = [
            {
                "role": "system",
                "content": """You are an expert Postman test script writer. Generate comprehensive JavaScript test scripts for collection-level execution.

Include:
1. Pre-request setup for dependencies
2. Environment variable management  
3. Data extraction from responses
4. Validation logic for integration points
5. Error handling and logging
6. Performance monitoring

Write production-ready JavaScript code that follows Postman best practices."""
            },
            {
                "role": "user",
                "content": f"""Module: {module_name}
Business Logic: {business_logic}
Requests: {module_requests}
Dependencies: {json.dumps(dependencies, indent=2)}

Generate intelligent test script for this module. Focus on:
- Proper variable extraction from responses
- Validation of dependent data
- Error handling for integration points
- Performance tracking
- Clear logging for debugging"""
            }
        ]
        
        return await self.chat_completion(messages)