import enum
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.orm import relationship
from app.database import Base


class KYCStatus(str, enum.Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class EntryType(str, enum.Enum):
    DEBIT = "DEBIT"
    CREDIT = "CREDIT"


class TransferStatus(str, enum.Enum):
    INITIATED = "INITIATED"
    SETTLED = "SETTLED"
    FAILED = "FAILED"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    phone_number = Column(String(20), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    hashed_pin = Column(String(255), nullable=False)

    # Single-device login enforcement
    active_device_id = Column(String(128), nullable=True)
    session_version = Column(Integer, default=1, nullable=False)

    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    kyc_profile = relationship("KYCProfile", back_populates="user", uselist=False)
    wallet = relationship("Wallet", back_populates="user", uselist=False)


class KYCProfile(Base):
    __tablename__ = "kyc_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    cnic_number = Column(String(15), unique=True, index=True, nullable=False)
    status = Column(Enum(KYCStatus), default=KYCStatus.PENDING, nullable=False)

    # Tier 0 (Unverified/Basic): PKR 50,000 | Tier 1 (Biometric Verified): PKR 200,000
    kyc_tier = Column(Integer, default=0, nullable=False)
    daily_transfer_limit = Column(Numeric(18, 2), default=Decimal("50000.00"), nullable=False)
    verified_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="kyc_profile")


class Wallet(Base):
    __tablename__ = "wallets"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    currency = Column(String(3), default="PKR", nullable=False)
    balance = Column(Numeric(18, 2), default=Decimal("0.00"), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Database-level guard preventing negative balances
    __table_args__ = (
        CheckConstraint("balance >= 0", name="check_wallet_balance_non_negative"),
    )

    user = relationship("User", back_populates="wallet")
    ledger_entries = relationship("LedgerEntry", back_populates="wallet")


class P2PTransfer(Base):
    __tablename__ = "p2p_transfers"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    idempotency_key = Column(String(100), unique=True, index=True, nullable=False)
    sender_wallet_id = Column(Integer, ForeignKey("wallets.id"), nullable=False)
    receiver_wallet_id = Column(Integer, ForeignKey("wallets.id"), nullable=False)
    amount = Column(Numeric(18, 2), nullable=False)
    status = Column(Enum(TransferStatus), default=TransferStatus.INITIATED, nullable=False)
    note = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        CheckConstraint("amount > 0", name="check_transfer_amount_positive"),
    )


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id = Column(Integer, primary_key=True, index=True)
    transfer_id = Column(String(36), ForeignKey("p2p_transfers.id"), index=True, nullable=False)
    wallet_id = Column(Integer, ForeignKey("wallets.id"), index=True, nullable=False)
    entry_type = Column(Enum(EntryType), nullable=False)
    amount = Column(Numeric(18, 2), nullable=False)
    balance_after = Column(Numeric(18, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    wallet = relationship("Wallet", back_populates="ledger_entries")
