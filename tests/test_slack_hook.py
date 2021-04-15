import unittest
from unittest import mock

from dengbase.slack_hook import SlackHook

TOKEN = "slack-api-token"


class TestSlackHook(unittest.TestCase):
    def test_token_is_set(self):
        hook = SlackHook(token=TOKEN)
        assert hook.token == TOKEN

    @mock.patch("dengbase.slack_hook.WebClient")
    def test_client_is_unset(self, mocked_webclient):
        SlackHook(token=TOKEN)

        assert mocked_webclient.call_count == 0

    @mock.patch("dengbase.slack_hook.WebClient")
    def test_client_is_set(self, mocked_webclient):
        hook = SlackHook(token=TOKEN)

        # we test that client has been set only once
        # despite multiple calls

        for _ in range(5):
            hook.client

        mocked_webclient.assert_called_once_with(token=TOKEN)

    @mock.patch("dengbase.slack_hook.WebClient")
    def test_upload_file(self, mocked_webclient):
        hook = SlackHook(token=TOKEN)

        file_path = "file-path"
        channel = "#channel"

        hook.upload_file(channel=channel, file_path=file_path)

        mocked_webclient().files_upload.assert_called_once_with(channels=channel, file=file_path)

    @mock.patch("dengbase.slack_hook.WebClient")
    def test_post_message_to_channel(self, mocked_webclient):
        hook = SlackHook(token=TOKEN)

        message = "message"
        channel = "#channel"

        hook.post_message_to_channel(channel=channel, message=message)

        mocked_webclient().chat_postMessage.assert_called_once_with(channel=channel, text=message)
