#!/usr/bin/env python3
"""
Startup script for the Integration Testing System
"""

import uvicorn
import logging
from pathlib import Path

# Ensure directories exist
directories = [
    "uploads",
    "sub_collections", 
    "reports/json",
    "reports/pdf",
    "logs"
]

for directory in directories:
    Path(directory).mkdir(parents=True, exist_ok=True)

if __name__ == "__main__":
    # Configure uvicorn logging
    logging.basicConfig(level=logging.INFO)
    
    print("🚀 Starting Integration Testing System...")
    print("📊 Server will be available at: http://localhost:8000")
    print("📖 API Documentation: http://localhost:8000/docs")
    print("💾 All files stored locally - no database required")
    print("🔧 Ensure Newman CLI is installed: npm install -g newman")
    print("")
    
    # Start the server
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )