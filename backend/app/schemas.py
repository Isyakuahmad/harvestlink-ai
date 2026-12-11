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


class SupplierListingCreate(BaseModel):
    commodity: str = Field(min_length=2, max_length=120)
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=3)
    unit: str = Field(min_length=1, max_length=40)
    quality_description: str = Field(min_length=3, max_length=4000)
    location: str = Field(min_length=2, max_length=255)
    price_per_unit: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    currency: Literal["NGN", "USD"] = "NGN"


class SupplierListingPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    supplier_id: int
    commodity: str
    quantity: Decimal
    unit: str
    quality_description: str
    location: str
    price_per_unit: Decimal | None
    currency: str
    status: str
    quality_verified: bool
    created_at: datetime


class VerificationCreate(BaseModel):
    verification_type: Literal["identity", "business", "farm", "warehouse", "product"]
    evidence_reference: str = Field(min_length=3, max_length=500)
    notes: str = Field(default="", max_length=2000)


class VerificationPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    verification_type: str
    evidence_reference: str
    notes: str
    status: str
    reviewer_note: str
    created_at: datetime
    reviewed_at: datetime | None


class VerificationReview(BaseModel):
    status: Literal["approved", "rejected"]
    reviewer_note: str = Field(default="", max_length=2000)


class FarmCreate(BaseModel):
    farm_name: str = Field(min_length=2, max_length=120)
    location: str = Field(min_length=2, max_length=255)
    farm_size: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    size_unit: Literal["hectares", "acres"] = "hectares"
    crops: str = Field(min_length=2, max_length=1000)


class FarmPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    farm_name: str
    location: str
    farm_size: Decimal
    size_unit: str
    crops: str
    created_at: datetime


class FarmActivityCreate(BaseModel):
    activity_type: Literal["planting", "input_application", "harvest", "sale", "training", "support_received"]
    crop: str = Field(min_length=2, max_length=120)
    activity_date: date
    quantity: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=3)
    unit: str = Field(default="", max_length=40)
    notes: str = Field(default="", max_length=3000)
    evidence_reference: str = Field(default="", max_length=500)


class FarmActivityPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    farm_id: int
    activity_type: str
    crop: str
    activity_date: date
    quantity: Decimal | None
    unit: str
    notes: str
    evidence_reference: str
    verification_status: str
    created_at: datetime


class OpportunityPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    programme_type: str
    description: str
    eligibility: str
    source_name: str
    source_url: str
    deadline: date | None
    status: str
    verified_at: datetime | None


class MatchPublic(BaseModel):
    listing: SupplierListingPublic
    match_status: str
    checks: list[str]


class OpportunityCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    programme_type: Literal["grant", "loan", "training", "subsidy", "other"]
    description: str = Field(min_length=5, max_length=4000)
    eligibility: str = Field(min_length=5, max_length=3000)
    source_name: str = Field(min_length=2, max_length=160)
    source_url: str = Field(min_length=8, max_length=500)
    deadline: date | None = None
    status: Literal["active", "expired", "unconfirmed"] = "unconfirmed"

    @field_validator("source_url")
    @classmethod
    def require_http_source(cls, value):
        if not value.startswith(("https://", "http://")):
            raise ValueError("source_url must use http or https")
        return value
