# AI-Enhanced Integration Testing System Setup

## Overview

This enhanced version uses **LangGraph** with **real AI models** (OpenAI/Anthropic) for intelligent API analysis, dependency detection, and test script generation.

## Key Improvements

### 1. **Real AI Analysis** (No More Pattern Matching!)
- **LangGraph Multi-Agent System**: Specialized agents for different analysis tasks
- **OpenAI/Anthropic Integration**: Uses actual LLMs for intelligent analysis
- **Context-Aware Processing**: Understands API interconnections and business logic

### 2. **Smart Dependency Detection**
- **Data Flow Analysis**: AI identifies how APIs pass data between each other
- **Automated Script Generation**: Creates JavaScript extraction and validation code
- **Variable Chaining**: Automatically handles `{{variable}}` dependencies

### 3. **Large Collection Handling**
- **Intelligent Chunking**: Splits collections >100 requests using smart strategies
- **Endpoint Grouping**: Groups related endpoints together
- **Module-Based Organization**: Organizes by business logic modules

## Installation

### 1. Install AI Dependencies

```bash
pip install -r requirements_ai.txt
```

### 2. Set Up Environment Variables

Copy the example environment file:
```bash
cp .env.example .env
```

Configure your API keys in `.env`:
```env
# Enable AI features
USE_LANGGRAPH_AI=true

# Choose provider
AI_PROVIDER=openai  # or anthropic
AI_MODEL=gpt-4-turbo-preview

# Add your API keys
OPENAI_API_KEY=your_actual_openai_key_here
ANTHROPIC_API_KEY=your_actual_anthropic_key_here
```

### 3. Install Newman (if not already installed)

```bash
npm install -g newman
```

## Usage

### Basic Usage (Pattern-Based - Default)
```bash
# Uses simple pattern matching (no API keys needed)
USE_LANGGRAPH_AI=false python run.py
```

### AI-Powered Usage (Recommended)
```bash
# Uses real AI analysis (requires API keys)
USE_LANGGRAPH_AI=true python run.py
```

## AI Features in Action

### 1. **Module Identification**
```python
# AI analyzes your collection and FRD to identify:
modules = [
    {
        "module_name": "authentication",
        "description": "User login and token management",
        "requests": ["POST /login", "POST /refresh-token", "POST /logout"],
        "business_logic": "Handles user authentication flow with JWT tokens",
        "test_scenarios": ["Valid login", "Invalid credentials", "Token refresh"]
    },
    {
        "module_name": "user_management", 
        "description": "User CRUD operations",
        "requests": ["GET /users", "POST /users", "PUT /users/{id}"],
        "dependencies": ["authentication"]  # AI detected this dependency
    }
]
```

### 2. **Smart Dependency Detection**
```javascript
// AI generates intelligent test scripts like:
pm.test("Extract user ID from login response", function () {
    const response = pm.response.json();
    
    // AI-detected data flow: login response → user requests
    if (response.user && response.user.id) {
        pm.environment.set("current_user_id", response.user.id);
        pm.environment.set("auth_token", response.access_token);
        console.log("✓ Extracted user_id:", response.user.id);
    } else {
        pm.test.skip("Login failed - skipping user ID extraction");
    }
});

// Validation for dependent requests
pm.test("Validate user ID is available", function () {
    const userId = pm.environment.get("current_user_id");
    pm.expect(userId).to.not.be.undefined;
    pm.expect(userId).to.match(/^\\d+$/); // Numeric ID validation
});
```

### 3. **Large Collection Chunking**
```bash
# For collections with >100 requests, AI automatically:
Original Collection (250 requests)
├── Chunk 1: Authentication Module (15 requests)
├── Chunk 2: User Management Module (45 requests)  
├── Chunk 3: Product Catalog Module (67 requests)
├── Chunk 4: Order Processing Module (89 requests)
└── Chunk 5: Payment & Reporting Module (34 requests)
```

## Configuration Options

### AI Providers
- **OpenAI**: `gpt-4-turbo-preview`, `gpt-3.5-turbo-1106`
- **Anthropic**: `claude-3-sonnet-20240229`, `claude-3-haiku-20240307`

### Chunking Strategies
- `endpoint_grouping`: Group by URL patterns (default)
- `module_based`: Group by business logic modules
- `size_based`: Simple size-based splitting

### Environment Variables
```env
USE_LANGGRAPH_AI=true          # Enable AI features
AI_PROVIDER=openai             # or anthropic
AI_MODEL=gpt-4-turbo-preview   # Model selection
MAX_COLLECTION_SIZE=100        # Chunking threshold
CHUNKING_STRATEGY=endpoint_grouping
```

## API Response Changes

With AI enabled, responses include:
```json
{
  "session_id": "abc-123",
  "execution_order": ["auth", "users", "products", "orders"],
  "intelligent_scripts": {
    "auth": "// AI-generated authentication test script...",
    "users": "// AI-generated user management script..."
  },
  "analysis_summary": "LangGraph AI Analysis Summary:\n- AI Provider: openai/gpt-4-turbo-preview\n- Total modules identified: 4\n- Modules with dependencies: 3\n- Execution order optimized: auth → users → products → orders"
}
```

## File Structure

```
sub_collections/
├── {session_id}_auth_ai_collection.json      # AI-generated auth module
├── {session_id}_users_ai_collection.json     # AI-generated user module
└── {session_id}_products_ai_collection.json  # AI-generated product module

reports/json/
├── {session_id}_auth_newman.json            # Auth execution results
├── {session_id}_users_newman.json           # User execution results
└── {session_id}_report.json                 # Combined AI analysis report
```

## Cost Considerations

- **OpenAI GPT-4**: ~$0.01-0.03 per request analysis
- **Anthropic Claude-3**: ~$0.008-0.024 per request analysis
- **Large collections**: Chunking reduces API calls and costs
- **Fallback**: System falls back to pattern matching if AI fails

## Troubleshooting

### AI Features Not Working
1. Check API keys are set correctly
2. Verify `USE_LANGGRAPH_AI=true`
3. Ensure AI dependencies are installed: `pip install -r requirements_ai.txt`

### Large Collections Timing Out
1. Reduce `MAX_COLLECTION_SIZE` in `.env`
2. Use `size_based` chunking strategy for faster processing
3. Consider using GPT-3.5 instead of GPT-4 for speed

### Newman Execution Fails
1. Verify Newman is installed: `newman --version`
2. Check collection file paths in generated sub-collections
3. Review Newman output in execution results