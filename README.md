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
3. Copy the **Private key** into a file, here `grouper-key.txt`. Grouper shows it only once.
4. Convert the file. Grouper shows the key as bare text, which the client can't read as it is:
   ```bash
   umask 077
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
pip install grouper-client@git+https://github.com/Tufts-Technology-Services/hpc-grouper-client.git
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
from grouper_client.grouper_client import GrouperClient
client = GrouperClient()
```

Example with parameters provided directly:
```python
from grouper_client.grouper_client import GrouperClient
client = GrouperClient(
    base_url='https://grouper.example.com/grouper-ws/servicesRest/json/2.4.000/',
    entity_id='your-entity-id',
    key_path='/path/to/your/private/key.pem',
    stem='YOUR_BASE:app:APPNAME'
)
```

Example of managing a group:
```python
client.create_group('lab_grp')
client.add_members_to_group('lab_grp', ['edover02', 'rtest01'])  # {'edover02': True, 'rtest01': True}
client.is_user_in_group('lab_grp', 'edover02')                   # True
client.get_group_members('lab_grp')                              # {'<subject id>': 'edover02', ...}
```

### Names and IDs
Grouper's terms can look like Unix or Active Directory ones but mean something else. This client uses these.
The last column is where to find the same value in AD at Tufts.

| Term | What it is | Example | In AD |
|---|---|---|---|
| `username` | A person's login name. At Tufts, their UTLN. | `edover02` | `sAMAccountName` |
| `subject_id` | Grouper's fixed identifier for a person. At Tufts, their trunk ID. | `1B3D5F7A9C2E4A6C8E0B2D4F6A8C0E2D` | `employeeNumber` and `tuftsEduTRUNK` |
| `group_name` | A group's name without the stem | `lab_grp` | `sAMAccountName`, for groups that Grouper sends to AD |
| group ID | Grouper's uuid for a group. `get_group_id` returns it; no method takes it. | `e0d1c2b3a4958677685940a3b2c1d0e9` | Not in AD, as far as we can tell. Find the group by name. |
| stem | The Grouper folder that holds your groups | `YOUR_BASE:app:APPNAME` | – |
| entity ID | What identifies your application when it signs in to Grouper | The part between `jwtUser_` and `_jwt` in [Creating the key](#creating-the-key) | – |

Almost every method takes usernames and group names. Only `get_users_by_id` takes subject IDs.

Some that are easy to mix up:
- Grouper keeps the username in an attribute called `uid`. That isn't the numeric Unix UID, which is
  `uidNumber` in AD.
- Subject IDs and group IDs look like AD's `objectGUID`, but are different values.
- A group ID isn't the Unix GID, which is `gidNumber` in AD.
- Grouper also has a "member ID" for each person, which isn't their subject ID. No method takes one, and as
  far as we can tell it isn't in AD.

### Things to know
- Give group names without the stem: `lab_grp`, not `YOUR_BASE:app:APPNAME:lab_grp`. The client puts
  the stem in front.
- Usernames are read from the subject attribute `uid`, so your Grouper has to return it. Without it,
  `get_group_members` and the `get_users_by_...` methods give `None` in place of usernames. To use
  another attribute, change `USERNAME_ATTRIBUTE` in `grouper_client/grouper_client.py`.
- Grouper calls anything that can be in a group, person or not, a *subject*. A group can be a member of
  another group. `get_group_members` then lists it by its group ID, with `None` for the username.
- Methods raise `requests.HTTPError` when Grouper answers with an HTTP error, and other `requests`
  exceptions, such as `Timeout` and `ConnectionError`, when they can't get an answer. All of them are
  kinds of `requests.RequestException`.
- A group or user that doesn't exist isn't always an error. Depending on the method, you get an
  `HTTPError`, a `ValueError`, or an ordinary result such as `False`. The list below says which.
- `GroupNotFoundError` is a kind of `ValueError`. Import it with `from grouper_client import GroupNotFoundError`.
- The tests' canned responses are based on Grouper 6.4. Other versions may answer differently.

### Methods:
Groups
- `get_groups(page_number=1, page_size=10000, stem=None, details=False)`: Lists the groups at any depth
  under a stem, one page at a time. Returns each group's extension (the last part of its name), or
  Grouper's full group dicts with `details=True`.
- `get_group(group_name)`: Looks up a group. Returns Grouper's `WsFindGroupsResults`; the group is in
  its `groupResults` list, which is left out if there is no such group.
- `get_group_id(group_name)`: Returns the group ID. An unknown group raises `GroupNotFoundError`.
- `group_exists(group_name)`: Returns whether a group exists.
- `create_group(group_name)`: Creates a group. Returns `True` if it was created or already existed.
- `delete_group(group_name)`: Deletes a group. Returns `True` if it was deleted or didn't exist.
- `get_qualified_groupname(group_name)`: Returns the group name with the stem in front.

Members
- `get_group_members(group_name)`: Returns a dict of subject ID to username, including people who are
  members through another group. An unknown group raises `GroupNotFoundError`.
- `is_user_in_group(group_name, username)`: Returns whether a user is a member, directly or through
  another group. An unknown user gives `False`; an unknown group raises
  `GroupNotFoundError`.
- `add_members_to_group(group_name, usernames)`: Adds members, keeping the existing ones. Returns
  a dict of username to `True` or `False`. An unknown group raises `HTTPError`. So does any unknown username,
  but **the others are still added**. To know who was added, add people one at a time or check
  `get_group_members` afterwards.
- `remove_members_from_group(group_name, usernames)`: Removes direct members. Returns a dict of
  username to `True` or `False`. It is also `True` for someone who wasn't a member or doesn't exist, and for
  someone who is still a member through another group. An unknown group raises `HTTPError`.
- `get_groups_for_member(username)`: Returns Grouper's `WsGetGroupsResults` for a user. The groups
  are in `['results'][0]['wsGroups']`, and can be anywhere in Grouper, not only under the stem. An unknown
  user raises `HTTPError`.

Users
- `user_exists(username)`: Returns whether a user exists in Grouper. Raises `ValueError` if the username
  matches more than one.
- `get_users_by_id(subject_ids)`: Returns a dict of subject ID to username. Raises `ValueError` if any ID
  isn't found or is repeated.
- `get_users_by_username(usernames)`: Returns a list of the usernames, as Grouper has them. Raises
  `ValueError` if any isn't found or is repeated.

Helpers for reading Grouper's responses (static methods)
- `read_username(attribute_values, attribute_names)`: Reads a username from a subject's `uid` attribute.
- `member_outcomes(results)`: Turns the results of adding or removing members into a dict of username to
  `True` or `False`.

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

## License
MIT. See [LICENSE](LICENSE).
