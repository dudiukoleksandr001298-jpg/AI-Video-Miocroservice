#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simple Canva OAuth2 Server - Just for Getting Tokens

This is a minimal Flask server that only handles OAuth2 token generation.
Run this once to get your tokens, then you can use the main app.

Usage:
    python simple_token_server.py
    
Then visit: http://localhost:8888/
"""

from flask import Flask, redirect, request, jsonify
import requests
import webbrowser
import threading
import time

app = Flask(__name__)

# Your Canva credentials
CLIENT_ID = ""
CLIENT_SECRET = ""
REDIRECT_URI = "http://localhost:8888/callback"

# Canva URLs
CANVA_AUTHORIZE_URL = "https://www.canva.com/api/oauth/authorize"
CANVA_TOKEN_URL = "https://api.canva.com/rest/v1/oauth/token"

# Store tokens (temporary)
tokens = {}


@app.route('/')
def index():
    """Home page with start button"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Canva Token Generator</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                max-width: 800px;
                margin: 50px auto;
                padding: 20px;
                background: #f5f5f5;
            }
            .container {
                background: white;
                padding: 40px;
                border-radius: 10px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }
            h1 {
                color: #333;
                text-align: center;
            }
            .button {
                display: block;
                width: 300px;
                margin: 30px auto;
                padding: 15px;
                background: #00c4cc;
                color: white;
                text-align: center;
                text-decoration: none;
                border-radius: 5px;
                font-size: 18px;
                font-weight: bold;
            }
            .button:hover {
                background: #00a3aa;
            }
            .info {
                background: #e3f2fd;
                padding: 15px;
                border-radius: 5px;
                margin: 20px 0;
            }
            .step {
                margin: 15px 0;
                padding: 10px;
                background: #f9f9f9;
                border-left: 4px solid #00c4cc;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🎨 Canva Token Generator</h1>
            
            <div class="info">
                <strong>What this does:</strong>
                <ul>
                    <li>Authorizes your app with Canva</li>
                    <li>Gets your access_token and refresh_token</li>
                    <li>Shows them to you to copy</li>
                </ul>
            </div>
            
            <div class="step">
                <strong>Step 1:</strong> Click the button below
            </div>
            <div class="step">
                <strong>Step 2:</strong> Authorize in Canva (new tab opens)
            </div>
            <div class="step">
                <strong>Step 3:</strong> Copy your tokens from the result page
            </div>
            
            <a href="/authorize" class="button">
                🚀 Start Authorization
            </a>
            
            <p style="text-align: center; color: #666; margin-top: 30px;">
                Your credentials are already configured!<br>
                Client ID: OC-AZNu_vCGKnqV
            </p>
        </div>
    </body>
    </html>
    """


@app.route('/authorize')
def authorize():
    """Redirect to Canva authorization"""
    params = {
        'client_id': CLIENT_ID,
        'redirect_uri': REDIRECT_URI,
        'response_type': 'code',
        'scope': 'design:content:read design:content:write asset:read asset:write'
    }
    
    auth_url = f"{CANVA_AUTHORIZE_URL}?"
    auth_url += "&".join([f"{k}={v}" for k, v in params.items()])
    
    return redirect(auth_url)


@app.route('/callback')
def callback():
    """Handle OAuth callback"""
    code = request.args.get('code')
    error = request.args.get('error')
    
    if error:
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Error</title>
            <style>
                body {{ font-family: Arial; max-width: 800px; margin: 50px auto; padding: 20px; }}
                .error {{ background: #ffebee; padding: 20px; border-radius: 5px; color: #c62828; }}
            </style>
        </head>
        <body>
            <div class="error">
                <h2>❌ Authorization Error</h2>
                <p>{error}</p>
                <a href="/">← Go Back</a>
            </div>
        </body>
        </html>
        """
    
    if not code:
        return """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Error</title>
            <style>
                body { font-family: Arial; max-width: 800px; margin: 50px auto; padding: 20px; }
                .error { background: #ffebee; padding: 20px; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="error">
                <h2>❌ No Authorization Code</h2>
                <p>No code received from Canva</p>
                <a href="/">← Go Back</a>
            </div>
        </body>
        </html>
        """
    
    # Exchange code for tokens
    data = {
        'grant_type': 'authorization_code',
        'code': code,
        'redirect_uri': REDIRECT_URI,
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET
    }
    
    try:
        response = requests.post(CANVA_TOKEN_URL, data=data)
        response.raise_for_status()
        
        tokens_data = response.json()
        access_token = tokens_data.get('access_token', '')
        refresh_token = tokens_data.get('refresh_token', '')
        expires_in = tokens_data.get('expires_in', 3600)
        
        # Store tokens
        tokens['access_token'] = access_token
        tokens['refresh_token'] = refresh_token
        
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Success! 🎉</title>
            <style>
                body {{
                    font-family: 'Courier New', monospace;
                    max-width: 900px;
                    margin: 50px auto;
                    padding: 20px;
                    background: #f5f5f5;
                }}
                .container {{
                    background: white;
                    padding: 30px;
                    border-radius: 10px;
                    box-shadow: 0 2px 10px rgba(0,0,0,0.1);
                }}
                h1 {{
                    color: #4caf50;
                    text-align: center;
                }}
                .success {{
                    background: #e8f5e9;
                    padding: 20px;
                    border-radius: 5px;
                    margin: 20px 0;
                    text-align: center;
                }}
                .token-box {{
                    background: #263238;
                    color: #aed581;
                    padding: 20px;
                    border-radius: 5px;
                    margin: 20px 0;
                    word-break: break-all;
                    font-size: 12px;
                    position: relative;
                }}
                .label {{
                    color: #ffa726;
                    font-weight: bold;
                    margin-bottom: 10px;
                }}
                .copy-btn {{
                    position: absolute;
                    top: 10px;
                    right: 10px;
                    background: #00c4cc;
                    color: white;
                    border: none;
                    padding: 8px 15px;
                    border-radius: 3px;
                    cursor: pointer;
                    font-size: 12px;
                }}
                .copy-btn:hover {{
                    background: #00a3aa;
                }}
                .instructions {{
                    background: #fff3e0;
                    padding: 20px;
                    border-radius: 5px;
                    margin: 20px 0;
                }}
                .instructions ol {{
                    margin: 10px 0;
                    padding-left: 20px;
                }}
                .instructions li {{
                    margin: 10px 0;
                }}
                code {{
                    background: #eeeeee;
                    padding: 2px 6px;
                    border-radius: 3px;
                    font-family: 'Courier New', monospace;
                }}
            </style>
            <script>
                function copyToken(tokenId) {{
                    const tokenText = document.getElementById(tokenId).innerText;
                    navigator.clipboard.writeText(tokenText).then(() => {{
                        alert('✅ Token copied to clipboard!');
                    }}).catch(() => {{
                        alert('❌ Failed to copy. Please copy manually.');
                    }});
                }}
            </script>
        </head>
        <body>
            <div class="container">
                <h1>✅ Tokens Generated Successfully!</h1>
                
                <div class="success">
                    <p style="font-size: 18px; margin: 0;">
                        🎉 Authorization complete!<br>
                        Expires in: {expires_in} seconds (~{expires_in//3600} hour)
                    </p>
                </div>
                
                <div class="token-box">
                    <button class="copy-btn" onclick="copyToken('access-token')">📋 Copy</button>
                    <div class="label">ACCESS TOKEN:</div>
                    <div id="access-token">{access_token}</div>
                </div>
                
                <div class="token-box">
                    <button class="copy-btn" onclick="copyToken('refresh-token')">📋 Copy</button>
                    <div class="label">REFRESH TOKEN:</div>
                    <div id="refresh-token">{refresh_token}</div>
                </div>
                
                <div class="instructions">
                    <h3>📝 Next Steps:</h3>
                    <ol>
                        <li>Open your <code>.env</code> file</li>
                        <li>Add these lines (or update existing ones):
                            <pre style="background: #263238; color: #aed581; padding: 15px; border-radius: 5px; overflow-x: auto;">CANVA_ACCESS_TOKEN={access_token[:50]}...
CANVA_REFRESH_TOKEN={refresh_token[:50]}...</pre>
                        </li>
                        <li>Save the <code>.env</code> file</li>
                        <li>Restart your Flask app:
                            <pre style="background: #263238; color: #aed581; padding: 15px; border-radius: 5px;">python app.py</pre>
                        </li>
                        <li>Test it works:
                            <pre style="background: #263238; color: #aed581; padding: 15px; border-radius: 5px;">curl http://localhost:5026/oauth/canva/test</pre>
                        </li>
                    </ol>
                    
                    <p style="margin-top: 20px; padding: 15px; background: #e3f2fd; border-radius: 5px;">
                        <strong>💡 Important:</strong> Tokens will auto-refresh! You never need to manually refresh them. 
                        The <code>CanvaAPIClient</code> handles it automatically.
                    </p>
                </div>
                
                <div style="text-align: center; margin-top: 30px;">
                    <p style="color: #666;">You can close this tab and shut down this server now.</p>
                    <p style="color: #999; font-size: 12px;">Press Ctrl+C in terminal to stop the server</p>
                </div>
            </div>
        </body>
        </html>
        """
        
    except Exception as e:
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Error</title>
            <style>
                body {{ font-family: Arial; max-width: 800px; margin: 50px auto; padding: 20px; }}
                .error {{ background: #ffebee; padding: 20px; border-radius: 5px; }}
            </style>
        </head>
        <body>
            <div class="error">
                <h2>❌ Token Exchange Failed</h2>
                <p>{str(e)}</p>
                <a href="/">← Go Back</a>
            </div>
        </body>
        </html>
        """


def open_browser():
    """Open browser after server starts"""
    time.sleep(1)
    webbrowser.open('http://localhost:8888/')


if __name__ == '__main__':
    print("\n" + "="*80)
    print("  CANVA TOKEN GENERATOR SERVER".center(80))
    print("="*80 + "\n")
    print("Starting server on http://localhost:8888/")
    print("Opening browser automatically...\n")
    print("Press Ctrl+C to stop server after you get your tokens\n")
    print("="*80 + "\n")
    
    # Open browser in background
    threading.Thread(target=open_browser, daemon=True).start()
    
    # Run server
    app.run(host='0.0.0.0', port=8888, debug=False)
