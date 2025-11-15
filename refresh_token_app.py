import requests
import json
import time
from dotenv import load_dotenv, set_key
from config import Config
import os

# Load environment variables from .env file
load_dotenv()

# Get access token and refresh token from .env file
access_token = Config.CANVA_ACCESS_TOKEN
refresh_token = Config.CANVA_REFRESH_TOKEN
client_id = Config.CANVA_CLIENT_ID
client_secret = Config.CANVA_CLIENT_SECRET

# URL to revoke the access token
revoke_url = "https://api.canva.com/v1/oauth/revoke"

# URL to refresh the token
refresh_url = "https://api.canva.com/v1/oauth/token"

# Function to revoke the token
def revoke_token():
    headers = {"Authorization": f"Bearer {access_token}",
               "Content-Type": "application/x-www-form-urlencoded"
               }
    response = requests.post(revoke_url, headers=headers)

    if response.status_code == 200:
        print("Token revoked successfully.")
    else:
        print("Failed to revoke token:", response.status_code, response.text)

# Function to refresh the token
def refresh_access_token():
    data = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": client_id,
        "client_secret": client_secret,
    }
    response = requests.post(refresh_url, data=data)

    if response.status_code == 200:
        new_tokens = response.json()
        new_access_token = new_tokens["access_token"]
        new_refresh_token = new_tokens["refresh_token"]

        print("New access token obtained:", new_access_token)
        return new_access_token, new_refresh_token
    else:
        print("Failed to refresh token:", response.status_code, response.text)
        return None, None

# Function to update the .env file with new tokens
def update_env_file(new_access_token, new_refresh_token):
    set_key(".env", "CANVA_ACCESS_TOKEN", new_access_token)
    set_key(".env", "CANVA_REFRESH_TOKEN", new_refresh_token)

def handle_token():
    # Check if the token is expired or nearing expiration (assuming 4 hours expiry)
    current_time = time.time()
    expiration_time = current_time + 20
    if current_time >= expiration_time:
        # Revoke the old token
        revoke_token()

        # Refresh the access token
        new_access_token, new_refresh_token = refresh_access_token()
        if new_access_token and new_refresh_token:
            # Update the .env file with new tokens
            update_env_file(new_access_token, new_refresh_token)
        else:
            print("Could not refresh the access token.")
    else:
        print("Token is still valid.")
