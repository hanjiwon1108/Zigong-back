import pandas as pd
from sklearn.ensemble import IsolationForest
from typing import List, Optional

from models.domain import Transaction, AssetPrediction, User, UserAnalytics

def analyze_consumption_pattern(transactions: List[Transaction], user: User) -> UserAnalytics:
    if not transactions:
        return UserAnalytics(
            user_id=user.id,
            consumption_type="알 수 없음",
            impulse_ratio=0.0,
            total_spent_last_30_days=0,
            predictions=[]
        )

    df = pd.DataFrame([t.model_dump() for t in transactions])
    df['date'] = pd.to_datetime(df['date'])

    # 충동 소비 비율 산출 (쇼핑, 배달 기준)
    total_spent = df['amount'].sum()
    impulse_spent = df[df['category'].isin(['쇼핑', '배달'])]['amount'].sum()
    impulse_ratio = float(impulse_spent / total_spent) if total_spent > 0 else 0.0

    if impulse_ratio > 0.4:
        consumption_type = "충동형 소비자"
    elif impulse_ratio > 0.2:
        consumption_type = "균형형 소비자"
    else:
        consumption_type = "계획형 소비자"

    total_spent_30d = int(
        df[df['date'] >= (pd.Timestamp.now() - pd.Timedelta(days=30))]['amount'].sum()
    )

    # 선형 자산 예측: user 실제 수입/자산 기반
    months_passed = max(1, len(df['date'].dt.to_period('M').unique()))
    monthly_spent = total_spent / months_passed
    monthly_saving = user.monthly_income - monthly_spent

    predictions = [
        AssetPrediction(year=y, predicted_amount=int(user.total_assets + monthly_saving * 12 * y))
        for y in [1, 3, 5]
    ]

    return UserAnalytics(
        user_id=user.id,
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
