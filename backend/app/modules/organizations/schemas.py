import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

AssignableRole = Literal["admin", "member", "viewer"]


class OrganizationIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)


class OrganizationOut(BaseModel):
    id: uuid.UUID
    name: str
    owner_id: uuid.UUID
    my_role: str
    created_at: datetime
    plan_active: bool
    seats_limit: int
    seats_used: int


class MemberOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str | None
    role: str
    joined_at: datetime | None


class MemberRoleIn(BaseModel):
    role: AssignableRole


class TransferOwnershipIn(BaseModel):
    user_id: uuid.UUID


class InviteIn(BaseModel):
    email: EmailStr
    role: AssignableRole = "member"


class InviteOut(BaseModel):
    id: uuid.UUID
    email: str
    role: str
    expires_at: datetime
    created_at: datetime


class AcceptInviteIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
