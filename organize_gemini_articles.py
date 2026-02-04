import os.path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/drive"]

# The name of the folder to place the articles in.
TARGET_FOLDER_NAME = "Gemini Articles"

# The query to find the articles to move.
# This query searches for files with "Gemini Export" in their name.
# You can customize this query to match your files.
FILE_QUERY = "name contains 'Gemini Export'"


def get_credentials():
    """Gets the user's credentials for the Google Drive API."""
    creds = None
    if os.path.exists("token.json"):
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        with open("token.json", "w") as token:
            token.write(creds.to_json())
    return creds


def search_files(service, query):
    """Searches for files in Google Drive."""
    files = []
    page_token = None
    while True:
        try:
            response = (
                service.files()
                .list(
                    q=query,
                    spaces="drive",
                    fields="nextPageToken, files(id, name, parents)",
                    pageToken=page_token,
                )
                .execute()
            )
            files.extend(response.get("files", []))
            page_token = response.get("nextPageToken", None)
            if page_token is None:
                break
        except HttpError as error:
            print(f"An error occurred: {error}")
            break
    return files


def create_folder(service, folder_name):
    """Creates a folder in Google Drive if it doesn't exist."""
    query = f"mimeType='application/vnd.google-apps.folder' and name='{folder_name}'"
    folders = search_files(service, query)
    if folders:
        print(f"Folder '{folder_name}' already exists.")
        return folders[0]["id"]
    else:
        file_metadata = {
            "name": folder_name,
            "mimeType": "application/vnd.google-apps.folder",
        }
        try:
            folder = service.files().create(body=file_metadata, fields="id").execute()
            print(f"Folder '{folder_name}' created.")
            return folder.get("id")
        except HttpError as error:
            print(f"An error occurred: {error}")
            return None


def move_file_to_folder(service, file_id, folder_id, previous_parents):
    """Moves a file to a specific folder in Google Drive."""
    try:
        service.files().update(
            fileId=file_id, addParents=folder_id, removeParents=previous_parents
        ).execute()
        print(f"Moved file {file_id} to folder {folder_id}")
    except HttpError as error:
        print(f"An error occurred: {error}")


def main():
    """
    This script organizes Gemini articles from Google Drive.
    """
    creds = get_credentials()
    service = build("drive", "v3", credentials=creds)

    target_folder_id = create_folder(service, TARGET_FOLDER_NAME)

    if target_folder_id:
        files_to_move = search_files(service, FILE_QUERY)
        if not files_to_move:
            print("No files found to move.")
            return

        for item in files_to_move:
            previous_parents = ",".join(item.get("parents"))
            move_file_to_folder(service, item.get("id"), target_folder_id, previous_parents)


if __name__ == "__main__":
    main()
