"""
Pydantic models for request/response validation
"""

from datetime import datetime
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field

class ModuleFlow(BaseModel):
    """Model representing a module flow"""
    module_name: str
    description: str
    requests: List[str]
    dependencies: List[str] = []
    estimated_duration: Optional[int] = None  # in seconds

class TestResult(BaseModel):
    """Model for individual test results"""
    request_name: str
    status: str  # "passed", "failed", "skipped"
    response_code: Optional[int] = None
    response_time: Optional[float] = None  # in milliseconds
    assertions: List[Dict[str, Any]] = []
    error_message: Optional[str] = None

class ModuleExecutionResult(BaseModel):
    """Model for module execution results"""
    module_name: str
    collection_path: str
    status: str  # "completed", "failed", "partial"
    start_time: datetime
    end_time: datetime
    duration: float  # in seconds
    total_requests: int
    passed_requests: int
    failed_requests: int
    test_results: List[TestResult]
    newman_output: Optional[str] = None
    error_message: Optional[str] = None

class TestExecutionResponse(BaseModel):
    """Response model for test execution"""
    session_id: str
    execution_results: List[ModuleExecutionResult]
    overall_status: str
    total_duration: float
    summary: Dict[str, Any]

class UploadResponse(BaseModel):
    """Response model for upload and test endpoint"""
    session_id: str = Field(..., description="Unique session identifier")
    uploaded_files: Dict[str, str] = Field(..., description="Paths of uploaded files")
    generated_subcollections: List[str] = Field(..., description="Paths of generated sub-collections")
    report_locations: Dict[str, str] = Field(..., description="Report file locations")
    module_flows: List[ModuleFlow] = Field(..., description="Detected module flows")
    execution_status: str = Field(..., description="Overall execution status")
    execution_results: List[ModuleExecutionResult] = Field(..., description="Detailed execution results")
    timestamp: datetime = Field(default_factory=datetime.now)

class AIAnalysisResult(BaseModel):
    """Model for AI analysis results"""
    module_flows: List[ModuleFlow]
    sub_collections: List[Dict[str, Any]]
    sub_collections_paths: List[str]
    test_scripts: Dict[str, str]
    analysis_summary: str