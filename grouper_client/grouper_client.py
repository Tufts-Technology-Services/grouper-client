"""
GrouperClient: manage groups and their members in Grouper.

    from grouper_client import GrouperClient

    client = GrouperClient()
    client.add_members_to_group('lab_grp', ['edover02'])

See api.py for the environment variables it takes its settings from.
"""

from grouper_client.api import (
    GROUPER_API_URL,
    GROUPER_ENTITY_ID,
    GROUPER_HPC_STEM,
    GROUPER_KEY_PATH,
    GrouperAPI,
    all_succeeded,
    as_list,
    is_unknown_user,
    looked_up,
    result_code,
)
from grouper_client.errors import GrouperError, GroupNotFoundError, UserNotFoundError


class GrouperClient:
    """
    Manages the groups under one stem, and the people in them.

    `api` is a GrouperAPI, for less common lookups and Grouper's own answers.

    The same names mean the same things in every method:
        - username: a person's login name, such as 'edover02'. At Tufts, their UTLN. Grouper keeps it in
          an attribute called uid, which is not the numeric Unix UID.
        - subject ID: Grouper's fixed identifier for a person. At Tufts, their trunk ID (tuftsEduTRUNK,
          AD's employeeNumber).
        - group_name: a group's name without the stem, such as 'lab_grp', for a group directly under it. For
          one anywhere else, its full name, such as 'RTGID:app:Other:lab_grp'. One with a colon is a full
          name. Methods return names in the same form, so they can be passed back in.
        - group ID: Grouper's uuid for a group. Not its Unix GID, AD SID or AD GUID.

    Groups anywhere can be looked up, but only those within the client's scope can be changed: those under its
    stem, unless it is given another scope. Other changes raise an OutOfScopeError before anything is sent to
    Grouper. That is to catch mistakes; what the entity may change is up to its privileges in Grouper.

    A GroupNotFoundError or UserNotFoundError is raised where a method says so. All of these are GrouperErrors. Any
    method raises requests' HTTPError if Grouper answers with another HTTP error, and requests' other
    exceptions, such as Timeout, if it can't get an answer.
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
        :param scope: The stem that changes are limited to, at any depth, if not `stem`: 'RTGID:app', say.
        :raises ValueError: If any but the scope are missing.
        """
        self.api = GrouperAPI(base_url, entity_id, key_path, stem, scope)

    # Groups

    def group_exists(self, group_name):
        """
        :return: Whether the group exists.
        """
        try:
            self.api.get_group(group_name)
        except GroupNotFoundError:
            return False
        return True

    def create_group(self, group_name):
        """
        :return: True if the group was created or already existed, False if Grouper reported a failure.
        """
        return self.api.save_group(group_name)

    def delete_group(self, group_name):
        """
        :return: True if the group was deleted or didn't exist, False if Grouper reported a failure.
        """
        return self.api.delete_group(group_name)

    # Members

    def get_group_members(self, group_name, details=False):
        """
        List a group's members, including people who are in it through a nested group.

        :param details: Whether to return a dict for each member, with their username and subject_id, instead of
            only usernames. The dicts include nested groups, whose username is None.
        :return: A list, empty if the group has no members. Members Grouper can't resolve are left out.
        :raises GroupNotFoundError: If the group doesn't exist.
        """
        members = self.api.find_members(group_name)
        return members if details else [member["username"] for member in members if member["username"]]

    def is_user_in_group(self, group_name, username):
        """
        :return: Whether the user is in the group, directly or through a nested group. False if there is no
            such user.
        :raises GroupNotFoundError: If the group doesn't exist.
        """
        return self.api.has_member(group_name, username)

    def add_members_to_group(self, group_name, usernames):
        """
        Add people to a group, keeping its existing members.

        :param usernames: A list of usernames.
        :return: A dict of two lists of usernames:
            - in_group: now in the group, whether or not they were before;
            - not_found: no such user. They don't stop the others from being added.
        :raises GroupNotFoundError: If the group doesn't exist.
        :raises GrouperError, HTTPError: If someone couldn't be added for another reason. Others may have been.
        """
        outcome = {"in_group": [], "not_found": []}
        usernames = as_list(usernames)
        if not self._anyone_to_change(group_name, usernames):
            return outcome
        results = self.api.add_members(group_name, usernames)
        raise_other_failures(results)
        for result in results:
            outcome["not_found" if is_unknown_user(result) else "in_group"].append(looked_up(result["wsSubject"]))
        return outcome

    def remove_members_from_group(self, group_name, usernames):
        """
        Remove people from a group. Only direct memberships can be removed.

        :param usernames: A list of usernames.
        :return: A dict of three lists of usernames:
            - not_in_group: not in the group now, whether or not they were before;
            - in_nested_group: still in the group, through another group that is a member of it. To remove
              them, remove them from the groups that get_nested_groups gives for them. Grouper
              only says so if the entity has READ on the group; otherwise they are in not_in_group;
            - not_found: no such user.
        :raises GroupNotFoundError: If the group doesn't exist.
        :raises GrouperError, HTTPError: If someone couldn't be removed. Others may have been.
        """
        outcome = {"not_in_group": [], "in_nested_group": [], "not_found": []}
        usernames = as_list(usernames)
        if not self._anyone_to_change(group_name, usernames):
            return outcome
        results = self.api.delete_members(group_name, usernames)
        raise_other_failures(results)
        for result in results:
            outcome[how_removal_ended(result)].append(looked_up(result["wsSubject"]))
        return outcome

    def get_nested_groups(self, group_name, username=None, full_names=False):
        """
        List the groups nested in a group: its members that are groups, their members that are groups, and so on.

        :param username: A user, to list only the nested groups that they are directly in. Those are the ones to
            remove them from so that they are no longer in this group.
        :param full_names: Whether to put the stem in every name. Otherwise groups directly under this
            client's stem are named without it.
        :return: A list, empty if there are none. Groups that the entity may not see can be missing from it.
        :raises GroupNotFoundError: If the group doesn't exist.
        :raises UserNotFoundError: If the user doesn't exist.
        """
        nested = self.api.find_nested_groups(group_name)
        if username is not None:
            theirs = {group["name"] for group in self.api.find_groups_for_user(username, direct=True)}
            nested = [name for name in nested if name in theirs]
        return self._as_names(nested, full_names)

    def _anyone_to_change(self, group_name, usernames):
        """
        :return: Whether there are any usernames. If not, there is nothing to send, but a missing group is
            still an error, as is one that is out of scope.
        """
        if not usernames:
            self.api.check_scope(group_name)
            self.api.get_group(group_name)
        return bool(usernames)

    # Users

    def user_exists(self, username):
        """
        :return: Whether the user exists in Grouper.
        :raises GrouperError: If Grouper can't tell, such as when the username matches more than one person.
        """
        try:
            self.api.find_users([{"subjectIdentifier": username}])
        except UserNotFoundError:
            return False
        return True

    def get_groups_for_member(self, username, everywhere=False, details=False, full_names=False):
        """
        List the groups a user is in, directly or through nested groups.

        :param everywhere: Whether to include groups outside the stem.
        :param details: Whether to return a dict for each group, with its name, full_name (with its stem) and
            group_id, instead of only names.
        :param full_names: Whether to put the stem in every name. Otherwise groups directly under this
            client's stem are named without it.
        :return: A list, empty if they are in none.
        :raises UserNotFoundError: If the user doesn't exist.
        """
        found = [
            group
            for group in self.api.find_groups_for_user(username)
            if everywhere or group["name"].startswith(f"{self.api.stem}:")
        ]
        names = self._as_names([group["name"] for group in found], full_names)
        if not details:
            return names
        return [
            {"name": name, "full_name": group["name"], "group_id": group["uuid"]} for name, group in zip(names, found)
        ]

    def _as_names(self, groups, full_names):
        """
        :param groups: A list of groups' full names.
        :return: The names to give for them.
        """
        return groups if full_names else [self.api.shorten_groupname(name) for name in groups]


def how_removal_ended(result):
    """
    :param result: Grouper's result for removing one person, once raise_other_failures has passed it.
    :return: The key in remove_members_from_group's answer that they belong under.
    """
    # Grouper counts an unknown user as removed. Only the lack of an identifierLookup tells.
    if is_unknown_user(result) or not result["wsSubject"].get("identifierLookup"):
        return "not_found"
    # Grouper calls membership through another group "effective"
    return "in_nested_group" if result_code(result).endswith("HAS_EFFECTIVE") else "not_in_group"


def raise_other_failures(results):
    """
    :param results: Grouper's results for adding or removing people, one each.
    :raises GrouperError: If any failed for another reason than not existing.
    """
    problems = [
        f"{looked_up(result.get('wsSubject') or {})} ({result_code(result)})"
        for result in results
        if not all_succeeded([result]) and not is_unknown_user(result)
    ]
    if problems:
        raise GrouperError(f"Grouper couldn't change: {', '.join(problems)}")
