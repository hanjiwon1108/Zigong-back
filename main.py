from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from data.dummy_generator import dummy_user, generate_dummy_transactions
from data.db import (
    init_db,
    create_user,
    get_user_by_id,
    get_transactions_for_user,
    insert_transactions,
    get_transaction_count,
)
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

@app.get("/api/user/{user_id}")
def get_user_info(user_id: int):
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    return user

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
