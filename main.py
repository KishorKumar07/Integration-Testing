"""
FastAPI Backend Integration Testing System
Handles Postman collection analysis, sub-collection generation, and Newman execution
"""

import os
import json
import uuid
import logging
import asyncio
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse
import aiofiles

from models.schemas import (
    UploadResponse, 
    TestExecutionResponse, 
    ModuleFlow, 
    TestResult
)
from services.ai_analyzer import AIAnalyzer
from services.newman_executor import NewmanExecutor
from services.report_generator import ReportGenerator
from utils.file_manager import FileManager
from utils.logger_config import setup_logging

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)

# Import LangGraph AI analyzer conditionally after logging is set up
try:
    from services.langgraph_ai_analyzer import LangGraphAIAnalyzer
    LANGGRAPH_AVAILABLE = True
    logger.info("LangGraph AI analyzer available")
except ImportError as e:
    logger.warning(f"LangGraph AI analyzer not available: {e}")
    LANGGRAPH_AVAILABLE = False
    LangGraphAIAnalyzer = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle application lifespan events"""
    # Startup
    directories = [
        "uploads",
        "sub_collections", 
        "reports/json",
        "reports/pdf",
        "logs"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
    
    logger.info("Application started - directories created")
    
    yield
    
    # Shutdown (if needed)
    logger.info("Application shutting down")

# Initialize FastAPI app with lifespan
app = FastAPI(
    title="Integration Testing System", 
    version="1.0.0",
    lifespan=lifespan
)

# Initialize services
file_manager = FileManager()

# Choose AI analyzer based on environment configuration
use_langgraph_ai = os.getenv("USE_LANGGRAPH_AI", "false").lower() == "true"
ai_provider = os.getenv("AI_PROVIDER", "groq")  # groq, openai, or anthropic
ai_model = os.getenv("AI_MODEL", "llama3-8b-8192")

if use_langgraph_ai and LANGGRAPH_AVAILABLE:
    try:
        # Use advanced LangGraph AI analyzer
        ai_analyzer = LangGraphAIAnalyzer(ai_provider=ai_provider, model=ai_model)
        logger.info(f"Using LangGraph AI analyzer with {ai_provider}/{ai_model}")
    except Exception as e:
        logger.warning(f"Failed to initialize LangGraph AI analyzer: {e}")
        logger.info("Falling back to pattern-based analyzer")
        ai_analyzer = AIAnalyzer()
else:
    # Use simple pattern-based analyzer
    ai_analyzer = AIAnalyzer()
    if use_langgraph_ai and not LANGGRAPH_AVAILABLE:
        logger.warning("LangGraph AI requested but not available - using pattern-based analyzer")
    else:
        logger.info("Using pattern-based AI analyzer")

newman_executor = NewmanExecutor()
report_generator = ReportGenerator()

@app.post("/upload-and-test", response_model=UploadResponse)
async def upload_and_test(
    collection_file: UploadFile = File(..., description="Postman collection JSON file"),
    frd_file: UploadFile = File(..., description="Functional Requirement Document")
):
    """
    Main endpoint that handles the complete testing flow:
    1. Upload and save files
    2. AI analysis to generate sub-collections
    3. Execute tests using Newman
    4. Generate reports
    """
    
    session_id = str(uuid.uuid4())
    logger.info(f"Starting new testing session: {session_id}")
    
    try:
        # Step 1: Upload and save files
        collection_path = await file_manager.save_uploaded_file(
            collection_file, "uploads", f"{session_id}_collection.json"
        )
        frd_path = await file_manager.save_uploaded_file(
            frd_file, "uploads", f"{session_id}_frd.txt"
        )
        
        logger.info(f"Files uploaded: {collection_path}, {frd_path}")
        
        # Step 2: Load and validate collection
        collection_data = await file_manager.load_json_file(collection_path)
        frd_content = await file_manager.load_text_file(frd_path)
        
        # Step 3: AI Analysis to generate sub-collections
        logger.info("Starting AI analysis...")
        analysis_result = await ai_analyzer.analyze_and_generate_subcollections(
            collection_data, frd_content, session_id
        )
        
        # Step 4: Execute tests using Newman
        logger.info("Starting Newman execution...")
        execution_results = await newman_executor.execute_all_subcollections(
            analysis_result["sub_collections"], session_id
        )
        
        # Step 5: Generate reports
        logger.info("Generating reports...")
        report_paths = await report_generator.generate_reports(
            execution_results, analysis_result, session_id
        )
        
        # Step 6: Prepare response
        response = UploadResponse(
            session_id=session_id,
            uploaded_files={
                "collection": collection_path,
                "frd": frd_path
            },
            generated_subcollections=analysis_result["sub_collections_paths"],
            report_locations=report_paths,
            module_flows=analysis_result["module_flows"],
            execution_status="completed",
            execution_results=execution_results
        )
        
        logger.info(f"Testing session completed: {session_id}")
        return response
        
    except Exception as e:
        logger.error(f"Error in testing session {session_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Testing failed: {str(e)}")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

@app.get("/sessions/{session_id}/reports")
async def get_session_reports(session_id: str):
    """Get report paths for a specific session"""
    try:
        json_report_path = f"reports/json/{session_id}_report.json"
        pdf_report_path = f"reports/pdf/{session_id}_report.pdf"
        
        reports = {}
        if Path(json_report_path).exists():
            reports["json"] = json_report_path
        if Path(pdf_report_path).exists():
            reports["pdf"] = pdf_report_path
            
        return {"session_id": session_id, "reports": reports}
        
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Reports not found: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)