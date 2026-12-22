"""The lower-level lookups in client.api."""

import pytest
from conftest import STEM, group, groups_found, person, subjects_response

from grouper_client import GrouperClient, GrouperError, GroupNotFoundError, UserNotFoundError


def test_the_client_passes_its_settings_on():
    client = GrouperClient("https://grouper.example.edu/ws", "entity", "/path/to/key", "a:stem")

    assert (client.api.url, client.api.entity_id) == ("https://grouper.example.edu/ws/", "entity")
    assert (client.api.key_path, client.api.stem) == ("/path/to/key", "a:stem")


def test_a_colon_at_the_end_of_a_stem_is_dropped():
    client = GrouperClient("https://grouper.example.edu/ws", "entity", "/path/to/key", "a:stem:", scope="a:")

    assert client.api.get_qualified_groupname("lab_grp") == "a:stem:lab_grp"
    assert client.api.scope == "a"


def test_a_missing_setting_raises():
    with pytest.raises(ValueError, match="GROUPER_HPC_STEM"):
        GrouperClient("https://grouper.example.edu/ws", "entity", "/path/to/key", None)


class TestGetGroups:
    def test_lists_the_groups_names(self, grouper_answering):
        client = grouper_answering(groups_found(group("chem_grp"), group("lab_grp")))

        assert client.api.get_groups() == ["chem_grp", "lab_grp"]
        assert client.api.sent[0][2]["WsRestFindGroupsRequest"]["wsQueryFilter"]["stemName"] == STEM

    def test_names_that_are_not_directly_under_the_stem_are_full(self, grouper_answering):
        client = grouper_answering(groups_found(group("lab_grp"), group("lab_grp", stem=f"{STEM}:folder")))

        assert client.api.get_groups() == ["lab_grp", f"{STEM}:folder:lab_grp"]

    def test_full_names(self, grouper_answering):
        assert grouper_answering(groups_found(group())).api.get_groups(full_names=True) == [f"{STEM}:lab_grp"]

    def test_details_are_groupers_own(self, grouper_answering):
        assert grouper_answering(groups_found(group())).api.get_groups(details=True) == [group()]

    @pytest.mark.parametrize("details, sent", [(True, "T"), (False, "F")])
    def test_grouper_is_asked_for_details_only_if_wanted(self, grouper_answering, details, sent):
        client = grouper_answering(groups_found(group()))

        client.api.get_groups(details=details)
        assert client.api.sent[0][2]["WsRestFindGroupsRequest"]["includeGroupDetail"] == sent

    @pytest.mark.parametrize("details", [True, False])
    def test_no_groups_is_an_empty_list(self, grouper_answering, details):
        assert grouper_answering(groups_found()).api.get_groups(details=details) == []


class TestGetGroup:
    def test_is_the_group_itself(self, grouper_answering):
        assert grouper_answering(groups_found(group())).api.get_group("lab_grp") == group()

    def test_its_id_is_the_uuid(self, grouper_answering):
        assert grouper_answering(groups_found(group())).api.get_group_id("lab_grp") == "uuid-lab_grp"

    @pytest.mark.parametrize("method", ["get_group", "get_group_id"])
    def test_a_missing_group_raises(self, grouper_answering, method):
        with pytest.raises(GroupNotFoundError, match=f"{STEM}:no_such_group"):
            getattr(grouper_answering(groups_found()).api, method)("no_such_group")


class TestGetUsersById:
    def test_matches_usernames_to_ids_in_any_order(self, grouper_answering):
        client = grouper_answering(subjects_response(person("edover02", "id-1"), person("kpark12", "id-2")))

        assert client.api.get_users_by_id(["id-2", "id-1"]) == {"id-1": "edover02", "id-2": "kpark12"}
        request = client.api.sent[0][2]["WsRestGetSubjectsRequest"]
        assert request["wsSubjectLookups"] == [{"subjectId": "id-2"}, {"subjectId": "id-1"}]

    @pytest.mark.parametrize("nobody", [[], iter([])])
    def test_no_ids_need_no_request(self, grouper_answering, nobody):
        assert grouper_answering().api.get_users_by_id(nobody) == {}

    def test_one_id_instead_of_a_list_is_refused(self, grouper_answering):
        with pytest.raises(TypeError, match="'id-1'"):
            grouper_answering().api.get_users_by_id("id-1")

    def test_unknown_ids_are_named(self, grouper_answering):
        unknown = {"id": "no-such-id", "resultCode": "SUBJECT_NOT_FOUND", "success": "F"}
        client = grouper_answering(subjects_response(person("edover02", "id-1"), unknown))

        with pytest.raises(UserNotFoundError) as raised:
            client.api.get_users_by_id(["id-1", "no-such-id"])
        assert raised.value.users == ["no-such-id"]


@pytest.mark.parametrize(
    "names, values, expected",
    [
        (["uid"], ["kpark12"], "kpark12"),
        # a display name can have parentheses of its own, so usernames aren't parsed from descriptions
        (["name", "uid", "description"], ["Kim(Jiwoo) Park", "kpark12", "Kim(Jiwoo) Park (kpark12)"], "kpark12"),
        (["uid"], [""], None),
        (["name"], ["Kim(Jiwoo) Park"], None),
    ],
)
def test_usernames_come_from_the_uid_attribute(grouper_answering, names, values, expected):
    response = subjects_response({"id": "id-1", "resultCode": "SUCCESS", "attributeValues": values})
    response["WsGetSubjectsResults"]["subjectAttributeNames"] = names

    assert grouper_answering(response).api.get_users_by_id(["id-1"]) == {"id-1": expected}


CALLS = {
    "group_exists": ("lab_grp",),
    "create_group": ("lab_grp",),
    "delete_group": ("lab_grp",),
    "get_group_members": ("lab_grp",),
    "get_nested_groups": ("lab_grp",),
    "is_user_in_group": ("lab_grp", "edover02"),
    "add_members_to_group": ("lab_grp", ["edover02"]),
    "remove_members_from_group": ("lab_grp", ["edover02"]),
    "user_exists": ("edover02",),
    "get_groups_for_member": ("edover02",),
}


@pytest.mark.parametrize("method, args", CALLS.items())
@pytest.mark.parametrize("answer", [{"message": "try later"}, ["try later"], None])
def test_an_answer_that_is_not_groupers_raises_with_the_answer_in_it(grouper_answering, method, args, answer):
    with pytest.raises(GrouperError, match="try later" if answer else "None"):
        getattr(grouper_answering(answer), method)(*args)
