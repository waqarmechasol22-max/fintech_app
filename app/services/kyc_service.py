from datetime import datetime, time, timezone
from decimal import Decimal
from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models import EntryType, KYCProfile, KYCStatus, LedgerEntry, Wallet


def verify_kyc_biometric(
    db: Session,
    user_id: int,
    cnic_number: str,
    biometric_token: str,
) -> KYCProfile:
    """Simulates NADRA biometric e-KYC verification and upgrades the user to Tier 1."""
    kyc = db.query(KYCProfile).filter(KYCProfile.user_id == user_id).first()
    if not kyc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="KYC profile not found.",
        )

    if kyc.cnic_number != cnic_number:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Submitted CNIC does not match registered profile.",
        )

    if kyc.status == KYCStatus.VERIFIED:
        return kyc

    # Simulated NADRA check (in production, call NADRA Verisys middleware API here)
    if not biometric_token.startswith("NADRA_OK_"):
        kyc.status = KYCStatus.REJECTED
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Biometric verification failed. Token must start with 'NADRA_OK_'.",
        )

    # Upgrade to Tier 1 (SBP Biometric Verified Account)
    kyc.status = KYCStatus.VERIFIED
    kyc.kyc_tier = 1
    kyc.daily_transfer_limit = Decimal("200000.00")
    kyc.verified_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(kyc)
    return kyc


def check_daily_kyc_limit(db: Session, wallet: Wallet, amount: Decimal) -> None:
    """Ensures the transfer does not exceed the sender's daily KYC tier limit."""
    kyc = db.query(KYCProfile).filter(KYCProfile.user_id == wallet.user_id).first()
    if not kyc or kyc.status == KYCStatus.REJECTED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Transfers blocked: KYC status is rejected or missing.",
        )

    # Sum all DEBIT ledger entries for this wallet since midnight UTC today
    today_start = datetime.combine(datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc)
    spent_today = (
        db.query(func.coalesce(func.sum(LedgerEntry.amount), Decimal("0.00")))
        .filter(
            LedgerEntry.wallet_id == wallet.id,
            LedgerEntry.entry_type == EntryType.DEBIT,
            LedgerEntry.created_at >= today_start,
        )
        .scalar()
    )

    if (spent_today + amount) > kyc.daily_transfer_limit:
        remaining = max(Decimal("0.00"), kyc.daily_transfer_limit - spent_today)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Daily KYC Tier {kyc.kyc_tier} limit exceeded. "
                f"Remaining daily limit: PKR {remaining:.2f}."
            ),
        )
