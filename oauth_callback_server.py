# -*- coding: utf-8 -*-
# FILE: ai-video-microservice/oauth_callback_server.py
# Simple local server to receive OAuth callbacks with PKCE support

import sys
sys.path.insert(0, '.')

from config import Config
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading
import webbrowser
import secrets
import hashlib
import base64


# Global variable to store the authorization code
authorization_code = None
server_should_stop = False


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """Handle OAuth callback requests"""
    
    def log_message(self, format, *args):
        """Suppress default logging"""
        pass
    
    def do_GET(self):
        """Handle GET requests (OAuth callback)"""
        global authorization_code, server_should_stop
        
        # Parse the URL
        parsed_url = urlparse(self.path)
        query_params = parse_qs(parsed_url.query)
        
        # Extract the authorization code
        if 'code' in query_params:
            authorization_code = query_params['code'][0]
            
            # Send success response
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            
            html = """
            <!DOCTYPE html>
            <html>
            <head>
                <title>Authorization Successful</title>
                <style>
                    body {
                        font-family: Arial, sans-serif;
                        display: flex;
                        justify-content: center;
                        align-items: center;
                        height: 100vh;
                        margin: 0;
                        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    }
                    .container {
                        background: white;
                        padding: 40px;
                        border-radius: 10px;
                        box-shadow: 0 10px 40px rgba(0,0,0,0.2);
                        text-align: center;
                        max-width: 500px;
                    }
                    h1 { color: #4CAF50; margin-bottom: 20px; }
                    p { color: #666; line-height: 1.6; }
                    .code { 
                        background: #f5f5f5; 
                        padding: 10px; 
                        border-radius: 5px;
                        word-break: break-all;
                        font-family: monospace;
                        margin: 20px 0;
                    }
                    .success { color: #4CAF50; font-size: 60px; }
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="success">✓</div>
                    <h1>Authorization Successful!</h1>
                    <p>Your authorization code has been received.</p>
                    <p>The script is now exchanging it for access tokens...</p>
                    <p class="code">Code: """ + authorization_code[:30] + """...</p>
                    <p><strong>You can close this window now.</strong></p>
                    <p>Check your terminal for the next steps!</p>
                </div>
            </body>
            </html>
            """
            
            self.wfile.write(html.encode())
            
            print("\n✓ Authorization code received!")
            print(f"   Code: {authorization_code[:30]}...{authorization_code[-20:]}")
            
            # Signal server to stop
            server_should_stop = True
            
        else:
            # No code in URL
            self.send_response(400)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            
            html = """
            <!DOCTYPE html>
            <html>
            <head>
                <title>Authorization Failed</title>
                <style>
                    body {
                        font-family: Arial, sans-serif;
                        display: flex;
                        justify-content: center;
                        align-items: center;
                        height: 100vh;
                        margin: 0;
                        background: #f44336;
                    }
                    .container {
                        background: white;
                        padding: 40px;
                        border-radius: 10px;
                        text-align: center;
                    }
                    h1 { color: #f44336; }
                </style>
            </head>
            <body>
                <div class="container">
                    <h1>❌ Authorization Failed</h1>
                    <p>No authorization code found in the callback.</p>
                    <p>Please try again.</p>
                </div>
            </body>
            </html>
            """
            
            self.wfile.write(html.encode())


def generate_pkce_pair():
    """Generate PKCE code verifier and code challenge"""
    code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('utf-8').rstrip('=')
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode('utf-8')).digest()
    ).decode('utf-8').rstrip('=')
    
    return code_verifier, code_challenge


def exchange_code_for_tokens(auth_code, code_verifier):
    """Exchange authorization code for tokens (with PKCE)"""
    
    token_url = "https://api.canva.com/rest/v1/oauth/token"
    
    data = {
        "grant_type": "authorization_code",
        "code": auth_code,
        "client_id": Config.CANVA_CLIENT_ID,
        "client_secret": Config.CANVA_CLIENT_SECRET,
        "redirect_uri": Config.CANVA_REDIRECT_URI,
        "code_verifier": code_verifier  # Include PKCE verifier
    }
    
    try:
        response = requests.post(
            token_url,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        
        if response.status_code == 200:
            return True, response.json()
        else:
            return False, response.json()
            
    except Exception as e:
        return False, {"error": str(e)}


def main():
    global authorization_code, server_should_stop
    
    print("\n" + "="*80)
    print("CANVA OAUTH - AUTOMATIC CALLBACK SERVER (with PKCE)")
    print("This will start a local server and handle the OAuth flow automatically!")
    print("="*80)
    
    # Check ngrok URL
    print("\n📋 Configuration:")
    print(f"   Client ID: {Config.CANVA_CLIENT_ID}")
    print(f"   Redirect URI: {Config.CANVA_REDIRECT_URI}")
    
    # Parse redirect URI to get port
    parsed_redirect = urlparse(Config.CANVA_REDIRECT_URI)
    
    if 'ngrok' in parsed_redirect.netloc:
        print(f"\n✓ Using ngrok URL: {parsed_redirect.netloc}")
        print(f"✓ Make sure ngrok is forwarding to: http://localhost:8080")
        print(f"\n   Run in another terminal: ngrok http 8080")
    else:
        print(f"\n⚠️  Redirect URI: {Config.CANVA_REDIRECT_URI}")
        print(f"   This doesn't look like an ngrok URL.")
        print(f"   Make sure it matches your Canva app settings!")
    
    # Generate PKCE pair
    print("\n" + "="*80)
    print("GENERATING PKCE PARAMETERS")
    print("="*80)
    
    code_verifier, code_challenge = generate_pkce_pair()
    
    print(f"\n✓ PKCE parameters generated:")
    print(f"   Code Verifier: {code_verifier[:30]}...{code_verifier[-10:]}")
    print(f"   Code Challenge: {code_challenge[:30]}...{code_challenge[-10:]}")
    
    # Generate authorization URL with PKCE
    scopes = [
        "asset:read",
        "asset:write",
        "brandtemplate:meta:read",
        "brandtemplate:content:read",
        "design:content:read",
        "design:content:write",
        "design:meta:read",
        "folder:read",
        "folder:write",
    ]
    
    from urllib.parse import urlencode
    params = {
        "client_id": Config.CANVA_CLIENT_ID,
        "redirect_uri": Config.CANVA_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(scopes),
        "code_challenge": code_challenge,
        "code_challenge_method": "S256"
    }
    
    auth_url = f"https://www.canva.com/api/oauth/authorize?{urlencode(params)}"
    
    print("\n" + "="*80)
    print("STEP 1: STARTING LOCAL SERVER")
    print("="*80)
    
    # Start server
    port = 8080
    server = HTTPServer(('localhost', port), OAuthCallbackHandler)
    
    print(f"\n✓ Server started on http://localhost:{port}")
    print(f"✓ Waiting for OAuth callback...")
    
    # Start server in a thread
    server_thread = threading.Thread(target=server.serve_forever)
    server_thread.daemon = True
    server_thread.start()
    
    print("\n" + "="*80)
    print("STEP 2: OPENING AUTHORIZATION URL")
    print("="*80)
    
    print(f"\n🌐 Opening browser for authorization...")
    print(f"\nIf browser doesn't open, copy this URL:")
    print("-" * 80)
    print(auth_url)
    print("-" * 80)
    
    # Open browser
    try:
        webbrowser.open(auth_url)
        print("\n✓ Browser opened!")
    except:
        print("\n⚠️  Couldn't open browser automatically.")
        print("   Please copy the URL above and open it manually.")
    
    print("\n📋 What happens next:")
    print("   1. Browser opens Canva authorization page")
    print("   2. You log in and click 'Authorize'")
    print("   3. Canva redirects to ngrok URL")
    print("   4. ngrok forwards to this local server")
    print("   5. Server receives the code automatically")
    print("   6. Script exchanges code for tokens (with PKCE verifier)")
    
    print("\n⏳ Waiting for authorization...")
    print("   (The browser will show a success page when done)")
    
    # Wait for authorization code
    import time
    timeout = 300  # 5 minutes
    start_time = time.time()
    
    while not authorization_code and not server_should_stop:
        time.sleep(0.5)
        
        if time.time() - start_time > timeout:
            print("\n\n❌ Timeout waiting for authorization.")
            print("   Please try again.")
            server.shutdown()
            return
    
    # Stop server
    server.shutdown()
    
    if not authorization_code:
        print("\n❌ No authorization code received.")
        return
    
    # Exchange code for tokens with PKCE
    print("\n" + "="*80)
    print("STEP 3: EXCHANGING CODE FOR TOKENS (with PKCE)")
    print("="*80)
    
    print("\n🔄 Calling Canva token endpoint...")
    print(f"   Using PKCE code_verifier: {code_verifier[:30]}...")
    
    success, result = exchange_code_for_tokens(authorization_code, code_verifier)
    
    if success:
        print("\n" + "="*80)
        print("🎉 SUCCESS! TOKENS RECEIVED!")
        print("="*80)
        
        access_token = result.get("access_token", "")
        refresh_token = result.get("refresh_token", "")
        expires_in = result.get("expires_in", 0)
        
        print(f"\n✓ Access Token (valid for {expires_in/3600:.1f} hours)")
        print(f"  {access_token[:50]}...{access_token[-30:]}")
        
        print(f"\n✓ Refresh Token")
        print(f"  {refresh_token[:50]}...{refresh_token[-30:]}")
        
        print("\n" + "="*80)
        print("UPDATE YOUR .ENV FILE")
        print("="*80)
        
        print("\n📝 Copy these lines to ai-video-microservice/.env:")
        print("-" * 80)
        print(f"\nCANVA_ACCESS_TOKEN={access_token}")
        print(f"CANVA_REFRESH_TOKEN={refresh_token}")
        print("\n" + "-" * 80)
        
        print("\n🔄 RESTART & TEST:")
        print("   pkill -f 'python app.py'")
        print("   python app.py &")
        print("   python test_token_refresh.py")
        
        print("\n" + "="*80)
        print("🎉 ALL DONE!")
        print("="*80)
        print("\n")
        
    else:
        error = result.get('error', 'Unknown')
        error_desc = result.get('error_description', 'No description')
        
        print("\n" + "="*80)
        print("❌ FAILED TO EXCHANGE CODE")
        print("="*80)
        
        print(f"\n❌ Error: {error}")
        print(f"   Description: {error_desc}")
        print(f"\n   Full response: {result}")
        
        print("\n📋 Try running the script again.")
        print("\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user\n")
    except Exception as e:
        print(f"\n❌ Error: {e}\n")
        import traceback
        traceback.print_exc()