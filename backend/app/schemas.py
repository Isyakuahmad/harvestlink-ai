from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

UserRole = Literal[
    "farmer",
    "trader",
    "aggregator",
    "buyer",
    "storage_operator",
    "logistics_provider",
]


class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=128)
    role: UserRole


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: str
    is_active: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class SourcingRequestCreate(BaseModel):
    commodity: str = Field(min_length=1, max_length=120)
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    unit: str = Field(min_length=1, max_length=40)
    quality_specifications: str = Field(min_length=1, max_length=4000)
    sourcing_location: str = Field(min_length=1, max_length=255)
    delivery_location: str = Field(min_length=1, max_length=255)
    required_by: date | None = None

    @field_validator(
        "commodity",
        "unit",
        "quality_specifications",
        "sourcing_location",
        "delivery_location",
        mode="before",
    )
    @classmethod
    def strip_required_text(cls, value):
        return value.strip() if isinstance(value, str) else value


class SourcingRequestPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    commodity: str
    quantity: Decimal
    unit: str
    quality_specifications: str
    sourcing_location: str
    delivery_location: str
    required_by: date | None
    status: str
    created_at: datetime
