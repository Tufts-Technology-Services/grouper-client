"""
grouper_client.probe, against a small in-memory Grouper: that its checks pass when Grouper behaves
as documented, and above all that it changes nothing but the throwaway groups it made itself.
"""

import pytest
from conftest import NO_SUCH_GROUP_HAS_MEMBER, NO_SUCH_GROUP_MEMBERS, STEM, http_error

from grouper_client import probe
from grouper_client.grouper_client import GrouperClient

OK = {"resultCode": "SUCCESS", "success": "T"}
PEOPLE = {"rtest01": "id-1", "edover02": "id-2"}


class InMemoryGrouper(GrouperClient):
    """Answers as Grouper 6.4 does, holding groups as a dict of full name to direct members."""

    def __init__(self, **groups):
        super().__init__(base_url="https://grouper.example.edu/", entity_id="test", key_path="unused", stem=STEM)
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
        username = name if name in PEOPLE else ""
        return {"id": PEOPLE.get(name, f"uuid-{name}"), "resultCode": "SUCCESS", "attributeValues": [username]}

    def _send_delete_request(self, endpoint, body=None, retries=0):
        return self._send_post_request(endpoint, body)

    def _send_post_request(self, endpoint, payload, headers=None, skip_auth=False):
        (kind, request), = payload.items()
        if kind == self.fail_on:
            raise http_error(500)
        return getattr(self, kind)(endpoint, request)

    def existing(self, name, status=404, body=None):
        if name not in self.groups:
            raise http_error(status, body)
        return name

    def WsRestFindGroupsRequest(self, endpoint, request):
        query = request["wsQueryFilter"]
        if "groupName" in query:
            found = [name for name in self.groups if name == query["groupName"]]
        else:
            start = (query["pageNumber"] - 1) * query["pageSize"]
            found = sorted(self.groups)[start : start + query["pageSize"]]
        results = {"resultMetadata": OK}
        if found:
            results["groupResults"] = [self.as_group(name) for name in found]
        return {"WsFindGroupsResults": results}

    def WsRestGetMembersRequest(self, endpoint, request):
        name = self.existing(request["wsGroupLookups"][0]["groupName"], 500, NO_SUCH_GROUP_MEMBERS)
        subjects = [self.subject(member) for member in sorted(self.everyone_in(name))]
        return {"WsGetMembersResults": {"subjectAttributeNames": ["uid"], "results": [{"wsSubjects": subjects}]}}

    def WsRestHasMemberRequest(self, endpoint, request):
        name = self.existing(endpoint.split("/")[1].replace("%3A", ":"), 404, NO_SUCH_GROUP_HAS_MEMBER)
        is_member = request["subjectLookups"][0]["subjectIdentifier"] in self.everyone_in(name)
        code = "IS_MEMBER" if is_member else "IS_NOT_MEMBER"
        return {"WsHasMemberResults": {"results": [{"resultMetadata": {"resultCode": code, "success": "T"}}]}}

    def WsRestGetGroupsRequest(self, endpoint, request):
        username = request["subjectLookups"][0]["subjectIdentifier"]
        if username not in PEOPLE:
            raise http_error(500)
        groups = [self.as_group(name) for name in self.groups if username in self.everyone_in(name)]
        return {"WsGetGroupsResults": {"results": [{"wsGroups": groups}]}}

    def WsRestGetSubjectsRequest(self, endpoint, request):
        subjects = []
        for lookup in request["wsSubjectLookups"]:
            people = [name for name, pk in PEOPLE.items() if name == lookup.get("subjectIdentifier") or pk == lookup.get("subjectId")]
            subjects += [self.subject(name) for name in people] or [{"resultCode": "SUBJECT_NOT_FOUND"}]
        return {"WsGetSubjectsResults": {"subjectAttributeNames": ["uid"], "wsSubjects": subjects}}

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

    def change_members(self, request, change):
        name = self.existing(request["wsGroupLookup"]["groupName"])
        self.changed.add(name)
        results = []
        for lookup in request["subjectLookups"]:
            username = lookup["subjectIdentifier"]
            change(name, username)
            results.append({"wsSubject": {"identifierLookup": username}, "resultMetadata": OK})
        return {"results": results}

    def WsRestAddMemberRequest(self, endpoint, request):
        unknown = []

        def add(name, username):
            if username not in {*PEOPLE, *self.groups}:
                unknown.append(username)
            elif username not in self.groups[name]:
                self.groups[name].append(username)

        results = self.change_members(request, add)
        if unknown:
            # the others are added all the same
            raise http_error(500)
        return {"WsAddMemberResults": results}

    def WsRestDeleteMemberRequest(self, endpoint, request):
        def remove(name, username):
            if username in self.groups[name]:
                self.groups[name].remove(username)

        return {"WsDeleteMemberResults": self.change_members(request, remove)}


def test_the_read_checks_pass_and_change_nothing(capsys):
    grouper = InMemoryGrouper(lab_grp=["rtest01"], other_grp=[])

    failures = probe.run_probe(grouper, "rtest01", group="lab_grp")

    assert failures == 0, capsys.readouterr().out
    assert grouper.changed == set()


def test_the_write_checks_pass_and_leave_grouper_as_it_was(capsys):
    grouper = InMemoryGrouper(lab_grp=["rtest01"])

    failures = probe.run_probe(grouper, "rtest01", write_group="zz_probe")

    assert failures == 0, capsys.readouterr().out
    assert grouper.changed == {f"{STEM}:zz_probe", f"{STEM}:zz_probe_nested"}
    assert grouper.groups == {f"{STEM}:lab_grp": ["rtest01"]}


@pytest.mark.parametrize("existing", ["zz_probe", "zz_probe_nested"])
def test_a_group_that_already_exists_is_never_touched(existing):
    grouper = InMemoryGrouper(**{existing: ["edover02"]})

    with pytest.raises(SystemExit, match="already exists"):
        probe.run_probe(grouper, "rtest01", write_group=existing.replace("_nested", ""))

    assert grouper.changed == set()


@pytest.mark.parametrize("request_kind", ["WsRestAddMemberRequest", "WsRestDeleteMemberRequest"])
def test_the_throwaway_groups_are_deleted_when_a_check_fails(request_kind):
    grouper = InMemoryGrouper()
    grouper.fail_on = request_kind

    assert probe.run_probe(grouper, "rtest01", write_group="zz_probe") > 0
    assert grouper.groups == {}


def test_groups_it_cannot_delete_are_named(capsys):
    grouper = InMemoryGrouper()
    grouper.fail_on = "WsRestGroupDeleteRequest"

    assert probe.run_probe(grouper, "rtest01", write_group="zz_probe") > 0
    assert f"DELETE BY HAND: {STEM}:zz_probe_nested" in capsys.readouterr().out
