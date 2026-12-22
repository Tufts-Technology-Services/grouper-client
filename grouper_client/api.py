"""
Requests to Grouper's web services, one method per request.

GrouperClient is built on this and is easier to use. Reach for GrouperAPI, as `client.api`, for Grouper's own
answers or for lookups that GrouperClient doesn't have.

These environment variables are the defaults for the arguments of GrouperClient and GrouperAPI. They have
no defaults of their own, and are read when this module is imported, so set them before importing it:
    - GROUPER_API_URL: The base URL for the Grouper API.
    - GROUPER_ENTITY_ID: The entity ID used for authentication.
    - GROUPER_KEY_PATH: The path to the private key that signs the JWT tokens.
    - GROUPER_HPC_STEM: The stem that holds the groups, e.g. 'RTGID:app:Deploy'.

abstract_client.py has the optional ones, for timeouts, retries and certificates.
"""

import datetime
import os
from contextlib import contextmanager
from urllib.parse import quote

import jwt
import requests

from grouper_client.abstract_client import AbstractClient
from grouper_client.errors import GrouperError, GroupNotFoundError, OutOfScopeError, UserNotFoundError
from grouper_client.models import (
    WsQueryFilter,
    WsRestAddMemberRequest,
    WsRestDeleteMemberRequest,
    WsRestFindGroupsRequest,
    WsRestGetGroupsRequest,
    WsRestGetMembersRequest,
    WsRestGetSubjectsRequest,
    WsRestGroupDeleteRequest,
    WsRestGroupSaveRequest,
    WsRestHasMemberRequest,
)

GROUPER_API_URL = os.getenv("GROUPER_API_URL")
GROUPER_ENTITY_ID = os.getenv("GROUPER_ENTITY_ID")
GROUPER_KEY_PATH = os.getenv("GROUPER_KEY_PATH")
GROUPER_HPC_STEM = os.getenv("GROUPER_HPC_STEM")

# the subject attribute holding the username; asked for by name, since Grouper's defaults leave it out
USERNAME_ATTRIBUTE = "uid"

# where Grouper looks up groups that are members of other groups
GROUP_SOURCE = "g:gsa"


class GrouperAPI(AbstractClient):
    """
    Sends requests to Grouper, signing in with a JWT it makes from the private key.

    Methods take a group's name without the stem, or its full name; one with a colon is a full name. Changes to
    a group outside the scope raise an OutOfScopeError, before anything is sent.

    Grouper's own answers are returned as dicts, less their outermost layer. Any method raises requests'
    HTTPError if Grouper answers with an HTTP error, and requests' other exceptions if it can't get an answer.
    """

    def __init__(
        self,
        base_url=GROUPER_API_URL,
        entity_id=GROUPER_ENTITY_ID,
        key_path=GROUPER_KEY_PATH,
        stem=GROUPER_HPC_STEM,
        scope=None,
    ):
        """
        :param base_url: The base URL for the Grouper API.
        :param entity_id: The entity ID used for authentication. Get this from Grouper.
        :param key_path: The path to the private key that signs the JWT tokens.
        :param stem: The stem that holds the groups, e.g. 'RTGID:app:Deploy'.
        :param scope: The stem that changes are limited to, at any depth, if not `stem`.
        :raises ValueError: If any but the scope are missing.
        """
        if base_url is None or entity_id is None or key_path is None or stem is None:
            raise ValueError(
                "base_url, entity_id, key_path and stem are required. Pass them, or set the environment variables "
                "GROUPER_API_URL, GROUPER_ENTITY_ID, GROUPER_KEY_PATH and GROUPER_HPC_STEM."
            )
        self.url = base_url if base_url.endswith("/") else base_url + "/"
        self.entity_id = entity_id
        self.key_path = key_path
        self.stem = stem.rstrip(":")
        self.scope = self.stem if scope is None else scope.rstrip(":")
        self.refresh_token = "NA"

    def renew_token(self, refresh_token="NA"):
        """
        Make a new JWT, signed with the private key. Requests call this themselves when they need to.

        :param refresh_token: Ignored: Grouper has no refresh tokens.
        """
        with open(self.key_path, encoding="utf-8") as key_file:
            key = key_file.read()
        issued_at = datetime.datetime.now(datetime.timezone.utc).timestamp()
        self.token = f"jwtUser_{self.entity_id}_{jwt.encode({'iat': issued_at}, key, algorithm='RS256')}"

    def get_qualified_groupname(self, group_name):
        """
        :return: The group's full name in Grouper: the group name with the stem in front, or as it is if it
            is a full name already. Names of groups can't have a colon in them.
        """
        return group_name if ":" in group_name else f"{self.stem}:{group_name}"

    def shorten_groupname(self, full_name):
        """
        :return: The shortest name that these methods take for the group: without the stem if it is directly
            under it, and otherwise the full name.
        """
        stem, _, name = full_name.rpartition(":")
        return name if stem == self.stem else full_name

    def name_groups(self, groups, full_names):
        """
        :param groups: A list of groups' full names.
        :param full_names: Whether to keep them as they are, instead of shortening the ones that can be.
        :return: A list of names, in the same order.
        """
        return groups if full_names else [self.shorten_groupname(name) for name in groups]

    def check_scope(self, group_name):
        """
        :raises OutOfScopeError: If the group isn't under the stem that changes are limited to.
        """
        full_name = self.get_qualified_groupname(group_name)
        if not is_under(full_name, self.scope):
            raise OutOfScopeError(f"{full_name} is outside {self.scope}")

    # Lookups

    def get_groups(self, page_number=1, page_size=10000, stem=None, details=False, full_names=False):
        """
        List one page of the groups under a stem, at any depth.

        :param stem: The stem to look under, if not this client's.
        :param details: Whether to return Grouper's dict for each group, instead of its name.
        :param full_names: Whether to put the stem in every name. Otherwise groups directly under this
            client's stem are named without it.
        :return: A list, empty if there are no groups.
        """
        query = WsQueryFilter(
            typeOfGroups="group",
            pageSize=page_size,
            pageNumber=page_number,
            sortString="extension",
            ascending=True,
            queryFilterType="FIND_BY_STEM_NAME",
            stemName=self.stem if stem is None else stem,
            stemNameScope="ALL_IN_SUBTREE",
            enabled=True,
        )
        groups = self._find_groups(WsRestFindGroupsRequest(wsQueryFilter=query, includeGroupDetail=details))
        if details:
            return groups
        return self.name_groups([group["name"] for group in groups], full_names)

    def get_group(self, group_name):
        """
        :return: Grouper's dict for the group, with its full name, uuid and more.
        :raises GroupNotFoundError: If the group doesn't exist.
        """
        query = WsQueryFilter(
            groupName=self.get_qualified_groupname(group_name), queryFilterType="FIND_BY_GROUP_NAME_EXACT"
        )
        groups = self._find_groups(WsRestFindGroupsRequest(wsQueryFilter=query))
        if not groups:
            raise self._group_not_found(group_name)
        return groups[0]

    def get_group_id(self, group_name):
        """
        :return: The group ID: Grouper's uuid for the group, not its Unix GID or AD SID.
        :raises GroupNotFoundError: If the group doesn't exist.
        """
        return self.get_group(group_name)["uuid"]

    def get_users_by_id(self, subject_ids):
        """
        Look up the usernames that go with some subject IDs.

        :return: A dict of subject ID to username, or to None for a user without one.
        :raises UserNotFoundError: If any of the IDs aren't found. The error's `users` lists them.
        :raises GrouperError: If Grouper can't look one up for another reason.
        """
        lookups = [{"subjectId": subject_id} for subject_id in as_list(subject_ids)]
        users = self.find_users(lookups) if lookups else []
        return {user["subject_id"]: user["username"] for user in users}

    def find_users(self, lookups):
        """
        Look up people by username or subject ID.

        :param lookups: A list of dicts, each with a subjectIdentifier (a username) or a subjectId.
        :return: A list of dicts with each person's username and subject_id.
        :raises UserNotFoundError: If any of them don't exist. The error's `users` lists them.
        :raises GrouperError: If Grouper can't look one up for another reason, such as a username that matches
            more than one person (SUBJECT_DUPLICATE).
        """
        request = WsRestGetSubjectsRequest(
            includeSubjectDetail=False, wsSubjectLookups=lookups, subjectAttributeNames=[USERNAME_ATTRIBUTE]
        )
        answer = self._post("subjects", request)
        subjects = read_part(answer, "WsGetSubjectsResults", "wsSubjects")
        failed = [subject for subject in subjects if subject["resultCode"] != "SUCCESS"]
        problems = [f"{looked_up(i)} ({i['resultCode']})" for i in failed if i["resultCode"] != "SUBJECT_NOT_FOUND"]
        if problems:
            raise GrouperError(f"Grouper couldn't look up: {', '.join(problems)}")
        if failed:
            raise UserNotFoundError(looked_up(subject) for subject in failed)
        users = read_attributes(answer["WsGetSubjectsResults"], subjects, USERNAME_ATTRIBUTE)
        return [{"username": username, "subject_id": subject_id} for subject_id, username in users]

    def find_members(self, group_name):
        """
        List a group's members, both direct and through other groups.

        :return: A list of dicts with each member's username and subject_id. The username is None for a member
            without one, such as another group. Members Grouper can't resolve are left out.
        :raises GroupNotFoundError: If the group doesn't exist.
        """
        members = self._read_members(group_name, USERNAME_ATTRIBUTE)
        return [{"username": username, "subject_id": subject_id} for subject_id, username in members]

    def find_nested_groups(self, group_name):
        """
        List the groups that are members of a group, directly or through each other. Grouper picks them out,
        so this is quick even if the group has thousands of people in it.

        :return: A list of the groups' full names.
        :raises GroupNotFoundError: If the group doesn't exist.
        """
        return [name for _, name in self._read_members(group_name, "name", sourceIds=[GROUP_SOURCE]) if name]

    def find_groups_for_user(self, username, direct=False):
        """
        List the groups a user is in, anywhere in Grouper.

        :param direct: Whether to leave out groups they are in only through another group.
        :return: A list of Grouper's dicts for the groups.
        :raises UserNotFoundError: If the user doesn't exist.
        """
        member_filter = {"memberFilter": "Immediate"} if direct else {}
        request = WsRestGetGroupsRequest(
            subjectLookups=[{"subjectIdentifier": username}], subjectAttributeNames=["description"], **member_filter
        )
        try:
            answer = self._post("subjects", request)
        except requests.HTTPError as error:
            if any(is_unknown_user(result) for result in results_in(error.response)):
                raise UserNotFoundError([username]) from error
            raise
        results = read_part(answer, "WsGetGroupsResults", "results")
        return results[0].get("wsGroups", []) if results else []

    def has_member(self, group_name, username):
        """
        :return: Whether a user is in a group, directly or through another group. False for an unknown user.
        :raises GroupNotFoundError: If the group doesn't exist.
        """
        request = WsRestHasMemberRequest(subjectLookups=[{"subjectIdentifier": username}])
        endpoint = f"groups/{quote(self.get_qualified_groupname(group_name), safe='')}/members"
        with self._raising_if_missing(group_name):
            answer = self._post(endpoint, request)
        results = read_part(answer, "WsHasMemberResults", "results")
        if not results:
            raise GrouperError(f"Grouper didn't say whether {username} is in {group_name}: {answer}")
        return result_code(results[0]) == "IS_MEMBER"

    # Changes

    def save_group(self, group_name):
        """
        Create a group, if it doesn't exist.

        :return: Whether Grouper reported success.
        """
        self.check_scope(group_name)
        full_name = self.get_qualified_groupname(group_name)
        to_save = {
            "wsGroupLookup": self._group_lookup(group_name),
            "wsGroup": {"extension": full_name.split(":")[-1], "name": full_name},
        }
        request = WsRestGroupSaveRequest(wsGroupToSaves=[to_save])
        return all_succeeded(read_part(self._post("groups", request), "WsGroupSaveResults", "results"))

    def delete_group(self, group_name):
        """
        Delete a group, if it exists.

        :return: Whether Grouper reported success.
        """
        self.check_scope(group_name)
        request = WsRestGroupDeleteRequest(wsGroupLookups=[self._group_lookup(group_name)])
        answer = self._post("groups", request)
        return all_succeeded(read_part(answer, "WsGroupDeleteResults", "results"))

    def add_members(self, group_name, usernames):
        """
        Add people to a group, keeping its existing members. People who don't exist don't stop the others.

        :return: A list of Grouper's results, one per person; `how_adding_ended` reads them.
        :raises GroupNotFoundError: If the group doesn't exist.
        :raises HTTPError: If anyone couldn't be added for another reason. Others may have been added.
        """
        usernames = as_list(usernames)
        self.check_scope(group_name)
        if not usernames:
            return self._nobody_to_change(group_name)
        request = WsRestAddMemberRequest(
            wsGroupLookup=self._group_lookup(group_name),
            subjectLookups=[{"subjectIdentifier": username} for username in usernames],
            replaceAllExisting=False,
        )
        try:
            with self._raising_if_missing(group_name):
                answer = self._post("groups", request)
        except requests.HTTPError as error:
            # Grouper answers with a 500 if anyone is unknown, but still adds the others, even those listed after them
            results = results_in(error.response)
            if any(is_unknown_user(result) for result in results) and not other_failures(results):
                return results
            raise
        return read_part(answer, "WsAddMemberResults", "results")

    def delete_members(self, group_name, usernames):
        """
        Remove people's direct memberships of a group.

        :return: A list of Grouper's results, one per person; `how_removal_ended` reads them. Grouper counts
            people who weren't members, or don't exist, as successes.
        :raises GroupNotFoundError: If the group doesn't exist.
        """
        usernames = as_list(usernames)
        self.check_scope(group_name)
        if not usernames:
            return self._nobody_to_change(group_name)
        request = WsRestDeleteMemberRequest(
            wsGroupLookup=self._group_lookup(group_name),
            subjectLookups=[{"subjectIdentifier": username} for username in usernames],
        )
        with self._raising_if_missing(group_name):
            answer = self._send_delete_request("groups", request_body(request))
        return read_part(answer, "WsDeleteMemberResults", "results")

    # Helpers

    def _post(self, endpoint, request):
        return self._send_post_request(endpoint, request_body(request))

    def _read_members(self, group_name, attribute_name, **limits):
        """
        :param attribute_name: The attribute to read for each member.
        :param limits: Fields of WsRestGetMembersRequest that limit which members Grouper sends.
        :return: A list of each member's subject ID and attribute; see read_attributes.
        """
        request = WsRestGetMembersRequest(
            includeSubjectDetail=False,
            wsGroupLookups=[self._group_lookup(group_name)],
            subjectAttributeNames=[attribute_name],
            **limits,
        )
        with self._raising_if_missing(group_name):
            answer = self._post("groups", request)
        results = read_part(answer, "WsGetMembersResults", "results")
        subjects = results[0].get("wsSubjects", []) if results else []
        return read_attributes(answer["WsGetMembersResults"], subjects, attribute_name)

    def _nobody_to_change(self, group_name):
        """
        :return: The results of changing nobody. Nothing needs sending, but a missing group is still an error.
        """
        self.get_group(group_name)
        return []

    def _find_groups(self, request):
        answer = self._post("groups", request)
        # Grouper leaves groupResults out when it finds no groups
        return read_part(answer, "WsFindGroupsResults").get("groupResults", [])

    def _group_lookup(self, group_name):
        return {"groupName": self.get_qualified_groupname(group_name)}

    def _group_not_found(self, group_name):
        return GroupNotFoundError(f"Group not found in Grouper: {self.get_qualified_groupname(group_name)}")

    @contextmanager
    def _raising_if_missing(self, group_name):
        """
        Turn an HTTPError that means the group doesn't exist into a GroupNotFoundError.

        The status doesn't tell: it can be a 500, as for Grouper's own failures, or a 404, as for a wrong
        URL. The result codes in the answer do.
        """
        try:
            yield
        except requests.HTTPError as error:
            answers = [overall_result(error.response), *results_in(error.response)]
            if "GROUP_NOT_FOUND" in [result_code(answer) for answer in answers]:
                raise self._group_not_found(group_name) from error
            raise


def is_under(full_name, stem):
    """
    :return: Whether a group is under a stem, at any depth.
    """
    return full_name.startswith(f"{stem}:")


def request_body(request):
    """
    :param request: One of the models.
    :return: The JSON to send for it. Fields that weren't given are left out, for Grouper's defaults.
    """
    return {type(request).__name__: request.model_dump(exclude_unset=True)}


def as_list(names):
    """
    :param names: Usernames or subject IDs, in any iterable.
    :raises TypeError: If it is a string, which would be taken for a list of one-letter names.
    """
    if isinstance(names, str):
        raise TypeError(f"Expected a list, not a string: {names!r}")
    return list(names)


# Reading Grouper's answers


def read_part(answer, *keys):
    """
    :param answer: The JSON of a successful response.
    :param keys: The keys that lead to the part wanted, outermost first.
    :return: That part of the answer.
    :raises GrouperError: If the answer doesn't have it, as when it comes from a proxy and not Grouper.
    """
    part = answer
    for key in keys:
        if not isinstance(part, dict) or key not in part:
            raise GrouperError(f"Unexpected answer from Grouper, without {'.'.join(keys)}: {str(answer)[:1000]}")
        part = part[key]
    return part


def overall_result(response):
    """
    :param response: The Response that came with an HTTPError, or None.
    :return: The answer in it, less its outermost layer. Empty if it isn't an answer from Grouper.
    """
    try:
        answer = response.json()
    except (AttributeError, ValueError):
        return {}
    if not isinstance(answer, dict):
        return {}
    return next((value for value in answer.values() if isinstance(value, dict)), {})


def results_in(response):
    """
    :param response: The Response that came with an HTTPError, or None.
    :return: A list of the results in it, one per person or group asked about.
    """
    return overall_result(response).get("results") or []


def result_metadata(result):
    return result.get("resultMetadata") or {}


def result_code(result):
    return result_metadata(result).get("resultCode")


def succeeded(result):
    return result_metadata(result).get("success") == "T"


def all_succeeded(results):
    """
    :return: Whether there are any results, and Grouper reported success for all of them.
    """
    return bool(results) and all(succeeded(result) for result in results)


def is_unknown_user(result):
    """
    :param result: One person's result.
    :return: Whether it failed because they don't exist. When adding members, the code is only EXCEPTION,
        and the message has the reason.
    """
    message = result_metadata(result).get("resultMessage") or ""
    code = result_code(result)
    return code == "SUBJECT_NOT_FOUND" or (code == "EXCEPTION" and "subjectFindResult=SUBJECT_NOT_FOUND" in message)


def looked_up(subject):
    """
    :return: The username or subject ID that a subject was looked up by. One that wasn't found can have it as
        its id.
    """
    return str(subject.get("identifierLookup") or subject.get("id"))


def other_failures(results):
    """
    :param results: The results of adding or removing people, one each.
    :return: A list of who failed for another reason than not existing, with the result codes.
    """
    return [
        f"{looked_up(result.get('wsSubject') or {})} ({result_code(result)})"
        for result in results
        if not succeeded(result) and not is_unknown_user(result)
    ]


def how_adding_ended(result):
    """
    :param result: The result of adding one person, which isn't one of the other_failures.
    :return: Where they are now: 'in_group' or 'not_found'.
    """
    return "not_found" if is_unknown_user(result) else "in_group"


def how_removal_ended(result):
    """
    :param result: The result of removing one person, which isn't one of the other_failures.
    :return: Where they are now: 'not_in_group', 'in_nested_group' or 'not_found'.
    """
    # Grouper counts an unknown user as removed. Only the lack of an identifierLookup tells.
    if is_unknown_user(result) or not result["wsSubject"].get("identifierLookup"):
        return "not_found"
    # Grouper calls membership through another group "effective"
    return "in_nested_group" if result_code(result).endswith("HAS_EFFECTIVE") else "not_in_group"


def read_attributes(answer, subjects, attribute_name):
    """
    :param answer: The answer the subjects came in, whose subjectAttributeNames name their attribute values.
    :return: A list of tuples of subject ID and attribute, one for each subject that Grouper could resolve. The
        attribute is None for a subject without it.
    """
    names = answer.get("subjectAttributeNames") or []
    found = []
    for subject in subjects:
        if subject["resultCode"] == "SUCCESS":
            values = dict(zip(names, subject.get("attributeValues") or []))
            found.append((subject["id"], (values.get(attribute_name) or "").strip() or None))
    return found
