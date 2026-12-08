from typing import List
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import LedgerEntry, User, Wallet
from app.schemas import (
    LedgerEntryResponse,
    P2PTransferRequest,
    P2PTransferResponse,
    WalletResponse,
)
from app.security import get_current_user
from app.services.transfer_service import execute_p2p_transfer

router = APIRouter(prefix="/wallets", tags=["Wallets & P2P Core"])


@router.get("/me", response_model=WalletResponse)
def get_my_wallet(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if not wallet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Wallet not found.")
    return wallet


@router.post("/transfer", response_model=P2PTransferResponse)
def create_p2p_transfer(
    payload: P2PTransferRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=8),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return execute_p2p_transfer(
        db=db,
        sender=current_user,
        receiver_phone=payload.receiver_phone,
        amount=payload.amount,
        transaction_pin=payload.transaction_pin,
        idempotency_key=idempotency_key,
        note=payload.note,
    )


@router.get("/ledger", response_model=List[LedgerEntryResponse])
def get_my_ledger_entries(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if not wallet:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Wallet not found.")

    entries = (
        db.query(LedgerEntry)
        .filter(LedgerEntry.wallet_id == wallet.id)
        .order_by(LedgerEntry.created_at.desc())
        .all()
    )
    return entries
