from flask import jsonify
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from google_auth.auth import get_user_credentials
from google_auth.constants import SHEET_RANGE_NAME


def create_spreadsheet(service, title:str):
    """Create a new Google Spreadsheet and return its ID."""
    spreadsheet_body = {"properties": {"title": title}}
    sheet = service.spreadsheets().create(body=spreadsheet_body).execute()
    return sheet['spreadsheetId']


def get_existing_spreadsheet(creds, sheet_title):
    """Check if a spreadsheet with the given title exists and return its ID."""
    drive_service = build('drive', 'v3', credentials=creds)

    query = f"name = '{sheet_title}' and mimeType = 'application/vnd.google-apps.spreadsheet' and trashed = false"
    response = drive_service.files().list(q=query).execute()

    files = response.get('files', [])
    if files:
        return files[0]['id']  # Return the first matching sheet's ID
    return None

def is_sheet_empty(service, spreadsheet_id):
    """Returns True if the sheet is empty."""
    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id,
        range="A1:Z1"  # Check the first row for headers
    ).execute()
    return 'values' not in result  # If no values, sheet is empty



def add_data_to_sheet(data: list, sheet_title: str, user_id: str = None):
    """Add data to the Google Sheet."""
    try:

        creds = get_user_credentials(user_id)
        if not creds:
           return False, {"error": "User has not connected YouTube account. Please authorize first."}

        service = build('sheets', 'v4', credentials=creds)

        # Create a new spreadsheet
        spreadsheet_id = get_existing_spreadsheet(creds=creds, sheet_title=sheet_title)
        existing_sheet = False

        if not spreadsheet_id:
            # Create a new spreadsheet
            spreadsheet_id = create_spreadsheet(service=service, title=sheet_title)
            print("Created new spreadsheet with ID:", spreadsheet_id)
            sheet_empty = True  # If we create a new sheet, it's empty
        else:
            print("Spreadsheet already exists with ID:", spreadsheet_id)
            sheet_empty = is_sheet_empty(service, spreadsheet_id)

        values = data if not sheet_empty else [data[0]] + data[1:]

        # Prepare the body for appending data
        body = {'values': values}
        result = service.spreadsheets().values().append(
            spreadsheetId=spreadsheet_id,
            range=SHEET_RANGE_NAME,
            valueInputOption='RAW',
            insertDataOption='INSERT_ROWS',
            body=body
        ).execute()

        print(f"{result.get('updates').get('updatedRows')} rows appended.")
        return True, result
    except HttpError as e:
        print(f"An error occurred while in google sheet: {e}")
        return False, {'error': e}

