from slack_sdk import WebClient
from typing import Any, Dict, Optional

from dengbase.base import BaseHook


class SlackHook(BaseHook):
    def __init__(
        self, token: str, extra_client_args: Optional[Dict[str, Any]] = None, context=None
    ):
        super().__init__(context=context)

        self.token = token

        if extra_client_args is None:
            self.extra_client_args = {}
        else:
            self.extra_client_args = extra_client_args

        self._client: Optional[WebClient] = None

    @property
    def client(self) -> WebClient:
        if self._client is None:
            client = WebClient(token=self.token, **self.extra_client_args)
            self._client = client
        else:
            client = self._client

        return client

    def upload_file(self, channel: str, file_path: str):
        self.client.files_upload(channels=channel, file=file_path)

    def post_message_to_channel(self, channel: str, message: str):
        self.client.chat_postMessage(channel=channel, text=message)
