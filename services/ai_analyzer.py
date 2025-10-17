"""
AI Analyzer Service
Analyzes Postman collections and FRD documents to generate module-based sub-collections
"""

import json
import logging
import re
from typing import Dict, List, Any, Tuple
from pathlib import Path

from models.schemas import ModuleFlow, AIAnalysisResult

logger = logging.getLogger(__name__)

class AIAnalyzer:
    """
    Service for analyzing Postman collections and generating sub-collections
    
    This service implements AI-like analysis logic to:
    1. Parse Postman collections and FRD documents
    2. Identify module flows and dependencies
    3. Generate sub-collections for each module
    4. Create test scripts for each sub-collection
    """
    
    def __init__(self):
        self.module_patterns = [
            r'auth|login|authentication',
            r'user|profile|account',
            r'product|item|catalog',
            r'order|purchase|cart',
            r'payment|billing|transaction',
            r'notification|email|sms',
            r'admin|management',
            r'report|analytics|dashboard'
        ]
    
    async def analyze_and_generate_subcollections(
        self, 
        collection_data: Dict[str, Any], 
        frd_content: str, 
        session_id: str
    ) -> Dict[str, Any]:
        """
        Main analysis method that processes collection and FRD
        
        Args:
            collection_data: Postman collection JSON data
            frd_content: FRD document content
            session_id: Unique session identifier
            
        Returns:
            Dictionary containing analysis results and generated sub-collections
        """
        
        logger.info(f"Starting AI analysis for session: {session_id}")
        
        try:
            # Step 1: Extract requests from collection
            requests = self._extract_requests_from_collection(collection_data)
            logger.info(f"Extracted {len(requests)} requests from collection")
            
            # Step 2: Analyze FRD to understand module structure
            frd_modules = self._analyze_frd_modules(frd_content)
            logger.info(f"Identified {len(frd_modules)} modules from FRD")
            
            # Step 3: Group requests into modules based on naming patterns and FRD
            module_flows = self._group_requests_into_modules(requests, frd_modules)
            logger.info(f"Grouped requests into {len(module_flows)} module flows")
            
            # Step 4: Detect dependencies between modules
            self._detect_module_dependencies(module_flows, requests)
            
            # Step 5: Generate sub-collections for each module
            sub_collections = self._generate_subcollections(
                collection_data, module_flows, session_id
            )
            
            # Step 6: Generate test scripts for each sub-collection
            test_scripts = self._generate_test_scripts(module_flows)
            
            # Step 7: Save sub-collections to files
            sub_collections_paths = await self._save_subcollections(
                sub_collections, test_scripts, session_id
            )
            
            # Prepare result
            result = {
                "module_flows": module_flows,
                "sub_collections": sub_collections,
                "sub_collections_paths": sub_collections_paths,
                "test_scripts": test_scripts,
                "analysis_summary": self._generate_analysis_summary(module_flows)
            }
            
            logger.info(f"AI analysis completed for session: {session_id}")
            return result
            
        except Exception as e:
            logger.error(f"AI analysis failed for session {session_id}: {str(e)}")
            raise
    
    def _extract_requests_from_collection(self, collection_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract all requests from Postman collection"""
        requests = []
        
        def extract_from_items(items):
            for item in items:
                if 'request' in item:
                    # This is a request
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
                    # This is a folder, recurse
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
    
    def _analyze_frd_modules(self, frd_content: str) -> List[Dict[str, Any]]:
        """
        Analyze FRD content to identify modules
        
        The AI prompt used internally expects structured JSON output with:
        {
            "modules": [
                {
                    "name": "module_name",
                    "description": "module_description", 
                    "endpoints": ["list", "of", "endpoints"],
                    "dependencies": ["dependent", "modules"]
                }
            ]
        }
        """
        
        modules = []
        
        # Simple pattern-based analysis (in a real implementation, this would use an LLM)
        frd_lower = frd_content.lower()
        
        # Look for common module indicators
        for pattern in self.module_patterns:
            if re.search(pattern, frd_lower):
                module_name = pattern.split('|')[0]  # Take first word as module name
                modules.append({
                    'name': module_name,
                    'description': f'Module for {module_name} related functionality',
                    'keywords': pattern.split('|'),
                    'endpoints': [],
                    'dependencies': []
                })
        
        # If no modules found, create a default one
        if not modules:
            modules.append({
                'name': 'general',
                'description': 'General API functionality',
                'keywords': ['general', 'api'],
                'endpoints': [],
                'dependencies': []
            })
        
        return modules
    
    def _group_requests_into_modules(
        self, 
        requests: List[Dict[str, Any]], 
        frd_modules: List[Dict[str, Any]]
    ) -> List[ModuleFlow]:
        """Group requests into module flows based on patterns and FRD analysis"""
        
        module_flows = []
        unassigned_requests = []
        
        for module_info in frd_modules:
            module_requests = []
            
            # Match requests to modules based on name patterns
            for request in requests:
                request_name = request['name'].lower()
                request_url = request['url'].lower()
                
                # Check if request matches any module keywords
                for keyword in module_info['keywords']:
                    if keyword in request_name or keyword in request_url:
                        module_requests.append(request['name'])
                        break
                else:
                    # If no match found for any module, add to unassigned
                    if request not in [r for mf in module_flows for r in mf.requests]:
                        unassigned_requests.append(request['name'])
            
            if module_requests:
                module_flow = ModuleFlow(
                    module_name=module_info['name'],
                    description=module_info['description'],
                    requests=module_requests,
                    dependencies=[],
                    estimated_duration=len(module_requests) * 5  # 5 seconds per request
                )
                module_flows.append(module_flow)
        
        # Create a general module for unassigned requests
        if unassigned_requests:
            general_flow = ModuleFlow(
                module_name='general',
                description='General API requests',
                requests=unassigned_requests,
                dependencies=[],
                estimated_duration=len(unassigned_requests) * 5
            )
            module_flows.append(general_flow)
        
        return module_flows
    
    def _detect_module_dependencies(
        self, 
        module_flows: List[ModuleFlow], 
        requests: List[Dict[str, Any]]
    ):
        """Detect dependencies between modules based on variable usage"""
        
        # Create a map of request names to their variable outputs/inputs
        variable_map = {}
        
        for request in requests:
            request_name = request['name']
            
            # Check for variable assignments in test scripts
            tests = request.get('tests', [])
            variables_set = []
            variables_used = []
            
            for test in tests:
                if test.get('listen') == 'test':
                    script = test.get('script', {}).get('exec', [])
                    script_text = '\n'.join(script) if isinstance(script, list) else str(script)
                    
                    # Look for variable assignments
                    var_assignments = re.findall(r'pm\.environment\.set\(["\']([^"\']+)["\']', script_text)
                    variables_set.extend(var_assignments)
            
            # Check for variable usage in URL, headers, body
            url = request.get('url', '')
            variables_used.extend(re.findall(r'\{\{([^}]+)\}\}', str(url)))
            
            headers = request.get('headers', [])
            for header in headers:
                if isinstance(header, dict):
                    variables_used.extend(re.findall(r'\{\{([^}]+)\}\}', str(header.get('value', ''))))
            
            variable_map[request_name] = {
                'sets': variables_set,
                'uses': variables_used
            }
        
        # Detect dependencies
        for i, module_flow in enumerate(module_flows):
            dependencies = set()
            
            # Check what variables this module uses
            module_variables_used = set()
            for request_name in module_flow.requests:
                if request_name in variable_map:
                    module_variables_used.update(variable_map[request_name]['uses'])
            
            # Check which other modules provide these variables
            for j, other_module in enumerate(module_flows):
                if i != j:  # Don't check against self
                    other_module_variables_set = set()
                    for request_name in other_module.requests:
                        if request_name in variable_map:
                            other_module_variables_set.update(variable_map[request_name]['sets'])
                    
                    # If this module uses variables that another module sets, add dependency
                    if module_variables_used.intersection(other_module_variables_set):
                        dependencies.add(other_module.module_name)
            
            module_flow.dependencies = list(dependencies)
    
    def _generate_subcollections(
        self, 
        original_collection: Dict[str, Any], 
        module_flows: List[ModuleFlow], 
        session_id: str
    ) -> List[Dict[str, Any]]:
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
            
            # Add requests for this module with enhanced test scripts
            for request_name in module_flow.requests:
                if request_name in request_map:
                    request_item = request_map[request_name].copy()
                    
                    # Add test scripts for specific request types
                    test_script = self._generate_request_test_script(request_name, request_item)
                    if test_script:
                        if 'event' not in request_item:
                            request_item['event'] = []
                        
                        # Add test script
                        test_event = {
                            "listen": "test",
                            "script": {
                                "type": "text/javascript",
                                "exec": test_script.split('\n')
                            }
                        }
                        request_item['event'].append(test_event)
                    
                    sub_collection['item'].append(request_item)
            
            sub_collections.append(sub_collection)
        
        return sub_collections
    
    def _generate_request_test_script(self, request_name: str, request_item: Dict[str, Any]) -> str:
        """Generate test script for individual requests"""
        
        request_lower = request_name.lower()
        
        # Login/Register requests - extract tokens
        if 'login' in request_lower:
            return """
if (pm.response.code === 200) {
    const jsonData = pm.response.json();
    if (jsonData.accessToken) {
        pm.environment.set("accessToken", jsonData.accessToken);
        console.log("[SUCCESS] Access token saved:", jsonData.accessToken.substring(0, 20) + "...");
    }
    if (jsonData.refreshToken) {
        pm.environment.set("refreshToken", jsonData.refreshToken);
    }
    // Check if this is admin login
    if (jsonData.user && jsonData.user.role === "admin") {
        pm.environment.set("adminAccessToken", jsonData.accessToken);
        console.log("[SUCCESS] Admin access token saved");
    }
}"""
        
        elif 'register' in request_lower:
            return """
if (pm.response.code === 201) {
    const jsonData = pm.response.json();
    if (jsonData.accessToken) {
        pm.environment.set("accessToken", jsonData.accessToken);
        console.log("[SUCCESS] Registration successful, access token saved");
    }
    if (jsonData.user && jsonData.user._id) {
        pm.environment.set("userId", jsonData.user._id);
    }
}"""
        
        # Product creation - extract product ID
        elif 'create' in request_lower and 'product' in request_lower:
            return """
if (pm.response.code === 201) {
    const jsonData = pm.response.json();
    if (jsonData.product && jsonData.product._id) {
        pm.environment.set("productId", jsonData.product._id);
        console.log("[SUCCESS] Product created, ID saved:", jsonData.product._id);
    }
}"""
        
        # Order creation - extract order ID
        elif 'create' in request_lower and 'order' in request_lower:
            return """
if (pm.response.code === 201) {
    const jsonData = pm.response.json();
    if (jsonData.order && jsonData.order._id) {
        pm.environment.set("orderId", jsonData.order._id);
        console.log("[SUCCESS] Order created, ID saved:", jsonData.order._id);
    }
}"""
        
        # General success validation
        else:
            return """
// Basic response validation
if (pm.response.code < 400) {
    console.log("[SUCCESS] Request successful:", pm.info.requestName);
} else {
    console.log("[ERROR] Request failed:", pm.info.requestName, "Status:", pm.response.code);
}"""
    
    def _generate_test_scripts(self, module_flows: List[ModuleFlow]) -> Dict[str, str]:
        """Generate collection-level test scripts for each module"""
        
        test_scripts = {}
        
        for module_flow in module_flows:
            # Check if module contains authentication requests
            has_auth = any('auth' in req.lower() or 'login' in req.lower() for req in module_flow.requests)
            has_admin = any('admin' in req.lower() for req in module_flow.requests)
            
            # Generate authentication setup script
            auth_setup = ""
            if has_auth or any('customer' in req.lower() for req in module_flow.requests):
                auth_setup = f"""
// Authentication Setup for Customer
if (!pm.environment.get("accessToken")) {{
    console.log("Setting up customer authentication...");
    
    // Get customer login credentials
    const customerEmail = pm.environment.get("customerEmail") || "customer@test.com";
    const customerPassword = pm.environment.get("customerPassword") || "password123";
    
    // Customer login request
    pm.sendRequest({{
        url: pm.environment.get("baseUrl") + "/api/auth/login",
        method: 'POST',
        header: {{
            'Content-Type': 'application/json'
        }},
        body: {{
            mode: 'raw',
            raw: JSON.stringify({{
                email: customerEmail,
                password: customerPassword
            }})
        }}
    }}, function (err, response) {{
        if (!err && response.code === 200) {{
            const jsonData = response.json();
            if (jsonData.accessToken) {{
                pm.environment.set("accessToken", jsonData.accessToken);
                console.log("[SUCCESS] Customer access token obtained");
            }}
            if (jsonData.refreshToken) {{
                pm.environment.set("refreshToken", jsonData.refreshToken);
            }}
        }} else {{
            console.log("[ERROR] Failed to get customer token:", err || response.code);
        }}
    }});
}}
"""
            
            if has_admin:
                auth_setup += f"""
// Authentication Setup for Admin
if (!pm.environment.get("adminAccessToken")) {{
    console.log("Setting up admin authentication...");
    
    // Get admin login credentials
    const adminEmail = pm.environment.get("adminEmail") || "admin@test.com";
    const adminPassword = pm.environment.get("adminPassword") || "admin123";
    
    // Admin login request
    pm.sendRequest({{
        url: pm.environment.get("baseUrl") + "/api/auth/login",
        method: 'POST',
        header: {{
            'Content-Type': 'application/json'
        }},
        body: {{
            mode: 'raw',
            raw: JSON.stringify({{
                email: adminEmail,
                password: adminPassword
            }})
        }}
    }}, function (err, response) {{
        if (!err && response.code === 200) {{
            const jsonData = response.json();
            if (jsonData.accessToken) {{
                pm.environment.set("adminAccessToken", jsonData.accessToken);
                console.log("[SUCCESS] Admin access token obtained");
            }}
        }} else {{
            console.log("[ERROR] Failed to get admin token:", err || response.code);
        }}
    }});
}}
"""
            
            script = f"""
// Collection-level test script for {module_flow.module_name} module
// Generated automatically for integration testing
{auth_setup}
pm.test("Module {module_flow.module_name} - Collection Status", function () {{
    console.log("Starting {module_flow.module_name} module execution");
    console.log("Requests in this module: {len(module_flow.requests)}");
    console.log("Dependencies: {', '.join(module_flow.dependencies)}");
}});

pm.test("Environment Variables Check", function () {{
    // Check if required environment variables are set
    const requiredVars = ["baseUrl", "customerEmail"];
    
    requiredVars.forEach(varName => {{
        const value = pm.environment.get(varName);
        pm.expect(value).to.not.be.undefined;
        console.log(`[OK] ${{varName}}: ${{value}}`);
    }});
}});

// Set collection start time
pm.globals.set("{module_flow.module_name}_start_time", new Date().getTime());
"""
            
            test_scripts[module_flow.module_name] = script.strip()
        
        return test_scripts
    
    async def _save_subcollections(
        self, 
        sub_collections: List[Dict[str, Any]], 
        test_scripts: Dict[str, str], 
        session_id: str
    ) -> List[str]:
        """Save sub-collections and test scripts to files"""
        
        sub_collections_paths = []
        
        for i, sub_collection in enumerate(sub_collections):
            # Generate filename
            module_name = sub_collection['info']['name'].split(' - ')[-1].lower().replace(' ', '_')
            filename = f"sub_collections/{session_id}_{module_name}_collection.json"
            
            # Add collection-level test script if available
            if module_name in test_scripts:
                pre_request_script = {
                    "listen": "prerequest",
                    "script": {
                        "type": "text/javascript",
                        "exec": test_scripts[module_name].split('\n')
                    }
                }
                sub_collection.setdefault('event', []).append(pre_request_script)
            
            # Save to file
            Path("sub_collections").mkdir(exist_ok=True)
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(sub_collection, f, indent=2, ensure_ascii=True)
            
            sub_collections_paths.append(filename)
            logger.info(f"Saved sub-collection: {filename}")
        
        return sub_collections_paths
    
    def _generate_analysis_summary(self, module_flows: List[ModuleFlow]) -> str:
        """Generate a summary of the analysis results"""
        
        total_requests = sum(len(mf.requests) for mf in module_flows)
        modules_with_deps = [mf for mf in module_flows if mf.dependencies]
        
        summary = f"""
AI Analysis Summary:
- Total modules identified: {len(module_flows)}
- Total requests: {total_requests}
- Modules with dependencies: {len(modules_with_deps)}
- Estimated total execution time: {sum(mf.estimated_duration or 0 for mf in module_flows)} seconds

Module Details:
"""
        
        for mf in module_flows:
            summary += f"- {mf.module_name}: {len(mf.requests)} requests"
            if mf.dependencies:
                summary += f" (depends on: {', '.join(mf.dependencies)})"
            summary += "\n"
        
        return summary.strip()