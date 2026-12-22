"""Recorder: that what it writes can be published, whatever is in Grouper's answers."""

from types import SimpleNamespace

import pytest
from conftest import STEM, http_error, http_response

from grouper_client.recording import Recorder


def page_for(answer, sent=None, status=200):
    """The page for one request that got this answer."""

    def send(http_method, endpoint, json=None, **kwargs):
        if status >= 400:
            raise http_error(status, answer)
        return http_response(status, answer)

    api = SimpleNamespace(_send=send, stem=STEM, url="https://grouper.example.edu/ws/v5/")
    recorder = Recorder(api, {"rtest01": "jdoe01"})
    recorder.label = "a check"
    try:
        api._send("POST", "subjects", json=sent or {"WsRestGetSubjectsRequest": {}})
    except Exception:
        assert status >= 400
    return recorder.as_markdown()


def answer_with(**parts):
    return {"WsGetSubjectsResults": {"subjectAttributeNames": ["name", "uid"], **parts}}


def test_people_are_made_up_but_consistent():
    subject = {
        "id": "T0012345",
        "name": "Kim (Jiwoo) Park",
        "sourceId": "people",
        "resultCode": "SUCCESS",
        "attributeValues": ["Kim (Jiwoo) Park", "kpark12"],
    }
    page = page_for(answer_with(wsSubjects=[subject]), sent={"WsRestGetSubjectsRequest": {"subjectId": "T0012345"}})

    for real in ("T0012345", "Park", "kpark12"):
        assert real not in page
    assert page.count("00000000000000000000000000000001") == 2


def test_real_names_inside_messages_are_replaced():
    subject = {"id": "id-9", "identifierLookup": "kpark12", "resultCode": "EXCEPTION"}
    message = f"not found: kpark12, group {STEM}:secret_grp, rtest01 at grouper.example.edu"
    group = {"extension": "secret_grp", "name": f"{STEM}:secret_grp", "uuid": "u"}
    page = page_for(answer_with(wsSubjects=[subject], wsGroup=group, resultMetadata={"resultMessage": message}), status=500)

    assert "not found: jdoe02, group YOUR_BASE:app:APPNAME:other_grp1, jdoe01 at grouper.example.com" in page


def test_fields_it_does_not_know_are_hidden():
    page = page_for(answer_with(homeAddress="1 Main St", wsSubjects=[{"id": "x", "resultCode": "SUCCESS"}]))

    assert "1 Main St" not in page
    assert '"homeAddress": "<homeAddress>"' in page


def test_long_lists_and_messages_are_cut():
    subjects = [{"id": f"id-{i}", "sourceId": "people", "resultCode": "SUCCESS"} for i in range(9)]
    page = page_for(answer_with(wsSubjects=subjects, resultMetadata={"resultMessage": "word " * 900}))

    assert "... 7 more" in page
    assert len(page) < 4000


@pytest.mark.parametrize("answer", [None, ["not Grouper's"]])
def test_an_answer_that_is_not_groupers_is_no_problem(answer):
    assert "HTTP 502" in page_for(answer, status=502)
