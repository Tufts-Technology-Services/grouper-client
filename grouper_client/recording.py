"""
Records what a client and Grouper send each other, for documentation and bug reports. Used by probe.py.

Nothing real is written. Names and IDs are replaced by made-up ones, the same one each time, and any field that
isn't known to be harmless is hidden.
"""

import json
import re
from urllib.parse import quote, unquote, urlsplit

import requests

from grouper_client.api import GROUP_SOURCE, USERNAME_ATTRIBUTE

FAKE_STEM = "YOUR_BASE:app:APPNAME"
KEEP_ITEMS = 2
KEEP_CHARACTERS = 600

# fields whose values say nothing about people, groups or the application
HARMLESS = set(
    """
    ascending enabled hasComposite includeGroupDetail includeSubjectDetail isCompositeFactor memberFilter millis
    pageNumber pageSize queryFilterType replaceAllExisting resultCode resultCode2 serverVersion sortString sourceId
    sourceIds stemNameScope subjectAttributeNames success success2 typeOfGroup typeOfGroups
    """.split()
)
ID_FIELDS = {"id", "uuid", "memberId", "subjectId", "createSubjectId", "modifySubjectId", "idIndex"}
GROUP_FIELDS = {"groupName", "name", "displayName", "extension", "displayExtension"}
USER_FIELDS = {"identifierLookup", "subjectIdentifier"}
MESSAGE_FIELDS = {"resultMessage", "resultMessage2"}

INTRODUCTION = """\
# What is sent to Grouper, and what it answers

Recorded from Grouper {version} by `python -m grouper_client.probe --record`, which can make this page again. It has
one example of each kind of answer, under the check that first got it.

- `{{GROUPER_API_URL}}` is the base URL, which ends in the version of the web service. It was `{service}` here.
- Every request has these headers:
  ```
  Accept: application/json
  Content-Type: application/json
  Authorization: Bearer jwtUser_<entity ID>_<signed JWT>
  ```
- Names, IDs and times are made up. Fields shown as `<field>` had a value that is left out.
- Lists are cut to {items} items and messages to {characters} characters. The rest is as it was sent.
"""


class Recorder:
    """
    Records the requests that a GrouperAPI sends from now on.

    Attributes:
        - label (str): What the next requests are for. They aren't recorded while it is None.
        - version (str): The version Grouper gave in its latest answer, or None.
    """

    def __init__(self, api, known_names):
        """
        :param known_names: A dict of usernames and group names, without the stem, to what to call them.
        """
        self.api = api
        self.label = None
        self.version = None
        self.exchanges = []
        self.fakes = Fakes(api, known_names)
        self._send = api._send
        api._send = self._send_and_record

    def _send_and_record(self, http_method, endpoint, **kwargs):
        try:
            response = self._send(http_method, endpoint, **kwargs)
        except requests.HTTPError as error:
            self._record(http_method, endpoint, kwargs.get("json"), error.response)
            raise
        self._record(http_method, endpoint, kwargs.get("json"), response)
        return response

    def _record(self, http_method, endpoint, sent, response):
        try:
            received = response.json()
        except ValueError:
            received = None
        parts = received.values() if isinstance(received, dict) else []
        for part in parts:
            if isinstance(part, dict):
                self.version = (part.get("responseMetadata") or {}).get("serverVersion", self.version)
        if self.label is None:
            return
        kind = kind_of_exchange(sent, response.status_code, received)
        if kind not in [exchange["kind"] for exchange in self.exchanges]:
            self.exchanges.append(
                {
                    "kind": kind,
                    "label": self.label,
                    "address": f"{http_method} {{GROUPER_API_URL}}/{self.fakes.replace_in_path(endpoint)}",
                    "sent": sent,
                    "status": response.status_code,
                    "received": received,
                }
            )

    def as_markdown(self):
        """
        :return: A Markdown page of the recorded requests and answers, grouped by the kind of request.
        """
        for exchange in self.exchanges:
            self.fakes.learn(exchange["sent"])
            self.fakes.learn(exchange["received"])
        by_request = {}
        for exchange in self.exchanges:
            by_request.setdefault(next(iter(exchange["sent"])), []).append(exchange)
        service = urlsplit(self.api.url).path.strip("/").split("/")[-1]
        page = [
            INTRODUCTION.format(
                version=self.version or "(unknown version)", service=service, items=KEEP_ITEMS, characters=KEEP_CHARACTERS
            )
        ]
        for request, exchanges in by_request.items():
            page.append(f"\n## {request}\n")
            page += [self._as_section(exchange) for exchange in exchanges]
        return "\n".join(page)

    def _as_section(self, exchange):
        received = exchange["received"]
        answer = "Not JSON." if received is None else as_json_block(self.fakes.replace_in(received))
        return (
            f"### {self.fakes.replace_in_text(exchange['label'])}\n\n"
            f"```\n{exchange['address']}\n```\n"
            f"{as_json_block(self.fakes.replace_in(exchange['sent']))}\n\n"
            f"HTTP {exchange['status']}\n\n{answer}\n"
        )


class Fakes:
    """Made-up names for the real ones in Grouper's JSON."""

    def __init__(self, api, known_names):
        self.stem = api.stem
        self.names = {}
        self.counts = {}
        self._add(api.stem, FAKE_STEM)
        self._add(urlsplit(api.url).hostname, "grouper.example.com")
        for real, fake in known_names.items():
            self._add(real, fake)
            self._add(f"{api.stem}:{real}", f"{FAKE_STEM}:{fake}")

    def _add(self, real, fake):
        self.names.setdefault(str(real).lower(), fake)

    def _next(self, kind, first=1):
        self.counts[kind] = self.counts.get(kind, first - 1) + 1
        return self.counts[kind]

    def learn(self, value, attribute_names=()):
        """Make up names for everything in this JSON that needs one."""
        if isinstance(value, list):
            for item in value:
                self.learn(item, attribute_names)
        if not isinstance(value, dict):
            return
        attribute_names = value.get("subjectAttributeNames") or attribute_names
        if "extension" in value:
            self._learn_group(value["name"])
        for key in USER_FIELDS & value.keys():
            self._learn_user_or_group(value[key])
        if "groupName" in value:
            self._learn_group(value["groupName"])
        if "attributeValues" in value:
            attributes = dict(zip(attribute_names, value["attributeValues"]))
            if value.get("sourceId") == GROUP_SOURCE:
                self._learn_group(attributes.get("name"))
            elif attributes.get(USERNAME_ATTRIBUTE):
                self._learn_user_or_group(attributes[USERNAME_ATTRIBUTE])
        for key in ID_FIELDS & value.keys():
            self._learn_id(key, value[key])
        for part in value.values():
            self.learn(part, attribute_names)

    def _learn_group(self, full_name):
        if not full_name or full_name.lower() in self.names:
            return
        fake = f"other_grp{self._next('group')}"
        stem, _, name = full_name.rpartition(":")
        under_stem = f"{stem}:".startswith(f"{self.stem}:")
        self._add(full_name, f"{FAKE_STEM if under_stem else 'OTHER:STEM'}:{fake}")
        self._add(name, fake)

    def _learn_user_or_group(self, name):
        if ":" in name:
            self._learn_group(name)
        elif name.lower() not in self.names:
            self._add(name, f"jdoe{self._next('user', first=2):02}")

    def _learn_id(self, key, value):
        if value and str(value).lower() not in self.names:
            self._add(value, str(self._next("index", first=10001)) if key == "idIndex" else f"{self._next('id'):032}")

    def replace_in(self, value, key=None, in_group=False):
        """
        :param key: The field that has this value.
        :param in_group: Whether that is a field of a group.
        :return: A copy of this JSON with nothing real in it.
        """
        if isinstance(value, dict):
            return {k: self.replace_in(v, k, "extension" in value) for k, v in value.items()}
        if isinstance(value, list):
            kept = [self.replace_in(item, key) for item in value[:KEEP_ITEMS]]
            return kept + ([f"... {len(value) - KEEP_ITEMS} more"] if len(value) > KEEP_ITEMS else [])
        if key in HARMLESS or not isinstance(value, str) or not value:
            return value if key in HARMLESS or not value else f"<{key}>"
        if key in MESSAGE_FIELDS:
            text = self.replace_in_text(value.split("\n\tat ")[0])
            return text[:KEEP_CHARACTERS] + (" ..." if len(text) > KEEP_CHARACTERS or "\n\tat " in value else "")
        if value.lower() in self.names:
            return self.names[value.lower()]
        if key in ("createTime", "modifyTime"):
            return "2026/01/15 09:30:00.000"
        if key == "name" and not in_group:
            return "Jane Doe"
        return f"<{key}>"

    def replace_in_text(self, text):
        # the longest first, so that a full name is replaced before the stem at the start of it
        real_names = sorted(self.names, key=len, reverse=True)
        pattern = "|".join(re.escape(name) for name in real_names)
        return re.sub(rf"(?<!\w)(?:{pattern})(?!\w)", lambda found: self.names[found[0].lower()], text, flags=re.I)

    def replace_in_path(self, path):
        for part in path.split("/"):
            name = unquote(part)
            if ":" in name:
                self._learn_group(name)
        return "/".join(quote(self.names.get(unquote(part).lower(), part), safe="") for part in path.split("/"))


def as_json_block(value):
    return f"```json\n{json.dumps(value, indent=2, ensure_ascii=False)}\n```"


def kind_of_exchange(sent, status, received):
    """
    :return: What makes a request and its answer worth showing separately from others: the fields in them, down to
        those of each result, and the result codes. Not the values, nor whether a group has a description.
    """
    codes = sorted(set(re.findall(r'"resultCode2?": "(\w+)"', json.dumps(received))))
    return repr((fields_in(sent, 5), status, fields_in(received, 3), codes))


def fields_in(value, depth):
    if isinstance(value, list):
        return sorted({repr(fields_in(item, depth)) for item in value})
    if not isinstance(value, dict) or depth == 0:
        return None
    return sorted((key, repr(fields_in(item, depth - 1))) for key, item in value.items() if key != "description")
