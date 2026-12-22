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

    python -m grouper_client.probe --member jdoe01 --group lab_grp --record requests.md

--record writes a Markdown page of the requests sent and Grouper's answers: verb, URL, JSON and HTTP status. Names
and IDs in it are replaced by made-up ones. With --write it includes the requests that change groups. Look it over
before you publish it.

Prints a line per check, then Grouper's version, and exits with 1 if any failed. A check that fails prints what
Grouper answered, which can include people's names and usernames.
"""

import argparse
import sys
from pathlib import Path

from grouper_client import GrouperClient, GroupNotFoundError, OutOfScopeError, UserNotFoundError
from grouper_client.recording import Recorder

NO_SUCH_GROUP = "zz_grouper_probe_no_such_group"
NO_SUCH_PERSON = "zzprobe99"


class Checks:
    """Runs checks, printing and counting the results."""

    def __init__(self, recorder):
        self.recorder = recorder
        self.failures = 0

    def expect(self, label, call, expected):
        """Check what `call` returns: equal to `expected` or, if that is a function, accepted by it."""
        self.recorder.label = label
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
        self.recorder.label = label
        try:
            answer = call()
        except Exception as error:
            status = getattr(getattr(error, "response", None), "status_code", None)
            self.report(f"{label} ({status})" if status else label, type(error) is error_type, describe_error(error))
        else:
            self.report(label, False, f"no error; got {answer!r}"[:1000])

    def report(self, label, passed, details):
        self.recorder.label = None
        print(f"{'PASS' if passed else 'FAIL'}  {label}")
        if not passed:
            self.failures += 1
            print(f"      {details}")


def describe_error(error):
    body = getattr(getattr(error, "response", None), "text", "")
    return f"raised {error!r} {body[:1000]}".rstrip()


def ignoring_case(expected):
    """Accepts an answer that is equal but for the case of its text, since Grouper's usernames can differ in it."""

    def lower(value):
        if isinstance(value, dict):
            return {key: lower(item) for key, item in value.items()}
        if isinstance(value, list):
            return sorted((lower(item) for item in value), key=str)
        return value.lower() if isinstance(value, str) else value

    return lambda answer: lower(answer) == lower(expected)


def check_users(checks, client, member):
    checks.expect("user_exists: a real user", lambda: client.user_exists(member), True)
    checks.expect("user_exists: an unknown user is False", lambda: client.user_exists(NO_SUCH_PERSON), False)
    under_stem = checks.expect(
        "get_groups_for_member: a list of names",
        lambda: client.get_groups_for_member(member),
        lambda names: isinstance(names, list) and all(isinstance(name, str) for name in names),
    )
    checks.expect(
        "get_groups_for_member: only groups under the stem",
        lambda: client.get_groups_for_member(member, details=True),
        lambda groups: all(group["full_name"].startswith(f"{client.api.stem}:") for group in groups),
    )
    checks.expect(
        "get_groups_for_member: everywhere includes at least those",
        lambda: client.get_groups_for_member(member, everywhere=True),
        lambda names: set(under_stem or []) <= set(names),
    )
    checks.expect_error(
        "get_groups_for_member: an unknown user raises UserNotFoundError",
        lambda: client.get_groups_for_member(NO_SUCH_PERSON),
        UserNotFoundError,
    )
    checks.expect_error(
        "api.get_users_by_id: an unknown ID raises UserNotFoundError",
        lambda: client.api.get_users_by_id([NO_SUCH_PERSON]),
        UserNotFoundError,
    )


def check_missing_group(checks, client, member):
    checks.expect("group_exists: an unknown group is False", lambda: client.group_exists(NO_SUCH_GROUP), False)
    calls = {
        "get_group_members": lambda: client.get_group_members(NO_SUCH_GROUP),
        "get_nested_groups": lambda: client.get_nested_groups(NO_SUCH_GROUP),
        "is_user_in_group": lambda: client.is_user_in_group(NO_SUCH_GROUP, member),
        "api.get_group": lambda: client.api.get_group(NO_SUCH_GROUP),
        "api.get_group_id": lambda: client.api.get_group_id(NO_SUCH_GROUP),
    }
    for method, call in calls.items():
        checks.expect_error(f"{method}: an unknown group raises GroupNotFoundError", call, GroupNotFoundError)


def check_group_list(checks, client):
    checks.expect(
        "api.get_groups: a page of names",
        lambda: client.api.get_groups(page_size=2),
        lambda names: isinstance(names, list) and 0 < len(names) <= 2 and all(isinstance(i, str) for i in names),
    )
    checks.expect(
        "api.get_groups: details gives dicts",
        lambda: client.api.get_groups(page_size=2, details=True),
        lambda groups: 0 < len(groups) <= 2 and all(i["name"].startswith(f"{client.api.stem}:") for i in groups),
    )
    checks.expect(
        "api.get_groups: a page past the end is an empty list",
        lambda: client.api.get_groups(page_number=100000, page_size=100),
        [],
    )


def check_group(checks, client, group):
    """Checks on a real group with people in it. Changes nothing."""
    full_name = client.api.get_qualified_groupname(group)
    checks.expect("group_exists: a real group", lambda: client.group_exists(group), True)
    checks.expect("group_exists: by its full name", lambda: client.group_exists(full_name), True)
    checks.expect(
        "get_nested_groups: a list of names",
        lambda: client.get_nested_groups(group),
        lambda names: isinstance(names, list) and all(isinstance(name, str) for name in names),
    )
    checks.expect(
        "api.get_group: the group", lambda: client.api.get_group(group), lambda answer: answer["name"] == full_name
    )
    group_id = checks.expect(
        "api.get_group_id: a uuid", lambda: client.api.get_group_id(group), lambda uuid: isinstance(uuid, str)
    )
    members = checks.expect(
        "get_group_members: details, at least one of them with a username",
        lambda: client.get_group_members(group, details=True),
        lambda answer: any(member["username"] for member in answer),
    )
    people = [member for member in members or [] if member["username"]]
    if not people:
        return
    checks.expect(
        "get_group_members: the usernames alone",
        lambda: client.get_group_members(group),
        ignoring_case([person["username"] for person in people]),
    )
    username, subject_id = people[0]["username"], people[0]["subject_id"]
    checks.expect(
        "api.get_users_by_id: a member's subject ID gives their username",
        lambda: client.api.get_users_by_id([subject_id]),
        {subject_id: username},
    )
    checks.expect("is_user_in_group: a member", lambda: client.is_user_in_group(group, username), True)
    checks.expect(
        "is_user_in_group: an unknown user is False", lambda: client.is_user_in_group(group, NO_SUCH_PERSON), False
    )
    checks.expect(
        "get_groups_for_member: includes the group, with its ID",
        lambda: client.get_groups_for_member(username, details=True),
        lambda groups: (full_name, group_id) in [(i["full_name"], i["group_id"]) for i in groups],
    )


def check_token_renewal(checks, client):
    client.api.token = "not-a-valid-token"
    checks.expect("a refused token is renewed", lambda: client.group_exists(NO_SUCH_GROUP), False)


def check_writes(checks, client, member, group):
    """Create two throwaway groups, change their members and delete them. CHANGES GROUPER."""
    nested = f"{group}_nested"
    for name in (group, nested):
        if client.group_exists(name):
            full_name = client.api.get_qualified_groupname(name)
            raise SystemExit(f"{full_name} already exists; nothing changed. Use another name.")
    # refused by the client, so nothing is sent; and there is no such stem in case it isn't
    elsewhere = f"zz_grouper_probe_no_such_stem:{NO_SUCH_GROUP}"
    for method in (client.create_group, client.delete_group):
        label = f"{method.__name__}: a group outside the stem raises OutOfScopeError"
        checks.expect_error(label, lambda method=method: method(elsewhere), OutOfScopeError)
    try:
        for name in (group, nested):
            checks.expect(f"create_group: {name}", lambda name=name: client.create_group(name), True)
        checks.expect("create_group: an existing group is True", lambda: client.create_group(group), True)
        checks.expect("group_exists: the new group", lambda: client.group_exists(group), True)
        checks.expect("get_group_members: an empty group is []", lambda: client.get_group_members(group), [])
        check_direct_member(checks, client, member, group)
        check_nested_member(checks, client, member, group, nested)
    finally:
        for name in (group, nested):
            delete_throwaway_group(checks, client, name)


def in_group(*usernames, not_found=()):
    """Accepts this answer from add_members_to_group."""
    return ignoring_case({"in_group": list(usernames), "not_found": list(not_found)})


def not_in_group(*usernames, in_nested_group=(), not_found=()):
    """Accepts this answer from remove_members_from_group."""
    return ignoring_case(
        {"not_in_group": list(usernames), "in_nested_group": list(in_nested_group), "not_found": list(not_found)}
    )


def check_direct_member(checks, client, member, group):
    def add(*usernames):
        return client.add_members_to_group(group, list(usernames))

    def remove(*usernames):
        return client.remove_members_from_group(group, list(usernames))

    checks.expect("add_members_to_group: nobody", lambda: add(), in_group())
    checks.expect(
        "add_members_to_group: an unknown user is not_found, and the real one is added",
        lambda: add(NO_SUCH_PERSON, member),
        in_group(member, not_found=[NO_SUCH_PERSON]),
    )
    checks.expect("is_user_in_group: they are a member", lambda: client.is_user_in_group(group, member), True)
    checks.expect("add_members_to_group: an existing member is in_group", lambda: add(member), in_group(member))
    checks.expect(
        "add_members_to_group: only an unknown user", lambda: add(NO_SUCH_PERSON), in_group(not_found=[NO_SUCH_PERSON])
    )
    checks.expect("get_group_members: them alone", lambda: client.get_group_members(group), ignoring_case([member]))
    checks.expect(
        "remove_members_from_group: an unknown user is not_found, and the real one is removed",
        lambda: remove(NO_SUCH_PERSON, member),
        not_in_group(member, not_found=[NO_SUCH_PERSON]),
    )
    checks.expect("is_user_in_group: no longer a member", lambda: client.is_user_in_group(group, member), False)
    checks.expect(
        "remove_members_from_group: someone who isn't a member is not_in_group",
        lambda: remove(member),
        not_in_group(member),
    )
    checks.expect("add_members_to_group: one new user", lambda: add(member), in_group(member))
    checks.expect("remove_members_from_group: one user", lambda: remove(member), not_in_group(member))
    for method in (client.add_members_to_group, client.remove_members_from_group):
        for usernames in ([member], []):
            checks.expect_error(
                f"{method.__name__}: an unknown group raises GroupNotFoundError, with {len(usernames)} to change",
                lambda method=method, usernames=usernames: method(NO_SUCH_GROUP, usernames),
                GroupNotFoundError,
            )


def check_nested_member(checks, client, member, group, nested):
    """Someone who is a member through another group: at first only that way, then directly too."""
    nested_name = client.api.get_qualified_groupname(nested)
    checks.expect("nested: add the user", lambda: client.add_members_to_group(nested, [member]), in_group(member))
    checks.expect(
        "nested: add the nested group",
        lambda: client.add_members_to_group(group, [nested_name]),
        in_group(nested_name),
    )
    checks.expect("nested: is_user_in_group is True", lambda: client.is_user_in_group(group, member), True)
    checks.expect(
        "nested: get_group_members has only the user", lambda: client.get_group_members(group), ignoring_case([member])
    )
    checks.expect(
        "nested: its details have the group too, as None",
        lambda: [i["username"] for i in client.get_group_members(group, details=True)],
        ignoring_case([member, None]),
    )
    checks.expect(
        "nested: get_groups_for_member has both groups",
        lambda: client.get_groups_for_member(member, full_names=True),
        lambda names: {client.api.get_qualified_groupname(group), nested_name} <= set(names),
    )
    checks.expect(
        "nested: get_nested_groups has the nested group",
        lambda: client.get_nested_groups(group, full_names=True),
        [nested_name],
    )
    checks.expect(
        "nested: and has it as one the user is directly in",
        lambda: client.get_nested_groups(group, member, full_names=True),
        [nested_name],
    )
    checks.expect(
        "nested: removing the user reports in_nested_group",
        lambda: client.remove_members_from_group(group, [member]),
        not_in_group(in_nested_group=[member]),
    )
    checks.expect("nested: they are still a member", lambda: client.is_user_in_group(group, member), True)
    checks.expect(
        "nested: add the user directly too", lambda: client.add_members_to_group(group, [member]), in_group(member)
    )
    checks.expect(
        "nested: removing them again reports in_nested_group",
        lambda: client.remove_members_from_group(group, [member]),
        not_in_group(in_nested_group=[member]),
    )
    checks.expect(
        "nested: removing them from what get_nested_groups gives",
        lambda: [client.remove_members_from_group(i, [member]) for i in client.get_nested_groups(group, member)],
        lambda answers: len(answers) == 1 and not_in_group(member)(answers[0]),
    )
    checks.expect("nested: so they aren't a member", lambda: client.is_user_in_group(group, member), False)
    checks.expect(
        "nested: get_nested_groups no longer has any for them", lambda: client.get_nested_groups(group, member), []
    )
    checks.expect(
        "nested: remove the nested group",
        lambda: client.remove_members_from_group(group, [nested_name]),
        not_in_group(nested_name),
    )
    checks.expect("nested: so none are nested", lambda: client.get_nested_groups(group), [])


def delete_throwaway_group(checks, client, name):
    checks.expect(f"delete_group: {name}", lambda: client.delete_group(name), True)
    if checks.expect(f"group_exists: {name} is gone", lambda: client.group_exists(name), False) is not False:
        print(f"      DELETE BY HAND: {client.api.get_qualified_groupname(name)}")


def run_probe(client, member, group=None, write_group=None, record_to=None):
    """
    Run the checks and return the number that failed. Changes Grouper only if given a `write_group`.

    :param record_to: The Path of a file to write the requests and answers to.
    """
    made_up_names = {member: "jdoe01", NO_SUCH_PERSON: "nosuch01", NO_SUCH_GROUP: "no_such_group"}
    if group:
        made_up_names[group] = "lab_grp"
    if write_group:
        made_up_names.update({write_group: "new_grp", f"{write_group}_nested": "new_grp_nested"})
    recorder = Recorder(client.api, made_up_names)
    checks = Checks(recorder)
    try:
        check_users(checks, client, member)
        check_missing_group(checks, client, member)
        check_group_list(checks, client)
        if group:
            check_group(checks, client, group)
        check_token_renewal(checks, client)
        if write_group:
            check_writes(checks, client, member, write_group)
            checks.expect("delete_group: a missing group is True", lambda: client.delete_group(write_group), True)
    finally:
        if record_to:
            record_to.write_text(recorder.as_markdown(), encoding="utf-8")
    print(f"\nGrouper {recorder.version or 'did not give its version'}")
    print(f"{checks.failures} failed" if checks.failures else "All passed")
    return checks.failures


def main():
    parser = argparse.ArgumentParser(
        prog="python -m grouper_client.probe",
        description="Check the client against a real Grouper. Read-only without --write.",
    )
    parser.add_argument(
        "--member",
        required=True,
        help="a real username to look up; --write also adds them to its own new groups and removes them",
    )
    parser.add_argument(
        "--group", help="an existing group with people in it, without the stem, to look up; never changed"
    )
    parser.add_argument(
        "--write",
        metavar="NEW_GROUP",
        help="CHANGES GROUPER: create, use and delete NEW_GROUP and NEW_GROUP_nested; neither may exist yet",
    )
    parser.add_argument(
        "--record", metavar="FILE", type=Path, help="write the requests and Grouper's answers to a Markdown file"
    )
    args = parser.parse_args()
    client = GrouperClient()
    print(f"{client.api.url}, stem {client.api.stem}\n")
    sys.exit(1 if run_probe(client, args.member, args.group, args.write, args.record) else 0)


if __name__ == "__main__":
    main()
