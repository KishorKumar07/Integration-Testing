"""
Newman Executor Service
Handles execution of Postman collections using Newman CLI with proper subprocess management
"""

import json
import subprocess
import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
import tempfile
import os

from models.schemas import ModuleExecutionResult, TestResult

logger = logging.getLogger(__name__)

class NewmanExecutor:
    """
    Service for executing Postman collections using Newman CLI
    
    Features:
    - Subprocess management for Newman execution
    - Environment variable chaining
    - Detailed result parsing
    - Error handling and logging
    - JSON report generation
    """
    
    def __init__(self):
        # Try to find Newman executable path
        self.newman_path = self._find_newman_path()
        self.temp_env_files = []
    
    async def execute_all_subcollections(
        self, 
        sub_collections: List[Dict[str, Any]], 
        session_id: str
    ) -> List[ModuleExecutionResult]:
        """
        Execute all sub-collections in dependency order
        
        Args:
            sub_collections: List of sub-collection data
            session_id: Session identifier for tracking
            
        Returns:
            List of execution results for each module
        """
        
        logger.info(f"Starting Newman execution for session: {session_id}")
        
        try:
            # Create environment file for variable chaining
            env_file = await self._create_environment_file(session_id)
            
            execution_results = []
            
            # Execute each sub-collection
            for i, sub_collection in enumerate(sub_collections):
                module_name = sub_collection['info']['name'].split(' - ')[-1]
                collection_path = f"sub_collections/{session_id}_{module_name.lower().replace(' ', '_')}_collection.json"
                
                logger.info(f"Executing module: {module_name}")
                
                result = await self._execute_single_collection(
                    collection_path, env_file, module_name, session_id
                )
                execution_results.append(result)
                
                # If execution failed, log and continue with next module
                if result.status == "failed":
                    logger.warning(f"Module {module_name} execution failed: {result.error_message}")
            
            logger.info(f"Newman execution completed for session: {session_id}")
            return execution_results
            
        except Exception as e:
            logger.error(f"Newman execution failed for session {session_id}: {str(e)}")
            raise
        finally:
            # Cleanup temporary files
            await self._cleanup_temp_files()
    
    async def _execute_single_collection(
        self, 
        collection_path: str, 
        env_file: str, 
        module_name: str, 
        session_id: str
    ) -> ModuleExecutionResult:
        """Execute a single collection and parse results"""
        
        start_time = datetime.now()
        
        try:
            # Prepare Newman command
            output_file = f"reports/json/{session_id}_{module_name.lower().replace(' ', '_')}_newman.json"
            
            command = [
                self.newman_path,
                "run", collection_path,
                "-e", env_file,
                "--reporters", "json",
                "--reporter-json-export", output_file,
                "--timeout-request", "30000",  # 30 second timeout
                "--timeout-script", "10000",   # 10 second script timeout
                "--bail",  # Stop on first failure (optional)
                "--verbose"
            ]
            
            logger.info(f"Running Newman command: {' '.join(command)}")
            
            # Execute Newman command
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=os.getcwd()
            )
            
            stdout, stderr = await process.communicate()
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            # Parse Newman output with error handling
            try:
                newman_output = stdout.decode('utf-8', errors='replace') + stderr.decode('utf-8', errors='replace')
            except UnicodeDecodeError:
                newman_output = stdout.decode('cp1252', errors='replace') + stderr.decode('cp1252', errors='replace')
            
            # Parse results from JSON report
            test_results = []
            total_requests = 0
            passed_requests = 0
            failed_requests = 0
            
            if Path(output_file).exists():
                with open(output_file, 'r', encoding='utf-8') as f:
                    newman_report = json.load(f)
                
                # Parse test results from Newman report
                test_results, total_requests, passed_requests, failed_requests = \
                    self._parse_newman_report(newman_report)
            
            # Determine execution status
            if process.returncode == 0:
                status = "completed"
            elif failed_requests > 0:
                status = "partial"
            else:
                status = "failed"
            
            result = ModuleExecutionResult(
                module_name=module_name,
                collection_path=collection_path,
                status=status,
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                total_requests=total_requests,
                passed_requests=passed_requests,
                failed_requests=failed_requests,
                test_results=test_results,
                newman_output=newman_output[:5000] if newman_output else None,  # Limit output size
                error_message=stderr.decode('utf-8', errors='replace') if stderr else None
            )
            
            logger.info(
                f"Module {module_name} completed: "
                f"{passed_requests}/{total_requests} requests passed"
            )
            
            return result
            
        except Exception as e:
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            logger.error(f"Error executing module {module_name}: {str(e)}")
            
            return ModuleExecutionResult(
                module_name=module_name,
                collection_path=collection_path,
                status="failed",
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                total_requests=0,
                passed_requests=0,
                failed_requests=0,
                test_results=[],
                newman_output=None,
                error_message=str(e)
            )
    
    def _parse_newman_report(self, newman_report: Dict[str, Any]) -> tuple:
        """Parse Newman JSON report to extract test results"""
        
        test_results = []
        
        # Get run summary
        run = newman_report.get('run', {})
        executions = run.get('executions', [])
        
        total_requests = len(executions)
        passed_requests = 0
        failed_requests = 0
        
        for execution in executions:
            item = execution.get('item', {})
            request_name = item.get('name', 'Unknown Request')
            
            # Get response information
            response = execution.get('response', {})
            response_code = response.get('code')
            response_time = response.get('responseTime')
            
            # Parse assertions
            assertions = []
            assertion_status = "passed"
            
            for assertion in execution.get('assertions', []):
                assertion_result = {
                    'assertion': assertion.get('assertion', ''),
                    'skipped': assertion.get('skipped', False),
                    'error': assertion.get('error', {})
                }
                assertions.append(assertion_result)
                
                if assertion.get('error'):
                    assertion_status = "failed"
            
            # Determine overall request status
            if execution.get('requestError'):
                status = "failed"
                failed_requests += 1
            elif assertion_status == "failed":
                status = "failed" 
                failed_requests += 1
            else:
                status = "passed"
                passed_requests += 1
            
            test_result = TestResult(
                request_name=request_name,
                status=status,
                response_code=response_code,
                response_time=response_time,
                assertions=assertions,
                error_message=str(execution.get('requestError', {})) if execution.get('requestError') else None
            )
            
            test_results.append(test_result)
        
        return test_results, total_requests, passed_requests, failed_requests
    
    async def _create_environment_file(self, session_id: str) -> str:
        """Create Newman environment file for variable chaining"""
        
        # Get base URL from environment or use default for local testing
        import os
        base_url = os.getenv("DEFAULT_BASE_URL", "http://localhost:4000")
        
        env_data = {
            "id": f"{session_id}-environment",
            "name": f"Integration Test Environment - {session_id}",
            "values": [
                {
                    "key": "baseUrl",
                    "value": base_url,
                    "enabled": True
                },
                {
                    "key": "base_url",
                    "value": base_url,
                    "enabled": True
                },
                {
                    "key": "api_base_url", 
                    "value": base_url,
                    "enabled": True
                },
                {
                    "key": "host",
                    "value": base_url.split("//")[-1].split("/")[0] if "//" in base_url else base_url,
                    "enabled": True
                },
                {
                    "key": "session_id",
                    "value": session_id,
                    "enabled": True
                },
                {
                    "key": "timestamp",
                    "value": datetime.now().isoformat(),
                    "enabled": True
                },
                {
                    "key": "customerEmail",
                    "value": "customer@test.com",
                    "enabled": True
                },
                {
                    "key": "customerPassword",
                    "value": "password123",
                    "enabled": True
                },
                {
                    "key": "customerName",
                    "value": "Test Customer",
                    "enabled": True
                },
                {
                    "key": "adminEmail",
                    "value": "admin@test.com",
                    "enabled": True
                },
                {
                    "key": "adminPassword",
                    "value": "admin123",
                    "enabled": True
                },
                {
                    "key": "adminName",
                    "value": "Test Admin",
                    "enabled": True
                },
                {
                    "key": "accessToken",
                    "value": "",
                    "enabled": True
                },
                {
                    "key": "adminAccessToken",
                    "value": "",
                    "enabled": True
                },
                {
                    "key": "refreshToken",
                    "value": "",
                    "enabled": True
                },
                {
                    "key": "productId",
                    "value": "prod1",
                    "enabled": True
                },
                {
                    "key": "orderId",
                    "value": "order1",
                    "enabled": True
                }
            ]
        }
        
        # Create temporary environment file
        env_file = f"temp_env_{session_id}.json"
        with open(env_file, 'w', encoding='utf-8') as f:
            json.dump(env_data, f, indent=2, ensure_ascii=True)
        
        self.temp_env_files.append(env_file)
        logger.info(f"Created environment file: {env_file}")
        
        return env_file
    
    async def _cleanup_temp_files(self):
        """Clean up temporary environment files"""
        
        for env_file in self.temp_env_files:
            try:
                if Path(env_file).exists():
                    Path(env_file).unlink()
                    logger.info(f"Cleaned up temp file: {env_file}")
            except Exception as e:
                logger.warning(f"Failed to cleanup {env_file}: {str(e)}")
        
        self.temp_env_files.clear()
    
    def _find_newman_path(self) -> str:
        """Find Newman executable path on different platforms"""
        import shutil
        import platform
        
        # First try to find newman in PATH
        newman_path = shutil.which("newman")
        if newman_path:
            return newman_path
            
        # On Windows, try common npm global install locations
        if platform.system() == "Windows":
            import os
            possible_paths = [
                os.path.expanduser("~\\AppData\\Roaming\\npm\\newman.cmd"),
                os.path.expanduser("~\\AppData\\Local\\npm\\newman.cmd"),
                "C:\\Users\\ACER\\AppData\\Roaming\\npm\\newman.cmd",
            ]
            
            for path in possible_paths:
                if os.path.exists(path):
                    logger.info(f"Found Newman at: {path}")
                    return path
        
        # Fallback to assuming newman is in PATH
        logger.warning("Newman path not found, using 'newman' assuming it's in PATH")
        return "newman"
    
    def check_newman_installation(self) -> bool:
        """Check if Newman CLI is installed and accessible"""
        
        try:
            result = subprocess.run(
                [self.newman_path, "--version"], 
                capture_output=True, 
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                logger.info(f"Newman version: {result.stdout.strip()}")
                return True
            else:
                logger.error("Newman not found or not working")
                return False
                
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            logger.error(f"Newman check failed: {str(e)}")
            return False
    
    async def get_execution_summary(
        self, 
        execution_results: List[ModuleExecutionResult]
    ) -> Dict[str, Any]:
        """Generate execution summary from results"""
        
        total_modules = len(execution_results)
        completed_modules = len([r for r in execution_results if r.status == "completed"])
        failed_modules = len([r for r in execution_results if r.status == "failed"])
        partial_modules = len([r for r in execution_results if r.status == "partial"])
        
        total_requests = sum(r.total_requests for r in execution_results)
        total_passed = sum(r.passed_requests for r in execution_results)
        total_failed = sum(r.failed_requests for r in execution_results)
        total_duration = sum(r.duration for r in execution_results)
        
        summary = {
            "total_modules": total_modules,
            "completed_modules": completed_modules,
            "failed_modules": failed_modules,
            "partial_modules": partial_modules,
            "total_requests": total_requests,
            "total_passed_requests": total_passed,
            "total_failed_requests": total_failed,
            "total_duration_seconds": total_duration,
            "success_rate": (total_passed / total_requests * 100) if total_requests > 0 else 0,
            "module_success_rate": (completed_modules / total_modules * 100) if total_modules > 0 else 0
        }
        
        return summary