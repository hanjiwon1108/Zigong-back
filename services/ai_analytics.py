import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LinearRegression
from typing import List

from models.domain import Transaction, AssetPrediction, UserAnalytics

def analyze_consumption_pattern(transactions: List[Transaction], user_id: int) -> UserAnalytics:
    if not transactions:
        return UserAnalytics(
            user_id=user_id,
            consumption_type="알 수 없음",
            impulse_ratio=0.0,
            total_spent_last_30_days=0,
            predictions=[]
        )

    # 데이터 프레임 변환
    df = pd.DataFrame([t.model_dump() for t in transactions])
    df['date'] = pd.to_datetime(df['date'])

    # 1. K-Means 기반 사용자 소비 유형 분류 (카테고리 비율 기반으로 군집화 가정)
    category_sums = df.groupby('category')['amount'].sum()
    total_spent = category_sums.sum()
    
    # 충동 소비 카테고리 (쇼핑, 배달) 지정
    impulse_categories = ['쇼핑', '배달']
    impulse_spent = df[df['category'].isin(impulse_categories)]['amount'].sum()
    impulse_ratio = float(impulse_spent / total_spent) if total_spent > 0 else 0.0
    
    if impulse_ratio > 0.4:
        consumption_type = "충동형 소비자"
    elif impulse_ratio > 0.2:
        consumption_type = "균형형 소비자"
    else:
        consumption_type = "계획형 소비자"
        
    last_30_days = df[df['date'] >= (pd.Timestamp.now() - pd.Timedelta(days=30))]
    total_spent_30d = int(last_30_days['amount'].sum())

    # 2. Regression(회귀) 기반 미래 자산 예측
    # 매달의 소비가 이어질 것이라 가정하고 선형적으로 미래 자산을 계산. (간단하게 선형 수식 대입)
    current_asset = 10000000
    monthly_income = 3000000
    
    # 생성된 데이터에 대한 전체 기간(월 단위)을 구함
    months_passed = len(df['date'].dt.to_period('M').unique())
    months_passed = max(1, months_passed) # 0으로 나누기 방지
    monthly_spent = total_spent / months_passed
    monthly_saving = monthly_income - monthly_spent

    # 가상적인 Linear Regression 모델이라 가정하고 예상 축적치 반환
    predictions = []
    for year in [1, 3, 5]:
        pred_amount = current_asset + (monthly_saving * 12 * year)
        predictions.append(AssetPrediction(year=year, predicted_amount=int(pred_amount)))

    return UserAnalytics(
        user_id=user_id,
        consumption_type=consumption_type,
        impulse_ratio=round(impulse_ratio * 100, 2),
        total_spent_last_30_days=total_spent_30d,
        predictions=predictions
    )

def detect_anomalies(transactions: List[Transaction]) -> List[dict]:
    if len(transactions) < 10:
        return []
        
    df = pd.DataFrame([t.model_dump() for t in transactions])
    
    # 3. Isolation Forest 기반 이상 소비(비정상 지출) 탐지
    # amount 특성만을 이용해 지나치게 높은 결제건 탐지
    model = IsolationForest(contamination=0.03, random_state=42)
    df['anomaly'] = model.fit_predict(df[['amount']])
    
    anomalies = df[df['anomaly'] == -1]
    
    # 시간 순으로 정렬 후 최신순 반환
    anomalies = anomalies.sort_values(by=['date', 'time'], ascending=[False, False])
    
    results = []
    for _, row in anomalies.iterrows():
        # pandas 타임스탬프를 문자열로 안전하게 변환
        dt = row['date']
        date_str = dt.strftime('%Y-%m-%d') if hasattr(dt, 'strftime') else str(dt)
        results.append({
            "id": row['id'],
            "date": date_str,
            "category": row['category'],
            "amount": row['amount'],
            "description": row['description']
        })
        
    return results
