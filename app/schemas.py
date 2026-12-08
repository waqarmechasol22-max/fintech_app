from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, field_validator
from app.models import EntryType, KYCStatus, TransferStatus


# --- Auth & User Schemas ---
class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone_number: str = Field(..., pattern=r"^03\d{9}$", description="Pakistani mobile format: 03XXXXXXXXX")
    cnic_number: str = Field(..., pattern=r"^\d{5}-\d{7}-\d{1}$", description="Format: XXXXX-XXXXXXX-X")
    password: str = Field(..., min_length=8)
    transaction_pin: str = Field(..., pattern=r"^\d{4}$", description="4-digit numeric PIN")
    device_id: str = Field(..., min_length=6, max_length=128)


class UserLoginRequest(BaseModel):
    phone_number: str = Field(..., pattern=r"^03\d{9}$")
    password: str
    device_id: str = Field(..., min_length=6, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    device_id: str
    message: str


class UserProfileResponse(BaseModel):
    id: int
    full_name: str
    phone_number: str
    active_device_id: Optional[str]
    is_active: bool

    class Config:
        from_attributes = True


# --- KYC Schemas ---
class KYCSubmitRequest(BaseModel):
    cnic_number: str = Field(..., pattern=r"^\d{5}-\d{7}-\d{1}$")
    biometric_token: str = Field(..., min_length=10, description="Simulated NADRA verification token")


class KYCResponse(BaseModel):
    cnic_number: str
    status: KYCStatus
    kyc_tier: int
    daily_transfer_limit: Decimal
    verified_at: Optional[datetime]

    class Config:
        from_attributes = True


# --- Wallet & P2P Transfer Schemas ---
class WalletResponse(BaseModel):
    id: int
    currency: str
    balance: Decimal

    class Config:
        from_attributes = True


class P2PTransferRequest(BaseModel):
    receiver_phone: str = Field(..., pattern=r"^03\d{9}$")
    amount: Decimal = Field(..., gt=Decimal("0.00"), max_digits=18, decimal_places=2)
    transaction_pin: str = Field(..., pattern=r"^\d{4}$")
    note: Optional[str] = Field(None, max_length=255)

    @field_validator("amount")
    @classmethod
    def validate_two_decimal_places(cls, value: Decimal) -> Decimal:
        if value.as_tuple().exponent < -2:
            raise ValueError("Amount cannot have more than 2 decimal places")
        return value


class P2PTransferResponse(BaseModel):
    transfer_id: str
    status: TransferStatus
    amount: Decimal
    sender_balance_after: Decimal
    note: Optional[str]
    created_at: datetime


class LedgerEntryResponse(BaseModel):
    id: int
    transfer_id: str
    entry_type: EntryType
    amount: Decimal
    balance_after: Decimal
    created_at: datetime

    class Config:
        from_attributes = True
