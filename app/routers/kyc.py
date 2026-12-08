from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import KYCProfile, User
from app.schemas import KYCResponse, KYCSubmitRequest
from app.security import get_current_user
from app.services.kyc_service import verify_kyc_biometric

router = APIRouter(prefix="/kyc", tags=["KYC Compliance"])


@router.get("/status", response_model=KYCResponse)
def get_kyc_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    kyc = db.query(KYCProfile).filter(KYCProfile.user_id == current_user.id).first()
    if not kyc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="KYC record not found.")
    return kyc


@router.post("/verify", response_model=KYCResponse)
def submit_biometric_kyc(
    payload: KYCSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return verify_kyc_biometric(
        db=db,
        user_id=current_user.id,
        cnic_number=payload.cnic_number,
        biometric_token=payload.biometric_token,
    )
