from decimal import Decimal
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.models import (
    EntryType,
    LedgerEntry,
    P2PTransfer,
    TransferStatus,
    User,
    Wallet,
)
from app.security import verify_secret
from app.services.kyc_service import check_daily_kyc_limit


def execute_p2p_transfer(
    db: Session,
    sender: User,
    receiver_phone: str,
    amount: Decimal,
    transaction_pin: str,
    idempotency_key: str,
    note: Optional[str] = None,
) -> dict:
    """Executes an ACID-compliant, double-entry P2P wallet transfer."""

    # 1. Verify 4-digit transaction PIN
    if not verify_secret(transaction_pin, sender.hashed_pin):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid 4-digit transaction PIN.",
        )

    # 2. Idempotency Guard (prevents double-spending on network retries)
    existing_transfer = (
        db.query(P2PTransfer)
        .filter(P2PTransfer.idempotency_key == idempotency_key)
        .first()
    )
    if existing_transfer:
        sender_debit = (
            db.query(LedgerEntry)
            .filter(
                LedgerEntry.transfer_id == existing_transfer.id,
                LedgerEntry.entry_type == EntryType.DEBIT,
            )
            .first()
        )
        return {
            "transfer_id": existing_transfer.id,
            "status": existing_transfer.status,
            "amount": existing_transfer.amount,
            "sender_balance_after": sender_debit.balance_after,
            "note": existing_transfer.note,
            "created_at": existing_transfer.created_at,
        }

    # 3. Lookup recipient and prevent self-transfers
    if sender.phone_number == receiver_phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot transfer funds to your own wallet.",
        )

    receiver = db.query(User).filter(User.phone_number == receiver_phone, User.is_active == True).first()
    if not receiver or not receiver.wallet or not sender.wallet:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipient wallet not found or inactive.",
        )

    # 4. Begin Atomic ACID Transaction with Deadlock-Safe Row Locking
    try:
        # Always lock rows in ascending ID order to prevent deadlocks
        wallet_ids = sorted([sender.wallet.id, receiver.wallet.id])
        locked_wallets = (
            db.query(Wallet)
            .filter(Wallet.id.in_(wallet_ids))
            .order_by(Wallet.id.asc())
            .with_for_update()
            .all()
        )
        wallet_map = {w.id: w for w in locked_wallets}
        sender_wallet = wallet_map[sender.wallet.id]
        receiver_wallet = wallet_map[receiver.wallet.id]

        # 5. Enforce KYC daily limit & sufficient balance
        check_daily_kyc_limit(db, sender_wallet, amount)

        if sender_wallet.balance < amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient balance. Available: PKR {sender_wallet.balance:.2f}.",
            )

        # 6. Create Transfer Record
        transfer = P2PTransfer(
            idempotency_key=idempotency_key,
            sender_wallet_id=sender_wallet.id,
            receiver_wallet_id=receiver_wallet.id,
            amount=amount,
            status=TransferStatus.SETTLED,
            note=note,
        )
        db.add(transfer)
        db.flush()  # Generates transfer.id before writing ledger entries

        # 7. Calculate new balances
        sender_new_balance = sender_wallet.balance - amount
        receiver_new_balance = receiver_wallet.balance + amount

        sender_wallet.balance = sender_new_balance
        receiver_wallet.balance = receiver_new_balance

        # 8. Write Double-Entry Ledger Rows (DEBIT + CREDIT must balance to zero)
        debit_entry = LedgerEntry(
            transfer_id=transfer.id,
            wallet_id=sender_wallet.id,
            entry_type=EntryType.DEBIT,
            amount=amount,
            balance_after=sender_new_balance,
        )
        credit_entry = LedgerEntry(
            transfer_id=transfer.id,
            wallet_id=receiver_wallet.id,
            entry_type=EntryType.CREDIT,
            amount=amount,
            balance_after=receiver_new_balance,
        )
        db.add_all([debit_entry, credit_entry])

        # 9. Commit entire transaction atomically
        db.commit()
        db.refresh(transfer)

        return {
            "transfer_id": transfer.id,
            "status": transfer.status,
            "amount": transfer.amount,
            "sender_balance_after": sender_new_balance,
            "note": transfer.note,
            "created_at": transfer.created_at,
        }

    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Transfer failed due to an internal ledger error. All changes rolled back.",
        ) from exc
