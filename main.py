import sqlite3
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from data.dummy_generator import dummy_user, generate_dummy_transactions
from data.db import (
    init_db,
    create_user,
    verify_user,
    create_session,
    get_user_by_id,
    get_transactions_for_user,
    insert_transactions,
    get_user_by_email,
    get_transaction_count,
    update_user,
    get_financial_products,
    add_financial_product,
    delete_financial_product,
)
from models.domain import (
    SignupRequest, LoginRequest, AuthResponse, UpdateUserRequest,
    FinancialProductRequest,
)
from services.fss_api import get_saving_products, get_deposit_products, warm_cache
from services.ai_analytics import analyze_consumption_pattern, detect_anomalies, train_anomaly_model

app = FastAPI(title="자공 API Backend")

init_db()
seed_user = get_user_by_id(1)
if seed_user is None:
    seed_user = create_user(
        name=dummy_user.name,
        email=dummy_user.email.lower(),
        password="password123",
        monthly_income=dummy_user.monthly_income,
        total_assets=dummy_user.total_assets,
    )
if get_transaction_count(seed_user.id) == 0:
    insert_transactions(generate_dummy_transactions(seed_user.id, days=180))
train_anomaly_model(get_transactions_for_user(seed_user.id))
warm_cache()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)


@app.exception_handler(Exception)
def handle_unexpected_error(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "서버 오류가 발생했습니다."})

@app.get("/")
def read_root():
    return {"message": "자공 AI API 서버 구동 중"}

@app.post("/api/auth/signup", response_model=AuthResponse)
def signup(payload: SignupRequest):
    if not payload.email.strip():
        raise HTTPException(status_code=422, detail="이메일을 입력해주세요.")
    if not payload.password:
        raise HTTPException(status_code=422, detail="비밀번호를 입력해주세요.")
    if payload.monthly_income < 0 or payload.total_assets < 0:
        raise HTTPException(status_code=422, detail="금액은 0 이상이어야 합니다.")
    if len(payload.password) < 6:
        raise HTTPException(status_code=422, detail="비밀번호는 6자 이상이어야 합니다.")
    existing = get_user_by_email(payload.email)
    if existing:
        raise HTTPException(status_code=409, detail="이미 등록된 이메일입니다.")
    try:
        user = create_user(
            name=payload.name,
            email=payload.email,
            password=payload.password,
            monthly_income=payload.monthly_income,
            total_assets=payload.total_assets,
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="이미 등록된 이메일입니다.") from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail="회원가입에 실패했습니다.") from exc
    token = create_session(user.id)
    return AuthResponse(token=token, user=user)


@app.post("/api/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest):
    if not payload.email.strip():
        raise HTTPException(status_code=422, detail="이메일을 입력해주세요.")
    if not payload.password:
        raise HTTPException(status_code=422, detail="비밀번호를 입력해주세요.")
    user = verify_user(payload.email, payload.password)
    if not user:
        raise HTTPException(status_code=401, detail="이메일 또는 비밀번호가 올바르지 않습니다.")
    token = create_session(user.id)
    return AuthResponse(token=token, user=user)

@app.get("/api/user/{user_id}")
def get_user_info(user_id: int):
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    return user


@app.put("/api/user/{user_id}")
def update_user_info(user_id: int, payload: UpdateUserRequest):
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    existing = get_user_by_email(payload.email)
    if existing and existing["id"] != user_id:
        raise HTTPException(status_code=409, detail="이미 등록된 이메일입니다.")
    if payload.monthly_income < 0 or payload.total_assets < 0:
        raise HTTPException(status_code=422, detail="금액은 0 이상이어야 합니다.")
    try:
        return update_user(
            user_id=user_id,
            name=payload.name,
            email=payload.email,
            monthly_income=payload.monthly_income,
            total_assets=payload.total_assets,
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="이미 등록된 이메일입니다.") from exc

@app.get("/api/transactions/{user_id}")
def get_transactions(user_id: int):
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    return get_transactions_for_user(user_id)

@app.get("/api/user/{user_id}/analytics")
def get_user_analytics(user_id: int):
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    user_tx = get_transactions_for_user(user_id)
    return analyze_consumption_pattern(user_tx, user)

@app.get("/api/user/{user_id}/anomalies")
def get_user_anomalies(user_id: int):
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    user_tx = get_transactions_for_user(user_id)
    return detect_anomalies(user_tx, user_id)


# ── 금융상품 (금감원 API) ──────────────────────────────────────────
@app.get("/api/fss/saving-products")
def fss_saving_products():
    return get_saving_products()


@app.get("/api/fss/deposit-products")
def fss_deposit_products():
    return get_deposit_products()


# ── 사용자 금융상품 등록/조회/삭제 ────────────────────────────────
@app.get("/api/user/{user_id}/financial-products")
def list_user_financial_products(user_id: int):
    return get_financial_products(user_id)


@app.post("/api/user/{user_id}/financial-products", status_code=201)
def create_user_financial_product(user_id: int, body: FinancialProductRequest):
    product_id = add_financial_product(
        user_id=user_id,
        product_type=body.product_type,
        fin_prdt_nm=body.fin_prdt_nm,
        kor_co_nm=body.kor_co_nm,
        monthly_amount=body.monthly_amount,
        intr_rate=body.intr_rate,
        save_trm=body.save_trm,
        start_date=body.start_date,
    )
    return {"id": product_id}


@app.delete("/api/user/{user_id}/financial-products/{product_id}")
def remove_user_financial_product(user_id: int, product_id: int):
    if not delete_financial_product(product_id, user_id):
        raise HTTPException(status_code=404, detail="상품을 찾을 수 없습니다.")
    return {"ok": True}
