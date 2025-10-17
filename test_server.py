"""
Simple Test API Server for Newman Testing
Provides mock endpoints that match the collection structure
"""

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import List, Optional, Annotated
import uvicorn
import json
import jwt
from datetime import datetime, timedelta

app = FastAPI(title="Test API Server", version="1.0.0")
security = HTTPBearer(auto_error=False)

# JWT settings
JWT_SECRET = "test_secret_key"
JWT_ALGORITHM = "HS256"

# Authentication helpers
def create_token(user_data: dict, is_admin: bool = False) -> str:
    payload = {
        "user_id": user_data["_id"],
        "email": user_data["email"],
        "role": "admin" if is_admin else user_data.get("role", "customer"),
        "exp": datetime.utcnow() + timedelta(hours=24)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if not credentials:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

def verify_admin(current_user: dict = Depends(verify_token)):
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user

def optional_auth(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if not credentials:
        return None
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except:
        return None

# Mock data
products = [
    {
        "_id": "prod1",
        "title": "Test Product 1",
        "description": "A test product",
        "price": 99.99,
        "stock": 10,
        "category": "electronics"
    }
]

users = []
orders = []

# Request models
class ProductCreate(BaseModel):
    title: str
    description: str
    price: float
    stock: int
    category: str
    images: List[str] = []

class UserRegister(BaseModel):
    email: str
    password: str
    name: Optional[str] = None
    fullName: Optional[str] = None
    
    @property
    def display_name(self) -> str:
        return self.name or self.fullName or "Unknown User"

class UserLogin(BaseModel):
    email: str
    password: str

class OrderCreate(BaseModel):
    items: List[dict]
    shippingAddress: dict

# Product endpoints
@app.get("/api/products")
async def list_products(
    category: Optional[str] = None,
    minPrice: Optional[float] = None,
    maxPrice: Optional[float] = None,
    sortBy: Optional[str] = None,
    order: Optional[str] = None,
    page: int = 1,
    limit: int = 10
):
    """List products with filtering and pagination"""
    filtered_products = products.copy()
    
    if category:
        filtered_products = [p for p in filtered_products if p["category"] == category]
    
    if minPrice is not None:
        filtered_products = [p for p in filtered_products if p["price"] >= minPrice]
    
    if maxPrice is not None:
        filtered_products = [p for p in filtered_products if p["price"] <= maxPrice]
    
    return {
        "products": filtered_products,
        "total": len(filtered_products),
        "page": page,
        "limit": limit,
        "totalPages": 1
    }

@app.post("/api/products")
async def create_product(product: ProductCreate, current_user: dict = Depends(verify_admin)):
    """Create a new product (admin only)"""
    new_product = product.dict()
    new_product["_id"] = f"prod{len(products) + 1}"
    products.append(new_product)
    
    return {
        "message": "Product created successfully",
        "product": new_product
    }

@app.get("/api/products/{product_id}")
async def get_product(product_id: str):
    """Get a specific product"""
    product = next((p for p in products if p["_id"] == product_id), None)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    return {"product": product}

@app.put("/api/products/{product_id}")
async def update_product(product_id: str, updates: dict, current_user: dict = Depends(verify_admin)):
    """Update a product (admin only)"""
    product = next((p for p in products if p["_id"] == product_id), None)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    product.update(updates)
    return {
        "message": "Product updated successfully",
        "product": product
    }

@app.delete("/api/products/{product_id}")
async def delete_product(product_id: str, current_user: dict = Depends(verify_admin)):
    """Delete a product (admin only)"""
    global products
    product_exists = any(p["_id"] == product_id for p in products)
    if not product_exists:
        raise HTTPException(status_code=404, detail="Product not found")
    
    products = [p for p in products if p["_id"] != product_id]
    return {"message": "Product deleted successfully"}

# User endpoints
@app.post("/api/auth/register")
async def register(user_data: UserRegister):
    """Register a new user"""
    # Check if user already exists
    if any(u["email"] == user_data.email for u in users):
        raise HTTPException(status_code=409, detail="User already exists")
    
    new_user = {
        "_id": f"user{len(users) + 1}",
        "email": user_data.email,
        "fullName": user_data.display_name,
        "role": "customer"
    }
    users.append(new_user)
    
    # Generate tokens
    access_token = create_token(new_user)
    refresh_token = f"refresh_{access_token[-20:]}"
    
    return {
        "message": "User registered successfully",
        "user": new_user,
        "accessToken": access_token,
        "refreshToken": refresh_token,
        "token": access_token  # For backward compatibility
    }

@app.post("/api/auth/login")
async def login(credentials: UserLogin):
    """User login"""
    user = next((u for u in users if u["email"] == credentials.email), None)
    if not user:
        # Create a mock user for testing
        user = {
            "_id": "user_test",
            "email": credentials.email,
            "fullName": "Test User",
            "role": "customer"
        }
        users.append(user)
    
    # Check for admin credentials
    is_admin = credentials.email == "admin@test.com" or "admin" in credentials.email.lower()
    if is_admin:
        user["role"] = "admin"
    
    # Generate tokens
    access_token = create_token(user, is_admin)
    refresh_token = f"refresh_{access_token[-20:]}"
    
    return {
        "message": "Login successful",
        "user": user,
        "accessToken": access_token,
        "refreshToken": refresh_token
    }

@app.get("/api/auth/me")
async def get_current_user(current_user: dict = Depends(verify_token)):
    """Get current user profile"""
    user = next((u for u in users if u["_id"] == current_user["user_id"]), None)
    if not user:
        # Fallback: return user data from token
        user = {
            "_id": current_user["user_id"],
            "email": current_user["email"],
            "fullName": "Token User",
            "role": current_user["role"]
        }
    
    return {"user": user}

# Order endpoints
@app.post("/api/orders")
async def create_order(order_data: OrderCreate, current_user: dict = Depends(verify_token)):
    """Create a new order"""
    new_order = {
        "_id": f"order{len(orders) + 1}",
        "userId": current_user["user_id"],
        "items": order_data.items,
        "shippingAddress": order_data.shippingAddress,
        "status": "pending",
        "total": 99.99,  # Mock total
        "createdAt": datetime.utcnow().isoformat() + "Z"
    }
    orders.append(new_order)
    
    return {
        "message": "Order created successfully",
        "order": new_order
    }

@app.get("/api/orders")
async def list_orders(current_user: dict = Depends(verify_admin)):
    """List orders (admin) or user orders"""
    return {
        "orders": orders,
        "total": len(orders)
    }

@app.get("/api/orders/my")
async def get_my_orders(current_user: dict = Depends(verify_token)):
    """Get current user's orders"""
    user_orders = [o for o in orders if o["userId"] == current_user["user_id"]]
    return {
        "orders": user_orders,
        "total": len(user_orders)
    }

@app.put("/api/orders/{order_id}")
async def update_order_status(order_id: str, updates: dict, current_user: dict = Depends(verify_admin)):
    """Update order status (admin only)"""
    order = next((o for o in orders if o["_id"] == order_id), None)
    if not order:
        # Create a mock order for testing if none exists
        if not orders:
            mock_order = {
                "_id": order_id,
                "userId": "user_mock",
                "items": [{"productId": "prod1", "quantity": 1}],
                "shippingAddress": {"street": "123 Test St", "city": "Test City"},
                "status": "pending",
                "total": 99.99,
                "createdAt": datetime.utcnow().isoformat() + "Z"
            }
            orders.append(mock_order)
            order = mock_order
        else:
            raise HTTPException(status_code=404, detail="Order not found")
    
    order.update(updates)
    return {
        "message": "Order updated successfully",
        "order": order
    }

# Health check
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "message": "Test API server is running",
        "endpoints": {
            "products": len(products),
            "users": len(users),
            "orders": len(orders)
        }
    }

if __name__ == "__main__":
    print("🚀 Starting Test API Server on http://localhost:4000")
    print("📖 API Documentation: http://localhost:4000/docs")
    print("💾 Mock data endpoints ready for Newman testing")
    print("")
    
    uvicorn.run(
        "test_server:app",
        host="0.0.0.0",
        port=4000,
        reload=True,
        log_level="info"
    )
