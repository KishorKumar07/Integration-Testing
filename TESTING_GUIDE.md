# Testing Guide for Integration Testing System

## 📋 Complete Postman Collection & Sample Files Created

I've created the following files for testing:

1. **`Integration_Testing_System.postman_collection.json`** - Main collection to test your API
2. **`sample_collection.json`** - Sample collection file for upload testing  
3. **`sample_frd.txt`** - Sample FRD document for upload testing

## 🚀 How to Test

### Step 1: Start Your FastAPI Server
```bash
python run.py
```
Server will be available at: `http://localhost:8000`

### Step 2: Import the Postman Collection
1. Open Postman
2. Import `Integration_Testing_System.postman_collection.json`
3. The collection will be added with 4 endpoints

### Step 3: Test the APIs

#### **🔍 1. Health Check** (GET)
- **URL**: `{{base_url}}/health` 
- **Purpose**: Verify the server is running
- **Expected Response**:
```json
{
  "status": "healthy",
  "timestamp": "2025-10-16T18:04:31Z"
}
```

#### **📤 2. Upload and Test - Complete Flow** (POST)
- **URL**: `{{base_url}}/upload-and-test`
- **Method**: POST (Form Data)
- **Files to Upload**:
  - `collection_file`: Select `sample_collection.json`
  - `frd_file`: Select `sample_frd.txt`

**Expected Response**:
```json
{
  "session_id": "uuid-string",
  "uploaded_files": {
    "collection": "uploads/session_collection.json",
    "frd": "uploads/session_frd.txt"  
  },
  "generated_subcollections": [
    "sub_collections/session_auth_collection.json",
    "sub_collections/session_user_collection.json",
    "sub_collections/session_product_collection.json"
  ],
  "report_locations": {
    "json": "reports/json/session_report.json",
    "pdf": "reports/pdf/session_report.pdf"
  },
  "module_flows": [
    {
      "module_name": "auth", 
      "description": "Module for auth related functionality",
      "requests": ["Login", "Refresh Token"],
      "dependencies": [],
      "estimated_duration": 10
    },
    {
      "module_name": "user",
      "description": "Module for user related functionality", 
      "requests": ["Get User Profile", "Update User Profile"],
      "dependencies": ["auth"],
      "estimated_duration": 10
    },
    {
      "module_name": "product",
      "description": "Module for product related functionality",
      "requests": ["Get All Products", "Create Product"], 
      "dependencies": ["auth"],
      "estimated_duration": 10
    }
  ],
  "execution_status": "completed",
  "execution_results": [...]
}
```

#### **📊 3. Get Session Reports** (GET)
- **URL**: `{{base_url}}/sessions/{{session_id}}/reports`
- **Purpose**: Retrieve report paths for a specific session
- **Note**: Uses the session_id from the previous request automatically

#### **🔐 4. Upload and Test - Auth Module Example** (POST)
- **URL**: `{{base_url}}/upload-and-test`
- **Purpose**: Test with specific auth-focused scenarios

## 🔧 Key Features Tested

### **✅ AI Analysis**
The sample files will trigger the AI analyzer to detect:
- **Auth Module**: Login, Refresh Token endpoints
- **User Module**: Profile management endpoints  
- **Product Module**: Product CRUD endpoints

### **✅ Variable Chaining**
The sample collection includes:
- `{{token}}` - JWT token from login
- `{{user_id}}` - User ID from login response
- `{{product_id}}` - Product ID from product creation
- `{{base_url}}` - Environment variable for API base URL

### **✅ Dependency Detection**
The system will detect:
- User endpoints depend on Auth (need `{{token}}`)
- Product creation depends on Auth (need `{{token}}`)

### **✅ Report Generation**
After processing, you'll get:
- JSON reports with detailed test results
- PDF reports with executive summaries
- Module-wise execution breakdowns

## 📈 Expected Module Detection

Based on the sample files, the AI should detect these modules:

1. **auth** - Authentication endpoints (Login, Refresh Token)
2. **user** - User management (Get Profile, Update Profile)  
3. **product** - Product management (Get Products, Create Product)

## 🔍 Test Script Examples

The Postman collection includes comprehensive test scripts:

```javascript
// Status validation
pm.test("Status code is 200", function () {
    pm.response.to.have.status(200);
});

// Response structure validation
pm.test("Response has session_id", function () {
    const jsonData = pm.response.json();
    pm.expect(jsonData).to.have.property('session_id');
    pm.environment.set('session_id', jsonData.session_id);
});

// Module detection validation
pm.test("Auth module detected", function () {
    const jsonData = pm.response.json();
    const authModule = jsonData.module_flows.find(m => m.module_name === 'auth');
    pm.expect(authModule).to.not.be.undefined;
});
```

## 🚨 Prerequisites

Make sure you have:
1. ✅ FastAPI server running (`python run.py`)
2. ✅ Newman CLI installed (`npm install -g newman`)
3. ✅ All Python dependencies installed (`pip install -r requirements.txt`)

## 📝 Notes

- The base_url is automatically set to `http://localhost:8000`
- Session IDs are automatically captured and reused
- File uploads use form-data format
- All responses include comprehensive validation tests

Start testing by running the **Health Check** first to ensure your server is working!