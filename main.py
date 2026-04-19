from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from data.dummy_generator import dummy_user, dummy_transactions
from services.ai_analytics import analyze_consumption_pattern, detect_anomalies

app = FastAPI(title="자공 API Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"message": "자공 AI API 서버 구동 중"}

@app.get("/api/user/{user_id}")
def get_user_info(user_id: int):
    return dummy_user

@app.get("/api/transactions/{user_id}")
def get_transactions(user_id: int):
    sorted_tx = sorted(dummy_transactions, key=lambda x: (x.date, x.time), reverse=True)
    return [t for t in sorted_tx if t.user_id == user_id]

@app.get("/api/user/{user_id}/analytics")
def get_user_analytics(user_id: int):
    user_tx = [t for t in dummy_transactions if t.user_id == user_id]
    return analyze_consumption_pattern(user_tx, dummy_user)

@app.get("/api/user/{user_id}/anomalies")
def get_user_anomalies(user_id: int):
    user_tx = [t for t in dummy_transactions if t.user_id == user_id]
    return detect_anomalies(user_tx)
