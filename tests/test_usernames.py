"""
Usernames come from the subject's uid attribute, which Grouper returns when asked for it.

They used to be parsed from the description, "Display Name (username)", but Grouper sends the
display name first by default, and a display name can have parentheses of its own: for
"Kim(Jiwoo) Park", whose description is "Kim(Jiwoo) Park (kpark12)", that gave "Jiwoo".

The responses below follow the shape Grouper 6.4 returned in probes on 2026-11-09, with made-up
people, ids and group names.
"""

import pytest

from grouper_client.grouper_client import GrouperClient

JIWOO = ["Kim(Jiwoo) Park", "Kim(Jiwoo) Park (kpark12)"]


def subject(subject_id, attribute_values, name):
    return {
        "resultCode": "SUCCESS",
        "success": "T",
        "memberId": f"member-{subject_id}",
        "id": subject_id,
        "name": name,
        "sourceId": "tuftsedutrunk_SubSourceID",
        "attributeValues": attribute_values,
    }


class RecordingClient(GrouperClient):
    """A client that records the request it would send and answers with a canned response."""

    def __init__(self, response):
        super().__init__(base_url="https://grouper.example.edu/", entity_id="test", key_path="unused", stem="test:stem")
        self.response = response
        self.sent = None

    def _send_post_request(self, endpoint, payload):
        self.sent = payload
        return self.response


def test_group_members_are_read_from_their_uid():
    response = {
        "WsGetMembersResults": {
            "subjectAttributeNames": ["uid"],
            "resultMetadata": {"resultCode": "SUCCESS", "success": "T"},
            "results": [
                {
                    "wsSubjects": [
                        subject("9A1F0C3E5B7D4E2A8C6B0D1E3F5A7C9B", ["kpark12"], "Kim(Jiwoo) Park"),
                        subject("1B3D5F7A9C2E4A6C8E0B2D4F6A8C0E2D", ["edover02"], "Eileen Dover"),
                    ]
                }
            ],
        }
    }
    client = RecordingClient(response)

    members = client.get_group_members("lab_grp")

    request = client.sent["WsRestGetMembersRequest"]
    assert request["subjectAttributeNames"] == ["uid"]
    # without subject detail, Grouper sends only the attributes asked for
    assert request["includeSubjectDetail"] == "F"
    assert members == {"9A1F0C3E5B7D4E2A8C6B0D1E3F5A7C9B": "kpark12", "1B3D5F7A9C2E4A6C8E0B2D4F6A8C0E2D": "edover02"}


def test_a_member_without_a_uid_has_no_username():
    response = {
        "WsGetMembersResults": {
            "subjectAttributeNames": ["uid"],
            "results": [{"wsSubjects": [subject("5C7E9A1B3D5F7A9C2E4A6C8E0B2D4F6A", [""], "Service Account")]}],
        }
    }

    members = RecordingClient(response).get_group_members("lab_grp")

    assert members == {"5C7E9A1B3D5F7A9C2E4A6C8E0B2D4F6A": None}


def test_the_uid_is_found_among_other_attributes():
    response = {
        "WsGetMembersResults": {
            "subjectAttributeNames": ["name", "uid", "description"],
            "results": [{"wsSubjects": [subject("1", ["Kim(Jiwoo) Park", "kpark12", JIWOO[1]], "Kim(Jiwoo) Park")]}],
        }
    }

    assert RecordingClient(response).get_group_members("lab_grp") == {"1": "kpark12"}


KPARK_ID = "9A1F0C3E5B7D4E2A8C6B0D1E3F5A7C9B"
EDOVER_ID = "1B3D5F7A9C2E4A6C8E0B2D4F6A8C0E2D"


def subjects_response(*subjects):
    return {"WsGetSubjectsResults": {"subjectAttributeNames": ["uid"], "wsSubjects": list(subjects)}}


def assert_asks_for_the_uid_alone(client):
    request = client.sent["WsRestGetSubjectsRequest"]
    assert request["subjectAttributeNames"] == ["uid"]
    assert request["includeSubjectDetail"] == "F"


def test_users_looked_up_by_username_are_read_from_the_uid():
    client = RecordingClient(subjects_response(subject(KPARK_ID, ["kpark12"], "Kim(Jiwoo) Park")))

    assert client.get_users_by_username(["kpark12"]) == ["kpark12"]
    assert_asks_for_the_uid_alone(client)


def test_users_looked_up_by_id_are_matched_to_their_ids():
    # answered in another order than asked, which must not mix them up
    client = RecordingClient(
        subjects_response(subject(EDOVER_ID, ["edover02"], "Eileen Dover"), subject(KPARK_ID, ["kpark12"], "Kim(Jiwoo) Park"))
    )

    assert client.get_users_by_id(subject_ids=[KPARK_ID, EDOVER_ID]) == {KPARK_ID: "kpark12", EDOVER_ID: "edover02"}
    assert_asks_for_the_uid_alone(client)
    assert client.sent["WsRestGetSubjectsRequest"]["wsSubjectLookups"] == [{"subjectId": KPARK_ID}, {"subjectId": EDOVER_ID}]


def test_an_id_grouper_does_not_know_raises():
    client = RecordingClient(subjects_response({"id": "no-such-id", "resultCode": "SUBJECT_NOT_FOUND", "success": "F"}))

    with pytest.raises(ValueError, match="Not all members were found"):
        client.get_users_by_id(["no-such-id"])
