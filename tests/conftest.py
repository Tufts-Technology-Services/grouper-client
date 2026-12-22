import json

import pytest
import requests

from grouper_client import GrouperClient
from grouper_client.api import GrouperAPI

STEM = "test:stem"
# where the clients under test think Grouper is; nothing is sent there
SETTINGS = {"base_url": "https://grouper.example.edu/", "entity_id": "test", "key_path": "unused", "stem": STEM}
OK = {"resultCode": "SUCCESS", "success": "T"}


class RecordingAPI(GrouperAPI):
    """
    An API whose transport records each request and answers from a list, in order.

    An answer that is an exception is raised instead of returned, as the real transport raises
    requests' HTTPError for a 4xx or 5xx status.
    """

    def __init__(self, *answers):
        super().__init__(**SETTINGS)
        self.answers = list(answers)
        self.sent = []

    def _answer(self, method, endpoint, payload):
        self.sent.append((method, endpoint, payload))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def _send_post_request(self, endpoint, payload, headers=None, skip_auth=False):
        return self._answer("POST", endpoint, payload)

    def _send_delete_request(self, endpoint, body=None, retries=0):
        return self._answer("DELETE", endpoint, body)


def client_using(api):
    """A GrouperClient that sends its requests through this API."""
    client = GrouperClient(**SETTINGS)
    client.api = api
    return client


@pytest.fixture
def grouper_answering():
    """Make a client whose Grouper gives these responses or errors, in order; client.api.sent has the requests."""
    return lambda *answers: client_using(RecordingAPI(*answers))


# Answers as Grouper 6.4 gave them in probes on 2026-11-09 and 2026-12-22, unless they say otherwise. The people,
# ids and group names are made up; the shapes, result codes and HTTP statuses are real.


def group(name="lab_grp", stem=STEM):
    return {"extension": name, "name": f"{stem}:{name}", "uuid": f"uuid-{name}", "typeOfGroup": "group", "enabled": "T"}


def groups_found(*groups):
    """Grouper leaves groupResults out when it finds none."""
    found = {"groupResults": list(groups)} if groups else {}
    return {"WsFindGroupsResults": {**found, "resultMetadata": OK}}


def person(username, subject_id):
    """A subject in an answer that was asked for the uid attribute alone."""
    return {"id": subject_id, "resultCode": "SUCCESS", "success": "T", "attributeValues": [username], "memberId": "m"}


def subjects_response(*subjects):
    return {"WsGetSubjectsResults": {"subjectAttributeNames": ["uid"], "wsSubjects": list(subjects), "resultMetadata": OK}}


def subject_failure(username, result_code="SUBJECT_NOT_FOUND"):
    return {"identifierLookup": username, "resultCode": result_code, "success": "F"}


def members_response(*subjects):
    results = [{"wsSubjects": list(subjects)}] if subjects else [{}]
    return {"WsGetMembersResults": {"subjectAttributeNames": ["uid"], "results": results, "resultMetadata": OK}}


def nested_groups(*full_names):
    """The answer when asked only for the members that are groups, with their name attribute."""
    answer = members_response(*[{"id": f"uuid-{i}", "resultCode": "SUCCESS", "attributeValues": [i]} for i in full_names])
    answer["WsGetMembersResults"]["subjectAttributeNames"] = ["name"]
    return answer


def member_result(username, result_code="SUCCESS"):
    """One person's result when adding or removing several."""
    success = "T" if result_code.startswith("SUCCESS") else "F"
    subject = {"identifierLookup": username, "id": f"id-{username}", "sourceId": "tuftsedutrunk_SubSourceID"}
    return {"wsSubject": subject, "resultMetadata": {"resultCode": result_code, "success": success}}


def unknown_when_adding(username):
    """Unlike other requests, this one has no SUBJECT_NOT_FOUND code: that is only in the message."""
    message = (
        "edu.internet2.middleware.grouper.ws.exceptions.WsInvalidQueryException: Problem with Subject, "
        "SUBJECT_NOT_FOUND, WsSubjectLookup[\n  cause=edu.internet2.middleware.subject.SubjectNotFoundException: "
        f"subject not found: {username},\n  subjectFindResult=SUBJECT_NOT_FOUND,subjectIdentifier={username}]\n\tat ..."
    )
    metadata = {"resultCode": "EXCEPTION", "resultMessage": message, "success": "F"}
    return {"wsSubject": {"id": username}, "resultMetadata": metadata}


def unknown_when_removing(username):
    """Grouper counts this as a success. All that tells it apart is the subject, which has only the name asked for."""
    return {"wsSubject": {"id": username}, "resultMetadata": {"resultCode": "SUCCESS_WASNT_IMMEDIATE", "success": "T"}}


def added(*results):
    return {"WsAddMemberResults": {"results": list(results), "resultMetadata": OK}}


def partly_added(*results):
    """The HTTPError for an addition where someone couldn't be added. The others are added all the same."""
    metadata = {"resultCode": "PROBLEM_WITH_ASSIGNMENT", "success": "F"}
    return http_error(500, {"WsAddMemberResults": {"results": list(results), "resultMetadata": metadata}})


def removed(*results):
    return {"WsDeleteMemberResults": {"results": list(results), "resultMetadata": OK}}


def groups_for_user(*groups):
    result = {"wsGroups": list(groups)} if groups else {}
    return {"WsGetGroupsResults": {"results": [{**result, "resultMetadata": OK}], "resultMetadata": OK}}


def no_groups_for_unknown_user(username):
    unknown = {"resultCode": "SUBJECT_NOT_FOUND", "success": "F"}
    result = {"wsSubject": {"identifierLookup": username}, "resultMetadata": unknown}
    metadata = {"resultCode": "PROBLEM_RETRIEVING_GROUPS", "success": "F"}
    return http_error(500, {"WsGetGroupsResults": {"results": [result], "resultMetadata": metadata}})


def no_such_group(results_key):
    """The HTTPError for a request about a group that doesn't exist: a 500 for its members, otherwise a 404."""
    metadata = {"resultCode": "GROUP_NOT_FOUND", "success": "F"}
    if results_key == "WsGetMembersResults":
        overall = {"resultCode": "PROBLEM_GETTING_MEMBERS", "success": "F"}
        return http_error(500, {results_key: {"results": [{"resultMetadata": metadata}], "resultMetadata": overall}})
    return http_error(404, {results_key: {"resultMetadata": metadata}})


def http_error(status, body=None):
    """The HTTPError the transport raises for a response with this status, and this body as JSON if given."""
    return requests.HTTPError(f"{status} Client Error", response=http_response(status, body))


def http_response(status, body=None):
    """The Response that requests gives for this status, and this body as JSON if given."""
    response = requests.Response()
    response.status_code = status
    response._content = b"" if body is None else json.dumps(body).encode()
    return response
