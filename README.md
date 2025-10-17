# Backend Integration Testing System

A FastAPI-based system for automated integration testing of Postman collections with AI-powered analysis and Newman execution.

## Features

- **Upload & Process**: Accept Postman collection JSON and FRD documents
- **AI Analysis**: Automatically analyze and generate module-based sub-collections
- **Newman Integration**: Execute tests using Newman CLI with proper dependency management
- **Environment Chaining**: Support for variable chaining between requests using `{{token}}` syntax
- **Comprehensive Reports**: Generate detailed JSON and PDF reports
- **Local Storage**: All files and results stored locally without database dependencies

## Architecture

```
├── main.py                 # FastAPI application entry point
├── run.py                  # Startup script
├── requirements.txt        # Python dependencies
├── models/
│   └── schemas.py         # Pydantic models for request/response validation
├── services/
│   ├── ai_analyzer.py     # AI analysis for module detection and sub-collection generation
│   ├── newman_executor.py # Newman CLI execution and result parsing
│   └── report_generator.py # JSON and PDF report generation
├── utils/
│   ├── file_manager.py    # File handling utilities
│   └── logger_config.py   # Logging configuration
├── uploads/               # Uploaded files storage
├── sub_collections/       # Generated sub-collections
├── reports/
│   ├── json/             # JSON reports
│   └── pdf/              # PDF reports
└── logs/                 # Application logs
```

## Prerequisites

1. **Python 3.10+**
2. **Node.js** (for Newman CLI)
3. **Newman CLI**: Install globally with `npm install -g newman`

## Installation

1. **Navigate to the project directory**:
   ```bash
   cd integration-testing-system
   ```

2. **Install Python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Verify Newman installation**:
   ```bash
   newman --version
   ```

## Usage

### 1. Start the FastAPI Server

```bash
python run.py
```

The server will start at `http://localhost:8000`

### 2. API Documentation

Visit `http://localhost:8000/docs` for interactive API documentation (Swagger UI)

### 3. Upload and Test Endpoint

**POST** `/upload-and-test`

Upload a Postman collection and FRD document to start the complete testing flow.

**Parameters**:
- `collection_file` (file): Postman collection JSON file
- `frd_file` (file): Functional Requirement Document (text file)

**Response Example**:
```json
{
  "session_id": "uuid-string",
  "uploaded_files": {
    "collection": "uploads/session_collection.json",
    "frd": "uploads/session_frd.txt"
  },
  "generated_subcollections": [
    "sub_collections/session_auth_collection.json",
    "sub_collections/session_user_collection.json"
  ],
  "report_locations": {
    "json": "reports/json/session_report.json",
    "pdf": "reports/pdf/session_report.pdf"
  },
  "module_flows": [
    {
      "module_name": "auth",
      "description": "Authentication module",
      "requests": ["Login", "Get Token"],
      "dependencies": [],
      "estimated_duration": 10
    }
  ],
  "execution_status": "completed",
  "execution_results": [
    {
      "module_name": "auth",
      "status": "completed",
      "total_requests": 2,
      "passed_requests": 2,
      "failed_requests": 0
    }
  ]
}
```

### 4. Health Check

**GET** `/health`

Check if the service is running.

### 5. Get Session Reports

**GET** `/sessions/{session_id}/reports`

Retrieve report paths for a specific session.

## AI Analysis Process

The AI analyzer implements pattern-based analysis to:

1. **Parse Postman Collections**: Extract requests, headers, and test scripts
2. **Analyze FRD Documents**: Identify module patterns and requirements
3. **Group Requests**: Organize requests into logical modules based on:
   - URL patterns
   - Request names
   - FRD content analysis
4. **Detect Dependencies**: Analyze environment variable usage (`{{token}}`, etc.)
5. **Generate Sub-collections**: Create modular collections for each identified flow
6. **Create Test Scripts**: Add collection-level test scripts for validation

**AI Prompt Structure**: The analysis expects structured JSON output with module information, endpoints, and dependencies for optimal processing.

## Newman Execution

The system executes Newman with:

- **Environment Variables**: Automatic variable chaining between requests
- **Timeouts**: 30-second request timeout, 10-second script timeout
- **Detailed Logging**: Comprehensive execution logs and error capture
- **Report Generation**: JSON reports for each module execution

## Reports

### JSON Reports
- Detailed test results with request-level information
- Performance metrics and response times
- Error analysis and failure details
- AI analysis summary

### PDF Reports
- Executive summary with key metrics
- Module-wise execution details
- Failed request analysis
- Professional formatting with tables and charts

## Example Usage with cURL

```bash
# Upload and test
curl -X POST "http://localhost:8000/upload-and-test" \
  -H "accept: application/json" \
  -H "Content-Type: multipart/form-data" \
  -F "collection_file=@collection.json" \
  -F "frd_file=@requirements.txt"

# Health check
curl -X GET "http://localhost:8000/health"

# Get reports
curl -X GET "http://localhost:8000/sessions/{session_id}/reports"
```

## Troubleshooting

### Newman Not Found
- Ensure Node.js is installed
- Install Newman globally: `npm install -g newman`
- Check PATH configuration

### Permission Issues
- Ensure write permissions for uploads, reports, and logs directories
- Run with appropriate user permissions

### Memory Issues
- For large collections, consider adjusting Python memory limits
- Monitor log files for memory-related errors

## Development

### Adding New Module Patterns
Modify `services/ai_analyzer.py`:
```python
self.module_patterns = [
    r'your-new-pattern|alternative',
    # existing patterns...
]
```

### Custom Report Templates
Extend `services/report_generator.py` to add custom PDF layouts or additional report formats.

### Newman Configuration
Customize Newman execution parameters in `services/newman_executor.py` for your specific testing needs.

## License

This project is provided as-is for integration testing purposes. Ensure compliance with your organization's software usage policies.