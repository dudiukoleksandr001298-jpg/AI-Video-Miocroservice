# import base64
# import json
# import os
# import threading
# from datetime import timedelta, datetime

# from bson import ObjectId
# from flask import url_for, session, redirect, request, jsonify
# from google.auth.exceptions import RefreshError
# from google.auth.transport.requests import Request
# from google.oauth2.credentials import Credentials
# from google_auth_oauthlib.flow import Flow
# from googleapiclient.discovery import build
# from googleapiclient.errors import HttpError

# from config import Config
# # from app import api_bp
# from db import db
# from google_auth.constants import SCOPES, YOUTUBE_TOKEN_REVOKE_MESSAGE
# from logger_config import logger

# CLIENT_SECRET_FILE = os.path.join(os.path.dirname(__file__), "client_secret.json")
# customer = db.get_collection('customer')

# google_client_id = Config.GOOGLE_CLIENT_ID
# google_client_secret = Config.GOOGLE_CLIENT_SECRET
# lock = threading.Lock()



# def connect_youtube(customer_id: str, req=None, redirect_url=None):
#     """Redirects user to Google OAuth for YouTube permissions"""

#     customer_obj = customer.find_one({"_id": ObjectId(customer_id)})
#     if not customer_obj:
#         logger.info(f'customer not found.')
#         return {"status": "error", "message": 'Invalid customer or Customer not found.'}

#     flow = Flow.from_client_secrets_file(
#         CLIENT_SECRET_FILE,
#         scopes=SCOPES,
#         redirect_uri=url_for("api.auth_callback_api", _external=True,  _scheme="https")
#     )

#     device_id = request.headers.get("X-Device-ID", "unknown_device")
#     device_name = request.headers.get("X-Device-Name", "unknown_device_name")
#     logger.info(f'Getting auth url..')
#     state_data = {
#         "customer_id": customer_id,
#         "redirect_url": redirect_url
#     }
#     encoded_state = base64.urlsafe_b64encode(json.dumps(state_data).encode()).decode()


#     auth_url, state = flow.authorization_url(prompt="consent",
#                                              state=encoded_state,
#                                              additional_params={
#                                                 "device_id": device_id,
#                                                 "device_name": device_name,
#                                              })
#     return {"status": "success", "auth_url": auth_url}


# def oauth_callback(customer_id: str):
#     """Handles OAuth response and stores access & refresh tokens"""

#     encoded_state = request.args.get("state")
#     error = request.args.get("error")  # Check if user denied access
#     if error:
#         logger.warning(f'OAuth access denied by user for customer_id {customer_id}')
#         return jsonify({"Message": "Authorization denied by user"}), 400

#     try:
#         state_data = json.loads(base64.urlsafe_b64decode(encoded_state).decode())
#         customer_id = state_data.get("customer_id")
#         redirect_url = state_data.get("redirect_url")
#     except Exception as e:
#         return jsonify({"error": "Invalid state parameter", "details": str(e)}), 400
#     flow = Flow.from_client_secrets_file(
#         CLIENT_SECRET_FILE,
#         scopes=SCOPES,
#         redirect_uri=url_for("api.auth_callback_api", _external=True, _scheme="https")
#     )

#     flow.fetch_token(authorization_response=request.url)
#     creds = flow.credentials
#     logger.info(f'Updating token to customer')
#     # Store tokens in MongoDB (NEW field names - matching user.py OAuth callback)
#     customer.update_one(
#         {"_id": ObjectId(customer_id)},
#         {"$set": {
#             "youtube_access_token": creds.token,
#             "youtube_refresh_token": creds.refresh_token,
#             "youtube_token_expiry": creds.expiry.isoformat() if creds.expiry else None,
#             "youtube_connected_at": datetime.utcnow().isoformat()
#         }},
#     )
#     return redirect(redirect_url)

# def get_creds(customer_id):
#     user_data = customer.find_one({"_id": ObjectId(customer_id)})
#     if not user_data:
#         logger.info(f'get_user_credentials :: customer not found')
#         return None

#     # Read from NEW YouTube token fields (matching user.py OAuth callback)
#     access_token = user_data.get("youtube_access_token")
#     refresh_token = user_data.get("youtube_refresh_token")

#     if not access_token or not refresh_token:
#         logger.info(f'get_user_credentials :: token not found')
#         return None

#     creds = Credentials(
#         token=access_token,
#         refresh_token=refresh_token,
#         token_uri="https://oauth2.googleapis.com/token",
#         client_id=google_client_id,
#         client_secret=google_client_secret
#     )

#     return creds


# def get_user_credentials(customer_id):
#     """Retrieves YouTube OAuth tokens for a user from MongoDB"""
#     creds = get_creds(customer_id)

#     creds.expiry = datetime.utcnow() - timedelta(hours=1)

#     print('creds.expired:::::::::::', creds.expired)
#     print('creds.access_token old::::::::', creds.token)
#     print('creds.refresh_token old:::::::::::', creds.refresh_token)

#     # Handle expired tokens
#     if creds.expired and creds.refresh_token:
#         with lock:
#             try:
#                 request = Request()
#                 creds.refresh(request)

#                 # Update tokens in database (NEW field names - matching user.py OAuth callback)
#                 customer.update_one(
#                     {"_id": ObjectId(customer_id)},
#                     {"$set": {
#                         "youtube_access_token": creds.token,
#                         "youtube_refresh_token": creds.refresh_token,
#                         "youtube_token_expiry": creds.expiry.isoformat() if creds.expiry else None
#                     }}
#                 )
#             except Exception as e:
#                 logger.info(f"Token refresh failed: {e}")
#                 return None
#     print()
#     print('new creds:;::::::::::::::::::::::')
#     print('creds.access_token::::::::', creds.token)
#     print('creds.refresh_token::::::::', creds.refresh_token)

#     return creds


# def check_token_validity(customer_id):
#     """Check if credentials are valid by making a test API call"""
#     try:
#         creds = get_creds(customer_id)
#         if creds is None:
#             logger.info(f"No valid credentials found for customer {customer_id}")
#             return False, f"No valid credentials found for customer {customer_id}", 210

#         youtube = build('youtube', 'v3', credentials=creds)
#         request = youtube.channels().list(
#             part='id',
#             mine=True,
#             maxResults=1
#         )
#         request.execute()
#         logger.info(f"Token validation successful for customer {customer_id}")
#         return True, f"Token validation successful for customer {customer_id}", 200

#     except RefreshError as e:
#         # This catches Google OAuth refresh errors during API calls
#         logger.info(f"Token refresh failed during API call for customer {customer_id}: {e}")
#         return False, YOUTUBE_TOKEN_REVOKE_MESSAGE, 211

#     except HttpError as e:
#         error_code = e.resp.status
#         # Check for authentication/authorization errors
#         if error_code in [401, 403]:
#             logger.info(f"Token appears to be revoked or invalid for customer {customer_id}: {e}")
#             return False, YOUTUBE_TOKEN_REVOKE_MESSAGE, 211

#         # Other errors might be temporary
#         logger.warning(f"API call failed with error {error_code} for customer {customer_id}: {e}")
#         return False, f"API call failed with error {error_code} for customer {customer_id}", 212

#     except Exception as e:
#         # Check if this is the invalid_grant error in string form
#         error_str = str(e)
#         if 'invalid_grant' in error_str.lower() or 'token has been expired or revoked' in error_str.lower():
#             logger.info(f"Token has been revoked for customer {customer_id}: {e}")
#             return False, YOUTUBE_TOKEN_REVOKE_MESSAGE, 211

#         logger.error(f"Unexpected error checking token validity for customer {customer_id}: {e}")
#         return False, f"Unexpected error checking token validity for customer {customer_id}", 213

import base64
import json
import os
import threading
from datetime import timedelta, datetime

from bson import ObjectId
from flask import url_for, session, redirect, request, jsonify, render_template_string
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config import Config
# from app import api_bp
from db import db
from google_auth.constants import SCOPES, YOUTUBE_TOKEN_REVOKE_MESSAGE
from logger_config import logger

CLIENT_SECRET_FILE = os.path.join(os.path.dirname(__file__), "client_secret.json")
customer = db.get_collection('customer')

google_client_id = Config.GOOGLE_CLIENT_ID
google_client_secret = Config.GOOGLE_CLIENT_SECRET
lock = threading.Lock()

REFRESH_THRESHOLD = timedelta(minutes=5)


def connect_youtube(customer_id: str, req=None, redirect_url=None):
    """Redirects user to Google OAuth for YouTube permissions"""

    # customer_obj = customer.find_one({"_id": ObjectId(customer_id)})
    # if not customer_obj:
    #     logger.info(f'customer not found.')
    #     return {"status": "error", "message": 'Invalid customer or Customer not found.'}
    logger.info(f'MOCK: Assuming customer {customer_id} exists for dev.')
    flow = Flow.from_client_secrets_file(
        CLIENT_SECRET_FILE,
        scopes=SCOPES,
        redirect_uri=url_for("api.api_auth_callback", _external=True, _scheme="http")  # CHANGED: Use "http" for local dev
    )

    device_id = request.headers.get("X-Device-ID", "unknown_device")
    device_name = request.headers.get("X-Device-Name", "unknown_device_name")
    logger.info(f'Getting auth url..')
    state_data = {
        "customer_id": customer_id,
        "redirect_url": redirect_url
    }
    encoded_state = base64.urlsafe_b64encode(json.dumps(state_data).encode()).decode()


    auth_url, state = flow.authorization_url(prompt="consent",
                                             state=encoded_state,
                                             additional_params={
                                                "device_id": device_id,
                                                "device_name": device_name,
                                             })
    return {"status": "success", "auth_url": auth_url}


def oauth_callback():
    """Handles OAuth response and stores access & refresh tokens"""

    encoded_state = request.args.get("state")
    error = request.args.get("error")  # Check if user denied access
    if error:
        logger.warning(f'OAuth access denied by user')
        return _render_error_html(f"Authorization denied by user: {error}"), 400  # CHANGED: Render HTML with postMessage for popup

    try:
        state_data = json.loads(base64.urlsafe_b64decode(encoded_state).decode())
        customer_id = state_data.get("customer_id")
        redirect_url = state_data.get("redirect_url")
    except Exception as e:
        logger.error(f"Invalid state: {e}")
        return _render_error_html(f"Invalid state parameter: {str(e)}"), 400  # CHANGED: Render HTML
    flow = Flow.from_client_secrets_file(
        CLIENT_SECRET_FILE,
        scopes=SCOPES,
        redirect_uri=url_for("api.auth_callback_api", _external=True, _scheme="http")  # CHANGED: Use "http" for local dev
    )

    flow.fetch_token(authorization_response=request.url)
    creds = flow.credentials
    logger.info(f'Updating token to customer {customer_id}')
    _save_tokens(
        customer_id,
        creds,
        extra_fields={
            "properties.youtube_connected_at": datetime.utcnow().isoformat(),
            "youtube_connected_at": datetime.utcnow().isoformat()
        }
    )
    
    # CHANGED: Check for redirect_url; if none (popup), render success HTML with postMessage; else redirect
    if redirect_url:
        return redirect(redirect_url)
    else:
        return _render_success_html(customer_id)


def _render_success_html(customer_id):
    """Render success HTML with postMessage to notify UI popup."""
    html_template = """
    <!DOCTYPE html>
    <html>
    <head><title>YouTube Connected!</title></head>
    <body>
        <h1>✅ Success!</h1>
        <p>YouTube tokens saved for customer: {{ customer_id }}</p>
        <script>
            if (window.opener) {
                window.opener.postMessage('youtube_oauth_success', '*');
            }
            setTimeout(() => { window.close(); }, 1000);
        </script>
    </body>
    </html>
    """
    return render_template_string(html_template, customer_id=customer_id)


def _render_error_html(error_msg):
    """Render error HTML with postMessage to notify UI popup."""
    html_template = """
    <!DOCTYPE html>
    <html>
    <head><title>OAuth Error</title></head>
    <body>
        <h1>❌ Error</h1>
        <p>{{ error_msg }}</p>
        <script>
            if (window.opener) {
                window.opener.postMessage('youtube_oauth_error:{{ error_msg }}', '*');
            }
            setTimeout(() => { window.close(); }, 3000);
        </script>
    </body>
    </html>
    """
    return render_template_string(html_template, error_msg=error_msg)


def _parse_expiry(raw_value):
    if not raw_value:
        return None
    try:
        return datetime.fromisoformat(raw_value)
    except Exception:
        return None


def _save_tokens(customer_id, creds, extra_fields=None):
    """Persist latest access/refresh tokens to MongoDB."""
    now_iso = datetime.utcnow().isoformat()
    expiry_iso = creds.expiry.isoformat() if creds.expiry else None
    fields = {
        # Preferred storage (nested in properties)
        "properties.access_token": creds.token,
        "properties.youtube_token_expiry": expiry_iso,
        "properties.youtube_tokens_updated_at": now_iso,
        # Legacy flat fields (backwards compatibility)
        "youtube_access_token": creds.token,
        "youtube_token_expiry": expiry_iso,
        "youtube_tokens_updated_at": now_iso
    }

    refresh_token = getattr(creds, "refresh_token", None)
    if refresh_token:
        fields["properties.refresh_token"] = refresh_token
        fields["youtube_refresh_token"] = refresh_token

    if extra_fields:
        fields.update(extra_fields)

    customer.update_one(
        {"_id": ObjectId(customer_id)},
        {"$set": fields}
    )


def _clear_tokens(customer_id):
    """Remove stored tokens so the user is forced to reconnect YouTube."""
    customer.update_one(
        {"_id": ObjectId(customer_id)},
        {"$unset": {
            "properties.access_token": "",
            "properties.refresh_token": "",
            "properties.youtube_token_expiry": "",
            "youtube_access_token": "",
            "youtube_refresh_token": "",
            "youtube_token_expiry": ""
        }}
    )

def get_creds(customer_id):
    user_data = customer.find_one({"_id": ObjectId(customer_id)})
    if not user_data:
        logger.info(f'get_user_credentials :: customer not found')
        return None

    props = user_data.get("properties") or {}

    access_token = props.get("access_token") or user_data.get("youtube_access_token")
    refresh_token = props.get("refresh_token") or user_data.get("youtube_refresh_token")
    expiry_source = props.get("youtube_token_expiry") or user_data.get("youtube_token_expiry")

    if not access_token or not refresh_token:
        logger.info(f'get_user_credentials :: token not found')
        return None

    creds = Credentials(
        token=access_token,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=google_client_id,
        client_secret=google_client_secret,
        expiry=_parse_expiry(expiry_source)
    )

    return creds


def get_user_credentials(customer_id):
    """Retrieves YouTube OAuth tokens for a user from MongoDB"""
    creds = get_creds(customer_id)
    if creds is None:
        return None

    def needs_refresh(token):
        if token.expiry is None:
            return True
        return token.expiry <= datetime.utcnow() + REFRESH_THRESHOLD

    if needs_refresh(creds) and creds.refresh_token:
        with lock:
            try:
                request = Request()
                creds.refresh(request)
                _save_tokens(customer_id, creds)
            except RefreshError as e:
                logger.warning(f"Token refresh failed for customer {customer_id}: {e}")
                _clear_tokens(customer_id)
                return None
            except Exception as e:
                logger.error(f"Token refresh error for customer {customer_id}: {e}")
                return None

    return creds


def check_token_validity(customer_id):
    """Check if credentials are valid by making a test API call"""
    try:
        creds = get_creds(customer_id)
        if creds is None:
            logger.info(f"No valid credentials found for customer {customer_id}")
            return False, f"No valid credentials found for customer {customer_id}", 210

        youtube = build('youtube', 'v3', credentials=creds)
        request = youtube.channels().list(
            part='id',
            mine=True,
            maxResults=1
        )
        request.execute()
        logger.info(f"Token validation successful for customer {customer_id}")
        return True, f"Token validation successful for customer {customer_id}", 200

    except RefreshError as e:
        # This catches Google OAuth refresh errors during API calls
        logger.info(f"Token refresh failed during API call for customer {customer_id}: {e}")
        return False, YOUTUBE_TOKEN_REVOKE_MESSAGE, 211

    except HttpError as e:
        error_code = e.resp.status
        # Check for authentication/authorization errors
        if error_code in [401, 403]:
            logger.info(f"Token appears to be revoked or invalid for customer {customer_id}: {e}")
            return False, YOUTUBE_TOKEN_REVOKE_MESSAGE, 211

        # Other errors might be temporary
        logger.warning(f"API call failed with error {error_code} for customer {customer_id}: {e}")
        return False, f"API call failed with error {error_code} for customer {customer_id}", 212

    except Exception as e:
        # Check if this is the invalid_grant error in string form
        error_str = str(e)
        if 'invalid_grant' in error_str.lower() or 'token has been expired or revoked' in error_str.lower():
            logger.info(f"Token has been revoked for customer {customer_id}: {e}")
            return False, YOUTUBE_TOKEN_REVOKE_MESSAGE, 211

        logger.error(f"Unexpected error checking token validity for customer {customer_id}: {e}")
        return False, f"Unexpected error checking token validity for customer {customer_id}", 213