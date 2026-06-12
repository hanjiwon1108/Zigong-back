from pydantic import BaseModel, Field, ConfigDict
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
    email: str
    monthly_income: int
    total_assets: int

class UpdateUserRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    name: str = Field(..., min_length=1)
    email: str = Field(..., min_length=3)
    monthly_income: int = Field(0, alias="monthlyIncome")
    total_assets: int = Field(0, alias="totalAssets")

class SignupRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    name: str
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=6)
    monthly_income: int = Field(0, alias="monthlyIncome")
    total_assets: int = Field(0, alias="totalAssets")

class LoginRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=6)

class AuthResponse(BaseModel):
    token: str
    user: User

class AssetPrediction(BaseModel):
    year: int
    predicted_amount: int

class UserAnalytics(BaseModel):
    user_id: int
    consumption_type: str
    impulse_ratio: float
    total_spent_last_30_days: int
    predictions: List[AssetPrediction]


class FinancialProductRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    product_type: str
    fin_prdt_nm: str
    kor_co_nm: str
    monthly_amount: int = Field(..., alias="monthlyAmount")
    intr_rate: float = Field(..., alias="intrRate")
    save_trm: int = Field(..., alias="saveTrm")
    start_date: str = Field(..., alias="startDate")


class FinancialProductResponse(BaseModel):
    id: int
    user_id: int
    product_type: str
    fin_prdt_nm: str
    kor_co_nm: str
    monthly_amount: int
    intr_rate: float
    save_trm: int
    start_date: str
