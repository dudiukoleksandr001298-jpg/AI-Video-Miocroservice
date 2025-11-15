import hashlib

import requests

from config import Config
from utils.api_request import send_api_request


def get_jwt_token():
    username = Config.API_USER_NAME
    client_secret = Config.API_CLIENT_SECRET
    password = Config.API_CLIENT_PASSWORD

    clear_string = f"{username}:{client_secret}:{password}"
    hash_object = hashlib.sha256(clear_string.encode())
    hash_hex = hash_object.hexdigest()

    headers = {
        'accept': 'application/json',
        'Content-Type': 'application/json'
    }

    data = {
        "UserName": username,
        "loginhash": hash_hex
    }
    url = 'https://ha.c.skj.fi/api/skj/LoginService/apiLogin'

    try:
        token = None
        response = send_api_request(url=url, method='POST', headers=headers, data=data)
        if response:
            token = response.get('jwt')

        return True, token

    except requests.exceptions.RequestException as e:
        print(f"Error: {e}")
        return False, e
