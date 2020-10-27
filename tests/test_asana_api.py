import json
from unittest import TestCase, mock

from dengbase.asana_api import Asana
from tests.resources.asana import GET_STORIES_RESPONSE, GET_TASK_RESPONSE

SONDER_GID = Asana.SONDER_GID
BASE_URL = Asana.API_BASE_URL
ACCESS_TOKEN = "xxxxx"
AUTH_HEADERS = {
    "authorization": f"Bearer {ACCESS_TOKEN}",
    "content-type": "application/json",
    "cache-control": "no-cache",
}

BASE_CONFIG = {}


class TestAsana(TestCase):
    def setUp(self):
        self.base_patch = mock.patch("dengbase.asana_api.Base")
        self.patched_base = self.base_patch.start()
        type(self.patched_base()).config = BASE_CONFIG
        type(self.patched_base()).logger = mock.MagicMock()

        self.request_patch = mock.patch("dengbase.asana_api.requests.request")
        self.mock_request = self.request_patch.start()

        self.hook = Asana(access_token=ACCESS_TOKEN)

    def tearDown(self):
        self.base_patch.stop()
        self.request_patch.stop()

    def test_auth_token(self):
        self.assertDictEqual(AUTH_HEADERS, self.hook.headers)

    def test_type_ahead(self):
        query = "query"
        self.hook.typeahead(query_string=query)

        request_type = "GET"
        expected_url = f"{BASE_URL}/workspaces/{SONDER_GID}/typeahead?{query}"
        self.mock_request.assert_called_once_with(
            request_type, expected_url, headers=AUTH_HEADERS
        )

    def test_get_project(self):
        self.hook.get_project(project_gid=1)

        request_type = "GET"
        expected_url = f"{BASE_URL}/projects/1"
        self.mock_request.assert_called_once_with(
            request_type, expected_url, headers=AUTH_HEADERS
        )

    def test_get_tasks(self):
        self.hook.get_tasks(project_gid=1)

        request_type = "GET"
        expected_url = f"{BASE_URL}/projects/1/tasks"
        self.mock_request.assert_called_once_with(
            request_type, expected_url, headers=AUTH_HEADERS
        )

    def test_get_stories(self):
        self.hook.get_stories(task_gid=1)

        request_type = "GET"
        expected_url = f"{BASE_URL}/tasks/1/stories"
        self.mock_request.assert_called_once_with(
            request_type, expected_url, headers=AUTH_HEADERS
        )

    def test_tasks_search(self):
        query = "query"
        self.hook.tasks_search(query_string=query)

        request_type = "GET"
        expected_url = f"{BASE_URL}/workspaces/{SONDER_GID}/tasks/search?{query}"
        self.mock_request.assert_called_once_with(
            request_type, expected_url, headers=AUTH_HEADERS
        )

    def test_add_comment(self):
        comment = "comment"
        self.hook.add_comment(task_gid=1, comment=comment)

        request_type = "POST"
        expected_url = f"{BASE_URL}/tasks/1/stories"
        payload = {"data": {"text": comment}}
        payload = json.dumps(payload)
        self.mock_request.assert_called_once_with(
            request_type, expected_url, data=payload, headers=AUTH_HEADERS
        )

    def test_add_comment_with_quotes_and_new_lines(self):

        comment = """a multi line comment
 with new lines and\" quotes and ends with a new line
"""

        self.hook.add_comment(task_gid=1, comment=comment)

        request_type = "POST"
        expected_url = f"{BASE_URL}/tasks/1/stories"
        expected_payload = (
            '{"data": {"text": "a multi line comment\n'
            ' with new lines and quotes and ends with a new line"}}'
        )

        self.mock_request.assert_called_once_with(
            request_type, expected_url, data=expected_payload, headers=AUTH_HEADERS
        )

    def test_complete_comment(self):
        self.hook.complete_task(task_gid=1)

        request_type = "PUT"
        expected_url = f"{BASE_URL}/tasks/1"
        payload = {"data": {"completed": True}}
        payload = json.dumps(payload)
        self.mock_request.assert_called_once_with(
            request_type, expected_url, data=payload, headers=AUTH_HEADERS
        )

    def test_ret_cleansed_name_protected(self):
        name = "date"
        expected = "date_dt"
        self.assertEqual(self.hook.ret_cleansed_name(name), expected)

    def test_ret_cleansed_name(self):
        name = "Test_String-query"
        expected = "test_string_query"
        self.assertEqual(self.hook.ret_cleansed_name(name), expected)

    @mock.patch("dengbase.asana_api.Asana.get_stories")
    def test_ret_comments(self, mock_get_stories):
        mock_get_stories.return_value = GET_STORIES_RESPONSE

        expected_parsed_comments = [
            {
                "created_at": "2020-05-21T21:08:06.512Z",
                "created_by": "An User",
                "text": "https://app.asana.com/0/726852359216978/list Any questions on this?",
            },
            {
                "created_at": "2020-05-22T18:33:16.090Z",
                "created_by": "Private User",
                "text": "https://app.asana.com/0/1136465361204275/list Where can we find the data for OR?",
            },
            {
                "created_at": "2020-05-22T19:47:21.901Z",
                "created_by": "An User",
                "text": "Confirmed that it comes from the daily_unit_economics table (it's a calculation you have to make using fields in that table): booked nights / bookable nights\n\ndaily unit economics is a database that has the status of every unit-date. these lines sum up all the unit-dates that are booked for room nights and all the unit-dates that are booked or not booked for bookable days\n\nroom nights / bookable days gets you occupancy",
            },
            {
                "created_at": "2020-05-22T19:56:00.062Z",
                "created_by": "Private User",
                "text": "Is that in snowflake?",
            },
            {
                "created_at": "2020-05-22T19:56:58.190Z",
                "created_by": "An User",
                "text": "Yea",
            },
            {
                "created_at": "2020-05-22T19:59:21.416Z",
                "created_by": "Private User",
                "text": "Hmm that will be tricky. We can't access snowflake data from where we are generating the feeds.\n\nhttps://app.asana.com/0/772092937463730/list Thoughts?",
            },
            {
                "created_at": "2020-05-23T03:15:56.008Z",
                "created_by": "Bob",
                "text": "Hmmm....yeah there is no existing snowflake integration. But we had to build a google sheets integration for our LTS partners. If the sheet can be populated with this data, that could work.",
            },
            {
                "created_at": "2020-05-26T16:19:37.455Z",
                "created_by": "Private User",
                "text": "https://app.asana.com/0/1136465361204275/list This will require some help from data-eng team.\n\nhttps://app.asana.com/0/1136655179767005/list Quick question for you, do we have any existing workflow template for piping data from snowflake to googlesheet/S3?",
            },
            {
                "created_at": "2020-05-26T18:54:49.199Z",
                "created_by": "Another User",
                "text": "https://app.asana.com/0/772092937463730/list is the google sheet integration between postgres and google sheets?\n\nhttps://app.asana.com/0/726852359216978/list there is not an existing template, but I can create a stage against the data that's needed, and I think there's a few options for making the data readily available in S3 once it's staged.  That might not be necessary, though.  The unit economics table to which Vanessa is referring is a modeled table built off of the inquiries table in PostGRES.  Prashan'ts google sheets integration might work if I can get you guys the right query.",
            },
            {
                "created_at": "2020-05-27T17:26:13.425Z",
                "created_by": "Bob",
                "text": "https://app.asana.com/0/1136655179767005/list Unfortunately no, its directly between app and google sheets. Its used like a cache. ",
            },
            {
                "created_at": "2020-05-27T17:58:30.526Z",
                "created_by": "Another User",
                "text": "We can always use a public metabase link to get this data into Google Sheets.  It's not very secure, but it's the fastest way to do this.  If everyone is ok with the security risk, then I can write a metabase question for this.  https://app.asana.com/0/772092937463730/list can you share a link to the gsheet you're using for this, then I can add the data there.  Quick question for https://app.asana.com/0/1136465361204275/list, when you say 'listing', is that based on the Sonder Unit id (like the number in the following URL - https://admin.sonder.com/units/15324)? ",
            },
            {
                "created_at": "2020-05-27T19:45:57.695Z",
                "created_by": "Private User",
                "text": "https://app.asana.com/0/1136655179767005/list listing actually refers to a collection of units. Unfortunately we can't cross join databases in metabase, so not sure if this route will work. The alternative is to get just units OR data into gsheet, then we'll compute the listing's OR on the application layer.\n\nWhat about ETL for a query from snowflake to S3?",
            },
            {
                "created_at": "2020-05-27T19:58:40.196Z",
                "created_by": "Another User",
                "text": "https://app.asana.com/0/726852359216978/list which database has the collection information?  There's probably a copy of it in the snowflake production replication in Metabase. \n\nThe snowflake to S3 option will require me to setup the ETL in the deng-jobs repo so it gets pickup up by our Airflow server, and there will be some latency in the data depending on the CRON schedule. https://docs.snowflake.com/en/user-guide/data-unload-s3.html.  This option will take until end of next week to be built and tested.",
            },
            {
                "created_at": "2020-05-27T20:03:47.525Z",
                "created_by": "Private User",
                "text": "Collection information is in prod_repl.otautomate_public.\n\nhttps://app.asana.com/0/1136655179767005/list We should do what you think is the long-term solution should be. It's likely we'll have more requests like this going forward.",
            },
            {
                "created_at": "2020-05-27T21:04:20.551Z",
                "created_by": "Another User",
                "text": "I'll bring this up in the data eng standup tomorrow, and follow up here with a good long term solution.  Thanks https://app.asana.com/0/726852359216978/list",
            },
            {
                "created_at": "2020-05-27T23:57:41.190Z",
                "created_by": "An User",
                "text": "Thanks all! Keep me posted 🙂",
            },
            {
                "created_at": "2020-05-29T21:37:56.073Z",
                "created_by": "Private User",
                "text": 'https://app.asana.com/0/1136465361204275/list FYI, data-eng will be circling back with a timeline on making the OR data available for feeds generation.\n\nhttps://app.asana.com/0/1136655179767005/list Just added a new S3 bucket named "distribution-inventory-analytics". Please let us know when data is available there and we can start consuming it. Thanks!\n\n\n',
            },
            {
                "created_at": "2020-05-29T21:40:55.109Z",
                "created_by": "An User",
                "text": "Thanks https://app.asana.com/0/726852359216978/list - for feeds and for GTM, correct?",
            },
            {
                "created_at": "2020-05-29T21:43:46.909Z",
                "created_by": "Private User",
                "text": "Adding for feeds and GTM will be separate work, but yes the pre-requisite work is the same.",
            },
            {
                "created_at": "2020-06-09T22:27:31.462Z",
                "created_by": "An User",
                "text": "Any update here? Thanks!",
            },
            {
                "created_at": "2020-06-10T03:58:13.021Z",
                "created_by": "Another User",
                "text": "HI https://app.asana.com/0/1136465361204275/list, I'll add some subtasks to track progress against the solution that we discussed last week.  By the end of the week Data Eng should be able to get a view with OR rates setup in Snowflake, and a new role setup for https://app.asana.com/0/726852359216978/list and https://app.asana.com/0/772092937463730/list to pick up the OR rates for their data feeds.",
            },
            {
                "created_at": "2020-07-24T18:49:48.333Z",
                "created_by": "An User",
                "text": "https://app.asana.com/0/726852359216978/list Checking in on this- is this still on your radar?",
            },
            {
                "created_at": "2020-07-24T19:30:25.880Z",
                "created_by": "Private User",
                "text": "https://app.asana.com/0/1136655179767005/list I think there were a number of tasks completed, can we now query OR data from listings service? ",
            },
            {
                "created_at": "2020-07-24T19:55:22.393Z",
                "created_by": "Another User",
                "text": "https://app.asana.com/0/726852359216978/list, yes, using the credentials in https://app.asana.com/0/0/1179668609628131 you can query the OR from listings service.",
            },
            {
                "created_at": "2020-07-24T20:06:25.496Z",
                "created_by": "Private User",
                "text": "Not seeing it on Lastpass, probably a permission issue.\n\nDo we establish connection directly with Snowflake from Ruby? Sorry I forgot what was the approach that we discussed, to get the OR data",
            },
            {
                "created_at": "2020-09-25T20:48:23.080Z",
                "created_by": "Private User",
                "text": "https://app.asana.com/0/1136655179767005/list bumping this up on your radar again",
            },
            {
                "created_at": "2020-09-28T17:46:32.562Z",
                "created_by": "Another User",
                "text": "Hey https://app.asana.com/0/726852359216978/list, I think I shared the credentials with you via slack back in July.  My understanding was that the plan was to establish the connection direct with Snowflake from Ruby.  I'd created an account specifically for this purpose which will only have access to these OR rates, so no one would be able to access anything else in Snowflake if the Ruby App was compromised.\n\nPlease let me know if you'd like me to connect you with our Snowflake solutions engineer if you need help leveraging Snowflake's API.  We also have a https://github.com/Flatbook/deng-base/blob/master/dengbase/sonder_snowflake.py that can be helpful for leveraging the Snowflake API cc https://app.asana.com/0/1188071025406657/list",
            },
            {
                "created_at": "2020-09-28T21:37:26.560Z",
                "created_by": "Private User",
                "text": "Assigning to https://app.asana.com/0/1156109154519913/list for further resource allocation.\n\nJim for your context the goal here is to send occupancy rate data in 1) Google Tag Manager  and 2) Google/Facebook feeds. The data source is in Snowflake that Stephanie helped set up.",
            },
            {
                "created_at": "2020-10-05T16:15:17.760Z",
                "created_by": "An User",
                "text": "https://app.asana.com/0/1156109154519913/list What are next steps here from the eng side? Do we have a resource that can help take this to the finish line?",
            },
        ]

        self.assertEqual(self.hook.ret_comments(1), expected_parsed_comments)

    @mock.patch("dengbase.asana_api.Asana.get_task")
    def test_return_task_fields(self, mock_get_task):
        mock_get_task.return_value = GET_TASK_RESPONSE
        parsed_response = {
            "gid": 1234,
            "est__effort": "",
            "mro_priority_": "P0",
            "_priority_": "",
        }

        self.assertDictEqual(self.hook.ret_task_fields(1234), parsed_response)

    @mock.patch("dengbase.asana_api.Asana.get_task")
    def test_return_task_fields_name(self, mock_get_task):
        mock_get_task.return_value = GET_TASK_RESPONSE
        parsed_response = {
            "gid": 1234,
            "name": "Adding OR to Google Tag Manager",
            "est__effort": "",
            "mro_priority_": "P0",
            "_priority_": "",
        }

        self.assertDictEqual(
            self.hook.ret_task_fields(1234, task_data_fields=["name"]), parsed_response
        )

    @mock.patch("dengbase.asana_api.Asana.get_task")
    def test_return_task_fields_missing_key(self, mock_get_task):
        mock_get_task.return_value = GET_TASK_RESPONSE
        with self.assertRaises(KeyError):
            self.hook.ret_task_fields(1234, task_data_fields=["fake_field"])
