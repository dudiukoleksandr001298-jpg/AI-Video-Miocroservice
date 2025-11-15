#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Canva OAuth2 Token Generator - Standalone Tool

This script helps you generate Canva access_token and refresh_token WITHOUT needing
a running Flask server. Perfect for first-time setup!

What it does:
1. Opens authorization URL in your browser
2. You authorize in Canva
3. Paste the code you get back
4. Script exchanges code for tokens
5. Tokens are saved to .env file

Usage:
    python canva_token_generator.py

Requirements:
    pip install requests

Author: Honkio Team
"""

import os
import sys
import webbrowser
import requests
from urllib.parse import urlencode, parse_qs, urlparse


# Canva OAuth2 Configuration
CANVA_OAUTH_AUTHORIZE_URL = "https://www.canva.com/api/oauth/authorize"
CANVA_OAUTH_TOKEN_URL = "https://api.canva.com/rest/v1/oauth/token"

# Your credentials from .env or hardcoded
CLIENT_ID = ""
CLIENT_SECRET = ""
REDIRECT_URI = "http://localhost:5026/oauth/canva/callback"  # Change if needed


def print_banner():
    """Print welcome banner"""
    print("\n" + "="*80)
    print("  CANVA OAUTH2 TOKEN GENERATOR".center(80))
    print("  Standalone Tool - No Server Required!".center(80))
    print("="*80 + "\n")


def print_success(msg):
    """Print success message"""
    print(f"\n✅ {msg}\n")


def print_error(msg):
    """Print error message"""
    print(f"\n❌ ERROR: {msg}\n")


def print_info(msg):
    """Print info message"""
    print(f"\nℹ️  {msg}")


def print_step(step_num, msg):
    """Print step message"""
    print(f"\n{'='*80}")
    print(f"  STEP {step_num}: {msg}")
    print(f"{'='*80}\n")


def load_credentials_from_env():
    """Try to load credentials from .env file"""
    global CLIENT_ID, CLIENT_SECRET, REDIRECT_URI
    
    if not os.path.exists('.env'):
        return False
    
    try:
        with open('.env', 'r') as f:
            for line in f:
                line = line.strip()
                if line.startswith('CANVA_CLIENT_ID='):
                    CLIENT_ID = line.split('=', 1)[1].strip()
                elif line.startswith('CANVA_CLIENT_SECRET='):
                    CLIENT_SECRET = line.split('=', 1)[1].strip()
                elif line.startswith('CANVA_REDIRECT_URI='):
                    REDIRECT_URI = line.split('=', 1)[1].strip()
        return True
    except Exception as e:
        print_error(f"Failed to load .env: {e}")
        return False


def generate_authorization_url():
    """Generate Canva authorization URL"""
    params = {
        'client_id': CLIENT_ID,
        'redirect_uri': REDIRECT_URI,
        'response_type': 'code',
        'scope': 'design:content:read design:content:write asset:read asset:write'
    }
    
    return f"{CANVA_OAUTH_AUTHORIZE_URL}?{urlencode(params)}"


def exchange_code_for_tokens(authorization_code):
    """Exchange authorization code for access and refresh tokens"""
    data = {
        'grant_type': 'authorization_code',
        'code': authorization_code,
        'redirect_uri': REDIRECT_URI,
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET
    }
    
    try:
        print_info("Exchanging authorization code for tokens...")
        response = requests.post(CANVA_OAUTH_TOKEN_URL, data=data)
        
        if response.status_code == 200:
            return response.json()
        else:
            print_error(f"HTTP {response.status_code}: {response.text}")
            return None
            
    except Exception as e:
        print_error(f"Request failed: {e}")
        return None


def save_tokens_to_env(access_token, refresh_token):
    """Save tokens to .env file"""
    try:
        # Read existing .env
        if os.path.exists('.env'):
            with open('.env', 'r') as f:
                lines = f.readlines()
        else:
            lines = []
        
        # Update or add token lines
        access_found = False
        refresh_found = False
        new_lines = []
        
        for line in lines:
            if line.strip().startswith('CANVA_ACCESS_TOKEN='):
                new_lines.append(f'CANVA_ACCESS_TOKEN={access_token}\n')
                access_found = True
            elif line.strip().startswith('CANVA_REFRESH_TOKEN='):
                new_lines.append(f'CANVA_REFRESH_TOKEN={refresh_token}\n')
                refresh_found = True
            else:
                new_lines.append(line)
        
        # Add tokens if not found
        if not access_found:
            new_lines.append(f'CANVA_ACCESS_TOKEN={access_token}\n')
        if not refresh_found:
            new_lines.append(f'CANVA_REFRESH_TOKEN={refresh_token}\n')
        
        # Write back
        with open('.env', 'w') as f:
            f.writelines(new_lines)
        
        return True
        
    except Exception as e:
        print_error(f"Failed to save to .env: {e}")
        return False


def main():
    """Main function"""
    print_banner()
    
    # Load credentials
    print_info("Loading credentials...")
    if os.path.exists('.env'):
        load_credentials_from_env()
        print_success("Loaded credentials from .env file")
    else:
        print_info("Using hardcoded credentials (you can create .env file later)")
    
    # Show current configuration
    print("\nCurrent Configuration:")
    print(f"  Client ID: {CLIENT_ID}")
    print(f"  Client Secret: {CLIENT_SECRET[:10]}..." )
    print(f"  Redirect URI: {REDIRECT_URI}")
    
    input("\nPress ENTER to continue...")
    
    # Generate authorization URL
    print_step(1, "AUTHORIZE IN CANVA")
    auth_url = generate_authorization_url()
    
    print("Opening Canva authorization page in your browser...\n")
    print("If browser doesn't open automatically, visit this URL:\n")
    print(f"  {auth_url}\n")
    
    # Try to open browser
    try:
        webbrowser.open(auth_url)
        print_success("Browser opened!")
    except:
        print_info("Could not open browser automatically")
    
    input("\nPress ENTER after you've authorized in Canva...")
    
    # Get authorization code
    print_step(2, "ENTER AUTHORIZATION CODE")
    
    print("After authorizing, Canva will redirect you to a URL like:\n")
    print(f"  {REDIRECT_URI}?code=XXXXX&state=YYYYY\n")
    print("The page might show an error (that's okay!). Just copy the URL from your browser.\n")
    
    # Option 1: Paste full URL
    print("Option 1: Paste the FULL redirect URL")
    full_url = input("Redirect URL: ").strip()
    
    authorization_code = None
    
    if full_url.startswith('http'):
        # Extract code from URL
        try:
            parsed = urlparse(full_url)
            params = parse_qs(parsed.query)
            authorization_code = params.get('code', [None])[0]
            
            if authorization_code:
                print_success(f"Extracted code: {authorization_code[:20]}...")
            else:
                print_error("Could not find 'code' parameter in URL")
                
        except Exception as e:
            print_error(f"Failed to parse URL: {e}")
    else:
        # Assume user pasted just the code
        authorization_code = full_url
    
    if not authorization_code:
        print_error("No authorization code provided. Exiting.")
        return 1
    
    # Exchange code for tokens
    print_step(3, "EXCHANGE CODE FOR TOKENS")
    
    tokens = exchange_code_for_tokens(authorization_code)
    
    if not tokens:
        print_error("Failed to get tokens. Please try again.")
        return 1
    
    # Success!
    access_token = tokens.get('access_token')
    refresh_token = tokens.get('refresh_token')
    expires_in = tokens.get('expires_in', 3600)
    
    print_success("Tokens generated successfully!")
    
    print("\n" + "="*80)
    print("  YOUR TOKENS")
    print("="*80 + "\n")
    
    print(f"Access Token (first 50 chars):")
    print(f"  {access_token[:50]}...\n")
    
    print(f"Refresh Token (first 50 chars):")
    print(f"  {refresh_token[:50]}...\n")
    
    print(f"Expires in: {expires_in} seconds (~{expires_in//3600} hour)\n")
    
    # Save to .env
    print_step(4, "SAVE TOKENS")
    
    save_choice = input("Save tokens to .env file? (y/n): ").strip().lower()
    
    if save_choice == 'y':
        if save_tokens_to_env(access_token, refresh_token):
            print_success(".env file updated successfully!")
        else:
            print_error("Failed to update .env file")
            print("\nManually add these to your .env file:\n")
            print(f"CANVA_ACCESS_TOKEN={access_token}")
            print(f"CANVA_REFRESH_TOKEN={refresh_token}\n")
    else:
        print("\nAdd these to your .env file manually:\n")
        print(f"CANVA_ACCESS_TOKEN={access_token}")
        print(f"CANVA_REFRESH_TOKEN={refresh_token}\n")
    
    # Final instructions
    print("\n" + "="*80)
    print("  NEXT STEPS")
    print("="*80 + "\n")
    
    print("1. Make sure these are in your .env file:")
    print(f"   CANVA_ACCESS_TOKEN={access_token[:30]}...")
    print(f"   CANVA_REFRESH_TOKEN={refresh_token[:30]}...")
    print()
    print("2. Start your Flask server:")
    print("   python app.py")
    print()
    print("3. Test the connection:")
    print("   curl http://localhost:5026/oauth/canva/test")
    print()
    print("4. Start generating videos!")
    print()
    print("✅ Setup complete! Tokens will auto-refresh when needed.")
    print()
    
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user. Exiting.\n")
        sys.exit(1)
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        sys.exit(1)
