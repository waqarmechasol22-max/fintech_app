from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import KYCProfile, User, Wallet
from app.schemas import (
    TokenResponse,
    UserLoginRequest,
    UserProfileResponse,
    UserRegisterRequest,
)
from app.security import (
    create_access_token,
    get_current_user,
    hash_secret,
    verify_secret,
)

router = APIRouter(prefix="/users", tags=["Users & Single-Device Auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    # Check duplicate phone or CNIC
    if db.query(User).filter(User.phone_number == payload.phone_number).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Phone number already registered.",
        )
    if db.query(KYCProfile).filter(KYCProfile.cnic_number == payload.cnic_number).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="CNIC number already registered.",
        )

    try:
        # Create User bound to initial device
        new_user = User(
            full_name=payload.full_name,
            phone_number=payload.phone_number,
            hashed_password=hash_secret(payload.password),
            hashed_pin=hash_secret(payload.transaction_pin),
            active_device_id=payload.device_id,
            session_version=1,
        )
        db.add(new_user)
        db.flush()

        # Create Tier 0 KYC Profile (PKR 50,000 daily limit)
        kyc_profile = KYCProfile(
            user_id=new_user.id,
            cnic_number=payload.cnic_number,
        )

        # Create PKR Wallet with PKR 10,000 sandbox seed balance for testing
        wallet = Wallet(
            user_id=new_user.id,
            currency="PKR",
            balance=Decimal("10000.00"),
        )

        db.add_all([kyc_profile, wallet])
        db.commit()
        db.refresh(new_user)

        token = create_access_token(
            user_id=new_user.id,
            device_id=new_user.active_device_id,
            session_version=new_user.session_version,
        )

        return TokenResponse(
            access_token=token,
            device_id=new_user.active_device_id,
            message="Account created with PKR 10,000.00 test balance and bound to this device.",
        )
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed. Transaction rolled back.",
        ) from exc


@router.post("/login", response_model=TokenResponse)
def login_user(payload: UserLoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.phone_number == payload.phone_number).first()
    if not user or not verify_secret(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid phone number or password.",
        )

    # Single-Device Enforcement: Bind new device and increment session_version
    previous_device = user.active_device_id
    user.active_device_id = payload.device_id
    user.session_version += 1
    db.commit()
    db.refresh(user)

    token = create_access_token(
        user_id=user.id,
        device_id=user.active_device_id,
        session_version=user.session_version,
    )

    msg = "Login successful."
    if previous_device and previous_device != payload.device_id:
        msg = f"Logged in on new device ({payload.device_id}). Previous device session terminated."

    return TokenResponse(
        access_token=token,
        device_id=user.active_device_id,
        message=msg,
    )


@router.get("/me", response_model=UserProfileResponse)
def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user
