"""
Simplified Groq AI Analyzer
Direct integration with Groq API without LangChain dependencies
"""

import os
import json
import asyncio
import logging
from typing import Dict, List, Any, Optional
import httpx
from pathlib import Path
import re

from models.schemas import ModuleFlow

logger = logging.getLogger(__name__)

class SimpleGroqAnalyzer:
    """
    Simplified Groq AI analyzer for API collection analysis
    Uses direct HTTP calls to Groq API without LangChain dependencies
    """
    
    def __init__(self, api_key: Optional[str] = None, model: str = "llama3-8b-8192"):
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.model = model
        self.base_url = "https://api.groq.com/openai/v1"
        
        if not self.api_key:
            raise ValueError("Groq API key not found. Set GROQ_API_KEY environment variable.")
    
    async def analyze_and_generate_subcollections(
        self, 
        collection_data: Dict[str, Any], 
        frd_content: str, 
        session_id: str
    ) -> Dict[str, Any]:
        """
        Main analysis method using direct Groq API calls
        """
        logger.info(f"Starting Groq AI analysis for session: {session_id}")
        
        try:
            # Step 1: Extract requests from collection
            requests = self._extract_requests_from_collection(collection_data)
            logger.info(f"Extracted {len(requests)} requests from collection")
            
            # Step 2: AI analysis for modules
            ai_modules = await self._analyze_modules_with_groq(requests, frd_content)
            logger.info(f"AI identified {len(ai_modules)} modules")
            
            # Step 3: AI dependency detection
            dependencies = await self._detect_dependencies_with_groq(requests)
            logger.info(f"AI detected {len(dependencies)} dependencies")
            
            # Step 4: Convert to ModuleFlow objects
            module_flows = self._create_module_flows(ai_modules, dependencies)
            
            # Step 5: Generate sub-collections
            sub_collections = self._generate_subcollections(
                collection_data, module_flows, session_id
            )
            
            # Step 6: Generate AI test scripts
            test_scripts = await self._generate_test_scripts_with_groq(module_flows)
            
            # Step 7: Save sub-collections with scripts
            sub_collections_paths = await self._save_subcollections(
                sub_collections, test_scripts, session_id
            )
            
            result = {
                "module_flows": module_flows,
                "sub_collections": sub_collections,
                "sub_collections_paths": sub_collections_paths,
                "test_scripts": test_scripts,
                "analysis_summary": self._generate_analysis_summary(module_flows)
            }
            
            logger.info(f"Groq AI analysis completed for session: {session_id}")
            return result
            
        except Exception as e:
            logger.error(f"Groq AI analysis failed for session {session_id}: {str(e)}")
            raise
    
    async def _groq_api_call(self, messages: List[Dict[str, str]]) -> str:
        """Make a direct API call to Groq"""
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.1,
            "max_tokens": 4000,
            "stream": False
        }
        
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
                if "choices" in result and len(result["choices"]) > 0:
                    return result["choices"][0]["message"]["content"]
                else:
                    raise ValueError(f"Invalid response from Groq API: {result}")
                    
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
    
    async def _analyze_modules_with_groq(self, requests: List[Dict[str, Any]], frd_content: str) -> List[Dict[str, Any]]:
        """Use Groq AI to identify modules"""
        
        request_summary = "\n".join([
            f"- {req['method']} {req['name']}: {req['url']}"
            for req in requests[:20]  # Limit for API efficiency
        ])
        
        if len(requests) > 20:
            request_summary += f"\n... and {len(requests) - 20} more requests"
        
        messages = [
            {
                "role": "system",
                "content": """You are an expert API testing architect. Analyze Postman collections and identify logical integration modules.

Respond with JSON array containing modules with:
- module_name: descriptive name
- description: what this module does
- requests: list of request names that belong to this module
- business_logic: explanation of business purpose
- test_scenarios: list of test scenarios

Focus on practical integration testing needs. Group related APIs together."""
            },
            {
                "role": "user",
                "content": f"""Collection Summary:
{request_summary}

FRD Content:
{frd_content[:2000]}...

Analyze and identify integration modules. Return JSON array of modules."""
            }
        ]
        
        try:
            response = await self._groq_api_call(messages)
            
            # Parse JSON from response
            json_match = re.search(r'\[.*\]', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                # Try to find single object
                json_match = re.search(r'\{.*\}', response, re.DOTALL)
                if json_match:
                    parsed = json.loads(json_match.group())
                    return [parsed] if not isinstance(parsed, list) else parsed
                else:
                    return json.loads(response)
                    
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"Failed to parse AI module response: {e}")
            # Fallback to pattern-based analysis
            return self._fallback_module_analysis(requests)
    
    async def _detect_dependencies_with_groq(self, requests: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Use Groq AI to detect dependencies"""
        
        formatted_requests = []
        for req in requests[:15]:  # Limit for API efficiency
            formatted_requests.append({
                'name': req['name'],
                'method': req['method'],
                'url': req['url'],
                'variables_in_url': re.findall(r'\{\{([^}]+)\}\}', req['url'])
            })
        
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
{json.dumps(formatted_requests, indent=2)}

Focus on realistic API integration patterns. Return JSON array of dependencies."""
            }
        ]
        
        try:
            response = await self._groq_api_call(messages)
            
            # Parse JSON from response
            json_match = re.search(r'\[.*\]', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            else:
                return json.loads(response)
                
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"Failed to parse AI dependency response: {e}")
            return []
    
    async def _generate_test_scripts_with_groq(self, module_flows: List[ModuleFlow]) -> Dict[str, str]:
        """Generate test scripts using Groq AI"""
        
        scripts = {}
        
        for module_flow in module_flows:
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
                    "content": f"""Module: {module_flow.module_name}
Description: {module_flow.description}
Requests: {module_flow.requests}
Dependencies: {module_flow.dependencies}

Generate intelligent test script for this module. Focus on:
- Proper variable extraction from responses
- Validation of dependent data
- Error handling for integration points
- Performance tracking
- Clear logging for debugging"""
                }
            ]
            
            try:
                response = await self._groq_api_call(messages)
                scripts[module_flow.module_name] = response
                logger.info(f"Generated AI script for module: {module_flow.module_name}")
            except Exception as e:
                logger.warning(f"Failed to generate script for {module_flow.module_name}: {e}")
                scripts[module_flow.module_name] = self._generate_fallback_script(module_flow)
        
        return scripts
    
    def _extract_requests_from_collection(self, collection_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract all requests from Postman collection"""
        requests = []
        
        def extract_from_items(items):
            for item in items:
                if 'request' in item:
                    request_info = {
                        'name': item.get('name', 'Unnamed Request'),
                        'method': item['request'].get('method', 'GET'),
                        'url': self._extract_url(item['request'].get('url', '')),
                        'headers': item['request'].get('header', []),
                        'body': item['request'].get('body', {}),
                        'tests': item.get('event', []),
                        'raw_item': item
                    }
                    requests.append(request_info)
                elif 'item' in item:
                    extract_from_items(item['item'])
        
        if 'item' in collection_data:
            extract_from_items(collection_data['item'])
        
        return requests
    
    def _extract_url(self, url_data) -> str:
        """Extract URL string from Postman URL object"""
        if isinstance(url_data, str):
            return url_data
        elif isinstance(url_data, dict):
            if 'raw' in url_data:
                return url_data['raw']
            elif 'host' in url_data:
                host = url_data['host']
                path = url_data.get('path', [])
                if isinstance(host, list):
                    host = '.'.join(host)
                if isinstance(path, list):
                    path = '/'.join(path)
                return f"{host}/{path}"
        return ""
    
    def _create_module_flows(self, ai_modules: List[Dict[str, Any]], dependencies: List[Dict[str, Any]]) -> List[ModuleFlow]:
        """Convert AI analysis to ModuleFlow objects"""
        
        module_flows = []
        
        for module in ai_modules:
            # Find dependencies for this module
            module_deps = []
            for dep in dependencies:
                target_req = dep.get('target_request', '')
                if target_req in module.get('requests', []):
                    # This module has a dependency
                    for other_module in ai_modules:
                        if dep.get('source_request', '') in other_module.get('requests', []):
                            dep_name = other_module.get('module_name', '')
                            if dep_name and dep_name not in module_deps:
                                module_deps.append(dep_name)
            
            module_flow = ModuleFlow(
                module_name=module.get('module_name', 'unknown'),
                description=module.get('description', ''),
                requests=module.get('requests', []),
                dependencies=module_deps,
                estimated_duration=len(module.get('requests', [])) * 8
            )
            module_flows.append(module_flow)
        
        return module_flows
    
    def _generate_subcollections(self, original_collection: Dict[str, Any], module_flows: List[ModuleFlow], session_id: str) -> List[Dict[str, Any]]:
        """Generate sub-collections for each module"""
        
        sub_collections = []
        
        # Create a map of request names to their full data
        request_map = {}
        
        def map_requests(items):
            for item in items:
                if 'request' in item:
                    request_map[item.get('name', 'Unnamed Request')] = item
                elif 'item' in item:
                    map_requests(item['item'])
        
        if 'item' in original_collection:
            map_requests(original_collection['item'])
        
        # Generate sub-collection for each module
        for module_flow in module_flows:
            sub_collection = {
                'info': {
                    'name': f"{original_collection['info']['name']} - {module_flow.module_name}",
                    'description': module_flow.description,
                    'schema': original_collection['info']['schema']
                },
                'item': [],
                'variable': original_collection.get('variable', []),
                'event': original_collection.get('event', [])
            }
            
            # Add requests for this module
            for request_name in module_flow.requests:
                if request_name in request_map:
                    sub_collection['item'].append(request_map[request_name])
            
            sub_collections.append(sub_collection)
        
        return sub_collections
    
    async def _save_subcollections(self, sub_collections: List[Dict[str, Any]], test_scripts: Dict[str, str], session_id: str) -> List[str]:
        """Save sub-collections with AI-generated scripts"""
        
        sub_collections_paths = []
        
        for sub_collection in sub_collections:
            module_name = sub_collection['info']['name'].split(' - ')[-1].lower().replace(' ', '_')
            filename = f"sub_collections/{session_id}_{module_name}_groq_collection.json"
            
            # Add AI-generated test script
            if module_name in test_scripts:
                ai_script = {
                    "listen": "prerequest",
                    "script": {
                        "type": "text/javascript",
                        "exec": test_scripts[module_name].split('\n')
                    }
                }
                sub_collection.setdefault('event', []).append(ai_script)
            
            # Save to file
            Path("sub_collections").mkdir(exist_ok=True)
            with open(filename, 'w') as f:
                json.dump(sub_collection, f, indent=2)
            
            sub_collections_paths.append(filename)
            logger.info(f"Saved Groq sub-collection: {filename}")
        
        return sub_collections_paths
    
    def _fallback_module_analysis(self, requests: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Fallback module analysis when AI fails"""
        
        modules = []
        
        # Simple pattern-based grouping
        patterns = {
            'auth': ['auth', 'login', 'token', 'signin', 'signup'],
            'user': ['user', 'profile', 'account', 'customer'],
            'product': ['product', 'item', 'catalog', 'inventory'],
            'order': ['order', 'cart', 'purchase', 'checkout'],
            'payment': ['payment', 'billing', 'transaction']
        }
        
        for module_name, keywords in patterns.items():
            module_requests = []
            for request in requests:
                request_text = f"{request['name']} {request['url']}".lower()
                if any(keyword in request_text for keyword in keywords):
                    module_requests.append(request['name'])
            
            if module_requests:
                modules.append({
                    'module_name': module_name,
                    'description': f'{module_name.capitalize()} related functionality',
                    'requests': module_requests,
                    'business_logic': f'Handles {module_name} operations',
                    'test_scenarios': [f'{module_name} functionality test']
                })
        
        # Add unmatched requests to general module
        all_matched = set()
        for module in modules:
            all_matched.update(module['requests'])
        
        unmatched = [req['name'] for req in requests if req['name'] not in all_matched]
        if unmatched:
            modules.append({
                'module_name': 'general',
                'description': 'General API functionality',
                'requests': unmatched,
                'business_logic': 'Mixed API operations',
                'test_scenarios': ['General functionality test']
            })
        
        return modules
    
    def _generate_fallback_script(self, module_flow: ModuleFlow) -> str:
        """Generate fallback script when AI fails"""
        
        return f'''// Collection-level test script for {module_flow.module_name} module
// Generated fallback script for integration testing

pm.test("{module_flow.module_name} Module - Basic Setup", function () {{
    console.log("Starting {module_flow.module_name} module execution");
    console.log("Requests in this module: {len(module_flow.requests)}");
    console.log("Dependencies: {', '.join(module_flow.dependencies)}");
}});

pm.test("Environment Variables Check", function () {{
    const requiredVars = ["base_url"];
    requiredVars.forEach(varName => {{
        const value = pm.environment.get(varName);
        pm.expect(value).to.not.be.undefined;
        console.log(`✓ ${{varName}}: ${{value}}`);
    }});
}});

pm.test("Response Status Check", function () {{
    if (pm.response) {{
        pm.expect(pm.response.code).to.be.oneOf([200, 201, 202, 204]);
        console.log(`Response status: ${{pm.response.code}}`);
    }}
}});
'''
    
    def _generate_analysis_summary(self, module_flows: List[ModuleFlow]) -> str:
        """Generate analysis summary"""
        
        total_requests = sum(len(mf.requests) for mf in module_flows)
        modules_with_deps = [mf for mf in module_flows if mf.dependencies]
        
        return f"""Groq AI Analysis Summary:
- AI Provider: groq/llama3-8b-8192
- Total modules identified: {len(module_flows)}
- Total requests: {total_requests}
- Modules with dependencies: {len(modules_with_deps)}
- Estimated total execution time: {sum(mf.estimated_duration or 0 for mf in module_flows)} seconds

Module Details:
""" + "\n".join([
    f"- {mf.module_name}: {len(mf.requests)} requests" + 
    (f" (depends on: {', '.join(mf.dependencies)})" if mf.dependencies else "")
    for mf in module_flows
])