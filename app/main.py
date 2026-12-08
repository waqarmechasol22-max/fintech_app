from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import Base, engine
from app.middleware.idempotency import FintechAuditAndIdempotencyMiddleware
from app.routers import kyc, users, wallets

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Fintech P2P Core API",
    description="ACID Double-Entry Ledger, e-KYC Tiers, Idempotency Middleware & Single-Device Auth",
    version="1.0.0",
)

app.add_middleware(FintechAuditAndIdempotencyMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router)
app.include_router(kyc.router)
app.include_router(wallets.router)

@app.get("/", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": "Fintech P2P Core"}
