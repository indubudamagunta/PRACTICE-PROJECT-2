"""
Authentication API routes
"""
from flask import request, jsonify, g
import logging
from core.auth import authenticate_user, generate_token, create_user, require_auth

logger = logging.getLogger(__name__)


def register_auth_feature(app):
    """Register authentication endpoints"""
    
    @app.route("/auth/login", methods=["POST"])
    def login():
        """Login endpoint"""
        try:
            data = request.get_json()
            
            if not data:
                return jsonify({"error": "No data provided"}), 400
            
            username = data.get("username")
            password = data.get("password")
            
            if not username or not password:
                return jsonify({"error": "Username and password required"}), 400
            
            user = authenticate_user(username, password)
            
            if not user:
                return jsonify({"error": "Invalid credentials"}), 401
            
            token = generate_token(user["id"], user["username"], user["role"])
            
            return jsonify({
                "success": True,
                "token": token,
                "user": {
                    "id": user["id"],
                    "username": user["username"],
                    "role": user["role"]
                }
            })
        
        except Exception as e:
            logger.error(f"Login error: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route("/auth/register", methods=["POST"])
    def register():
        """Register new user"""
        try:
            data = request.get_json()
            
            if not data:
                return jsonify({"error": "No data provided"}), 400
            
            username = data.get("username")
            password = data.get("password")
            role = data.get("role", "user")
            
            if not username or not password:
                return jsonify({"error": "Username and password required"}), 400
            
            if len(password) < 6:
                return jsonify({"error": "Password must be at least 6 characters"}), 400
            
            success, result = create_user(username, password, role)
            
            if not success:
                return jsonify({"error": result}), 400
            
            return jsonify({
                "success": True,
                "message": "User created successfully",
                "user_id": result
            })
        
        except Exception as e:
            logger.error(f"Registration error: {e}")
            return jsonify({"error": str(e)}), 500
    
    @app.route("/auth/me", methods=["GET"])
    @require_auth
    def me():
        """Get current user info"""
        return jsonify({
            "success": True,
            "user": g.user
        })
    
    @app.route("/auth/verify", methods=["POST"])
    def verify():
        """Verify token"""
        try:
            auth_header = request.headers.get('Authorization', '')
            token = auth_header.replace('Bearer ', '')
            
            if not token:
                return jsonify({"valid": False, "error": "No token provided"}), 401
            
            from core.auth import verify_token
            payload = verify_token(token)
            
            if payload:
                return jsonify({
                    "valid": True, 
                    "user": {
                        "user_id": payload.get("user_id"),
                        "username": payload.get("username"),
                        "role": payload.get("role")
                    }
                })
            
            return jsonify({"valid": False, "error": "Invalid token"}), 401
        
        except Exception as e:
            logger.error(f"Token verification error: {e}")
            return jsonify({"valid": False, "error": str(e)}), 500