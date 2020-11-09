import io
import os
import pprint
import time
import traceback

import googleapiclient
import httplib2
from googleapiclient import discovery, http  # needed for patching
from oauth2client import client

from dengbase.base import Base


class Drive:
    """Helper class for Google Drive API"""

    # OAuth 2.0 scope that will be authorized.
    # Check https://developers.google.com/drive/scopes for all available scopes.
    OAUTH2_SCOPE = "https://www.googleapis.com/auth/drive"
    # Location of the client secrets.
    CLIENT_SECRETS = "/var/src/deng-base/.ssh/goog_client_secrets.json"
    # Saved access token file
    ACCESS_TOKEN_FILE = "/var/src/deng-base/.ssh/goog_access_token.json"
    # Drive service identifier
    SERVICE_NAME = "drive"
    # Google API version
    API_VERSION = "v3"
    # Google drive mime types
    MIME_TYPES = {
        "folder": "application/vnd.google-apps.folder",
        "text": "text/plain",
        "stream": "application/octet-stream",
    }
    UPLOAD_SLEEP_TIME = 15

    def __init__(self, client_secrets=None, access_token_file=None):
        self.base = Base()
        if client_secrets is None:
            self.client_secrets = Drive.CLIENT_SECRETS
        else:
            self.client_secrets = client_secrets
        if access_token_file is None:
            self.access_token_file = Drive.ACCESS_TOKEN_FILE
        else:
            self.access_token_file = access_token_file

    def perform_oauth2_auth_flow(
        self, oauth2_scope=None, client_secrets=None, access_token_file=None
    ):
        """Initializing Access: Perform OAuth2.0 authorization flow and save access token info to access_token_file"""
        if oauth2_scope is None:
            oauth2_scope = Drive.OAUTH2_SCOPE
        if client_secrets is None:
            client_secrets = self.client_secrets
        if access_token_file is None:
            access_token_file = self.access_token_file
        flow = client.flow_from_clientsecrets(client_secrets, oauth2_scope)
        flow.params["access_type"] = "offline"  # offline access
        flow.params["include_granted_scopes"] = "true"
        flow.redirect_uri = client.OOB_CALLBACK_URN
        authorize_url = flow.step1_get_authorize_url()
        print("Grab auth code following link in your browser: " + authorize_url)
        code = input("Enter verification code: ").strip()
        credentials = flow.step2_exchange(code)
        with open(access_token_file, "w+") as f:
            f.write(credentials.to_json().replace(",", ",\n"))

    def ret_service_handler(self, access_token_file=None):
        """Return Google Drive service handler from passed file containing access token"""
        if access_token_file is None:
            access_token_file = self.access_token_file
        with open(access_token_file, "r") as f:
            access_token = f.read()
        credentials = client.OAuth2Credentials.from_json(access_token)
        print(credentials.to_json())
        # Create an authorized Drive API client.
        http_handle = httplib2.Http()
        credentials.authorize(http_handle)
        return googleapiclient.discovery.build(
            Drive.SERVICE_NAME, Drive.API_VERSION, http=http_handle
        )

    @staticmethod
    def ret_team_drive_id(service, team_drive_name):
        """return team drive id"""
        team_drive = service.teamdrives().list().execute()
        # print (team_drive)
        for item in team_drive["teamDrives"]:
            if team_drive_name == item["name"]:
                return item["id"]

    @staticmethod
    def ret_team_drive_file_id_old(service, team_drive_id, file_name):
        """return id of file"""
        next_page_token = "just_for_initializing"
        while next_page_token:
            if next_page_token == "just_for_initializing":
                next_page_token = None
            files = (
                service.files()
                .list(
                    supportsTeamDrives=True,
                    includeTeamDriveItems=True,
                    teamDriveId=team_drive_id,
                    corpora="teamDrive",
                    pageToken=next_page_token,
                )
                .execute()
            )
            for file in files["files"]:
                if file_name == file["name"]:
                    return file["id"]
            next_page_token = files["nextPageToken"]

    @staticmethod
    def ret_team_drive_file_id(
        service, team_drive_id, file_name, parent_folder_id=None
    ):
        """return id of file"""
        if parent_folder_id is None:
            q = None
        else:
            ### we are only searching for files inside this parent_folder_id
            q = "'%s' in parents" % parent_folder_id
        next_page_token = "just_for_initializing"
        while next_page_token:
            if next_page_token == "just_for_initializing":
                next_page_token = None
            files = (
                service.files()
                .list(
                    supportsTeamDrives=True,
                    includeTeamDriveItems=True,
                    teamDriveId=team_drive_id,
                    corpora="teamDrive",
                    q=q,
                    pageToken=next_page_token,
                )
                .execute()
            )
            for file in files["files"]:
                if file_name == file["name"]:
                    print(file)
                    return file["id"]
            if "nextPageToken" in files.keys():
                next_page_token = files["nextPageToken"]
            else:
                next_page_token = None
        return None

    @staticmethod
    def upload_file_to_drive(service, file_metadata):
        """Copy file to Google drive"""
        # MediaFileUpload abstracts uploading file contents from a file on disk.
        media_body = googleapiclient.http.MediaFileUpload(
            file_metadata["upload_file"],
            mimetype=file_metadata["mimetype"],
            resumable=True,
        )
        # The body contains the metadata for the file.
        body = {
            "name": file_metadata["name"],
            "description": file_metadata["description"],
            "teamDriveId": file_metadata["teamDriveId"],
            "parents": [file_metadata["folderId"]],
        }
        #             'capabilities': {"canDownload": False, "canCopy": False}
        # Perform the request and print the result.
        new_file = (
            service.files()
            .create(body=body, media_body=media_body, supportsTeamDrives=True)
            .execute()
        )
        pprint.pprint(new_file)

    @staticmethod
    def download_file_from_drive(service, file_id, local_filename):
        """Download a Drive file's content to the local filesystem."""
        request = service.files().get_media(fileId=file_id)
        fh = io.FileIO(local_filename, "wb")
        downloader = googleapiclient.http.MediaIoBaseDownload(fh, request)
        done = False
        while done is False:
            status, done = downloader.next_chunk()
            print("Download %d%%." % int(status.progress() * 100))

    @staticmethod
    def delete_file(service, file_id):
        """Permanently delete a file, skipping the trash."""
        try:
            service.files().delete(fileId=file_id, supportsTeamDrives=True).execute()
        except:
            traceback.print_exc()

    def create_folder(self, service, team_drive_id, parent_folder_id, new_folder):
        """Create folder in team drive"""

        file_id = self.ret_team_drive_file_id(
            service, team_drive_id, new_folder, parent_folder_id
        )
        if file_id is not None:
            ### folder has already been created
            return

        file_metadata = {
            "name": new_folder,
            "mimeType": "application/vnd.google-apps.folder",
            "teamDriveId": team_drive_id,
            "parents": [parent_folder_id],
        }
        file = (
            service.files()
            .create(body=file_metadata, supportsTeamDrives=True, fields="id")
            .execute()
        )
        print("Folder ID: %s" % file.get("id"))

    def ret_search_teamdrive_files(
        self, service, team_drive_name, search, file_extension="csv"
    ):
        """Return list of files searched"""
        team_drive_id = self.ret_team_drive_id(service, team_drive_name)
        page_token = None
        files_found = []
        while True:
            response = (
                service.files()
                .list(
                    q=search,
                    supportsTeamDrives=True,
                    includeTeamDriveItems=True,
                    teamDriveId=team_drive_id,
                    corpora="teamDrive",
                    fields="nextPageToken, files(id, name, fileExtension, parents)",
                    pageToken=page_token,
                )
                .execute()
            )
            for file in response.get("files", []):
                # Process change
                # print ('Found file: %s (%s) (%s)' % (file.get('name'), file.get('id'), file.get('fileExtension')))
                if file.get("fileExtension") == file_extension:
                    files_found.append(file)
            page_token = response.get("nextPageToken", None)
            if page_token is None:
                break
        return files_found

    def upload_to_gdrive_folder(
        self, upload_file, sub_folder_name, description, team_drive, folder
    ):
        """commonly used upload file to google drive; create sub_folder_name and place file in there"""
        try:
            svc = self.ret_service_handler()
            team_drive_id = self.ret_team_drive_id(svc, team_drive)
            # print ("Team Drive ID: " + str(team_drive_id))

            print("Team Drive: ", team_drive)
            print(team_drive_id)
            parent_folder_id = self.ret_team_drive_file_id(svc, team_drive_id, folder)
            # print ("Parent Folder ID: " + str(parent_folder_id))

            if sub_folder_name:
                self.create_folder(
                    svc, team_drive_id, parent_folder_id, sub_folder_name
                )
                ### sleep first so we can successfully get folder_id of newly created folder
                time.sleep(self.UPLOAD_SLEEP_TIME)
                folder_id = self.ret_team_drive_file_id(
                    svc, team_drive_id, sub_folder_name
                )
            else:
                folder_id = self.ret_team_drive_file_id(svc, team_drive_id, folder)

            print("Folder: ", folder_id)
            meta = {
                "upload_file": upload_file,
                "mimetype": Drive.MIME_TYPES["stream"],
                "name": os.path.basename(upload_file),
                "teamDriveId": team_drive_id,
                "folderId": folder_id,
                "description": description,
            }
            self.upload_file_to_drive(svc, meta)
        except:
            self.base.log(__file__, traceback.format_exc())
            return None
