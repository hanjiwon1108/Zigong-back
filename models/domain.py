from pydantic import BaseModel
from typing import List, Optional

class Transaction(BaseModel):
    id: int
    user_id: int
    date: str
    time: str
    category: str
    amount: int
    description: str

class User(BaseModel):
    id: int
    name: str
    monthly_income: int
    total_assets: int

class AssetPrediction(BaseModel):
    year: int
    predicted_amount: int

class UserAnalytics(BaseModel):
    user_id: int
    consumption_type: str
    impulse_ratio: float
    total_spent_last_30_days: int
    predictions: List[AssetPrediction]
