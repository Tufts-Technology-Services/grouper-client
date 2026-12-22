"""
grouper_client.probe, against a small in-memory Grouper: that its checks pass when Grouper behaves
as documented, and above all that it changes nothing but the throwaway groups it made itself.
"""

import json
import re
from urllib.parse import unquote

import pytest
from conftest import (
    OK,
    SETTINGS,
    STEM,
    added,
    client_using,
    groups_for_user,
    groups_found,
    http_error,
    http_response,
    member_result,
    members_response,
    nested_groups,
    no_groups_for_unknown_user,
    no_such_group,
    partly_added,
    person,
    removed,
    subject_failure,
    subjects_response,
    unknown_when_adding,
    unknown_when_removing,
)

from grouper_client import probe
from grouper_client.api import GrouperAPI

PEOPLE = {"rtest01": "id-1", "edover02": "id-2"}


class InMemoryGrouper(GrouperAPI):
    """Answers as Grouper 6.4 does, holding groups as a dict of full name to direct members."""

    def __init__(self, **groups):
        super().__init__(**SETTINGS)
        self.groups = {f"{STEM}:{name}": list(members) for name, members in groups.items()}
        self.changed = set()
        self.fail_on = None

    def everyone_in(self, name):
        people = set()
        for member in self.groups[name]:
            people |= self.everyone_in(member) | {member} if member in self.groups else {member}
        return people

    def as_group(self, name):
        return {"name": name, "extension": name.split(":")[-1], "uuid": f"uuid-{name}"}

    def subject(self, name):
        return person(name, PEOPLE[name]) if name in PEOPLE else person("", f"uuid-{name}")

    def existing(self, name, results_key):
        if name not in self.groups:
            raise no_such_group(results_key)
        return name

    def _send(self, http_method, endpoint, json=None, **kwargs):
        ((kind, request),) = json.items()
        if kind == self.fail_on:
            raise http_error(500)
        answer = getattr(self, kind)(endpoint, request)
        next(iter(answer.values()))["responseMetadata"] = {"millis": "3", "serverVersion": "6.6.0"}
        return http_response(200, answer)

    def WsRestFindGroupsRequest(self, endpoint, request):
        query = request["wsQueryFilter"]
        if "groupName" in query:
            found = [name for name in self.groups if name == query["groupName"]]
        else:
            start = (query["pageNumber"] - 1) * query["pageSize"]
            found = sorted(self.groups)[start : start + query["pageSize"]]
        return groups_found(*[self.as_group(name) for name in found])

    def WsRestGetMembersRequest(self, endpoint, request):
        name = self.existing(request["wsGroupLookups"][0]["groupName"], "WsGetMembersResults")
        if request.get("sourceIds") == ["g:gsa"]:
            return nested_groups(*sorted(self.everyone_in(name) & set(self.groups)))
        return members_response(*[self.subject(member) for member in sorted(self.everyone_in(name))])

    def WsRestHasMemberRequest(self, endpoint, request):
        name = self.existing(unquote(endpoint.split("/")[1]), "WsHasMemberResults")
        is_member = request["subjectLookups"][0]["subjectIdentifier"] in self.everyone_in(name)
        code = "IS_MEMBER" if is_member else "IS_NOT_MEMBER"
        return {"WsHasMemberResults": {"results": [{"resultMetadata": {"resultCode": code, "success": "T"}}]}}

    def WsRestGetGroupsRequest(self, endpoint, request):
        username = request["subjectLookups"][0]["subjectIdentifier"]
        if username not in PEOPLE:
            raise no_groups_for_unknown_user(username)
        members_of = self.groups.get if request.get("memberFilter") == "Immediate" else self.everyone_in
        return groups_for_user(*[self.as_group(name) for name in self.groups if username in members_of(name)])

    def WsRestGetSubjectsRequest(self, endpoint, request):
        subjects = []
        for lookup in request["wsSubjectLookups"]:
            asked = lookup.get("subjectIdentifier") or lookup.get("subjectId")
            found = [self.subject(name) for name, subject_id in PEOPLE.items() if asked in (name, subject_id)]
            subjects += found or [subject_failure(asked)]
        return subjects_response(*subjects)

    def WsRestGroupSaveRequest(self, endpoint, request):
        name = request["wsGroupToSaves"][0]["wsGroup"]["name"]
        self.changed.add(name)
        self.groups.setdefault(name, [])
        return {"WsGroupSaveResults": {"results": [{"resultMetadata": OK}]}}

    def WsRestGroupDeleteRequest(self, endpoint, request):
        name = request["wsGroupLookups"][0]["groupName"]
        self.changed.add(name)
        self.groups.pop(name, None)
        return {"WsGroupDeleteResults": {"results": [{"resultMetadata": OK}]}}

    def WsRestAddMemberRequest(self, endpoint, request):
        name = self.existing(request["wsGroupLookup"]["groupName"], "WsAddMemberResults")
        self.changed.add(name)
        results, all_known = [], True
        for username in [lookup["subjectIdentifier"] for lookup in request["subjectLookups"]]:
            if username not in {*PEOPLE, *self.groups}:
                results.append(unknown_when_adding(username))
                all_known = False
            elif username in self.groups[name]:
                results.append(member_result(username, "SUCCESS_ALREADY_EXISTED"))
            else:
                self.groups[name].append(username)
                results.append(member_result(username))
        if not all_known:
            raise partly_added(*results)
        return added(*results)

    def WsRestDeleteMemberRequest(self, endpoint, request):
        name = self.existing(request["wsGroupLookup"]["groupName"], "WsDeleteMemberResults")
        self.changed.add(name)
        return removed(*[self.remove(name, lookup["subjectIdentifier"]) for lookup in request["subjectLookups"]])

    def remove(self, name, username):
        if username not in {*PEOPLE, *self.groups}:
            return unknown_when_removing(username)
        code = "SUCCESS" if username in self.groups[name] else "SUCCESS_WASNT_IMMEDIATE"
        self.groups[name] = [member for member in self.groups[name] if member != username]
        if username in self.everyone_in(name):
            code += "_BUT_HAS_EFFECTIVE"
        return member_result(username, code)


def test_the_read_checks_pass_and_change_nothing(capsys):
    grouper = InMemoryGrouper(lab_grp=["rtest01"], other_grp=[])

    failures = probe.run_probe(client_using(grouper), "rtest01", group="lab_grp")

    assert failures == 0, capsys.readouterr().out
    assert grouper.changed == set()


def test_the_write_checks_pass_and_leave_grouper_as_it_was(capsys):
    grouper = InMemoryGrouper(lab_grp=["rtest01"])

    failures = probe.run_probe(client_using(grouper), "rtest01", write_group="zz_probe")

    assert failures == 0, capsys.readouterr().out
    assert grouper.changed == {f"{STEM}:zz_probe", f"{STEM}:zz_probe_nested"}
    assert grouper.groups == {f"{STEM}:lab_grp": ["rtest01"]}


@pytest.mark.parametrize("existing", ["zz_probe", "zz_probe_nested"])
def test_a_group_that_already_exists_is_never_touched(existing):
    grouper = InMemoryGrouper(**{existing: ["edover02"]})

    with pytest.raises(SystemExit, match="already exists"):
        probe.run_probe(client_using(grouper), "rtest01", write_group=existing.replace("_nested", ""))

    assert grouper.changed == set()


@pytest.mark.parametrize("request_kind", ["WsRestAddMemberRequest", "WsRestDeleteMemberRequest"])
def test_the_throwaway_groups_are_deleted_when_a_check_fails(request_kind):
    grouper = InMemoryGrouper()
    grouper.fail_on = request_kind

    assert probe.run_probe(client_using(grouper), "rtest01", write_group="zz_probe") > 0
    assert grouper.groups == {}


def test_groups_it_cannot_delete_are_named(capsys):
    grouper = InMemoryGrouper()
    grouper.fail_on = "WsRestGroupDeleteRequest"

    assert probe.run_probe(client_using(grouper), "rtest01", write_group="zz_probe") > 0
    assert f"DELETE BY HAND: {STEM}:zz_probe_nested" in capsys.readouterr().out


def test_the_grouper_version_is_reported(capsys):
    probe.run_probe(client_using(InMemoryGrouper()), "rtest01")

    assert "Grouper 6.6.0" in capsys.readouterr().out


class TestRecord:
    @pytest.fixture
    def recorded(self, tmp_path):
        """The page from a probe of everything, with real-looking names in Grouper."""
        grouper = InMemoryGrouper(chem_grp=["rtest01", "edover02"], secret_grp=["rtest01"])
        page = tmp_path / "requests.md"
        client = client_using(grouper)
        assert probe.run_probe(client, "rtest01", group="chem_grp", write_group="zz_probe", record_to=page) == 0
        return page.read_text()

    def test_has_the_verbs_addresses_and_version(self, recorded):
        assert "Grouper 6.6.0" in recorded
        assert "POST {GROUPER_API_URL}/groups\n" in recorded
        assert "DELETE {GROUPER_API_URL}/groups\n" in recorded
        assert "POST {GROUPER_API_URL}/groups/YOUR_BASE%3Aapp%3AAPPNAME%3Alab_grp/members\n" in recorded

    def test_has_every_request_and_the_failures(self, recorded):
        for request in (
            "FindGroups GetMembers HasMember GetGroups GetSubjects GroupSave GroupDelete AddMember DeleteMember".split()
        ):
            assert f"## WsRest{request}Request" in recorded
        for text in ("HTTP 404", "HTTP 500", "GROUP_NOT_FOUND", "SUBJECT_NOT_FOUND", "HAS_EFFECTIVE"):
            assert text in recorded

    def test_the_json_is_valid(self, recorded):
        blocks = re.findall(r"```json\n(.*?)```", recorded, re.S)

        assert len(blocks) > 20
        for block in blocks:
            json.loads(block)

    def test_has_nothing_real_in_it(self, recorded):
        real_ones = "rtest01 edover02 id-1 id-2 chem_grp secret_grp zz_probe test:stem example.edu"
        for real in real_ones.split():
            assert real not in recorded, real

    def test_the_same_kind_of_answer_is_shown_once(self, recorded):
        # checked for several groups and at several points, but it always looks the same
        assert recorded.count('"WsRestGroupDeleteRequest": {') == 1

    def test_is_written_even_if_checks_fail(self, tmp_path):
        grouper = InMemoryGrouper()
        grouper.fail_on = "WsRestGetGroupsRequest"
        page = tmp_path / "requests.md"

        assert probe.run_probe(client_using(grouper), "rtest01", record_to=page) > 0
        assert "HTTP 500" in page.read_text()
