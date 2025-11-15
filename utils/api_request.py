import requests

def send_api_request(url: str,  method: str, headers: dict = None, data = None, **kwargs):
    res = requests.request(method, url, headers=headers, json=data, **kwargs)
    return res.json()