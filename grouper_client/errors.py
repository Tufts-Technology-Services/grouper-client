"""The errors this client raises about groups and users. Failed requests raise requests' own exceptions."""


class GrouperError(Exception):
    """Something asked of Grouper couldn't be done or answered. The base of the other errors here."""


class GroupNotFoundError(GrouperError):
    """A group that doesn't exist in Grouper."""


class UserNotFoundError(GrouperError):
    """
    One or more users who don't exist in Grouper.

    Attributes:
        - users (list): The usernames or subject IDs that weren't found, as they were asked for.
    """

    def __init__(self, users):
        self.users = list(users)
        super().__init__(self.users)

    def __str__(self):
        return f"Not found in Grouper: {', '.join(self.users)}"


class OutOfScopeError(GrouperError):
    """A change to a group outside the client's scope. Nothing was sent to Grouper."""
