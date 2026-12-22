# What is sent to Grouper, and what it answers

Recorded from Grouper 6.6.0 by `python -m grouper_client.probe --record`, which can make this page again. It has
one example of each kind of answer, under the check that first got it.

- `{GROUPER_API_URL}` is the base URL, which ends in the version of the web service. It was `v5_14_000` here.
- Every request has these headers:
  ```
  Accept: application/json
  Content-Type: application/json
  Authorization: Bearer jwtUser_<entity ID>_<signed JWT>
  ```
- Names, IDs and times are made up. Fields shown as `<field>` had a value that is left out.
- Lists are cut to 2 items and messages to 600 characters. The rest is as it was sent.


## WsRestGetSubjectsRequest

### user_exists: a real user

```
POST {GROUPER_API_URL}/subjects
```
```json
{
  "WsRestGetSubjectsRequest": {
    "includeSubjectDetail": "F",
    "wsSubjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ],
    "subjectAttributeNames": [
      "uid"
    ]
  }
}
```

HTTP 200

```json
{
  "WsGetSubjectsResults": {
    "subjectAttributeNames": [
      "uid"
    ],
    "wsSubjects": [
      {
        "identifierLookup": "jdoe01",
        "resultCode": "SUCCESS",
        "success": "T",
        "id": "00000000000000000000000000000001",
        "name": "Jane Doe",
        "sourceId": "tuftsedutrunk_SubSourceID",
        "attributeValues": [
          "jdoe01"
        ]
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Queried 1 subjects",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "26",
      "serverVersion": "6.6.0"
    }
  }
}
```

### user_exists: an unknown user is False

```
POST {GROUPER_API_URL}/subjects
```
```json
{
  "WsRestGetSubjectsRequest": {
    "includeSubjectDetail": "F",
    "wsSubjectLookups": [
      {
        "subjectIdentifier": "nosuch01"
      }
    ],
    "subjectAttributeNames": [
      "uid"
    ]
  }
}
```

HTTP 200

```json
{
  "WsGetSubjectsResults": {
    "subjectAttributeNames": [
      "uid"
    ],
    "wsSubjects": [
      {
        "identifierLookup": "nosuch01",
        "resultCode": "SUBJECT_NOT_FOUND",
        "success": "F"
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Queried 1 subjects",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "68",
      "serverVersion": "6.6.0"
    }
  }
}
```

### api.get_users_by_id: an unknown ID raises UserNotFoundError

```
POST {GROUPER_API_URL}/subjects
```
```json
{
  "WsRestGetSubjectsRequest": {
    "includeSubjectDetail": "F",
    "wsSubjectLookups": [
      {
        "subjectId": "nosuch01"
      }
    ],
    "subjectAttributeNames": [
      "uid"
    ]
  }
}
```

HTTP 200

```json
{
  "WsGetSubjectsResults": {
    "subjectAttributeNames": [
      "uid"
    ],
    "wsSubjects": [
      {
        "resultCode": "SUBJECT_NOT_FOUND",
        "success": "F",
        "id": "nosuch01"
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Queried 1 subjects",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "6",
      "serverVersion": "6.6.0"
    }
  }
}
```

### api.get_users_by_id: a member's subject ID gives their username

```
POST {GROUPER_API_URL}/subjects
```
```json
{
  "WsRestGetSubjectsRequest": {
    "includeSubjectDetail": "F",
    "wsSubjectLookups": [
      {
        "subjectId": "00000000000000000000000000000043"
      }
    ],
    "subjectAttributeNames": [
      "uid"
    ]
  }
}
```

HTTP 200

```json
{
  "WsGetSubjectsResults": {
    "subjectAttributeNames": [
      "uid"
    ],
    "wsSubjects": [
      {
        "resultCode": "SUCCESS",
        "success": "T",
        "id": "00000000000000000000000000000043",
        "name": "Jane Doe",
        "sourceId": "tuftsedutrunk_SubSourceID",
        "attributeValues": [
          "jdoe02"
        ]
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Queried 1 subjects",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "1",
      "serverVersion": "6.6.0"
    }
  }
}
```


## WsRestGetGroupsRequest

### get_groups_for_member: a list of names

```
POST {GROUPER_API_URL}/subjects
```
```json
{
  "WsRestGetGroupsRequest": {
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ],
    "subjectAttributeNames": [
      "description"
    ]
  }
}
```

HTTP 201

```json
{
  "WsGetGroupsResults": {
    "results": [
      {
        "wsGroups": [
          {
            "extension": "other_grp1",
            "typeOfGroup": "group",
            "displayExtension": "other_grp1",
            "description": "<description>",
            "displayName": "OTHER:STEM:other_grp1",
            "name": "OTHER:STEM:other_grp1",
            "uuid": "00000000000000000000000000000002",
            "idIndex": "10001",
            "enabled": "T"
          },
          {
            "extension": "other_grp2",
            "typeOfGroup": "group",
            "displayExtension": "other_grp2",
            "description": "<description>",
            "displayName": "OTHER:STEM:other_grp2",
            "name": "OTHER:STEM:other_grp2",
            "uuid": "00000000000000000000000000000003",
            "idIndex": "10002",
            "enabled": "T"
          },
          "... 34 more"
        ],
        "resultMetadata": {
          "resultCode": "SUCCESS",
          "success": "T"
        },
        "wsSubject": {
          "identifierLookup": "jdoe01",
          "resultCode": "SUCCESS",
          "success": "T",
          "id": "00000000000000000000000000000001",
          "name": "Jane Doe",
          "sourceId": "tuftsedutrunk_SubSourceID",
          "attributeValues": [
            "<attributeValues>"
          ]
        }
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe01]\n\nmemberFilter: All, includeGroupDetail: false, actAsSubject: null\n, params: null\n fieldName1: null\n, scope: null, wsStemLookup: null\n, stemScope: null, enabled: null, pageSize: null, pageNumber: null, sortString: null, ascending: null\n, pointInTimeFrom: null, pointInTimeTo: null",
      "success": "T"
    },
    "subjectAttributeNames": [
      "description"
    ],
    "responseMetadata": {
      "millis": "65",
      "serverVersion": "6.6.0"
    }
  }
}
```

### get_groups_for_member: an unknown user raises UserNotFoundError

```
POST {GROUPER_API_URL}/subjects
```
```json
{
  "WsRestGetGroupsRequest": {
    "subjectLookups": [
      {
        "subjectIdentifier": "nosuch01"
      }
    ],
    "subjectAttributeNames": [
      "description"
    ]
  }
}
```

HTTP 500

```json
{
  "WsGetGroupsResults": {
    "results": [
      {
        "resultMetadata": {
          "resultCode": "SUBJECT_NOT_FOUND",
          "resultMessage": "Problem with subjectLookup, SUBJECT_NOT_FOUND, WsSubjectLookup[\n  cause=edu.internet2.middleware.subject.SubjectNotFoundException: subject not found: nosuch01,\n  subjectFindResult=SUBJECT_NOT_FOUND,subjectIdentifier=nosuch01],",
          "success": "F"
        },
        "wsSubject": {
          "id": "nosuch01"
        }
      }
    ],
    "resultMetadata": {
      "resultCode": "PROBLEM_RETRIEVING_GROUPS",
      "resultMessage": "There were 0 successes and 1 failures of groups retrieved for subjects.",
      "success": "F"
    },
    "subjectAttributeNames": [
      "description"
    ],
    "responseMetadata": {
      "millis": "68",
      "serverVersion": "6.6.0"
    }
  }
}
```

### nested: and has it as one the user is directly in

```
POST {GROUPER_API_URL}/subjects
```
```json
{
  "WsRestGetGroupsRequest": {
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ],
    "subjectAttributeNames": [
      "description"
    ],
    "memberFilter": "Immediate"
  }
}
```

HTTP 201

```json
{
  "WsGetGroupsResults": {
    "results": [
      {
        "wsGroups": [
          {
            "extension": "other_grp1",
            "typeOfGroup": "group",
            "displayExtension": "other_grp1",
            "description": "<description>",
            "displayName": "OTHER:STEM:other_grp1",
            "name": "OTHER:STEM:other_grp1",
            "uuid": "00000000000000000000000000000002",
            "idIndex": "10001",
            "enabled": "T"
          },
          {
            "extension": "other_grp2",
            "typeOfGroup": "group",
            "displayExtension": "other_grp2",
            "description": "<description>",
            "displayName": "OTHER:STEM:other_grp2",
            "name": "OTHER:STEM:other_grp2",
            "uuid": "00000000000000000000000000000003",
            "idIndex": "10002",
            "enabled": "T"
          },
          "... 34 more"
        ],
        "resultMetadata": {
          "resultCode": "SUCCESS",
          "success": "T"
        },
        "wsSubject": {
          "identifierLookup": "jdoe01",
          "resultCode": "SUCCESS",
          "success": "T",
          "id": "00000000000000000000000000000001",
          "name": "Jane Doe",
          "sourceId": "tuftsedutrunk_SubSourceID",
          "attributeValues": [
            "<attributeValues>"
          ]
        }
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe01]\n\nmemberFilter: Immediate, includeGroupDetail: false, actAsSubject: null\n, params: null\n fieldName1: null\n, scope: null, wsStemLookup: null\n, stemScope: null, enabled: null, pageSize: null, pageNumber: null, sortString: null, ascending: null\n, pointInTimeFrom: null, pointInTimeTo: null",
      "success": "T"
    },
    "subjectAttributeNames": [
      "description"
    ],
    "responseMetadata": {
      "millis": "8",
      "serverVersion": "6.6.0"
    }
  }
}
```


## WsRestFindGroupsRequest

### group_exists: an unknown group is False

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestFindGroupsRequest": {
    "wsQueryFilter": {
      "queryFilterType": "FIND_BY_GROUP_NAME_EXACT",
      "groupName": "YOUR_BASE:app:APPNAME:no_such_group"
    }
  }
}
```

HTTP 200

```json
{
  "WsFindGroupsResults": {
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsQueryFilter: WsQueryFilter[groupName=YOUR_BASE:app:APPNAME:no_such_group,queryFilterType=FIND_BY_GROUP_NAME_EXACT]\n, includeGroupDetail: false, actAsSubject: null, paramNames: \n, params: null\n, wsGroupLookups: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "2",
      "serverVersion": "6.6.0"
    }
  }
}
```

### api.get_groups: a page of names

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestFindGroupsRequest": {
    "wsQueryFilter": {
      "typeOfGroups": "group",
      "pageSize": 2,
      "pageNumber": 1,
      "sortString": "extension",
      "ascending": "T",
      "queryFilterType": "FIND_BY_STEM_NAME",
      "stemName": "YOUR_BASE:app:APPNAME",
      "stemNameScope": "ALL_IN_SUBTREE",
      "enabled": "T"
    },
    "includeGroupDetail": "F"
  }
}
```

HTTP 200

```json
{
  "WsFindGroupsResults": {
    "groupResults": [
      {
        "extension": "other_grp37",
        "typeOfGroup": "group",
        "displayExtension": "other_grp37",
        "displayName": "YOUR_BASE:app:APPNAME:other_grp37",
        "name": "YOUR_BASE:app:APPNAME:other_grp37",
        "uuid": "00000000000000000000000000000038",
        "idIndex": "10037",
        "enabled": "T"
      },
      {
        "extension": "other_grp38",
        "typeOfGroup": "group",
        "displayExtension": "other_grp38",
        "displayName": "YOUR_BASE:app:APPNAME:other_grp38",
        "name": "YOUR_BASE:app:APPNAME:other_grp38",
        "uuid": "00000000000000000000000000000039",
        "idIndex": "10038",
        "enabled": "T"
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsQueryFilter: WsQueryFilter[ascending=T,enabled=T,pageNumber=1,pageSize=2,queryFilterType=FIND_BY_STEM_NAME,sortString=extension,stemName=YOUR_BASE:app:APPNAME,stemNameScope=ALL_IN_SUBTREE,typeOfGroups=group]\n, includeGroupDetail: false, actAsSubject: null, paramNames: \n, params: null\n, wsGroupLookups: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "46",
      "serverVersion": "6.6.0"
    }
  }
}
```

### api.get_groups: details gives dicts

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestFindGroupsRequest": {
    "wsQueryFilter": {
      "typeOfGroups": "group",
      "pageSize": 2,
      "pageNumber": 1,
      "sortString": "extension",
      "ascending": "T",
      "queryFilterType": "FIND_BY_STEM_NAME",
      "stemName": "YOUR_BASE:app:APPNAME",
      "stemNameScope": "ALL_IN_SUBTREE",
      "enabled": "T"
    },
    "includeGroupDetail": "T"
  }
}
```

HTTP 200

```json
{
  "WsFindGroupsResults": {
    "groupResults": [
      {
        "extension": "other_grp37",
        "typeOfGroup": "group",
        "displayExtension": "other_grp37",
        "displayName": "YOUR_BASE:app:APPNAME:other_grp37",
        "name": "YOUR_BASE:app:APPNAME:other_grp37",
        "uuid": "00000000000000000000000000000038",
        "detail": {
          "hasComposite": "F",
          "typeNames": [],
          "createSubjectId": "00000000000000000000000000000040",
          "createTime": "2026/01/15 09:30:00.000",
          "isCompositeFactor": "F",
          "modifySubjectId": "00000000000000000000000000000040",
          "modifyTime": "2026/01/15 09:30:00.000"
        },
        "idIndex": "10037",
        "enabled": "T"
      },
      {
        "extension": "other_grp38",
        "typeOfGroup": "group",
        "displayExtension": "other_grp38",
        "displayName": "YOUR_BASE:app:APPNAME:other_grp38",
        "name": "YOUR_BASE:app:APPNAME:other_grp38",
        "uuid": "00000000000000000000000000000039",
        "detail": {
          "hasComposite": "F",
          "typeNames": [],
          "createSubjectId": "00000000000000000000000000000040",
          "createTime": "2026/01/15 09:30:00.000",
          "isCompositeFactor": "F",
          "modifySubjectId": "00000000000000000000000000000040",
          "modifyTime": "2026/01/15 09:30:00.000"
        },
        "idIndex": "10038",
        "enabled": "T"
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsQueryFilter: WsQueryFilter[ascending=T,enabled=T,pageNumber=1,pageSize=2,queryFilterType=FIND_BY_STEM_NAME,sortString=extension,stemName=YOUR_BASE:app:APPNAME,stemNameScope=ALL_IN_SUBTREE,typeOfGroups=group]\n, includeGroupDetail: true, actAsSubject: null, paramNames: \n, params: null\n, wsGroupLookups: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "62",
      "serverVersion": "6.6.0"
    }
  }
}
```

### api.get_groups: a page past the end is an empty list

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestFindGroupsRequest": {
    "wsQueryFilter": {
      "typeOfGroups": "group",
      "pageSize": 100,
      "pageNumber": 100000,
      "sortString": "extension",
      "ascending": "T",
      "queryFilterType": "FIND_BY_STEM_NAME",
      "stemName": "YOUR_BASE:app:APPNAME",
      "stemNameScope": "ALL_IN_SUBTREE",
      "enabled": "T"
    },
    "includeGroupDetail": "F"
  }
}
```

HTTP 200

```json
{
  "WsFindGroupsResults": {
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsQueryFilter: WsQueryFilter[ascending=T,enabled=T,pageNumber=100000,pageSize=100,queryFilterType=FIND_BY_STEM_NAME,sortString=extension,stemName=YOUR_BASE:app:APPNAME,stemNameScope=ALL_IN_SUBTREE,typeOfGroups=group]\n, includeGroupDetail: false, actAsSubject: null, paramNames: \n, params: null\n, wsGroupLookups: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "46",
      "serverVersion": "6.6.0"
    }
  }
}
```

### group_exists: a real group

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestFindGroupsRequest": {
    "wsQueryFilter": {
      "queryFilterType": "FIND_BY_GROUP_NAME_EXACT",
      "groupName": "YOUR_BASE:app:APPNAME:lab_grp"
    }
  }
}
```

HTTP 200

```json
{
  "WsFindGroupsResults": {
    "groupResults": [
      {
        "extension": "lab_grp",
        "typeOfGroup": "group",
        "displayExtension": "lab_grp",
        "displayName": "YOUR_BASE:app:APPNAME:lab_grp",
        "name": "YOUR_BASE:app:APPNAME:lab_grp",
        "uuid": "00000000000000000000000000000041",
        "idIndex": "10039",
        "enabled": "T"
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsQueryFilter: WsQueryFilter[groupName=YOUR_BASE:app:APPNAME:lab_grp,queryFilterType=FIND_BY_GROUP_NAME_EXACT]\n, includeGroupDetail: false, actAsSubject: null, paramNames: \n, params: null\n, wsGroupLookups: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "7",
      "serverVersion": "6.6.0"
    }
  }
}
```


## WsRestGetMembersRequest

### get_group_members: an unknown group raises GroupNotFoundError

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestGetMembersRequest": {
    "includeSubjectDetail": "F",
    "wsGroupLookups": [
      {
        "groupName": "YOUR_BASE:app:APPNAME:no_such_group"
      }
    ],
    "subjectAttributeNames": [
      "uid"
    ]
  }
}
```

HTTP 500

```json
{
  "WsGetMembersResults": {
    "subjectAttributeNames": [
      "uid"
    ],
    "resultMetadata": {
      "resultCode": "PROBLEM_GETTING_MEMBERS",
      "resultMessage": "There were 0 successes and 1 failures of getting members for groups.",
      "success": "F"
    },
    "responseMetadata": {
      "millis": "1",
      "serverVersion": "6.6.0"
    },
    "results": [
      {
        "resultMetadata": {
          "resultCode": "GROUP_NOT_FOUND",
          "resultMessage": "Invalid group for 'wsGroupLookup', WsGroupLookup[\n  groupFindResult=GROUP_NOT_FOUND,groupName=YOUR_BASE:app:APPNAME:no_such_group,pitGroups=[]], WsGroupLookup[\n  groupFindResult=GROUP_NOT_FOUND,groupName=YOUR_BASE:app:APPNAME:no_such_group,pitGroups=[]], null",
          "success": "F"
        }
      }
    ]
  }
}
```

### get_nested_groups: an unknown group raises GroupNotFoundError

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestGetMembersRequest": {
    "includeSubjectDetail": "F",
    "wsGroupLookups": [
      {
        "groupName": "YOUR_BASE:app:APPNAME:no_such_group"
      }
    ],
    "sourceIds": [
      "g:gsa"
    ],
    "subjectAttributeNames": [
      "name"
    ]
  }
}
```

HTTP 500

```json
{
  "WsGetMembersResults": {
    "subjectAttributeNames": [
      "name"
    ],
    "resultMetadata": {
      "resultCode": "PROBLEM_GETTING_MEMBERS",
      "resultMessage": "There were 0 successes and 1 failures of getting members for groups.",
      "success": "F"
    },
    "responseMetadata": {
      "millis": "1",
      "serverVersion": "6.6.0"
    },
    "results": [
      {
        "resultMetadata": {
          "resultCode": "GROUP_NOT_FOUND",
          "resultMessage": "Invalid group for 'wsGroupLookup', WsGroupLookup[\n  groupFindResult=GROUP_NOT_FOUND,groupName=YOUR_BASE:app:APPNAME:no_such_group,pitGroups=[]], WsGroupLookup[\n  groupFindResult=GROUP_NOT_FOUND,groupName=YOUR_BASE:app:APPNAME:no_such_group,pitGroups=[]], null",
          "success": "F"
        }
      }
    ]
  }
}
```

### get_nested_groups: a list of names

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestGetMembersRequest": {
    "includeSubjectDetail": "F",
    "wsGroupLookups": [
      {
        "groupName": "YOUR_BASE:app:APPNAME:lab_grp"
      }
    ],
    "sourceIds": [
      "g:gsa"
    ],
    "subjectAttributeNames": [
      "name"
    ]
  }
}
```

HTTP 200

```json
{
  "WsGetMembersResults": {
    "subjectAttributeNames": [
      "name"
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookups: Array size: 1: [0]: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:lab_grp,pitGroups=[]]\n\n, memberFilter: All, includeSubjectDetail: false, actAsSubject: null, fieldName: null, subjectAttributeNames: Array size: 1: [0]: name\n\n, paramNames: \n, params: null\n, sourceIds: Array size: 1: [0]: g:gsa\n\n, pointInTimeFrom: null, pointInTimeTo: null, pageSize: null, pageNumber: null, sortString: null, ascending: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "7",
      "serverVersion": "6.6.0"
    },
    "results": [
      {
        "wsGroup": {
          "extension": "lab_grp",
          "typeOfGroup": "group",
          "displayExtension": "lab_grp",
          "displayName": "YOUR_BASE:app:APPNAME:lab_grp",
          "name": "YOUR_BASE:app:APPNAME:lab_grp",
          "uuid": "00000000000000000000000000000041",
          "idIndex": "10039",
          "enabled": "T"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS",
          "success": "T"
        }
      }
    ]
  }
}
```

### get_group_members: details, at least one of them with a username

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestGetMembersRequest": {
    "includeSubjectDetail": "F",
    "wsGroupLookups": [
      {
        "groupName": "YOUR_BASE:app:APPNAME:lab_grp"
      }
    ],
    "subjectAttributeNames": [
      "uid"
    ]
  }
}
```

HTTP 200

```json
{
  "WsGetMembersResults": {
    "subjectAttributeNames": [
      "uid"
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookups: Array size: 1: [0]: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:lab_grp,pitGroups=[]]\n\n, memberFilter: All, includeSubjectDetail: false, actAsSubject: null, fieldName: null, subjectAttributeNames: Array size: 1: [0]: uid\n\n, paramNames: \n, params: null\n, sourceIds: null\n, pointInTimeFrom: null, pointInTimeTo: null, pageSize: null, pageNumber: null, sortString: null, ascending: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "16",
      "serverVersion": "6.6.0"
    },
    "results": [
      {
        "wsGroup": {
          "extension": "lab_grp",
          "typeOfGroup": "group",
          "displayExtension": "lab_grp",
          "displayName": "YOUR_BASE:app:APPNAME:lab_grp",
          "name": "YOUR_BASE:app:APPNAME:lab_grp",
          "uuid": "00000000000000000000000000000041",
          "idIndex": "10039",
          "enabled": "T"
        },
        "wsSubjects": [
          {
            "resultCode": "SUCCESS",
            "success": "T",
            "memberId": "00000000000000000000000000000042",
            "id": "00000000000000000000000000000043",
            "name": "Jane Doe",
            "sourceId": "tuftsedutrunk_SubSourceID",
            "attributeValues": [
              "jdoe02"
            ]
          },
          {
            "resultCode": "SUCCESS",
            "success": "T",
            "memberId": "00000000000000000000000000000044",
            "id": "00000000000000000000000000000045",
            "name": "Jane Doe",
            "sourceId": "tuftsedutrunk_SubSourceID",
            "attributeValues": [
              "jdoe03"
            ]
          },
          "... 9 more"
        ],
        "resultMetadata": {
          "resultCode": "SUCCESS",
          "success": "T"
        }
      }
    ]
  }
}
```

### get_group_members: an empty group is []

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestGetMembersRequest": {
    "includeSubjectDetail": "F",
    "wsGroupLookups": [
      {
        "groupName": "YOUR_BASE:app:APPNAME:new_grp"
      }
    ],
    "subjectAttributeNames": [
      "uid"
    ]
  }
}
```

HTTP 200

```json
{
  "WsGetMembersResults": {
    "subjectAttributeNames": [
      "uid"
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookups: Array size: 1: [0]: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]]\n\n, memberFilter: All, includeSubjectDetail: false, actAsSubject: null, fieldName: null, subjectAttributeNames: Array size: 1: [0]: uid\n\n, paramNames: \n, params: null\n, sourceIds: null\n, pointInTimeFrom: null, pointInTimeTo: null, pageSize: null, pageNumber: null, sortString: null, ascending: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "4",
      "serverVersion": "6.6.0"
    },
    "results": [
      {
        "wsGroup": {
          "extension": "new_grp",
          "typeOfGroup": "group",
          "displayExtension": "new_grp",
          "displayName": "YOUR_BASE:app:APPNAME:new_grp",
          "name": "YOUR_BASE:app:APPNAME:new_grp",
          "uuid": "00000000000000000000000000000064",
          "idIndex": "10040",
          "enabled": "T"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS",
          "success": "T"
        }
      }
    ]
  }
}
```

### nested: get_nested_groups has the nested group

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestGetMembersRequest": {
    "includeSubjectDetail": "F",
    "wsGroupLookups": [
      {
        "groupName": "YOUR_BASE:app:APPNAME:new_grp"
      }
    ],
    "sourceIds": [
      "g:gsa"
    ],
    "subjectAttributeNames": [
      "name"
    ]
  }
}
```

HTTP 200

```json
{
  "WsGetMembersResults": {
    "subjectAttributeNames": [
      "name"
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookups: Array size: 1: [0]: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]]\n\n, memberFilter: All, includeSubjectDetail: false, actAsSubject: null, fieldName: null, subjectAttributeNames: Array size: 1: [0]: name\n\n, paramNames: \n, params: null\n, sourceIds: Array size: 1: [0]: g:gsa\n\n, pointInTimeFrom: null, pointInTimeTo: null, pageSize: null, pageNumber: null, sortString: null, ascending: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "5",
      "serverVersion": "6.6.0"
    },
    "results": [
      {
        "wsGroup": {
          "extension": "new_grp",
          "typeOfGroup": "group",
          "displayExtension": "new_grp",
          "displayName": "YOUR_BASE:app:APPNAME:new_grp",
          "name": "YOUR_BASE:app:APPNAME:new_grp",
          "uuid": "00000000000000000000000000000064",
          "idIndex": "10040",
          "enabled": "T"
        },
        "wsSubjects": [
          {
            "resultCode": "SUCCESS",
            "success": "T",
            "memberId": "00000000000000000000000000000065",
            "id": "00000000000000000000000000000066",
            "name": "YOUR_BASE:app:APPNAME:new_grp_nested",
            "sourceId": "g:gsa",
            "attributeValues": [
              "YOUR_BASE:app:APPNAME:new_grp_nested"
            ]
          }
        ],
        "resultMetadata": {
          "resultCode": "SUCCESS",
          "success": "T"
        }
      }
    ]
  }
}
```


## WsRestHasMemberRequest

### is_user_in_group: an unknown group raises GroupNotFoundError

```
POST {GROUPER_API_URL}/groups/YOUR_BASE%3Aapp%3AAPPNAME%3Ano_such_group/members
```
```json
{
  "WsRestHasMemberRequest": {
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ]
  }
}
```

HTTP 404

```json
{
  "WsHasMemberResults": {
    "resultMetadata": {
      "resultCode": "GROUP_NOT_FOUND",
      "resultMessage": "Invalid group for 'wsGroupLookup', WsGroupLookup[\n  groupFindResult=GROUP_NOT_FOUND,groupName=YOUR_BASE:app:APPNAME:no_such_group,pitGroups=[]], clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:no_such_group,pitGroups=[]], subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe01]\n\n memberFilter: All, actAsSubject: null, fieldName: null, includeGroupDetail: false, includeSubjectDetail: false, subjectAttributeNames: null\n,params: null\n,pointInTimeFrom: null, pointInTimeTo: null",
      "success": "F"
    },
    "responseMetadata": {
      "millis": "1",
      "serverVersion": "6.6.0"
    }
  }
}
```

### is_user_in_group: a member

```
POST {GROUPER_API_URL}/groups/YOUR_BASE%3Aapp%3AAPPNAME%3Alab_grp/members
```
```json
{
  "WsRestHasMemberRequest": {
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe02"
      }
    ]
  }
}
```

HTTP 200

```json
{
  "WsHasMemberResults": {
    "results": [
      {
        "wsSubject": {
          "identifierLookup": "jdoe02",
          "resultCode": "SUCCESS",
          "success": "T",
          "id": "00000000000000000000000000000043",
          "name": "Jane Doe",
          "sourceId": "tuftsedutrunk_SubSourceID"
        },
        "resultMetadata": {
          "resultCode": "IS_MEMBER",
          "success": "T"
        }
      }
    ],
    "wsGroup": {
      "extension": "lab_grp",
      "typeOfGroup": "group",
      "displayExtension": "lab_grp",
      "displayName": "YOUR_BASE:app:APPNAME:lab_grp",
      "name": "YOUR_BASE:app:APPNAME:lab_grp",
      "uuid": "00000000000000000000000000000041",
      "idIndex": "10039",
      "enabled": "T"
    },
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:lab_grp,pitGroups=[]], subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe02]\n\n memberFilter: All, actAsSubject: null, fieldName: null, includeGroupDetail: false, includeSubjectDetail: false, subjectAttributeNames: null\n,params: null\n,pointInTimeFrom: null, pointInTimeTo: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "11",
      "serverVersion": "6.6.0"
    }
  }
}
```

### is_user_in_group: an unknown user is False

```
POST {GROUPER_API_URL}/groups/YOUR_BASE%3Aapp%3AAPPNAME%3Alab_grp/members
```
```json
{
  "WsRestHasMemberRequest": {
    "subjectLookups": [
      {
        "subjectIdentifier": "nosuch01"
      }
    ]
  }
}
```

HTTP 200

```json
{
  "WsHasMemberResults": {
    "results": [
      {
        "wsSubject": {
          "id": "nosuch01"
        },
        "resultMetadata": {
          "resultCode": "IS_NOT_MEMBER",
          "resultCode2": "SUBJECT_NOT_FOUND",
          "resultMessage": "Subject: WsSubjectLookup[\n  cause=edu.internet2.middleware.subject.SubjectNotFoundException: subject not found: nosuch01,\n  subjectFindResult=SUBJECT_NOT_FOUND,subjectIdentifier=nosuch01] had problems: SUBJECT_NOT_FOUND",
          "success": "T"
        }
      }
    ],
    "wsGroup": {
      "extension": "lab_grp",
      "typeOfGroup": "group",
      "displayExtension": "lab_grp",
      "displayName": "YOUR_BASE:app:APPNAME:lab_grp",
      "name": "YOUR_BASE:app:APPNAME:lab_grp",
      "uuid": "00000000000000000000000000000041",
      "idIndex": "10039",
      "enabled": "T"
    },
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:lab_grp,pitGroups=[]], subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=nosuch01]\n\n memberFilter: All, actAsSubject: null, fieldName: null, includeGroupDetail: false, includeSubjectDetail: false, subjectAttributeNames: null\n,params: null\n,pointInTimeFrom: null, pointInTimeTo: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "69",
      "serverVersion": "6.6.0"
    }
  }
}
```

### is_user_in_group: no longer a member

```
POST {GROUPER_API_URL}/groups/YOUR_BASE%3Aapp%3AAPPNAME%3Anew_grp/members
```
```json
{
  "WsRestHasMemberRequest": {
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ]
  }
}
```

HTTP 200

```json
{
  "WsHasMemberResults": {
    "results": [
      {
        "wsSubject": {
          "identifierLookup": "jdoe01",
          "resultCode": "SUCCESS",
          "success": "T",
          "id": "00000000000000000000000000000001",
          "name": "Jane Doe",
          "sourceId": "tuftsedutrunk_SubSourceID"
        },
        "resultMetadata": {
          "resultCode": "IS_NOT_MEMBER",
          "success": "T"
        }
      }
    ],
    "wsGroup": {
      "extension": "new_grp",
      "typeOfGroup": "group",
      "displayExtension": "new_grp",
      "displayName": "YOUR_BASE:app:APPNAME:new_grp",
      "name": "YOUR_BASE:app:APPNAME:new_grp",
      "uuid": "00000000000000000000000000000064",
      "idIndex": "10040",
      "enabled": "T"
    },
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]], subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe01]\n\n memberFilter: All, actAsSubject: null, fieldName: null, includeGroupDetail: false, includeSubjectDetail: false, subjectAttributeNames: null\n,params: null\n,pointInTimeFrom: null, pointInTimeTo: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "25",
      "serverVersion": "6.6.0"
    }
  }
}
```


## WsRestGroupSaveRequest

### create_group: new_grp

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestGroupSaveRequest": {
    "wsGroupToSaves": [
      {
        "wsGroupLookup": {
          "groupName": "YOUR_BASE:app:APPNAME:new_grp"
        },
        "wsGroup": {
          "extension": "new_grp",
          "name": "YOUR_BASE:app:APPNAME:new_grp"
        }
      }
    ]
  }
}
```

HTTP 201

```json
{
  "WsGroupSaveResults": {
    "results": [
      {
        "wsGroup": {
          "extension": "new_grp",
          "typeOfGroup": "group",
          "displayExtension": "new_grp",
          "displayName": "YOUR_BASE:app:APPNAME:new_grp",
          "name": "YOUR_BASE:app:APPNAME:new_grp",
          "uuid": "00000000000000000000000000000064",
          "idIndex": "10040",
          "enabled": "T"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS_INSERTED",
          "success": "T"
        }
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupToSaves: Array size: 1: [0]: WsGroupToSave[\n  wsGroup=WsGroup[extension=new_grp,name=YOUR_BASE:app:APPNAME:new_grp],\n  wsGroupLookup=WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroup...\n, actAsSubject: null, txType: NONE, paramNames: \n, params: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "581",
      "serverVersion": "6.6.0"
    }
  }
}
```

### create_group: an existing group is True

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestGroupSaveRequest": {
    "wsGroupToSaves": [
      {
        "wsGroupLookup": {
          "groupName": "YOUR_BASE:app:APPNAME:new_grp"
        },
        "wsGroup": {
          "extension": "new_grp",
          "name": "YOUR_BASE:app:APPNAME:new_grp"
        }
      }
    ]
  }
}
```

HTTP 201

```json
{
  "WsGroupSaveResults": {
    "results": [
      {
        "wsGroup": {
          "extension": "new_grp",
          "typeOfGroup": "group",
          "displayExtension": "new_grp",
          "displayName": "YOUR_BASE:app:APPNAME:new_grp",
          "name": "YOUR_BASE:app:APPNAME:new_grp",
          "uuid": "00000000000000000000000000000064",
          "idIndex": "10040",
          "enabled": "T"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS_NO_CHANGES_NEEDED",
          "success": "T"
        }
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupToSaves: Array size: 1: [0]: WsGroupToSave[\n  wsGroup=WsGroup[extension=new_grp,name=YOUR_BASE:app:APPNAME:new_grp],\n  wsGroupLookup=WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroup...\n, actAsSubject: null, txType: NONE, paramNames: \n, params: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "9",
      "serverVersion": "6.6.0"
    }
  }
}
```


## WsRestAddMemberRequest

### add_members_to_group: an unknown user is not_found, and the real one is added

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestAddMemberRequest": {
    "wsGroupLookup": {
      "groupName": "YOUR_BASE:app:APPNAME:new_grp"
    },
    "subjectLookups": [
      {
        "subjectIdentifier": "nosuch01"
      },
      {
        "subjectIdentifier": "jdoe01"
      }
    ],
    "replaceAllExisting": "F"
  }
}
```

HTTP 500

```json
{
  "WsAddMemberResults": {
    "results": [
      {
        "wsSubject": {
          "id": "nosuch01"
        },
        "resultMetadata": {
          "resultCode": "EXCEPTION",
          "resultMessage": "edu.internet2.middleware.grouper.ws.exceptions.WsInvalidQueryException: Problem with Subject, SUBJECT_NOT_FOUND, WsSubjectLookup[\n  cause=edu.internet2.middleware.subject.SubjectNotFoundException: subject not found: nosuch01,\n  subjectFindResult=SUBJECT_NOT_FOUND,subjectIdentifier=nosuch01] ...",
          "success": "F"
        }
      },
      {
        "wsSubject": {
          "identifierLookup": "jdoe01",
          "resultCode": "SUCCESS",
          "success": "T",
          "id": "00000000000000000000000000000001",
          "name": "Jane Doe",
          "sourceId": "tuftsedutrunk_SubSourceID"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS",
          "success": "T"
        }
      }
    ],
    "wsGroupAssigned": {
      "extension": "new_grp",
      "typeOfGroup": "group",
      "displayExtension": "new_grp",
      "displayName": "YOUR_BASE:app:APPNAME:new_grp",
      "name": "YOUR_BASE:app:APPNAME:new_grp",
      "uuid": "00000000000000000000000000000064",
      "idIndex": "10040",
      "enabled": "T"
    },
    "resultMetadata": {
      "resultCode": "PROBLEM_WITH_ASSIGNMENT",
      "resultMessage": "There were 1 successes and 1 failures of users added to the group.",
      "success": "F"
    },
    "responseMetadata": {
      "millis": "157",
      "serverVersion": "6.6.0"
    }
  }
}
```

### add_members_to_group: an existing member is in_group

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestAddMemberRequest": {
    "wsGroupLookup": {
      "groupName": "YOUR_BASE:app:APPNAME:new_grp"
    },
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ],
    "replaceAllExisting": "F"
  }
}
```

HTTP 201

```json
{
  "WsAddMemberResults": {
    "results": [
      {
        "wsSubject": {
          "identifierLookup": "jdoe01",
          "resultCode": "SUCCESS",
          "success": "T",
          "id": "00000000000000000000000000000001",
          "name": "Jane Doe",
          "sourceId": "tuftsedutrunk_SubSourceID"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS_ALREADY_EXISTED",
          "success": "T"
        }
      }
    ],
    "wsGroupAssigned": {
      "extension": "new_grp",
      "typeOfGroup": "group",
      "displayExtension": "new_grp",
      "displayName": "YOUR_BASE:app:APPNAME:new_grp",
      "name": "YOUR_BASE:app:APPNAME:new_grp",
      "uuid": "00000000000000000000000000000064",
      "idIndex": "10040",
      "enabled": "T"
    },
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]], subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe01]\n\n, replaceAllExisting: false, actAsSubject: null, fieldName: null, txType: NONE, includeGroupDetail: false, includeSubjectDetail: false, subjectAttributeNames: null\n, params: null\n, disabledDate: null, enabledDate: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "9",
      "serverVersion": "6.6.0"
    }
  }
}
```

### add_members_to_group: only an unknown user

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestAddMemberRequest": {
    "wsGroupLookup": {
      "groupName": "YOUR_BASE:app:APPNAME:new_grp"
    },
    "subjectLookups": [
      {
        "subjectIdentifier": "nosuch01"
      }
    ],
    "replaceAllExisting": "F"
  }
}
```

HTTP 500

```json
{
  "WsAddMemberResults": {
    "results": [
      {
        "wsSubject": {
          "id": "nosuch01"
        },
        "resultMetadata": {
          "resultCode": "EXCEPTION",
          "resultMessage": "edu.internet2.middleware.grouper.ws.exceptions.WsInvalidQueryException: Problem with Subject, SUBJECT_NOT_FOUND, WsSubjectLookup[\n  cause=edu.internet2.middleware.subject.SubjectNotFoundException: subject not found: nosuch01,\n  subjectFindResult=SUBJECT_NOT_FOUND,subjectIdentifier=nosuch01] ...",
          "success": "F"
        }
      }
    ],
    "wsGroupAssigned": {
      "extension": "new_grp",
      "typeOfGroup": "group",
      "displayExtension": "new_grp",
      "displayName": "YOUR_BASE:app:APPNAME:new_grp",
      "name": "YOUR_BASE:app:APPNAME:new_grp",
      "uuid": "00000000000000000000000000000064",
      "idIndex": "10040",
      "enabled": "T"
    },
    "resultMetadata": {
      "resultCode": "PROBLEM_WITH_ASSIGNMENT",
      "resultMessage": "There were 0 successes and 1 failures of users added to the group.",
      "success": "F"
    },
    "responseMetadata": {
      "millis": "72",
      "serverVersion": "6.6.0"
    }
  }
}
```

### add_members_to_group: one new user

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestAddMemberRequest": {
    "wsGroupLookup": {
      "groupName": "YOUR_BASE:app:APPNAME:new_grp"
    },
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ],
    "replaceAllExisting": "F"
  }
}
```

HTTP 201

```json
{
  "WsAddMemberResults": {
    "results": [
      {
        "wsSubject": {
          "identifierLookup": "jdoe01",
          "resultCode": "SUCCESS",
          "success": "T",
          "id": "00000000000000000000000000000001",
          "name": "Jane Doe",
          "sourceId": "tuftsedutrunk_SubSourceID"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS",
          "success": "T"
        }
      }
    ],
    "wsGroupAssigned": {
      "extension": "new_grp",
      "typeOfGroup": "group",
      "displayExtension": "new_grp",
      "displayName": "YOUR_BASE:app:APPNAME:new_grp",
      "name": "YOUR_BASE:app:APPNAME:new_grp",
      "uuid": "00000000000000000000000000000064",
      "idIndex": "10040",
      "enabled": "T"
    },
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]], subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe01]\n\n, replaceAllExisting: false, actAsSubject: null, fieldName: null, txType: NONE, includeGroupDetail: false, includeSubjectDetail: false, subjectAttributeNames: null\n, params: null\n, disabledDate: null, enabledDate: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "14",
      "serverVersion": "6.6.0"
    }
  }
}
```

### add_members_to_group: an unknown group raises GroupNotFoundError, with 1 to change

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestAddMemberRequest": {
    "wsGroupLookup": {
      "groupName": "YOUR_BASE:app:APPNAME:no_such_group"
    },
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ],
    "replaceAllExisting": "F"
  }
}
```

HTTP 404

```json
{
  "WsAddMemberResults": {
    "resultMetadata": {
      "resultCode": "GROUP_NOT_FOUND",
      "resultMessage": "Invalid group for 'wsGroupLookup', WsGroupLookup[\n  groupFindResult=GROUP_NOT_FOUND,groupName=YOUR_BASE:app:APPNAME:no_such_group,pitGroups=[]],\nProblem in HibernateSession: HibernateSession (4a2be172): new, readonly, NONE, notActiveTransaction, session (null), clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:no_such_group,pitGroups=[]], subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe01]\n\n, replaceAllExisting: false, actAsSubject: null, fieldName: null, txType: NONE, includeGroupDetail: false, includeSubjectDetail: false, subjectAtt ...",
      "success": "F"
    },
    "responseMetadata": {
      "millis": "1",
      "serverVersion": "6.6.0"
    }
  }
}
```


## WsRestDeleteMemberRequest

### remove_members_from_group: an unknown user is not_found, and the real one is removed

```
DELETE {GROUPER_API_URL}/groups
```
```json
{
  "WsRestDeleteMemberRequest": {
    "wsGroupLookup": {
      "groupName": "YOUR_BASE:app:APPNAME:new_grp"
    },
    "subjectLookups": [
      {
        "subjectIdentifier": "nosuch01"
      },
      {
        "subjectIdentifier": "jdoe01"
      }
    ]
  }
}
```

HTTP 200

```json
{
  "WsDeleteMemberResults": {
    "results": [
      {
        "wsSubject": {
          "id": "nosuch01"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS_WASNT_IMMEDIATE",
          "resultMessage": "Subject: WsSubjectLookup[\n  cause=edu.internet2.middleware.subject.SubjectNotFoundException: subject not found: nosuch01,\n  memberFindResult=INVALID_QUERY,\n  subjectFindResult=SUBJECT_NOT_FOUND,subjectIdentifier=nosuch01] had problems: SUBJECT_NOT_FOUND",
          "success": "T"
        }
      },
      {
        "wsSubject": {
          "identifierLookup": "jdoe01",
          "resultCode": "SUCCESS",
          "success": "T",
          "id": "00000000000000000000000000000001",
          "name": "Jane Doe",
          "sourceId": "tuftsedutrunk_SubSourceID"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS",
          "success": "T"
        }
      }
    ],
    "wsGroup": {
      "extension": "new_grp",
      "typeOfGroup": "group",
      "displayExtension": "new_grp",
      "displayName": "YOUR_BASE:app:APPNAME:new_grp",
      "name": "YOUR_BASE:app:APPNAME:new_grp",
      "uuid": "00000000000000000000000000000064",
      "idIndex": "10040",
      "enabled": "T"
    },
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]], subjectLookups: Array size: 2: [0]: WsSubjectLookup[subjectIdentifier=nosuch01]\n[1]: WsSubjectLookup[subjectIden...\n, actAsSubject: null, fieldName: null, txType: NONE\n, params: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "90",
      "serverVersion": "6.6.0"
    }
  }
}
```

### remove_members_from_group: one user

```
DELETE {GROUPER_API_URL}/groups
```
```json
{
  "WsRestDeleteMemberRequest": {
    "wsGroupLookup": {
      "groupName": "YOUR_BASE:app:APPNAME:new_grp"
    },
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ]
  }
}
```

HTTP 200

```json
{
  "WsDeleteMemberResults": {
    "results": [
      {
        "wsSubject": {
          "identifierLookup": "jdoe01",
          "resultCode": "SUCCESS",
          "success": "T",
          "id": "00000000000000000000000000000001",
          "name": "Jane Doe",
          "sourceId": "tuftsedutrunk_SubSourceID"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS",
          "success": "T"
        }
      }
    ],
    "wsGroup": {
      "extension": "new_grp",
      "typeOfGroup": "group",
      "displayExtension": "new_grp",
      "displayName": "YOUR_BASE:app:APPNAME:new_grp",
      "name": "YOUR_BASE:app:APPNAME:new_grp",
      "uuid": "00000000000000000000000000000064",
      "idIndex": "10040",
      "enabled": "T"
    },
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]], subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe01]\n\n, actAsSubject: null, fieldName: null, txType: NONE\n, params: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "34",
      "serverVersion": "6.6.0"
    }
  }
}
```

### remove_members_from_group: an unknown group raises GroupNotFoundError, with 1 to change

```
DELETE {GROUPER_API_URL}/groups
```
```json
{
  "WsRestDeleteMemberRequest": {
    "wsGroupLookup": {
      "groupName": "YOUR_BASE:app:APPNAME:no_such_group"
    },
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ]
  }
}
```

HTTP 404

```json
{
  "WsDeleteMemberResults": {
    "resultMetadata": {
      "resultCode": "GROUP_NOT_FOUND",
      "resultMessage": "Invalid group for 'wsGroupLookup', WsGroupLookup[\n  groupFindResult=GROUP_NOT_FOUND,groupName=YOUR_BASE:app:APPNAME:no_such_group,pitGroups=[]],\nProblem in HibernateSession: HibernateSession (70644dd5): new, readonly, NONE, notActiveTransaction, session (null), clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:no_such_group,pitGroups=[]], subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe01]\n\n, actAsSubject: null, fieldName: null, txType: NONE\n, params: null",
      "success": "F"
    },
    "responseMetadata": {
      "millis": "1",
      "serverVersion": "6.6.0"
    }
  }
}
```

### nested: removing the user reports in_nested_group

```
DELETE {GROUPER_API_URL}/groups
```
```json
{
  "WsRestDeleteMemberRequest": {
    "wsGroupLookup": {
      "groupName": "YOUR_BASE:app:APPNAME:new_grp"
    },
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ]
  }
}
```

HTTP 200

```json
{
  "WsDeleteMemberResults": {
    "results": [
      {
        "wsSubject": {
          "identifierLookup": "jdoe01",
          "resultCode": "SUCCESS",
          "success": "T",
          "id": "00000000000000000000000000000001",
          "name": "Jane Doe",
          "sourceId": "tuftsedutrunk_SubSourceID"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS_WASNT_IMMEDIATE_BUT_HAS_EFFECTIVE",
          "success": "T"
        }
      }
    ],
    "wsGroup": {
      "extension": "new_grp",
      "typeOfGroup": "group",
      "displayExtension": "new_grp",
      "displayName": "YOUR_BASE:app:APPNAME:new_grp",
      "name": "YOUR_BASE:app:APPNAME:new_grp",
      "uuid": "00000000000000000000000000000064",
      "idIndex": "10040",
      "enabled": "T"
    },
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]], subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe01]\n\n, actAsSubject: null, fieldName: null, txType: NONE\n, params: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "15",
      "serverVersion": "6.6.0"
    }
  }
}
```

### nested: removing them again reports in_nested_group

```
DELETE {GROUPER_API_URL}/groups
```
```json
{
  "WsRestDeleteMemberRequest": {
    "wsGroupLookup": {
      "groupName": "YOUR_BASE:app:APPNAME:new_grp"
    },
    "subjectLookups": [
      {
        "subjectIdentifier": "jdoe01"
      }
    ]
  }
}
```

HTTP 200

```json
{
  "WsDeleteMemberResults": {
    "results": [
      {
        "wsSubject": {
          "identifierLookup": "jdoe01",
          "resultCode": "SUCCESS",
          "success": "T",
          "id": "00000000000000000000000000000001",
          "name": "Jane Doe",
          "sourceId": "tuftsedutrunk_SubSourceID"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS_BUT_HAS_EFFECTIVE",
          "success": "T"
        }
      }
    ],
    "wsGroup": {
      "extension": "new_grp",
      "typeOfGroup": "group",
      "displayExtension": "new_grp",
      "displayName": "YOUR_BASE:app:APPNAME:new_grp",
      "name": "YOUR_BASE:app:APPNAME:new_grp",
      "uuid": "00000000000000000000000000000064",
      "idIndex": "10040",
      "enabled": "T"
    },
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookup: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]], subjectLookups: Array size: 1: [0]: WsSubjectLookup[subjectIdentifier=jdoe01]\n\n, actAsSubject: null, fieldName: null, txType: NONE\n, params: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "28",
      "serverVersion": "6.6.0"
    }
  }
}
```


## WsRestGroupDeleteRequest

### delete_group: new_grp

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestGroupDeleteRequest": {
    "wsGroupLookups": [
      {
        "groupName": "YOUR_BASE:app:APPNAME:new_grp"
      }
    ]
  }
}
```

HTTP 200

```json
{
  "WsGroupDeleteResults": {
    "results": [
      {
        "wsGroup": {
          "extension": "new_grp",
          "typeOfGroup": "group",
          "displayExtension": "new_grp",
          "displayName": "YOUR_BASE:app:APPNAME:new_grp",
          "name": "YOUR_BASE:app:APPNAME:new_grp",
          "uuid": "00000000000000000000000000000064",
          "idIndex": "10040",
          "enabled": "T"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS",
          "resultMessage": "Group 'YOUR_BASE:app:APPNAME:new_grp' was deleted.",
          "success": "T"
        }
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookups: Array size: 1: [0]: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]]\n\n, actAsSubject: null, txType: NONE, includeGroupDetail: false, paramNames: \n, params: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "111",
      "serverVersion": "6.6.0"
    }
  }
}
```

### delete_group: a missing group is True

```
POST {GROUPER_API_URL}/groups
```
```json
{
  "WsRestGroupDeleteRequest": {
    "wsGroupLookups": [
      {
        "groupName": "YOUR_BASE:app:APPNAME:new_grp"
      }
    ]
  }
}
```

HTTP 200

```json
{
  "WsGroupDeleteResults": {
    "results": [
      {
        "wsGroup": {
          "extension": "new_grp",
          "name": "YOUR_BASE:app:APPNAME:new_grp"
        },
        "resultMetadata": {
          "resultCode": "SUCCESS_GROUP_NOT_FOUND",
          "resultMessage": "Cant find group: 'WsGroupLookup[\n  groupFindResult=GROUP_NOT_FOUND,groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]]'.",
          "success": "T"
        }
      }
    ],
    "resultMetadata": {
      "resultCode": "SUCCESS",
      "resultMessage": "Success for: clientVersion: 5.14.0, wsGroupLookups: Array size: 1: [0]: WsGroupLookup[groupName=YOUR_BASE:app:APPNAME:new_grp,pitGroups=[]]\n\n, actAsSubject: null, txType: NONE, includeGroupDetail: false, paramNames: \n, params: null",
      "success": "T"
    },
    "responseMetadata": {
      "millis": "2",
      "serverVersion": "6.6.0"
    }
  }
}
```
