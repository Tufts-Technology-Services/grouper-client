"""
The requests this client sends, as Grouper names their parts. Each goes in its body under its own name.
"""

from typing import Annotated, Literal, Optional
from typing_extensions import TypedDict, Self
from pydantic import BaseModel, ConfigDict, PlainSerializer, PositiveInt, model_validator

# Grouper's booleans are the strings T and F
GrouperBool = Annotated[bool, PlainSerializer(lambda value: 'T' if value else 'F', return_type=str)]


class WsQueryFilter(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    typeOfGroups: Literal['group'] = 'group'
    pageSize: Optional[PositiveInt] = None
    pageNumber: Optional[PositiveInt] = None
    sortString: Optional[str] = None
    ascending: Optional[GrouperBool] = None
    queryFilterType: Literal['FIND_BY_STEM_NAME', 'FIND_BY_GROUP_NAME_EXACT']
    stemName: Optional[str] = None
    stemNameScope: Optional[Literal['ALL_IN_SUBTREE']] = None
    enabled: Optional[GrouperBool] = None
    groupName: Optional[str] = None


class WsRestFindGroupsRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, frozen=True)
    wsQueryFilter: WsQueryFilter
    includeGroupDetail: Optional[GrouperBool] = None


class SubjectLookup(BaseModel):
    subjectIdentifier: Optional[str] = None
    subjectId: Optional[str] = None

    @model_validator(mode='after')
    def check_fields(self) -> Self:
        if not (self.subjectIdentifier or self.subjectId):
            raise ValueError('Either subjectIdentifier or subjectId must be provided')
        return self


class WsRestGetGroupsRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, frozen=True)
    subjectLookups: list[SubjectLookup]
    subjectAttributeNames: list[str]
    # Immediate is only the groups they are directly in; Grouper's default is all of them
    memberFilter: Optional[Literal['Immediate']] = None


class WsGroupLookup(TypedDict):
    groupName: str


class WsRestGetMembersRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, frozen=True)
    includeSubjectDetail: GrouperBool
    wsGroupLookups: list[WsGroupLookup]
    # only members from these sources, such as g:gsa for groups; Grouper's default is all of them
    sourceIds: Optional[list[str]] = None
    # attributes to return besides Grouper's defaults; the response lists them all in subjectAttributeNames
    subjectAttributeNames: Optional[list[str]] = None


class WsRestAddMemberRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, frozen=True)
    wsGroupLookup: WsGroupLookup
    subjectLookups: list[SubjectLookup]
    replaceAllExisting: GrouperBool


class WsRestDeleteMemberRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, frozen=True)
    wsGroupLookup: WsGroupLookup
    subjectLookups: list[SubjectLookup]


class WsRestGetSubjectsRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, frozen=True)
    includeSubjectDetail: GrouperBool
    wsSubjectLookups: list[SubjectLookup]
    # attributes to return besides Grouper's defaults; the response lists them all in subjectAttributeNames
    subjectAttributeNames: Optional[list[str]] = None


class WsGroup(TypedDict):
    extension: str
    name: str


class WsGroupToSave(TypedDict):
    wsGroupLookup: WsGroupLookup
    wsGroup: WsGroup


class WsRestGroupSaveRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, frozen=True)
    wsGroupToSaves: list[WsGroupToSave]


class WsRestGroupDeleteRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, frozen=True)
    wsGroupLookups: list[WsGroupLookup]


class WsRestHasMemberRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, frozen=True)
    subjectLookups: list[SubjectLookup]
