"""
Collection Chunker Utility
Handles large Postman collections by splitting them into manageable chunks
Uses intelligent grouping strategies for optimal module organization
"""

import json
import logging
from typing import Dict, List, Any, Optional
from pathlib import Path
from urllib.parse import urlparse
import re

logger = logging.getLogger(__name__)

class CollectionChunker:
    """
    Utility for chunking large Postman collections into manageable pieces
    
    Features:
    - Size-based chunking (max requests per chunk)
    - Endpoint grouping strategy (group by URL patterns)
    - Module-based grouping (group by naming patterns)
    - Dependency-aware chunking (keep related requests together)
    """
    
    def __init__(self):
        self.common_patterns = [
            r'/api/v\d+/auth/',
            r'/api/v\d+/users?/',
            r'/api/v\d+/products?/',
            r'/api/v\d+/orders?/',
            r'/api/v\d+/payments?/',
            r'/api/v\d+/admin/',
            r'/api/v\d+/reports?/',
        ]
    
    async def chunk_collection(
        self, 
        collection_data: Dict[str, Any], 
        max_chunk_size: int = 50,
        strategy: str = "endpoint_grouping"
    ) -> List[Dict[str, Any]]:
        """
        Split large collection into smaller chunks
        
        Args:
            collection_data: Original Postman collection
            max_chunk_size: Maximum requests per chunk
            strategy: Chunking strategy ('size_based', 'endpoint_grouping', 'module_based')
            
        Returns:
            List of collection chunks
        """
        
        logger.info(f"Chunking collection with strategy: {strategy}, max_size: {max_chunk_size}")
        
        try:
            # Extract all requests first
            all_requests = self._extract_all_requests(collection_data)
            total_requests = len(all_requests)
            
            logger.info(f"Total requests to chunk: {total_requests}")
            
            if total_requests <= max_chunk_size:
                logger.info("Collection size below threshold - no chunking needed")
                return [collection_data]
            
            # Apply chunking strategy
            if strategy == "size_based":
                chunks = self._chunk_by_size(all_requests, max_chunk_size)
            elif strategy == "endpoint_grouping":
                chunks = self._chunk_by_endpoint_groups(all_requests, max_chunk_size)
            elif strategy == "module_based":
                chunks = self._chunk_by_module_patterns(all_requests, max_chunk_size)
            else:
                raise ValueError(f"Unknown chunking strategy: {strategy}")
            
            # Convert request chunks back to collection format
            collection_chunks = []
            for i, chunk_requests in enumerate(chunks):
                chunk_collection = self._create_chunk_collection(
                    collection_data, chunk_requests, i + 1
                )
                collection_chunks.append(chunk_collection)
            
            logger.info(f"Created {len(collection_chunks)} chunks from collection")
            return collection_chunks
            
        except Exception as e:
            logger.error(f"Collection chunking failed: {str(e)}")
            # Fallback: return original collection as single chunk
            return [collection_data]
    
    def _extract_all_requests(self, collection_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract all requests with their folder context"""
        requests = []
        
        def extract_recursive(items, folder_path=""):
            for item in items:
                if 'request' in item:
                    # This is a request
                    request_info = {
                        'name': item.get('name', 'Unnamed Request'),
                        'method': item['request'].get('method', 'GET'),
                        'url': self._extract_url(item['request'].get('url', '')),
                        'folder_path': folder_path,
                        'raw_item': item,
                        'headers': item['request'].get('header', []),
                        'body': item['request'].get('body', {}),
                        'tests': item.get('event', [])
                    }
                    requests.append(request_info)
                elif 'item' in item:
                    # This is a folder
                    folder_name = item.get('name', 'Unnamed Folder')
                    new_path = f"{folder_path}/{folder_name}" if folder_path else folder_name
                    extract_recursive(item['item'], new_path)
        
        if 'item' in collection_data:
            extract_recursive(collection_data['item'])
        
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
    
    def _chunk_by_size(self, requests: List[Dict[str, Any]], max_chunk_size: int) -> List[List[Dict[str, Any]]]:
        """Simple size-based chunking"""
        chunks = []
        current_chunk = []
        
        for request in requests:
            if len(current_chunk) >= max_chunk_size:
                chunks.append(current_chunk)
                current_chunk = []
            current_chunk.append(request)
        
        if current_chunk:
            chunks.append(current_chunk)
        
        logger.info(f"Size-based chunking created {len(chunks)} chunks")
        return chunks
    
    def _chunk_by_endpoint_groups(self, requests: List[Dict[str, Any]], max_chunk_size: int) -> List[List[Dict[str, Any]]]:
        """Group requests by URL patterns and endpoint similarities"""
        
        # Group by URL patterns
        endpoint_groups = {}
        unmatched_requests = []
        
        for request in requests:
            url = request['url']
            group_key = self._get_endpoint_group(url)
            
            if group_key:
                if group_key not in endpoint_groups:
                    endpoint_groups[group_key] = []
                endpoint_groups[group_key].append(request)
            else:
                unmatched_requests.append(request)
        
        logger.info(f"Endpoint grouping identified {len(endpoint_groups)} groups")
        
        # Create chunks from groups
        chunks = []
        
        for group_key, group_requests in endpoint_groups.items():
            if len(group_requests) <= max_chunk_size:
                # Group fits in single chunk
                chunks.append(group_requests)
            else:
                # Split large group into multiple chunks
                group_chunks = self._chunk_by_size(group_requests, max_chunk_size)
                chunks.extend(group_chunks)
        
        # Handle unmatched requests
        if unmatched_requests:
            if len(unmatched_requests) <= max_chunk_size:
                chunks.append(unmatched_requests)
            else:
                unmatched_chunks = self._chunk_by_size(unmatched_requests, max_chunk_size)
                chunks.extend(unmatched_chunks)
        
        return chunks
    
    def _chunk_by_module_patterns(self, requests: List[Dict[str, Any]], max_chunk_size: int) -> List[List[Dict[str, Any]]]:
        """Group requests by module patterns (auth, user, product, etc.)"""
        
        module_groups = {
            'auth': [],
            'user': [],
            'product': [],
            'order': [],
            'payment': [],
            'admin': [],
            'report': [],
            'general': []
        }
        
        # Classify requests into modules
        for request in requests:
            module = self._classify_request_module(request)
            module_groups[module].append(request)
        
        logger.info(f"Module-based grouping distribution: {[(k, len(v)) for k, v in module_groups.items() if v]}")
        
        # Create chunks from modules
        chunks = []
        
        for module_name, module_requests in module_groups.items():
            if not module_requests:
                continue
                
            if len(module_requests) <= max_chunk_size:
                chunks.append(module_requests)
            else:
                # Split large modules
                module_chunks = self._chunk_by_size(module_requests, max_chunk_size)
                chunks.extend(module_chunks)
        
        return chunks
    
    def _get_endpoint_group(self, url: str) -> Optional[str]:
        """Determine endpoint group based on URL patterns"""
        
        url_lower = url.lower()
        
        # Check against common patterns
        for pattern in self.common_patterns:
            if re.search(pattern, url_lower):
                return pattern
        
        # Extract path-based grouping
        try:
            parsed = urlparse(url)
            path_parts = [p for p in parsed.path.split('/') if p]
            
            if len(path_parts) >= 2:
                # Use first two path segments as group key
                return f"/{path_parts[0]}/{path_parts[1]}"
            elif path_parts:
                return f"/{path_parts[0]}"
        except Exception:
            pass
        
        return None
    
    def _classify_request_module(self, request: Dict[str, Any]) -> str:
        """Classify request into module based on name, URL, and folder"""
        
        # Check name and URL for keywords
        text_to_check = f"{request['name']} {request['url']} {request['folder_path']}".lower()
        
        module_keywords = {
            'auth': ['auth', 'login', 'logout', 'token', 'signin', 'signup', 'register'],
            'user': ['user', 'profile', 'account', 'customer', 'member'],
            'product': ['product', 'item', 'catalog', 'inventory', 'goods'],
            'order': ['order', 'cart', 'purchase', 'checkout', 'basket'],
            'payment': ['payment', 'billing', 'invoice', 'transaction', 'charge'],
            'admin': ['admin', 'management', 'settings', 'config'],
            'report': ['report', 'analytics', 'dashboard', 'stats', 'metrics']
        }
        
        for module, keywords in module_keywords.items():
            if any(keyword in text_to_check for keyword in keywords):
                return module
        
        return 'general'
    
    def _create_chunk_collection(
        self, 
        original_collection: Dict[str, Any], 
        chunk_requests: List[Dict[str, Any]], 
        chunk_number: int
    ) -> Dict[str, Any]:
        """Create a new collection from chunk requests"""
        
        # Create new collection metadata
        chunk_collection = {
            'info': {
                'name': f"{original_collection['info']['name']} - Chunk {chunk_number}",
                'description': f"Auto-generated chunk {chunk_number} containing {len(chunk_requests)} requests",
                'schema': original_collection['info']['schema']
            },
            'item': [],
            'variable': original_collection.get('variable', []),
            'event': original_collection.get('event', [])
        }
        
        # Organize requests by folder structure
        folder_map = {}
        
        for request in chunk_requests:
            folder_path = request['folder_path']
            
            if not folder_path:
                # Root level request
                chunk_collection['item'].append(request['raw_item'])
            else:
                # Request in folder(s)
                self._add_request_to_folder_structure(
                    chunk_collection, request, folder_path, folder_map
                )
        
        logger.info(f"Created chunk collection with {len(chunk_requests)} requests")
        return chunk_collection
    
    def _add_request_to_folder_structure(
        self, 
        collection: Dict[str, Any], 
        request: Dict[str, Any], 
        folder_path: str,
        folder_map: Dict[str, Any]
    ):
        """Add request to appropriate folder in collection structure"""
        
        path_parts = folder_path.split('/')
        current_items = collection['item']
        current_path = ""
        
        # Navigate/create folder structure
        for part in path_parts:
            current_path = f"{current_path}/{part}" if current_path else part
            
            # Find existing folder or create new one
            folder_item = None
            for item in current_items:
                if item.get('name') == part and 'item' in item:
                    folder_item = item
                    break
            
            if not folder_item:
                # Create new folder
                folder_item = {
                    'name': part,
                    'item': []
                }
                current_items.append(folder_item)
                folder_map[current_path] = folder_item
            
            current_items = folder_item['item']
        
        # Add request to final folder
        current_items.append(request['raw_item'])
    
    async def analyze_collection_structure(self, collection_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze collection structure for optimal chunking"""
        
        requests = self._extract_all_requests(collection_data)
        
        # Analyze by different dimensions
        analysis = {
            'total_requests': len(requests),
            'folder_distribution': {},
            'method_distribution': {},
            'endpoint_groups': {},
            'module_distribution': {},
            'chunking_recommendation': {}
        }
        
        # Folder distribution
        for request in requests:
            folder = request['folder_path'] or 'root'
            analysis['folder_distribution'][folder] = analysis['folder_distribution'].get(folder, 0) + 1
        
        # Method distribution
        for request in requests:
            method = request['method']
            analysis['method_distribution'][method] = analysis['method_distribution'].get(method, 0) + 1
        
        # Endpoint group analysis
        for request in requests:
            group = self._get_endpoint_group(request['url']) or 'unmatched'
            analysis['endpoint_groups'][group] = analysis['endpoint_groups'].get(group, 0) + 1
        
        # Module distribution
        for request in requests:
            module = self._classify_request_module(request)
            analysis['module_distribution'][module] = analysis['module_distribution'].get(module, 0) + 1
        
        # Chunking recommendations
        total = len(requests)
        if total <= 50:
            analysis['chunking_recommendation'] = {
                'strategy': 'none',
                'reason': 'Collection size manageable without chunking'
            }
        elif len(analysis['endpoint_groups']) > 1:
            analysis['chunking_recommendation'] = {
                'strategy': 'endpoint_grouping',
                'reason': 'Multiple endpoint patterns detected',
                'estimated_chunks': len([v for v in analysis['endpoint_groups'].values() if v > 0])
            }
        else:
            analysis['chunking_recommendation'] = {
                'strategy': 'size_based',
                'reason': 'Large collection with uniform structure',
                'estimated_chunks': (total // 50) + 1
            }
        
        logger.info(f"Collection analysis completed: {analysis['chunking_recommendation']}")
        return analysis