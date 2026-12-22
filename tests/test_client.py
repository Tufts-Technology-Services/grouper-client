"""The methods of GrouperClient."""

import json
import pickle

import pytest
import requests
from conftest import (
    STEM,
    added,
    group,
    groups_for_user,
    groups_found,
    http_error,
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

from grouper_client import GrouperClient, GrouperError, GroupNotFoundError, OutOfScopeError, UserNotFoundError


class TestGroups:
    def test_a_group_grouper_finds_exists(self, grouper_answering):
        client = grouper_answering(groups_found(group()))

        assert client.group_exists("lab_grp") is True
        query = {"queryFilterType": "FIND_BY_GROUP_NAME_EXACT", "groupName": f"{STEM}:lab_grp"}
        assert client.api.sent == [("POST", "groups", {"WsRestFindGroupsRequest": {"wsQueryFilter": query}})]

    def test_a_missing_group_does_not(self, grouper_answering):
        assert grouper_answering(groups_found()).group_exists("no_such_group") is False

    @pytest.mark.parametrize("result_code", ["SUCCESS_INSERTED", "SUCCESS_NO_CHANGES_NEEDED"])
    def test_creating_a_group_succeeds_whether_or_not_it_existed(self, grouper_answering, result_code):
        results = [{"resultMetadata": {"resultCode": result_code, "success": "T"}}]
        client = grouper_answering({"WsGroupSaveResults": {"results": results}})

        assert client.create_group("lab_grp") is True
        to_save = {
            "wsGroupLookup": {"groupName": f"{STEM}:lab_grp"},
            "wsGroup": {"extension": "lab_grp", "name": f"{STEM}:lab_grp"},
        }
        assert client.api.sent == [("POST", "groups", {"WsRestGroupSaveRequest": {"wsGroupToSaves": [to_save]}})]

    @pytest.mark.parametrize("result_code", ["SUCCESS", "SUCCESS_GROUP_NOT_FOUND"])
    def test_deleting_a_group_succeeds_whether_or_not_it_existed(self, grouper_answering, result_code):
        results = [{"resultMetadata": {"resultCode": result_code, "success": "T"}}]
        client = grouper_answering({"WsGroupDeleteResults": {"results": results}})

        assert client.delete_group("lab_grp") is True
        # a POST, not a DELETE: it is the request that says to delete
        lookup = {"groupName": f"{STEM}:lab_grp"}
        assert client.api.sent == [("POST", "groups", {"WsRestGroupDeleteRequest": {"wsGroupLookups": [lookup]}})]

    def test_a_change_grouper_reports_as_failed_is_false(self, grouper_answering):
        results = [{"resultMetadata": {"resultCode": "INSUFFICIENT_PRIVILEGES", "success": "F"}}]

        assert grouper_answering({"WsGroupSaveResults": {"results": results}}).create_group("lab_grp") is False
        assert grouper_answering({"WsGroupDeleteResults": {"results": results}}).delete_group("lab_grp") is False


class TestGetGroupMembers:
    # a group that is a member has a subject ID, but no username
    MEMBERS = members_response(person("edover02", "id-1"), person("kpark12", "id-2"), person("", "uuid-nested"))

    def test_lists_usernames(self, grouper_answering):
        client = grouper_answering(self.MEMBERS)

        assert client.get_group_members("lab_grp") == ["edover02", "kpark12"]
        request = client.api.sent[0][2]["WsRestGetMembersRequest"]
        assert request["subjectAttributeNames"] == ["uid"]
        # without subject detail, Grouper sends only the attributes asked for
        assert request["includeSubjectDetail"] == "F"

    def test_details_have_subject_ids_and_nested_groups(self, grouper_answering):
        assert grouper_answering(self.MEMBERS).get_group_members("lab_grp", details=True) == [
            {"username": "edover02", "subject_id": "id-1"},
            {"username": "kpark12", "subject_id": "id-2"},
            {"username": None, "subject_id": "uuid-nested"},
        ]

    def test_an_empty_group_has_none(self, grouper_answering):
        assert grouper_answering(members_response()).get_group_members("lab_grp") == []

    def test_a_missing_group_raises(self, grouper_answering):
        client = grouper_answering(no_such_group("WsGetMembersResults"))

        with pytest.raises(GroupNotFoundError, match=f"{STEM}:no_such_group"):
            client.get_group_members("no_such_group")

    @pytest.mark.parametrize("body", [None, [], {"WsGetMembersResults": {"resultMetadata": {"resultCode": "EXCEPTION"}}}])
    def test_any_other_500_is_not_taken_for_a_missing_group(self, grouper_answering, body):
        with pytest.raises(requests.HTTPError):
            grouper_answering(http_error(500, body)).get_group_members("lab_grp")


class TestIsUserInGroup:
    # someone who doesn't exist is IS_NOT_MEMBER too, with a resultCode2 of SUBJECT_NOT_FOUND
    @pytest.mark.parametrize("result_code, expected", [("IS_MEMBER", True), ("IS_NOT_MEMBER", False)])
    def test_reads_the_member_result(self, grouper_answering, result_code, expected):
        results = [{"resultMetadata": {"resultCode": result_code, "success": "T"}}]
        client = grouper_answering({"WsHasMemberResults": {"results": results}})

        assert client.is_user_in_group("lab_grp", "kpark12") is expected
        payload = {"WsRestHasMemberRequest": {"subjectLookups": [{"subjectIdentifier": "kpark12"}]}}
        assert client.api.sent == [("POST", "groups/test%3Astem%3Alab_grp/members", payload)]

    def test_a_slash_in_the_name_does_not_change_the_address(self, grouper_answering):
        client = grouper_answering({"WsHasMemberResults": {"results": [{"resultMetadata": {"resultCode": "IS_MEMBER"}}]}})

        client.is_user_in_group("lab/grp", "kpark12")
        assert client.api.sent[0][1] == "groups/test%3Astem%3Alab%2Fgrp/members"

    def test_a_missing_group_raises(self, grouper_answering):
        with pytest.raises(GroupNotFoundError):
            grouper_answering(no_such_group("WsHasMemberResults")).is_user_in_group("no_such_group", "kpark12")

    def test_a_404_from_a_wrong_url_is_not_taken_for_a_missing_group(self, grouper_answering):
        with pytest.raises(requests.HTTPError):
            grouper_answering(http_error(404)).is_user_in_group("lab_grp", "kpark12")


class TestAddMembersToGroup:
    def test_new_and_existing_members_are_in_the_group(self, grouper_answering):
        client = grouper_answering(added(member_result("edover02"), member_result("kpark12", "SUCCESS_ALREADY_EXISTED")))

        outcome = client.add_members_to_group("lab_grp", ["edover02", "kpark12"])

        assert outcome == {"in_group": ["edover02", "kpark12"], "not_found": []}
        assert client.api.sent[0][:2] == ("POST", "groups")
        assert client.api.sent[0][2]["WsRestAddMemberRequest"] == {
            "wsGroupLookup": {"groupName": f"{STEM}:lab_grp"},
            "subjectLookups": [{"subjectIdentifier": "edover02"}, {"subjectIdentifier": "kpark12"}],
            "replaceAllExisting": "F",
        }

    def test_someone_who_does_not_exist_is_reported(self, grouper_answering):
        client = grouper_answering(partly_added(unknown_when_adding("zzprobe99"), member_result("edover02")))

        outcome = client.add_members_to_group("lab_grp", ["zzprobe99", "edover02"])

        assert outcome == {"in_group": ["edover02"], "not_found": ["zzprobe99"]}

    def test_any_other_failure_is_raised(self, grouper_answering):
        client = grouper_answering(partly_added(unknown_when_adding("zzprobe99"), member_result("edover02", "EXCEPTION")))

        with pytest.raises(requests.HTTPError):
            client.add_members_to_group("lab_grp", ["zzprobe99", "edover02"])

    def test_a_failure_in_a_successful_response_is_raised(self, grouper_answering):
        client = grouper_answering(added(member_result("edover02", "INSUFFICIENT_PRIVILEGES")))

        with pytest.raises(GrouperError, match="edover02 .INSUFFICIENT_PRIVILEGES"):
            client.add_members_to_group("lab_grp", ["edover02"])

    def test_a_missing_group_raises(self, grouper_answering):
        with pytest.raises(GroupNotFoundError):
            grouper_answering(no_such_group("WsAddMemberResults")).add_members_to_group("no_such_group", ["edover02"])


class TestRemoveMembersFromGroup:
    def test_everyone_is_sorted_by_how_they_end_up(self, grouper_answering):
        client = grouper_answering(
            removed(
                member_result("edover02"),
                member_result("kpark12", "SUCCESS_WASNT_IMMEDIATE"),  # wasn't a member
                # still members through another group; these two codes are from Grouper's source
                member_result("rtest01", "SUCCESS_BUT_HAS_EFFECTIVE"),
                member_result("rtest02", "SUCCESS_WASNT_IMMEDIATE_BUT_HAS_EFFECTIVE"),
                unknown_when_removing("zzprobe99"),
            )
        )

        outcome = client.remove_members_from_group("lab_grp", ["edover02", "kpark12", "rtest01", "rtest02", "zzprobe99"])

        assert outcome == {
            "not_in_group": ["edover02", "kpark12"],
            "in_nested_group": ["rtest01", "rtest02"],
            "not_found": ["zzprobe99"],
        }
        assert client.api.sent[0][:2] == ("DELETE", "groups")

    def test_an_unknown_user_reported_as_a_failure_is_not_found_too(self, grouper_answering):
        """Grouper 6.4 reports them as a success, but doesn't for other requests."""
        client = grouper_answering(removed(member_result("zzprobe99", "SUBJECT_NOT_FOUND")))

        outcome = client.remove_members_from_group("lab_grp", ["zzprobe99"])

        assert outcome == {"not_in_group": [], "in_nested_group": [], "not_found": ["zzprobe99"]}

    def test_a_failure_is_raised(self, grouper_answering):
        client = grouper_answering(removed(member_result("edover02", "INSUFFICIENT_PRIVILEGES")))

        with pytest.raises(GrouperError, match="edover02 .INSUFFICIENT_PRIVILEGES"):
            client.remove_members_from_group("lab_grp", ["edover02"])

    def test_a_missing_group_raises(self, grouper_answering):
        client = grouper_answering(no_such_group("WsDeleteMemberResults"))

        with pytest.raises(GroupNotFoundError):
            client.remove_members_from_group("no_such_group", ["edover02"])


@pytest.mark.parametrize("method", ["add_members_to_group", "remove_members_from_group"])
class TestWhoToChange:
    def test_one_username_instead_of_a_list_is_refused(self, grouper_answering, method):
        """Python would take it for a list of one-letter usernames."""
        client = grouper_answering()

        with pytest.raises(TypeError, match="'edover02'"):
            getattr(client, method)("lab_grp", "edover02")
        assert client.api.sent == []

    @pytest.mark.parametrize("nobody", [[], iter([])])
    def test_nobody_changes_nothing(self, grouper_answering, method, nobody):
        client = grouper_answering(groups_found(group()))

        assert not any(getattr(client, method)("lab_grp", nobody).values())
        assert "WsRestFindGroupsRequest" in client.api.sent[0][2]

    def test_a_missing_group_still_raises(self, grouper_answering, method):
        with pytest.raises(GroupNotFoundError):
            getattr(grouper_answering(groups_found()), method)("no_such_group", [])


class TestGetGroupsForMember:
    ELSEWHERE = group("AllActiveUsers", stem="etc")
    # its name starts like the stem's, but it isn't under it
    LOOKALIKE = group("lab_grp", stem=f"{STEM}2")
    IN_A_FOLDER = group("lab_grp", stem=f"{STEM}:folder")

    def test_lists_the_groups_under_the_stem(self, grouper_answering):
        client = grouper_answering(groups_for_user(group("lab_grp"), self.ELSEWHERE, self.LOOKALIKE, group("chem_grp")))

        assert client.get_groups_for_member("kpark12") == ["lab_grp", "chem_grp"]

    def test_only_a_group_directly_under_the_stem_has_a_short_name(self, grouper_answering):
        client = grouper_answering(groups_for_user(group("lab_grp"), self.IN_A_FOLDER))

        assert client.get_groups_for_member("kpark12") == ["lab_grp", f"{STEM}:folder:lab_grp"]

    def test_everywhere_includes_the_rest(self, grouper_answering):
        client = grouper_answering(groups_for_user(group("lab_grp"), self.ELSEWHERE, self.LOOKALIKE))

        assert client.get_groups_for_member("kpark12", everywhere=True) == [
            "lab_grp",
            "etc:AllActiveUsers",
            f"{STEM}2:lab_grp",
        ]

    def test_full_names(self, grouper_answering):
        client = grouper_answering(groups_for_user(group("lab_grp")))

        assert client.get_groups_for_member("kpark12", full_names=True) == [f"{STEM}:lab_grp"]

    def test_details(self, grouper_answering):
        client = grouper_answering(groups_for_user(group("lab_grp"), self.ELSEWHERE))

        assert client.get_groups_for_member("kpark12", everywhere=True, details=True) == [
            {"name": "lab_grp", "full_name": f"{STEM}:lab_grp", "group_id": "uuid-lab_grp"},
            {"name": "etc:AllActiveUsers", "full_name": "etc:AllActiveUsers", "group_id": "uuid-AllActiveUsers"},
        ]

    def test_someone_in_no_groups(self, grouper_answering):
        assert grouper_answering(groups_for_user()).get_groups_for_member("kpark12") == []

    def test_an_unknown_user_raises(self, grouper_answering):
        with pytest.raises(UserNotFoundError) as raised:
            grouper_answering(no_groups_for_unknown_user("zzprobe99")).get_groups_for_member("zzprobe99")
        assert raised.value.users == ["zzprobe99"]

    def test_any_other_500_is_an_http_error(self, grouper_answering):
        with pytest.raises(requests.HTTPError):
            grouper_answering(http_error(500)).get_groups_for_member("kpark12")


class TestGetNestedGroups:
    NESTED = nested_groups(f"{STEM}:lab_staff", "other:stem:lab_postdocs")

    def test_lists_the_members_that_are_groups(self, grouper_answering):
        client = grouper_answering(self.NESTED)

        assert client.get_nested_groups("lab_grp") == ["lab_staff", "other:stem:lab_postdocs"]
        ((_, _, payload),) = client.api.sent
        # so that Grouper doesn't send the people, who can be thousands
        assert payload["WsRestGetMembersRequest"]["sourceIds"] == ["g:gsa"]

    def test_full_names(self, grouper_answering):
        names = grouper_answering(self.NESTED).get_nested_groups("lab_grp", full_names=True)

        assert names == [f"{STEM}:lab_staff", "other:stem:lab_postdocs"]

    def test_with_a_username_lists_only_those_the_person_is_directly_in(self, grouper_answering):
        theirs = groups_for_user(group("unrelated"), group("lab_postdocs", stem="other:stem"))
        client = grouper_answering(self.NESTED, theirs)

        assert client.get_nested_groups("lab_grp", "rtest01") == ["other:stem:lab_postdocs"]
        assert client.api.sent[1][2]["WsRestGetGroupsRequest"]["memberFilter"] == "Immediate"

    def test_none(self, grouper_answering):
        assert grouper_answering(nested_groups()).get_nested_groups("lab_grp") == []

    def test_a_missing_group_raises(self, grouper_answering):
        with pytest.raises(GroupNotFoundError):
            grouper_answering(no_such_group("WsGetMembersResults")).get_nested_groups("no_such_group")

    def test_an_unknown_user_raises_even_if_nothing_is_nested(self, grouper_answering):
        client = grouper_answering(nested_groups(), no_groups_for_unknown_user("zzprobe99"))

        with pytest.raises(UserNotFoundError):
            client.get_nested_groups("lab_grp", "zzprobe99")


def test_a_full_name_is_used_as_it_is(grouper_answering):
    client = grouper_answering(groups_found(group("lab_grp", stem="other:stem")))

    assert client.group_exists("other:stem:lab_grp") is True
    assert client.api.sent[0][2]["WsRestFindGroupsRequest"]["wsQueryFilter"]["groupName"] == "other:stem:lab_grp"


class TestScope:
    CHANGES = {
        "create_group": (),
        "delete_group": (),
        "add_members_to_group": (["edover02"],),
        "remove_members_from_group": (["edover02"],),
    }

    @pytest.mark.parametrize("method, args", CHANGES.items())
    @pytest.mark.parametrize("name", ["other:stem:lab_grp", f"{STEM}2:lab_grp", STEM])
    def test_a_change_outside_the_stem_is_refused_before_asking_grouper(self, grouper_answering, method, args, name):
        client = grouper_answering()

        with pytest.raises(OutOfScopeError, match=f"{name} is outside {STEM}"):
            getattr(client, method)(name, *args)
        assert client.api.sent == []

    @pytest.mark.parametrize("method", ["add_members_to_group", "remove_members_from_group"])
    def test_even_with_nobody_to_change(self, grouper_answering, method):
        with pytest.raises(OutOfScopeError):
            getattr(grouper_answering(), method)("other:stem:lab_grp", [])

    @pytest.mark.parametrize("name", [f"{STEM}:lab_grp", f"{STEM}:folder:lab_grp"])
    def test_full_names_under_the_stem_can_be_changed(self, grouper_answering, name):
        client = grouper_answering({"WsGroupSaveResults": {"results": [{"resultMetadata": {"success": "T"}}]}})

        assert client.create_group(name) is True
        (saved,) = client.api.sent[0][2]["WsRestGroupSaveRequest"]["wsGroupToSaves"]
        assert saved["wsGroup"] == {"extension": "lab_grp", "name": name}

    def test_a_wider_scope_allows_more(self, grouper_answering):
        client = grouper_answering(added(member_result("edover02")))
        client.api.scope = "other"

        client.add_members_to_group("other:stem:lab_grp", ["edover02"])

        lookup = client.api.sent[0][2]["WsRestAddMemberRequest"]["wsGroupLookup"]
        assert lookup == {"groupName": "other:stem:lab_grp"}

    def test_is_the_stem_unless_given(self):
        settings = ("https://grouper.example.edu/", "entity", "/path/to/key", "a:stem")

        assert GrouperClient(*settings).api.scope == "a:stem"
        assert GrouperClient(*settings, scope="a").api.scope == "a"


class TestUserExists:
    def test_a_user_grouper_finds_exists(self, grouper_answering):
        assert grouper_answering(subjects_response(person("rtest01", "id-1"))).user_exists("rtest01") is True

    def test_an_unknown_username_does_not(self, grouper_answering):
        assert grouper_answering(subjects_response(subject_failure("zzprobe99"))).user_exists("zzprobe99") is False

    @pytest.mark.parametrize("result_code", ["SUBJECT_DUPLICATE", "SOURCE_UNAVAILABLE"])
    def test_raises_when_grouper_cannot_tell(self, grouper_answering, result_code):
        """These result codes are from Grouper's source, not a probe."""
        client = grouper_answering(subjects_response(subject_failure("rtest01", result_code)))

        with pytest.raises(GrouperError, match=f"rtest01 .{result_code}") as raised:
            client.user_exists("rtest01")
        assert not isinstance(raised.value, UserNotFoundError)


def test_one_except_catches_them_all():
    assert issubclass(OutOfScopeError, GrouperError)
    assert issubclass(GroupNotFoundError, GrouperError)
    assert issubclass(UserNotFoundError, GrouperError)


def test_the_user_error_survives_pickling(grouper_answering):
    """Task queues pickle the exceptions their tasks raise."""
    client = grouper_answering(subjects_response(subject_failure("zzprobe99"), subject_failure("zzprobe98")))
    with pytest.raises(UserNotFoundError) as raised:
        client.api.get_users_by_id(["zzprobe99", "zzprobe98"])

    error = pickle.loads(pickle.dumps(raised.value))

    assert error.users == ["zzprobe99", "zzprobe98"]
    assert str(error) == "Not found in Grouper: zzprobe99, zzprobe98"


HAS_MEMBER = {"WsHasMemberResults": {"results": [{"resultMetadata": {"resultCode": "IS_MEMBER", "success": "T"}}]}}


@pytest.mark.parametrize(
    "look_up_or_change, answers",
    [
        (lambda client, who: client.is_user_in_group("lab_grp", who), [HAS_MEMBER]),
        (lambda client, who: client.add_members_to_group("lab_grp", [who]), [added(member_result("rtest01"))]),
        (lambda client, who: client.remove_members_from_group("lab_grp", [who]), [removed(member_result("rtest01"))]),
        (lambda client, who: client.get_nested_groups("lab_grp", who), [nested_groups("x:y"), groups_for_user()]),
        (lambda client, who: client.user_exists(who), [subjects_response(person("rtest01", "id-1"))]),
        (lambda client, who: client.get_groups_for_member(who), [groups_for_user()]),
        (lambda client, who: client.api.get_users_by_id([who]), [subjects_response(person("kpark12", "rtest01"))]),
    ],
    ids=[
        "is_user_in_group",
        "add_members_to_group",
        "remove_members_from_group",
        "get_nested_groups",
        "user_exists",
        "get_groups_for_member",
        "get_users_by_id",
    ],
)
def test_who_is_asked_about_is_in_the_body_and_never_in_the_url(grouper_answering, look_up_or_change, answers):
    """URLs are kept in access logs, and Grouper's "lite" requests would put the person in them."""
    client = grouper_answering(*answers)

    look_up_or_change(client, "rtest01")

    assert not any("rtest01" in endpoint for _, endpoint, _ in client.api.sent)
    assert any("rtest01" in json.dumps(payload) for _, _, payload in client.api.sent)
