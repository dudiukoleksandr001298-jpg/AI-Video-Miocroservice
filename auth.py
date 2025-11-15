from flask import request, jsonify
from config import Config
from db import db
from datetime import datetime
from functools import wraps
from bson import ObjectId


session_collection = db["session"]
customer_collection = db["customer"]  # Add this


def get_token_from_db(access_token):
    return session_collection.find_one({"oauth.access_token": access_token})

def is_token_valid(token_data):
    # Check if token exists
    if not token_data:
        return False, "Token does not exist"

    oauth_data = token_data.get("oauth")
    # Check if token is revoked
    if oauth_data.get("revoked"):
        return False, "Token has been revoked"
    
    # Check if token is expired
    expires_at = oauth_data.get("expires")
    if expires_at < datetime.now():
        return False, "Token has expired"
    return True, "Token is valid"


def token_required(fun):
    @wraps(fun)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        
        if auth_header and auth_header.startswith('Bearer '):
            access_token = auth_header.split(" ")[1]
        else:
            return jsonify({"error": "Authorization header missing or improperly formatted"}), 401
        
        # Retrieve the token from the database
        token_data = get_token_from_db(access_token)
        
        # Validate the token
        is_valid, message = is_token_valid(token_data)
        if not is_valid:
            return jsonify({"error": message}), 401
        
        # ? NEW: Attach user data to request
        customer_id = token_data.get("customer_id")
        if customer_id:
            user_data = customer_collection.find_one({"_id": ObjectId(customer_id)})
            if user_data:
                request.user_data = user_data
            else:
                return jsonify({"error": "User not found"}), 404
        else:
            return jsonify({"error": "Customer ID not found in token"}), 401
            
        return fun(*args, **kwargs)
    return decorated


# ? NEW: Create an alias so routes can import either name
require_auth = token_required