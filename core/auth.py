"""
Authentication and authorization for multi-user support
"""
import hashlib
import secrets
import datetime
import logging
from typing import Dict, Optional, Tuple
from functools import wraps
from flask import request, jsonify, g

# Try to import jwt, provide helpful error if missing
try:
    import jwt
except ImportError:
    raise ImportError("PyJWT is required. Install with: pip install PyJWT")

logger = logging.getLogger(__name__)

# Secret key for JWT (should be in environment variable)
SECRET_KEY = None


def init_auth(secret_key: str):
    """Initialize authentication with secret key"""
    global SECRET_KEY
    SECRET_KEY = secret_key
    logger.info("Authentication initialized")


def hash_password(password: str) -> str:
    """Hash password with salt"""
    salt = secrets.token_hex(16)
    hash_obj = hashlib.sha256(f"{salt}{password}".encode()).hexdigest()
    return f"{salt}:{hash_obj}"


def verify_password(password: str, hashed: str) -> bool:
    """Verify password against hash"""
    try:
        salt, hash_value = hashed.split(':')
        new_hash = hashlib.sha256(f"{salt}{password}".encode()).hexdigest()
        return new_hash == hash_value
    except:
        return False


def generate_token(user_id: str, username: str, role: str = "user") -> str:
    """Generate JWT token"""
    if not SECRET_KEY:
        raise ValueError("Auth not initialized. Call init_auth() first.")
    
    payload = {
        'user_id': user_id,
        'username': username,
        'role': role,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)
    }
    
    return jwt.encode(payload, SECRET_KEY, algorithm='HS256')


def verify_token(token: str) -> Optional[Dict]:
    """Verify JWT token"""
    if not SECRET_KEY:
        logger.error("Auth not initialized")
        return None
    
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("Token expired")
        return None
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token: {e}")
        return None


def require_auth(f):
    """Decorator to require authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        
        if not auth_header:
            return jsonify({"error": "No authorization token"}), 401
        
        try:
            parts = auth_header.split(' ')
            if len(parts) != 2 or parts[0].lower() != 'bearer':
                return jsonify({"error": "Invalid authorization header format"}), 401
            
            token = parts[1]
            payload = verify_token(token)
            
            if not payload:
                return jsonify({"error": "Invalid or expired token"}), 401
            
            g.user = payload
            return f(*args, **kwargs)
        
        except Exception as e:
            logger.error(f"Auth error: {e}")
            return jsonify({"error": "Authentication failed"}), 401
    
    return decorated_function


def require_admin(f):
    """Decorator to require admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        
        if not auth_header:
            return jsonify({"error": "No authorization token"}), 401
        
        try:
            token = auth_header.split(' ')[1]
            payload = verify_token(token)
            
            if not payload:
                return jsonify({"error": "Invalid or expired token"}), 401
            
            if payload.get('role') != 'admin':
                return jsonify({"error": "Admin access required"}), 403
            
            g.user = payload
            return f(*args, **kwargs)
        
        except Exception as e:
            logger.error(f"Auth error: {e}")
            return jsonify({"error": "Authentication failed"}), 401
    
    return decorated_function


# Simple in-memory user store (replace with database in production)
_users = {}


def create_user(username: str, password: str, role: str = "user") -> Tuple[bool, str]:
    """Create a new user"""
    if username in _users:
        return False, "Username already exists"
    
    user_id = secrets.token_hex(8)
    _users[username] = {
        "id": user_id,
        "username": username,
        "password_hash": hash_password(password),
        "role": role,
        "created_at": datetime.datetime.utcnow().isoformat()
    }
    
    logger.info(f"Created user: {username} (role: {role})")
    return True, user_id


def authenticate_user(username: str, password: str) -> Optional[Dict]:
    """Authenticate user"""
    user = _users.get(username)
    
    if not user:
        logger.warning(f"Login attempt for non-existent user: {username}")
        return None
    
    if verify_password(password, user["password_hash"]):
        logger.info(f"User authenticated: {username}")
        return {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"]
        }
    
    logger.warning(f"Failed login attempt for: {username}")
    return None


def create_default_admin():
    """Create default admin user"""
    if "admin" not in _users:
        create_user("admin", "admin123", "admin")
        logger.info("Created default admin user (admin/admin123)")
        print("\n⚠️  Default admin user created: admin / admin123")
        print("   Please change the password in production!\n")