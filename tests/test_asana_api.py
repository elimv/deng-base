import json
from unittest import TestCase, mock

from dengbase.asana_api import Asana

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
        mock_get_stories.return_value = {
            "data": [
                {
                    "gid": "1176579238951688",
                    "created_at": "2020-05-19T17:39:56.255Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "added_to_project",
                    "resource_type": "story",
                    "text": "added to Extended Stay | Performance Marketing",
                    "type": "system",
                },
                {
                    "gid": "1176579604016024",
                    "created_at": "2020-05-19T17:41:47.469Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "assigned",
                    "resource_type": "story",
                    "text": "assigned the task",
                    "type": "system",
                },
                {
                    "gid": "1176579692539492",
                    "created_at": "2020-05-19T17:41:49.590Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "due_date_changed",
                    "resource_type": "story",
                    "text": "changed the due date to May 22",
                    "type": "system",
                },
                {
                    "gid": "1176981992223358",
                    "created_at": "2020-05-21T21:08:06.512Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/726852359216978/list Any questions on this?",
                    "type": "comment",
                },
                {
                    "gid": "1177122054256466",
                    "created_at": "2020-05-22T18:33:16.090Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/1136465361204275/list Where can we find the data for OR?",
                    "type": "comment",
                },
                {
                    "gid": "1177130293663274",
                    "created_at": "2020-05-22T19:47:21.901Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Confirmed that it comes from the daily_unit_economics table (it's a calculation you have to make using fields in that table): booked nights / bookable nights\n\ndaily unit economics is a database that has the status of every unit-date. these lines sum up all the unit-dates that are booked for room nights and all the unit-dates that are booked or not booked for bookable days\n\nroom nights / bookable days gets you occupancy",
                    "type": "comment",
                },
                {
                    "gid": "1177130154132581",
                    "created_at": "2020-05-22T19:56:00.062Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Is that in snowflake?",
                    "type": "comment",
                },
                {
                    "gid": "1177135117911026",
                    "created_at": "2020-05-22T19:56:58.190Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Yea",
                    "type": "comment",
                },
                {
                    "gid": "1177130154132584",
                    "created_at": "2020-05-22T19:59:21.416Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Hmm that will be tricky. We can't access snowflake data from where we are generating the feeds.\n\nhttps://app.asana.com/0/772092937463730/list Thoughts?",
                    "type": "comment",
                },
                {
                    "gid": "1162650968190114",
                    "created_at": "2020-05-23T03:15:56.008Z",
                    "created_by": {
                        "gid": "772092937463727",
                        "name": "Bob",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Hmmm....yeah there is no existing snowflake integration. But we had to build a google sheets integration for our LTS partners. If the sheet can be populated with this data, that could work.",
                    "type": "comment",
                },
                {
                    "gid": "1177492897277685",
                    "created_at": "2020-05-26T16:17:46.714Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_liked",
                    "resource_type": "story",
                    "text": "liked your comment",
                    "type": "system",
                },
                {
                    "gid": "1177474841897006",
                    "created_at": "2020-05-26T16:19:37.455Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/1136465361204275/list This will require some help from data-eng team.\n\nhttps://app.asana.com/0/1136655179767005/list Quick question for you, do we have any existing workflow template for piping data from snowflake to googlesheet/S3?",
                    "type": "comment",
                },
                {
                    "gid": "1177521679153978",
                    "created_at": "2020-05-26T18:54:49.199Z",
                    "created_by": {
                        "gid": "1136655179541704",
                        "name": "Another User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/772092937463730/list is the google sheet integration between postgres and google sheets?\n\nhttps://app.asana.com/0/726852359216978/list there is not an existing template, but I can create a stage against the data that's needed, and I think there's a few options for making the data readily available in S3 once it's staged.  That might not be necessary, though.  The unit economics table to which Vanessa is referring is a modeled table built off of the inquiries table in PostGRES.  Prashan'ts google sheets integration might work if I can get you guys the right query.",
                    "type": "comment",
                },
                {
                    "gid": "1177705856287096",
                    "created_at": "2020-05-27T17:26:13.425Z",
                    "created_by": {
                        "gid": "772092937463727",
                        "name": "Bob",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/1136655179767005/list Unfortunately no, its directly between app and google sheets. Its used like a cache. ",
                    "type": "comment",
                },
                {
                    "gid": "1177719261367570",
                    "created_at": "2020-05-27T17:58:30.526Z",
                    "created_by": {
                        "gid": "1136655179541704",
                        "name": "Another User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "We can always use a public metabase link to get this data into Google Sheets.  It's not very secure, but it's the fastest way to do this.  If everyone is ok with the security risk, then I can write a metabase question for this.  https://app.asana.com/0/772092937463730/list can you share a link to the gsheet you're using for this, then I can add the data there.  Quick question for https://app.asana.com/0/1136465361204275/list, when you say 'listing', is that based on the Sonder Unit id (like the number in the following URL - https://admin.sonder.com/units/15324)? ",
                    "type": "comment",
                },
                {
                    "gid": "1177731291513770",
                    "created_at": "2020-05-27T19:45:57.695Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/1136655179767005/list listing actually refers to a collection of units. Unfortunately we can't cross join databases in metabase, so not sure if this route will work. The alternative is to get just units OR data into gsheet, then we'll compute the listing's OR on the application layer.\n\nWhat about ETL for a query from snowflake to S3?",
                    "type": "comment",
                },
                {
                    "gid": "1177737485832530",
                    "created_at": "2020-05-27T19:58:40.196Z",
                    "created_by": {
                        "gid": "1136655179541704",
                        "name": "Another User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/726852359216978/list which database has the collection information?  There's probably a copy of it in the snowflake production replication in Metabase. \n\nThe snowflake to S3 option will require me to setup the ETL in the deng-jobs repo so it gets pickup up by our Airflow server, and there will be some latency in the data depending on the CRON schedule. https://docs.snowflake.com/en/user-guide/data-unload-s3.html.  This option will take until end of next week to be built and tested.",
                    "type": "comment",
                },
                {
                    "gid": "1177731291513772",
                    "created_at": "2020-05-27T20:03:47.525Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Collection information is in prod_repl.otautomate_public.\n\nhttps://app.asana.com/0/1136655179767005/list We should do what you think is the long-term solution should be. It's likely we'll have more requests like this going forward.",
                    "type": "comment",
                },
                {
                    "gid": "1177737485832532",
                    "created_at": "2020-05-27T21:04:20.551Z",
                    "created_by": {
                        "gid": "1136655179541704",
                        "name": "Another User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "I'll bring this up in the data eng standup tomorrow, and follow up here with a good long term solution.  Thanks https://app.asana.com/0/726852359216978/list",
                    "type": "comment",
                },
                {
                    "gid": "1177751716733741",
                    "created_at": "2020-05-27T21:27:54.784Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_liked",
                    "resource_type": "story",
                    "text": "liked your comment",
                    "type": "system",
                },
                {
                    "gid": "1177765118155754",
                    "created_at": "2020-05-27T23:57:30.594Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_liked",
                    "resource_type": "story",
                    "text": "liked your comment",
                    "type": "system",
                },
                {
                    "gid": "1177765233668859",
                    "created_at": "2020-05-27T23:57:41.190Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Thanks all! Keep me posted 🙂",
                    "type": "comment",
                },
                {
                    "gid": "1178125405061442",
                    "created_at": "2020-05-29T21:37:56.073Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": 'https://app.asana.com/0/1136465361204275/list FYI, data-eng will be circling back with a timeline on making the OR data available for feeds generation.\n\nhttps://app.asana.com/0/1136655179767005/list Just added a new S3 bucket named "distribution-inventory-analytics". Please let us know when data is available there and we can start consuming it. Thanks!\n\n\n',
                    "type": "comment",
                },
                {
                    "gid": "1178128048085715",
                    "created_at": "2020-05-29T21:40:33.725Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_liked",
                    "resource_type": "story",
                    "text": "liked your comment",
                    "type": "system",
                },
                {
                    "gid": "1178127835703683",
                    "created_at": "2020-05-29T21:40:55.109Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Thanks https://app.asana.com/0/726852359216978/list - for feeds and for GTM, correct?",
                    "type": "comment",
                },
                {
                    "gid": "1178125405061444",
                    "created_at": "2020-05-29T21:43:46.909Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Adding for feeds and GTM will be separate work, but yes the pre-requisite work is the same.",
                    "type": "comment",
                },
                {
                    "gid": "1178130096408372",
                    "created_at": "2020-05-29T22:07:40.009Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_liked",
                    "resource_type": "story",
                    "text": "liked your comment",
                    "type": "system",
                },
                {
                    "gid": "1179644012576002",
                    "created_at": "2020-06-09T22:27:31.462Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Any update here? Thanks!",
                    "type": "comment",
                },
                {
                    "gid": "1179668609628130",
                    "created_at": "2020-06-10T03:58:13.021Z",
                    "created_by": {
                        "gid": "1136655179541704",
                        "name": "Another User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "HI https://app.asana.com/0/1136465361204275/list, I'll add some subtasks to track progress against the solution that we discussed last week.  By the end of the week Data Eng should be able to get a view with OR rates setup in Snowflake, and a new role setup for https://app.asana.com/0/726852359216978/list and https://app.asana.com/0/772092937463730/list to pick up the OR rates for their data feeds.",
                    "type": "comment",
                },
                {
                    "gid": "1179766712036101",
                    "created_at": "2020-06-10T14:36:52.285Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_liked",
                    "resource_type": "story",
                    "text": "liked your comment",
                    "type": "system",
                },
                {
                    "gid": "1186091831405003",
                    "created_at": "2020-07-24T18:49:48.333Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/726852359216978/list Checking in on this- is this still on your radar?",
                    "type": "comment",
                },
                {
                    "gid": "1186096684990483",
                    "created_at": "2020-07-24T19:30:25.880Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/1136655179767005/list I think there were a number of tasks completed, can we now query OR data from listings service? ",
                    "type": "comment",
                },
                {
                    "gid": "1186100988428186",
                    "created_at": "2020-07-24T19:55:22.393Z",
                    "created_by": {
                        "gid": "1136655179541704",
                        "name": "Another User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/726852359216978/list, yes, using the credentials in https://app.asana.com/0/0/1179668609628131 you can query the OR from listings service.",
                    "type": "comment",
                },
                {
                    "gid": "1186100630026866",
                    "created_at": "2020-07-24T20:06:25.496Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Not seeing it on Lastpass, probably a permission issue.\n\nDo we establish connection directly with Snowflake from Ruby? Sorry I forgot what was the approach that we discussed, to get the OR data",
                    "type": "comment",
                },
                {
                    "gid": "1195885415355278",
                    "created_at": "2020-09-25T20:48:23.080Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/1136655179767005/list bumping this up on your radar again",
                    "type": "comment",
                },
                {
                    "gid": "1196169321322842",
                    "created_at": "2020-09-28T17:46:32.562Z",
                    "created_by": {
                        "gid": "1136655179541704",
                        "name": "Another User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Hey https://app.asana.com/0/726852359216978/list, I think I shared the credentials with you via slack back in July.  My understanding was that the plan was to establish the connection direct with Snowflake from Ruby.  I'd created an account specifically for this purpose which will only have access to these OR rates, so no one would be able to access anything else in Snowflake if the Ruby App was compromised.\n\nPlease let me know if you'd like me to connect you with our Snowflake solutions engineer if you need help leveraging Snowflake's API.  We also have a https://github.com/Flatbook/deng-base/blob/master/dengbase/sonder_snowflake.py that can be helpful for leveraging the Snowflake API cc https://app.asana.com/0/1188071025406657/list",
                    "type": "comment",
                },
                {
                    "gid": "1196201281060185",
                    "created_at": "2020-09-28T19:56:26.261Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "added_to_project",
                    "resource_type": "story",
                    "text": "added to [Sonder.com] Planning Board",
                    "type": "system",
                },
                {
                    "gid": "1196201286481141",
                    "created_at": "2020-09-28T19:56:32.673Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "section_changed",
                    "resource_type": "story",
                    "text": 'moved this Task from "(no section)" to "Marketing Support" in [Sonder.com] Planning Board',
                    "type": "system",
                },
                {
                    "gid": "1196201237195523",
                    "created_at": "2020-09-28T19:56:34.709Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "enum_custom_field_changed",
                    "resource_type": "story",
                    "text": 'changed MRO Priority: to "P0"',
                    "type": "system",
                },
                {
                    "gid": "1196201291085367",
                    "created_at": "2020-09-28T19:56:37.226Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "due_date_changed",
                    "resource_type": "story",
                    "text": "removed the due date",
                    "type": "system",
                },
                {
                    "gid": "1196217617952274",
                    "created_at": "2020-09-28T21:34:56.718Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "name_changed",
                    "resource_type": "story",
                    "text": 'changed the name to "Adding OR to Google Tag Manager"',
                    "type": "system",
                },
                {
                    "gid": "1196217742334118",
                    "created_at": "2020-09-28T21:34:58.150Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "notes_changed",
                    "resource_type": "story",
                    "text": "changed the description",
                    "type": "system",
                },
                {
                    "gid": "1196179721341176",
                    "created_at": "2020-09-28T21:37:26.560Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "Assigning to https://app.asana.com/0/1156109154519913/list for further resource allocation.\n\nJim for your context the goal here is to send occupancy rate data in 1) Google Tag Manager  and 2) Google/Facebook feeds. The data source is in Snowflake that Stephanie helped set up.",
                    "type": "comment",
                },
                {
                    "gid": "1196218056447558",
                    "created_at": "2020-09-28T21:37:31.646Z",
                    "created_by": {
                        "gid": "726852359216975",
                        "name": "Private User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "assigned",
                    "resource_type": "story",
                    "text": "assigned to Joe",
                    "type": "system",
                },
                {
                    "gid": "1196389266346753",
                    "created_at": "2020-09-29T15:34:34.165Z",
                    "created_by": {
                        "gid": "1156109154224551",
                        "name": "Joe",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_liked",
                    "resource_type": "story",
                    "text": "liked your comment",
                    "type": "system",
                },
                {
                    "gid": "1197383887482082",
                    "created_at": "2020-10-05T16:15:17.760Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "comment_added",
                    "resource_type": "story",
                    "text": "https://app.asana.com/0/1156109154519913/list What are next steps here from the eng side? Do we have a resource that can help take this to the finish line?",
                    "type": "comment",
                },
                {
                    "gid": "1197959495155988",
                    "created_at": "2020-10-07T23:41:56.914Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "added_to_project",
                    "resource_type": "story",
                    "text": "added to Marketing <> Eng",
                    "type": "system",
                },
                {
                    "gid": "1197959496480866",
                    "created_at": "2020-10-07T23:41:59.033Z",
                    "created_by": {
                        "gid": "1136465360971694",
                        "name": "An User",
                        "resource_type": "user",
                    },
                    "resource_subtype": "section_changed",
                    "resource_type": "story",
                    "text": 'moved this Task from "Untitled section" to "Outstanding" in Marketing <> Eng',
                    "type": "system",
                },
            ]
        }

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
        mock_get_task.return_value = {
            "data": {
                "gid": "1234",
                "assignee": {
                    "gid": "1156109154224551",
                    "name": "Abraham",
                    "resource_type": "user",
                },
                "assignee_status": "inbox",
                "completed": False,
                "completed_at": None,
                "created_at": "2020-05-19T17:39:56.021Z",
                "custom_fields": [
                    {
                        "gid": "957603830826017",
                        "enabled": True,
                        "name": "Est. Effort",
                        "number_value": None,
                        "precision": 2,
                        "created_by": {
                            "gid": "524269037433070",
                            "name": "Private User",
                            "resource_type": "user",
                        },
                        "resource_subtype": "number",
                        "resource_type": "custom_field",
                        "type": "number",
                    },
                    {
                        "gid": "1121126701493376",
                        "enabled": True,
                        "enum_options": [
                            {
                                "gid": "1121126701493377",
                                "color": "red",
                                "enabled": True,
                                "name": "P0",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "1121126701493378",
                                "color": "yellow-orange",
                                "enabled": True,
                                "name": "P1",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "1121126701493379",
                                "color": "yellow",
                                "enabled": True,
                                "name": "P2",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "1156076379922132",
                                "color": "yellow-green",
                                "enabled": True,
                                "name": "P3",
                                "resource_type": "enum_option",
                            },
                        ],
                        "enum_value": {
                            "gid": "1121126701493377",
                            "color": "red",
                            "enabled": True,
                            "name": "P0",
                            "resource_type": "enum_option",
                        },
                        "name": "MRO Priority:",
                        "created_by": {
                            "gid": "386418980099518",
                            "name": "Liam Dickson",
                            "resource_type": "user",
                        },
                        "resource_subtype": "enum",
                        "resource_type": "custom_field",
                        "type": "enum",
                    },
                    {
                        "gid": "852535030742252",
                        "enabled": True,
                        "enum_options": [
                            {
                                "gid": "852535030742253",
                                "color": "red",
                                "enabled": True,
                                "name": "P0",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "994827680426137",
                                "color": "yellow-orange",
                                "enabled": True,
                                "name": "P0.5",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "852535030742254",
                                "color": "yellow",
                                "enabled": True,
                                "name": "P1",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "852535030742255",
                                "color": "green",
                                "enabled": True,
                                "name": "P2",
                                "resource_type": "enum_option",
                            },
                        ],
                        "enum_value": None,
                        "name": "-Priority-",
                        "created_by": {
                            "gid": "48746738726112",
                            "name": "Karim El Hajj",
                            "resource_type": "user",
                        },
                        "resource_subtype": "enum",
                        "resource_type": "custom_field",
                        "type": "enum",
                    },
                ],
                "due_at": None,
                "due_on": None,
                "followers": [
                    {
                        "gid": "1136465360971694",
                        "name": "Lincon",
                        "resource_type": "user",
                    },
                    {
                        "gid": "772092937463727",
                        "name": "Washington",
                        "resource_type": "user",
                    },
                    {
                        "gid": "1136655179541704",
                        "name": "Obama",
                        "resource_type": "user",
                    },
                    {
                        "gid": "1188071024940611",
                        "name": "Fred",
                        "resource_type": "user",
                    },
                    {
                        "gid": "1156109154224551",
                        "name": "Abraham",
                        "resource_type": "user",
                    },
                ],
                "hearted": False,
                "hearts": [],
                "liked": False,
                "likes": [],
                "memberships": [
                    {
                        "project": {
                            "gid": "1171273209829460",
                            "name": "Extended Stay | Performance Marketing",
                            "resource_type": "project",
                        },
                        "section": {
                            "gid": "1171925932805441",
                            "name": "Ideas / todos",
                            "resource_type": "section",
                        },
                    },
                    {
                        "project": {
                            "gid": "1128036370305000",
                            "name": "[Sonder.com] Planning Board",
                            "resource_type": "project",
                        },
                        "section": {
                            "gid": "1156930415295881",
                            "name": "Marketing Support",
                            "resource_type": "section",
                        },
                    },
                    {
                        "project": {
                            "gid": "1197957605650890",
                            "name": "Marketing <> Eng",
                            "resource_type": "project",
                        },
                        "section": {
                            "gid": "1197957605650894",
                            "name": "Outstanding",
                            "resource_type": "section",
                        },
                    },
                ],
                "modified_at": "2020-10-07T23:41:59.204Z",
                "name": "Adding OR to Google Tag Manager",
                "notes": "Occupancy Rates in Google Tag Manager\nWe need the occupancy rate for a listing, as well as a city available in Google Tag Manager so we can send it to the ad-networks for better targeting capabilities. These are called\xa0https://developers.google.com/tag-manager/devguide. You’re currently sending a few of\xa0https://tagmanager.google.com/#/container/accounts/133408702/containers/10809151/workspaces/1000082/variables\xa0(e.g. bookingAmount, city, etc.)\nWe’d like the following two variables to be sent on listings pages and checkout pages:\n    city_occupancy_rate_1_month\xa0- the occupancy rate of the whole city in the next 30 days.\n    city_occupancy_rate_2_months\xa0- the occupancy rate of the whole city in the next 60 days.\n    city_occupancy_rate_3_months\xa0- the occupancy rate of the whole city in the next 90 days.\n    city_occupancy_rate_4_months\xa0- the occupancy rate of the whole city in the next 120 days.\n    listing_occupancy_rate_1_month\xa0- the occupancy rate of the listing in the next 30 days.\n    listing_occupancy_rate_2_months\xa0- the occupancy rate of the listing in the next 60 days.\n    listing_occupancy_rate_3_months\xa0- the occupancy rate of the listing in the next 90 days.\n    listing_occupancy_rate_4_months\xa0- the occupancy rate of the listing in the next 120 days.\n\nWe recommend finding where these existing variables are being sent and adding these extra variables to the same set-up.\xa0",
                "num_hearts": 0,
                "num_likes": 0,
                "parent": None,
                "permalink_url": "https://app.asana.com/0/1128036370305000/1234",
                "projects": [
                    {
                        "gid": "1128036370305000",
                        "name": "[Sonder.com] Planning Board",
                        "resource_type": "project",
                    },
                    {
                        "gid": "1171273209829460",
                        "name": "Extended Stay | Performance Marketing",
                        "resource_type": "project",
                    },
                    {
                        "gid": "1197957605650890",
                        "name": "Marketing <> Eng",
                        "resource_type": "project",
                    },
                ],
                "resource_type": "task",
                "start_on": None,
                "tags": [],
                "resource_subtype": "default_task",
                "workspace": {
                    "gid": "14435158881936",
                    "name": "sonder.com",
                    "resource_type": "workspace",
                },
            }
        }

        parsed_response = {
            "gid": 1234,
            "est__effort": "",
            "mro_priority_": "P0",
            "_priority_": "",
        }

        self.assertDictEqual(self.hook.ret_task_fields(1234), parsed_response)

    @mock.patch("dengbase.asana_api.Asana.get_task")
    def test_return_task_fields_name(self, mock_get_task):
        mock_get_task.return_value = {
            "data": {
                "gid": "1234",
                "assignee": {
                    "gid": "1156109154224551",
                    "name": "Abraham",
                    "resource_type": "user",
                },
                "assignee_status": "inbox",
                "completed": False,
                "completed_at": None,
                "created_at": "2020-05-19T17:39:56.021Z",
                "custom_fields": [
                    {
                        "gid": "957603830826017",
                        "enabled": True,
                        "name": "Est. Effort",
                        "number_value": None,
                        "precision": 2,
                        "created_by": {
                            "gid": "524269037433070",
                            "name": "Private User",
                            "resource_type": "user",
                        },
                        "resource_subtype": "number",
                        "resource_type": "custom_field",
                        "type": "number",
                    },
                    {
                        "gid": "1121126701493376",
                        "enabled": True,
                        "enum_options": [
                            {
                                "gid": "1121126701493377",
                                "color": "red",
                                "enabled": True,
                                "name": "P0",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "1121126701493378",
                                "color": "yellow-orange",
                                "enabled": True,
                                "name": "P1",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "1121126701493379",
                                "color": "yellow",
                                "enabled": True,
                                "name": "P2",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "1156076379922132",
                                "color": "yellow-green",
                                "enabled": True,
                                "name": "P3",
                                "resource_type": "enum_option",
                            },
                        ],
                        "enum_value": {
                            "gid": "1121126701493377",
                            "color": "red",
                            "enabled": True,
                            "name": "P0",
                            "resource_type": "enum_option",
                        },
                        "name": "MRO Priority:",
                        "created_by": {
                            "gid": "386418980099518",
                            "name": "Liam Dickson",
                            "resource_type": "user",
                        },
                        "resource_subtype": "enum",
                        "resource_type": "custom_field",
                        "type": "enum",
                    },
                    {
                        "gid": "852535030742252",
                        "enabled": True,
                        "enum_options": [
                            {
                                "gid": "852535030742253",
                                "color": "red",
                                "enabled": True,
                                "name": "P0",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "994827680426137",
                                "color": "yellow-orange",
                                "enabled": True,
                                "name": "P0.5",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "852535030742254",
                                "color": "yellow",
                                "enabled": True,
                                "name": "P1",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "852535030742255",
                                "color": "green",
                                "enabled": True,
                                "name": "P2",
                                "resource_type": "enum_option",
                            },
                        ],
                        "enum_value": None,
                        "name": "-Priority-",
                        "created_by": {
                            "gid": "48746738726112",
                            "name": "Karim El Hajj",
                            "resource_type": "user",
                        },
                        "resource_subtype": "enum",
                        "resource_type": "custom_field",
                        "type": "enum",
                    },
                ],
                "due_at": None,
                "due_on": None,
                "followers": [
                    {
                        "gid": "1136465360971694",
                        "name": "Lincon",
                        "resource_type": "user",
                    },
                    {
                        "gid": "772092937463727",
                        "name": "Washington",
                        "resource_type": "user",
                    },
                    {
                        "gid": "1136655179541704",
                        "name": "Obama",
                        "resource_type": "user",
                    },
                    {
                        "gid": "1188071024940611",
                        "name": "Fred",
                        "resource_type": "user",
                    },
                    {
                        "gid": "1156109154224551",
                        "name": "Abraham",
                        "resource_type": "user",
                    },
                ],
                "hearted": False,
                "hearts": [],
                "liked": False,
                "likes": [],
                "memberships": [
                    {
                        "project": {
                            "gid": "1171273209829460",
                            "name": "Extended Stay | Performance Marketing",
                            "resource_type": "project",
                        },
                        "section": {
                            "gid": "1171925932805441",
                            "name": "Ideas / todos",
                            "resource_type": "section",
                        },
                    },
                    {
                        "project": {
                            "gid": "1128036370305000",
                            "name": "[Sonder.com] Planning Board",
                            "resource_type": "project",
                        },
                        "section": {
                            "gid": "1156930415295881",
                            "name": "Marketing Support",
                            "resource_type": "section",
                        },
                    },
                    {
                        "project": {
                            "gid": "1197957605650890",
                            "name": "Marketing <> Eng",
                            "resource_type": "project",
                        },
                        "section": {
                            "gid": "1197957605650894",
                            "name": "Outstanding",
                            "resource_type": "section",
                        },
                    },
                ],
                "modified_at": "2020-10-07T23:41:59.204Z",
                "name": "Adding OR to Google Tag Manager",
                "notes": "Occupancy Rates in Google Tag Manager\nWe need the occupancy rate for a listing, as well as a city available in Google Tag Manager so we can send it to the ad-networks for better targeting capabilities. These are called\xa0https://developers.google.com/tag-manager/devguide. You’re currently sending a few of\xa0https://tagmanager.google.com/#/container/accounts/133408702/containers/10809151/workspaces/1000082/variables\xa0(e.g. bookingAmount, city, etc.)\nWe’d like the following two variables to be sent on listings pages and checkout pages:\n    city_occupancy_rate_1_month\xa0- the occupancy rate of the whole city in the next 30 days.\n    city_occupancy_rate_2_months\xa0- the occupancy rate of the whole city in the next 60 days.\n    city_occupancy_rate_3_months\xa0- the occupancy rate of the whole city in the next 90 days.\n    city_occupancy_rate_4_months\xa0- the occupancy rate of the whole city in the next 120 days.\n    listing_occupancy_rate_1_month\xa0- the occupancy rate of the listing in the next 30 days.\n    listing_occupancy_rate_2_months\xa0- the occupancy rate of the listing in the next 60 days.\n    listing_occupancy_rate_3_months\xa0- the occupancy rate of the listing in the next 90 days.\n    listing_occupancy_rate_4_months\xa0- the occupancy rate of the listing in the next 120 days.\n\nWe recommend finding where these existing variables are being sent and adding these extra variables to the same set-up.\xa0",
                "num_hearts": 0,
                "num_likes": 0,
                "parent": None,
                "permalink_url": "https://app.asana.com/0/1128036370305000/1234",
                "projects": [
                    {
                        "gid": "1128036370305000",
                        "name": "[Sonder.com] Planning Board",
                        "resource_type": "project",
                    },
                    {
                        "gid": "1171273209829460",
                        "name": "Extended Stay | Performance Marketing",
                        "resource_type": "project",
                    },
                    {
                        "gid": "1197957605650890",
                        "name": "Marketing <> Eng",
                        "resource_type": "project",
                    },
                ],
                "resource_type": "task",
                "start_on": None,
                "tags": [],
                "resource_subtype": "default_task",
                "workspace": {
                    "gid": "14435158881936",
                    "name": "sonder.com",
                    "resource_type": "workspace",
                },
            }
        }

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
        mock_get_task.return_value = {
            "data": {
                "gid": "1234",
                "assignee": {
                    "gid": "1156109154224551",
                    "name": "Abraham",
                    "resource_type": "user",
                },
                "assignee_status": "inbox",
                "completed": False,
                "completed_at": None,
                "created_at": "2020-05-19T17:39:56.021Z",
                "custom_fields": [
                    {
                        "gid": "957603830826017",
                        "enabled": True,
                        "name": "Est. Effort",
                        "number_value": None,
                        "precision": 2,
                        "created_by": {
                            "gid": "524269037433070",
                            "name": "Private User",
                            "resource_type": "user",
                        },
                        "resource_subtype": "number",
                        "resource_type": "custom_field",
                        "type": "number",
                    },
                    {
                        "gid": "1121126701493376",
                        "enabled": True,
                        "enum_options": [
                            {
                                "gid": "1121126701493377",
                                "color": "red",
                                "enabled": True,
                                "name": "P0",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "1121126701493378",
                                "color": "yellow-orange",
                                "enabled": True,
                                "name": "P1",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "1121126701493379",
                                "color": "yellow",
                                "enabled": True,
                                "name": "P2",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "1156076379922132",
                                "color": "yellow-green",
                                "enabled": True,
                                "name": "P3",
                                "resource_type": "enum_option",
                            },
                        ],
                        "enum_value": {
                            "gid": "1121126701493377",
                            "color": "red",
                            "enabled": True,
                            "name": "P0",
                            "resource_type": "enum_option",
                        },
                        "name": "MRO Priority:",
                        "created_by": {
                            "gid": "386418980099518",
                            "name": "Liam Dickson",
                            "resource_type": "user",
                        },
                        "resource_subtype": "enum",
                        "resource_type": "custom_field",
                        "type": "enum",
                    },
                    {
                        "gid": "852535030742252",
                        "enabled": True,
                        "enum_options": [
                            {
                                "gid": "852535030742253",
                                "color": "red",
                                "enabled": True,
                                "name": "P0",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "994827680426137",
                                "color": "yellow-orange",
                                "enabled": True,
                                "name": "P0.5",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "852535030742254",
                                "color": "yellow",
                                "enabled": True,
                                "name": "P1",
                                "resource_type": "enum_option",
                            },
                            {
                                "gid": "852535030742255",
                                "color": "green",
                                "enabled": True,
                                "name": "P2",
                                "resource_type": "enum_option",
                            },
                        ],
                        "enum_value": None,
                        "name": "-Priority-",
                        "created_by": {
                            "gid": "48746738726112",
                            "name": "Karim El Hajj",
                            "resource_type": "user",
                        },
                        "resource_subtype": "enum",
                        "resource_type": "custom_field",
                        "type": "enum",
                    },
                ],
                "due_at": None,
                "due_on": None,
                "followers": [
                    {
                        "gid": "1136465360971694",
                        "name": "Lincon",
                        "resource_type": "user",
                    },
                    {
                        "gid": "772092937463727",
                        "name": "Washington",
                        "resource_type": "user",
                    },
                    {
                        "gid": "1136655179541704",
                        "name": "Obama",
                        "resource_type": "user",
                    },
                    {
                        "gid": "1188071024940611",
                        "name": "Fred",
                        "resource_type": "user",
                    },
                    {
                        "gid": "1156109154224551",
                        "name": "Abraham",
                        "resource_type": "user",
                    },
                ],
                "hearted": False,
                "hearts": [],
                "liked": False,
                "likes": [],
                "memberships": [
                    {
                        "project": {
                            "gid": "1171273209829460",
                            "name": "Extended Stay | Performance Marketing",
                            "resource_type": "project",
                        },
                        "section": {
                            "gid": "1171925932805441",
                            "name": "Ideas / todos",
                            "resource_type": "section",
                        },
                    },
                    {
                        "project": {
                            "gid": "1128036370305000",
                            "name": "[Sonder.com] Planning Board",
                            "resource_type": "project",
                        },
                        "section": {
                            "gid": "1156930415295881",
                            "name": "Marketing Support",
                            "resource_type": "section",
                        },
                    },
                    {
                        "project": {
                            "gid": "1197957605650890",
                            "name": "Marketing <> Eng",
                            "resource_type": "project",
                        },
                        "section": {
                            "gid": "1197957605650894",
                            "name": "Outstanding",
                            "resource_type": "section",
                        },
                    },
                ],
                "modified_at": "2020-10-07T23:41:59.204Z",
                "name": "Adding OR to Google Tag Manager",
                "notes": "Occupancy Rates in Google Tag Manager\nWe need the occupancy rate for a listing, as well as a city available in Google Tag Manager so we can send it to the ad-networks for better targeting capabilities. These are called\xa0https://developers.google.com/tag-manager/devguide. You’re currently sending a few of\xa0https://tagmanager.google.com/#/container/accounts/133408702/containers/10809151/workspaces/1000082/variables\xa0(e.g. bookingAmount, city, etc.)\nWe’d like the following two variables to be sent on listings pages and checkout pages:\n    city_occupancy_rate_1_month\xa0- the occupancy rate of the whole city in the next 30 days.\n    city_occupancy_rate_2_months\xa0- the occupancy rate of the whole city in the next 60 days.\n    city_occupancy_rate_3_months\xa0- the occupancy rate of the whole city in the next 90 days.\n    city_occupancy_rate_4_months\xa0- the occupancy rate of the whole city in the next 120 days.\n    listing_occupancy_rate_1_month\xa0- the occupancy rate of the listing in the next 30 days.\n    listing_occupancy_rate_2_months\xa0- the occupancy rate of the listing in the next 60 days.\n    listing_occupancy_rate_3_months\xa0- the occupancy rate of the listing in the next 90 days.\n    listing_occupancy_rate_4_months\xa0- the occupancy rate of the listing in the next 120 days.\n\nWe recommend finding where these existing variables are being sent and adding these extra variables to the same set-up.\xa0",
                "num_hearts": 0,
                "num_likes": 0,
                "parent": None,
                "permalink_url": "https://app.asana.com/0/1128036370305000/1234",
                "projects": [
                    {
                        "gid": "1128036370305000",
                        "name": "[Sonder.com] Planning Board",
                        "resource_type": "project",
                    },
                    {
                        "gid": "1171273209829460",
                        "name": "Extended Stay | Performance Marketing",
                        "resource_type": "project",
                    },
                    {
                        "gid": "1197957605650890",
                        "name": "Marketing <> Eng",
                        "resource_type": "project",
                    },
                ],
                "resource_type": "task",
                "start_on": None,
                "tags": [],
                "resource_subtype": "default_task",
                "workspace": {
                    "gid": "14435158881936",
                    "name": "sonder.com",
                    "resource_type": "workspace",
                },
            }
        }

        with self.assertRaises(KeyError):
            self.hook.ret_task_fields(1234, task_data_fields=["fake_field"])
