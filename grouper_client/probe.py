"""
Check that this client behaves as documented against a real Grouper.

Read-only, unless --write is given:

    python -m grouper_client.probe --member jdoe01 --group lab_grp

Set GROUPER_API_URL, GROUPER_ENTITY_ID, GROUPER_KEY_PATH and GROUPER_HPC_STEM first, as for the client.

--member is the username of a real person. They are looked up by the checks on users: that they exist, and
which groups they are in. With --write they are also added to the throwaway groups and removed again, so
use your own username. They needn't be in --group.

--group is an existing group, without the stem, that has people in it. It is only ever read, even with
--write: the checks look it up, list its members, and look up one of those members by subject ID. That member is
whoever Grouper lists first, not --member. Without --group, these checks are left out.

    python -m grouper_client.probe --member jdoe01 --write zz_grouper_probe

--write CHANGES GROUPER. It creates two groups under the stem, zz_grouper_probe and
zz_grouper_probe_nested, adds and removes --member, and deletes both groups at the end, even if a check
fails. It stops before changing anything if either group already exists. If your Grouper provisions
groups elsewhere, such as to AD, they can appear there briefly.

Prints a line per check, and exits with 1 if any failed. A check that fails prints what Grouper answered,
which can include people's names and usernames.
"""

import argparse
import sys

import requests

from grouper_client.grouper_client import GrouperClient, GroupNotFoundError

NO_SUCH_GROUP = "zz_grouper_probe_no_such_group"
NO_SUCH_PERSON = "zzprobe99"


class Checks:
    """Runs checks, printing and counting the results."""

    def __init__(self):
        self.failures = 0

    def expect(self, label, call, expected):
        """Check what `call` returns: equal to `expected` or, if that is a function, accepted by it."""
        try:
            answer = call()
        except Exception as error:
            self.report(label, False, describe_error(error))
            return None
        passed = expected(answer) if callable(expected) else answer == expected
        self.report(label, passed, f"got {answer!r}"[:1000])
        return answer

    def expect_error(self, label, call, error_type):
        """Check that `call` raises `error_type`."""
        try:
            answer = call()
        except Exception as error:
            status = getattr(getattr(error, "response", None), "status_code", None)
            self.report(f"{label} ({status})" if status else label, type(error) is error_type, describe_error(error))
        else:
            self.report(label, False, f"no error; got {answer!r}"[:1000])

    def report(self, label, passed, details):
        print(f"{'PASS' if passed else 'FAIL'}  {label}")
        if not passed:
            self.failures += 1
            print(f"      {details}")


def describe_error(error):
    body = getattr(getattr(error, "response", None), "text", "")
    return f"raised {error!r} {body[:1000]}".rstrip()


def same_names(expected):
    """Accepts these usernames in any order or case."""
    return lambda names: sorted(str(name).lower() for name in names) == sorted(name.lower() for name in expected)


def check_users(checks, client, member):
    checks.expect("user_exists: a real user", lambda: client.user_exists(member), True)
    checks.expect("user_exists: an unknown user is False", lambda: client.user_exists(NO_SUCH_PERSON), False)
    checks.expect(
        "get_users_by_username: a list with the username",
        lambda: client.get_users_by_username([member]),
        lambda users: isinstance(users, list) and same_names([member])(users),
    )
    checks.expect_error(
        "get_users_by_username: an unknown user raises ValueError",
        lambda: client.get_users_by_username([member, NO_SUCH_PERSON]),
        ValueError,
    )
    checks.expect_error(
        "get_users_by_username: a repeated user raises ValueError",
        lambda: client.get_users_by_username([member, member]),
        ValueError,
    )
    checks.expect(
        "get_groups_for_member: a dict of results",
        lambda: client.get_groups_for_member(member),
        lambda answer: isinstance(answer["results"], list),
    )
    checks.expect_error(
        "get_groups_for_member: an unknown user raises HTTPError",
        lambda: client.get_groups_for_member(NO_SUCH_PERSON),
        requests.HTTPError,
    )


def check_missing_group(checks, client, member):
    checks.expect("group_exists: an unknown group is False", lambda: client.group_exists(NO_SUCH_GROUP), False)
    checks.expect(
        "get_group: an unknown group has no groupResults",
        lambda: client.get_group(NO_SUCH_GROUP),
        lambda answer: "groupResults" not in answer,
    )
    checks.expect_error(
        "get_group_id: an unknown group raises GroupNotFoundError",
        lambda: client.get_group_id(NO_SUCH_GROUP),
        GroupNotFoundError,
    )
    checks.expect_error(
        "is_user_in_group: an unknown group raises GroupNotFoundError",
        lambda: client.is_user_in_group(NO_SUCH_GROUP, member),
        GroupNotFoundError,
    )
    checks.expect_error(
        "get_group_members: an unknown group raises GroupNotFoundError",
        lambda: client.get_group_members(NO_SUCH_GROUP),
        GroupNotFoundError,
    )


def check_group_list(checks, client):
    checks.expect(
        "get_groups: a page of names",
        lambda: client.get_groups(page_size=2),
        lambda names: isinstance(names, list) and 0 < len(names) <= 2 and all(isinstance(i, str) for i in names),
    )
    checks.expect(
        "get_groups: details gives dicts",
        lambda: client.get_groups(page_size=2, details=True),
        lambda groups: 0 < len(groups) <= 2 and all(i["name"].startswith(f"{client.stem}:") for i in groups),
    )
    checks.expect(
        "get_groups: a page past the end is an empty list",
        lambda: client.get_groups(page_number=100000, page_size=100),
        [],
    )


def check_group(checks, client, group):
    """Checks on a real group with people in it. Changes nothing."""
    checks.expect("group_exists: a real group", lambda: client.group_exists(group), True)
    checks.expect(
        "get_group: the group is in groupResults",
        lambda: client.get_group(group),
        lambda answer: [i["name"] for i in answer["groupResults"]] == [client.get_qualified_groupname(group)],
    )
    checks.expect("get_group_id: a uuid", lambda: client.get_group_id(group), lambda uuid: isinstance(uuid, str))
    members = checks.expect(
        "get_group_members: subject IDs to usernames, at least one of them known",
        lambda: client.get_group_members(group),
        lambda answer: isinstance(answer, dict) and any(answer.values()),
    )
    person = next(((pk, name) for pk, name in (members or {}).items() if name), None)
    if person is None:
        return
    subject_id, username = person
    checks.expect(
        "get_users_by_id: a member's subject ID gives their username",
        lambda: client.get_users_by_id([subject_id]),
        {subject_id: username},
    )
    checks.expect("is_user_in_group: a member", lambda: client.is_user_in_group(group, username), True)
    checks.expect(
        "is_user_in_group: an unknown user is False", lambda: client.is_user_in_group(group, NO_SUCH_PERSON), False
    )
    checks.expect(
        "get_groups_for_member: includes the group",
        lambda: client.get_groups_for_member(username),
        lambda answer: client.get_qualified_groupname(group) in [i["name"] for i in answer["results"][0]["wsGroups"]],
    )


def check_token_renewal(checks, client):
    client.token = "not-a-valid-token"
    checks.expect("a refused token is renewed", lambda: client.group_exists(NO_SUCH_GROUP), False)


def check_writes(checks, client, member, group):
    """Create two throwaway groups, change their members and delete them. CHANGES GROUPER."""
    nested = f"{group}_nested"
    for name in (group, nested):
        if client.group_exists(name):
            raise SystemExit(f"{client.get_qualified_groupname(name)} already exists; nothing changed. Use another name.")
    try:
        for name in (group, nested):
            checks.expect(f"create_group: {name}", lambda name=name: client.create_group(name), True)
        checks.expect("create_group: an existing group is True", lambda: client.create_group(group), True)
        checks.expect("group_exists: the new group", lambda: client.group_exists(group), True)
        checks.expect("get_group_members: an empty group is {}", lambda: client.get_group_members(group), {})
        check_direct_member(checks, client, member, group)
        check_nested_member(checks, client, member, group, nested)
    finally:
        for name in (group, nested):
            delete_throwaway_group(checks, client, name)


def check_direct_member(checks, client, member, group):
    def add(*usernames):
        return client.add_members_to_group(group, list(usernames))

    def remove(*usernames):
        return client.remove_members_from_group(group, list(usernames))

    checks.expect_error(
        "add_members_to_group: an unknown user raises HTTPError", lambda: add(NO_SUCH_PERSON, member), requests.HTTPError
    )
    checks.expect(
        "is_user_in_group: but the real user with them was added", lambda: client.is_user_in_group(group, member), True
    )
    checks.expect("remove_members_from_group: that user", lambda: remove(member), {member: True})
    checks.expect("add_members_to_group: a user", lambda: add(member), {member: True})
    checks.expect("is_user_in_group: they are a member", lambda: client.is_user_in_group(group, member), True)
    checks.expect("add_members_to_group: again is True", lambda: add(member), {member: True})
    checks.expect(
        "get_group_members: them alone",
        lambda: client.get_group_members(group),
        lambda members: same_names([member])(members.values()),
    )
    checks.expect("remove_members_from_group: the user", lambda: remove(member), {member: True})
    checks.expect("is_user_in_group: no longer a member", lambda: client.is_user_in_group(group, member), False)
    checks.expect("remove_members_from_group: again is True", lambda: remove(member), {member: True})
    checks.expect(
        "remove_members_from_group: an unknown user is True", lambda: remove(NO_SUCH_PERSON), {NO_SUCH_PERSON: True}
    )
    for method in (client.add_members_to_group, client.remove_members_from_group):
        checks.expect_error(
            f"{method.__name__}: an unknown group raises HTTPError",
            lambda method=method: method(NO_SUCH_GROUP, [member]),
            requests.HTTPError,
        )


def check_nested_member(checks, client, member, group, nested):
    """Someone who is a member only through another group."""
    nested_name = client.get_qualified_groupname(nested)
    checks.expect("nested: add the user", lambda: client.add_members_to_group(nested, [member]), {member: True})
    checks.expect(
        "nested: add the nested group", lambda: client.add_members_to_group(group, [nested_name]), {nested_name: True}
    )
    checks.expect("nested: is_user_in_group is True", lambda: client.is_user_in_group(group, member), True)
    checks.expect(
        "nested: get_group_members has the user, and the group itself as None",
        lambda: client.get_group_members(group),
        lambda members: sorted(str(name).lower() for name in members.values()) == sorted([member.lower(), "none"]),
    )
    checks.expect(
        "nested: removing the user reports success", lambda: client.remove_members_from_group(group, [member]), {member: True}
    )
    checks.expect("nested: but they are still a member", lambda: client.is_user_in_group(group, member), True)


def delete_throwaway_group(checks, client, name):
    checks.expect(f"delete_group: {name}", lambda: client.delete_group(name), True)
    if checks.expect(f"group_exists: {name} is gone", lambda: client.group_exists(name), False) is not False:
        print(f"      DELETE BY HAND: {client.get_qualified_groupname(name)}")


def run_probe(client, member, group=None, write_group=None):
    """Run the checks and return the number that failed. Changes Grouper only if given a `write_group`."""
    checks = Checks()
    check_users(checks, client, member)
    check_missing_group(checks, client, member)
    check_group_list(checks, client)
    if group:
        check_group(checks, client, group)
    check_token_renewal(checks, client)
    if write_group:
        check_writes(checks, client, member, write_group)
        checks.expect("delete_group: a missing group is True", lambda: client.delete_group(write_group), True)
    print(f"\n{checks.failures} failed" if checks.failures else "\nAll passed")
    return checks.failures


def main():
    parser = argparse.ArgumentParser(
        prog="python -m grouper_client.probe",
        description="Check the client against a real Grouper. Read-only without --write.",
    )
    parser.add_argument("--member", required=True, help="a real username to look up; --write also adds them to its own new groups and removes them")
    parser.add_argument("--group", help="an existing group with people in it, without the stem, to look up; never changed")
    parser.add_argument("--write", metavar="NEW_GROUP", help="CHANGES GROUPER: create, use and delete NEW_GROUP and NEW_GROUP_nested; neither may exist yet")
    args = parser.parse_args()
    client = GrouperClient()
    print(f"{client.url}, stem {client.stem}\n")
    sys.exit(1 if run_probe(client, args.member, args.group, args.write) else 0)


if __name__ == "__main__":
    main()
