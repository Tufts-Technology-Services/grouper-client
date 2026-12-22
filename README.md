# grouper-client
This package provides a client for interacting with the Grouper API. It allows for 
managing groups, users, and memberships within a Grouper environment. The client 
supports operations such as retrieving groups, checking group or user existence, 
managing group memberships, and creating or deleting groups.

The client uses JWT tokens for authentication and requires configuration
parameters such as the Grouper API URL, entity ID, and private key path.

## Prerequisites
Python 3.9 or later.

You will need to have the following information to use the GrouperClient:
- Grouper API URL
- Entity ID
- private key for JWT token generation
- Stem (folder) that holds the groups you will manage

The API URL comes from your Grouper administrator. You can create the entity ID and key yourself, as below,
if your Grouper allows it.

### Creating the key
The client signs in as a Grouper *local entity*, with a key that Grouper generates. Grouper's documentation
has the full steps:
[Grouper web services - authentication - self-service JWT](https://spaces.at.internet2.edu/spaces/Grouper/pages/207650892/Grouper+web+services+-+authentication+-+self-service+JWT).
In short:

1. In the Grouper UI, create a local entity for your application, or open one you have ADMIN on. Your
   Grouper may limit who can manage keys.
2. Open its **WS JWT key** page and choose **Create and download key**. You can limit the networks the key
   works from and set an expiration date.
3. Make a file that only you can read:
   ```bash
   umask 077
   touch grouper-key.txt
   ```
   Paste the **Private key** into it with a text editor. Grouper shows the key only once. Don't paste it into the
   terminal, which can cut off long lines.
4. Convert the file, in the same shell so that the new file is private too. Grouper shows the key as bare text,
   which the client can't read as it is:
   ```bash
   tr -d '[:space:]' < grouper-key.txt | openssl base64 -d -A | openssl pkey -inform DER -out grouper.key
   ```
   Set `GROUPER_KEY_PATH` to the path of `grouper.key`, and delete `grouper-key.txt`.
5. Find the **Sample authorization header** on the same page. Set `GROUPER_ENTITY_ID` to the part between
   `jwtUser_` and `_jwt`.
6. Give the local entity the privileges it needs on your stem. A new one has none of its own.

Keep the key out of version control. You don't need to create any tokens: the client signs them itself.

### If your key can't be parsed
`InvalidKeyError: Could not parse the provided public key` (it says "public", but means your private key)
usually means that the key file has no label lines, or the wrong ones.

- If the file is the bare text from Grouper, convert it as in step 4.
- If its first and last lines include the word `RSA`, someone may have added the wrong label. Keys from
  Grouper are in PKCS#8 format, and that label is for PKCS#1, which `cryptography` 45 and later don't accept
  for them. Make a copy of the file, remove `RSA` and the space after it from both lines, and point
  `GROUPER_KEY_PATH` at the copy. Leave the dashes and everything else as they are.

## Installation

You can install the package using pip:
```bash
pip install "grouper-client@git+https://github.com/Tufts-Technology-Services/grouper-client.git@v1.0.0"
```

## Usage
To use the GrouperClient, you can set the following environment variables, or provide these values 
directly when instantiating the client. The variables are read when `grouper_client` is imported,
so set them before importing it. All four values are required.
- `GROUPER_API_URL`: The base URL of the Grouper API.
- `GROUPER_ENTITY_ID`: The entity ID for JWT authentication.
- `GROUPER_KEY_PATH`: The file path to the private key used for signing JWT tokens.
- `GROUPER_HPC_STEM`: The stem for group operations.

These environment variables are optional, and are also read at import:
- `GROUPER_VERIFY_CERTS`: Whether to verify TLS certificates (default `true`).
- `GROUPER_CONNECT_TIMEOUT`: Seconds to wait for a connection (default `10`).
- `GROUPER_READ_TIMEOUT`: Seconds to wait for a response (default `60`).
- `GROUPER_RETRIES`: How many times to retry after a timeout, or a 401 or 403 response (default `3`).

Example with environment variables set:
```python
from grouper_client import GrouperClient
client = GrouperClient()
```

Example with parameters provided directly:
```python
from grouper_client import GrouperClient
client = GrouperClient(
    base_url='https://grouper.example.com/grouper-ws/servicesRest/json/2.4.000/',
    entity_id='your-entity-id',
    key_path='/path/to/your/private/key.pem',
    stem='YOUR_BASE:app:APPNAME'
)
```

Example of managing a group:
```python
client.create_group('lab_grp')                                   # True
client.add_members_to_group('lab_grp', ['edover02', 'nosuch01'])  # {'in_group': ['edover02'], 'not_found': ['nosuch01']}
client.is_user_in_group('lab_grp', 'edover02')                   # True
client.get_group_members('lab_grp')                              # ['edover02']
client.get_groups_for_member('edover02')                         # ['lab_grp']
```

### Names and IDs
Grouper's terms can look like Unix or Active Directory ones but mean something else. This client uses these.
The last column is where to find the same value in AD at Tufts.

| Term | What it is | Example | In AD |
|---|---|---|---|
| `username` | A person's login name. At Tufts, their UTLN. | `edover02` | `sAMAccountName` |
| `subject_id` | Grouper's fixed identifier for a person. At Tufts, their trunk ID. | `1B3D5F7A9C2E4A6C8E0B2D4F6A8C0E2D` | `employeeNumber` and `tuftsEduTRUNK` |
| `group_name`, or `name` in results | A group's name without the stem, or its full name if it isn't directly under the stem | `lab_grp` | `sAMAccountName`, for groups that Grouper sends to AD |
| `group_id` | Grouper's uuid for a group. No method takes it. | `e0d1c2b3a4958677685940a3b2c1d0e9` | Not in AD, as far as we can tell. Find the group by name. |
| stem | The Grouper folder that holds your groups | `YOUR_BASE:app:APPNAME` | – |
| entity ID | What identifies your application when it signs in to Grouper | The part between `jwtUser_` and `_jwt` in [Creating the key](#creating-the-key) | – |

Methods take usernames and group names. Only `api.get_users_by_id` takes subject IDs.

Some that are easy to mix up:
- Grouper keeps the username in an attribute called `uid`. That isn't the numeric Unix UID, which is
  `uidNumber` in AD.
- Subject IDs and group IDs look like AD's `objectGUID`, but are different values.
- A group ID isn't the Unix GID, which is `gidNumber` in AD.
- Grouper also has a "member ID" for each person, which isn't their subject ID. No method takes one, and as
  far as we can tell it isn't in AD.

### Group names
Give a group directly under your stem by its short name, `lab_grp`; the client puts the stem in front. Give one
anywhere else by its full name, such as `YOUR_BASE:app:OTHERAPP:lab_grp` or `YOUR_BASE:app:APPNAME:folder:lab_grp`.
A name with a colon is taken as a full name.

Methods return names in the same form, so you can pass them back in. Use `full_names=True` to get the full name
of every group.

You can look up groups anywhere your entity is allowed to, but the client only changes groups under your stem.
Changing any other raises `OutOfScopeError` before anything is sent to Grouper. To allow more, give a higher stem as
the scope:
```python
client = GrouperClient(scope='YOUR_BASE:app')
```
This is to catch mistakes. What your entity can really change is decided by its privileges in Grouper.

### Methods

Groups
- `group_exists(group_name)`: Returns `True` or `False`.
- `create_group(group_name)`: Returns `True` if the group was created or already existed.
- `delete_group(group_name)`: Returns `True` if the group was deleted or didn't exist.

Members
- `get_group_members(group_name, details=False)`: Returns a list of usernames, including people who are in the
  group through a nested group (a group that is a member of it). With `details=True`, returns a list of dicts
  instead. These include the nested groups themselves, which have no username:
  ```python
  [{'username': 'edover02', 'subject_id': '1B3D5F7A9C2E4A6C8E0B2D4F6A8C0E2D'},
   {'username': None, 'subject_id': 'e0d1c2b3a4958677685940a3b2c1d0e9'}]
  ```
- `is_user_in_group(group_name, username)`: Returns whether a user is in the group, directly or through a
  nested group. It is `False` for a user who doesn't exist.
- `get_nested_groups(group_name, username=None, full_names=False)`: Returns a list of the names of the groups nested
  in a group, at any level. With a `username`, returns only the nested groups that person is directly in. It is quick
  even for a group with thousands of people. Groups that your entity can't see may be missing.
- `add_members_to_group(group_name, usernames)`: Adds people, keeping the existing members. Returns a dict of
  two lists:
  - `in_group`: they are in the group now, whether or not they were before.
  - `not_found`: there is no such user. The others are still added.
- `remove_members_from_group(group_name, usernames)`: Removes people. Returns a dict of three lists:
  - `not_in_group`: they aren't in the group now, whether or not they were before.
  - `in_nested_group`: they are still in the group, through a nested group. Remove them from that group instead:
    ```python
    for nested in client.get_nested_groups('lab_grp', 'edover02'):
        client.remove_members_from_group(nested, ['edover02'])
    ```
    Your entity needs READ on the group as well as UPDATE. Without it, Grouper doesn't say that they are still
    in the group, and they are listed in `not_in_group`.
  - `not_found`: there is no such user.

Users
- `user_exists(username)`: Returns `True` or `False`. Raises `GrouperError` if Grouper can't tell, such as when
  the username matches more than one person.
- `get_groups_for_member(username, everywhere=False, details=False, full_names=False)`: Returns a list of the names of the groups
  a user is in, directly or through nested groups. Only groups under your stem are included, unless you use
  `everywhere=True`. With `details=True`, returns a list of dicts instead:
  ```python
  [{'name': 'lab_grp', 'full_name': 'YOUR_BASE:app:APPNAME:lab_grp', 'group_id': 'e0d1c2b3a4958677685940a3b2c1d0e9'}]
  ```

### Errors
- `GroupNotFoundError`: the group doesn't exist. Raised by every method that looks up a group, except
  `group_exists`, `create_group` and `delete_group`.
- `UserNotFoundError`: the user doesn't exist. Raised by `get_groups_for_member` and `api.get_users_by_id`. Its
  `users` lists who wasn't found.
- `OutOfScopeError`: the change was to a group outside the client's scope, so it wasn't sent.
- `GrouperError`: Grouper answered, but couldn't do what was asked for another reason. The three above are kinds
  of `GrouperError`, so catching it catches them all.
- `requests.HTTPError`: Grouper answered with any other HTTP error, such as when your entity lacks a privilege.
- Other `requests` exceptions, such as `Timeout` and `ConnectionError`: there was no answer. These and
  `HTTPError` are kinds of `requests.RequestException`.

If adding or removing several people raises an error other than `GroupNotFoundError` or `OutOfScopeError`,
some of them may have been changed. It is safe to try again.

```python
from grouper_client import GroupNotFoundError

try:
    client.add_members_to_group('no_such_group', ['edover02'])
except GroupNotFoundError as error:
    print(error)  # Group not found in Grouper: YOUR_BASE:app:APPNAME:no_such_group
```

### Lower-level methods
`client.api` has less common lookups:
- `api.get_groups(page_number=1, page_size=10000, stem=None, details=False, full_names=False)`: Lists the
  groups at any depth under a stem, one page at a time. Returns a list of names, or of Grouper's own dicts with `details=True`.
- `api.get_group(group_name)`: Returns Grouper's own dict for a group.
- `api.get_group_id(group_name)`: Returns the group ID.
- `api.get_users_by_id(subject_ids)`: Returns a dict of subject ID to username. Raises `UserNotFoundError` if
  any of the IDs are unknown.
- `api.get_qualified_groupname(group_name)`: Returns the group's full name.

It also has the requests that the methods above are built on; see `grouper_client/api.py`.
[docs/grouper-requests.md](docs/grouper-requests.md) shows each of them as it is sent, with HTTP verb, URL and
JSON, and what Grouper answers.

### Things to know
- Usernames and subject IDs are sent in the request body, never in the URL, so they don't end up in access logs.
  Keep it this way if you add requests: some of Grouper's "lite" ones have the person in the URL. Group names can
  be in the URL, as in `is_user_in_group`.
- Usernames are read from the subject attribute `uid`, so your Grouper has to return it. Without it,
  `get_group_members` leaves people out, or gives `None` for their username with `details=True`. To use
  another attribute, change `USERNAME_ATTRIBUTE` in `grouper_client/api.py`.
- Grouper calls anything that can be in a group, person or not, a *subject*. The subject ID of a nested group
  is its group ID.
- To nest a group in another, give `add_members_to_group` its full name, stem included, as if it were a username.
- The client was last checked against Grouper 6.6.0. Other versions may answer differently.

### Upgrading from 0.2 or earlier
Version 1.0 changes what most methods return:
- `get_group_members` returns a list of usernames, not a dict of subject ID to username.
- `get_groups_for_member` returns a list of names, not Grouper's own answer, and leaves out groups outside the
  stem unless you use `everywhere=True`.
- `add_members_to_group` and `remove_members_from_group` return the lists described above, not a dict of
  username to `True` or `False`.
- A group name with a colon is a full name. Before, the stem was put in front of it too. `create_group`,
  `delete_group`, `add_members_to_group` and `remove_members_from_group` only work under your stem, unless you give the
  client another `scope`.
- `api.get_groups` gives groups in folders under the stem by their full names, not only the last part.
- A missing group raises `GroupNotFoundError` instead of `requests.HTTPError`. `user_exists` returns `False` for
  an unknown user.
- `get_groups`, `get_group`, `get_group_id`, `get_users_by_id` and `get_qualified_groupname` are under
  `client.api`. `get_group` returns the group itself, and `get_users_by_id` a dict.
- The `member_username`, `member_usernames` and `member_ids` arguments are now `username`, `usernames` and
  `subject_ids`.
- `get_users_by_username`, `extract_username`, `read_username` and `member_outcomes` are gone.

## Checking it against your Grouper
The package includes a probe that checks that the client behaves as described here with your Grouper. Set
the environment variables above first. It is read-only unless you give it `--write`:
```bash
python -m grouper_client.probe --member jdoe01 --group lab_grp
```
- `--member` is the username of a real person to look up. They needn't be in the group.
- `--group` is an existing group with people in it. It is only read, never changed. Leave it out to skip
  the checks that need one.

With `--write NEW_GROUP` it also creates two throwaway groups, `NEW_GROUP` and `NEW_GROUP_nested`, adds and
removes the `--member` person, and deletes both groups. It stops if either already exists. See the top of
`grouper_client/probe.py` for details.

It also prints your Grouper's version. With `--record FILE` it writes a Markdown page of the requests it sent and
the answers it got: HTTP verb, URL, JSON and status. Names and IDs in it are replaced by made-up ones, but look it
over before you publish it. [docs/grouper-requests.md](docs/grouper-requests.md) was made this way.

## License
MIT. See [LICENSE](LICENSE).
