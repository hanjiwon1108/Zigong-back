import json
import os
from datetime import datetime
from typing import List, Dict, Any, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from models.domain import Transaction, AssetPrediction, User, UserAnalytics

MODEL_DIR = os.getenv("MODEL_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))
MODEL_META_PATH = os.path.join(MODEL_DIR, "anomaly_model.json")
MODEL_ARTIFACT_PATH = os.path.join(MODEL_DIR, "anomaly_model.joblib")
def _anomaly_cache_path(user_id: int) -> str:
    return os.path.join(MODEL_DIR, f"anomaly_cache_{user_id}.json")


def _load_anomaly_cache(user_id: int) -> List[dict] | None:
    path = _anomaly_cache_path(user_id)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _save_anomaly_cache(results: List[dict], user_id: int) -> None:
    _ensure_model_dir()
    with open(_anomaly_cache_path(user_id), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, default=str)


def _ensure_model_dir() -> None:
    os.makedirs(MODEL_DIR, exist_ok=True)


def _robust_z_scores(amount_series: pd.Series) -> pd.Series:
    series = pd.Series(amount_series, dtype="float64")
    median_amount = float(series.median())
    deviation = (series - median_amount).abs()
    mad = float(deviation.median())
    scale = mad if mad > 0 else float(amount_series.std())
    if scale == 0 or scale != scale:
        scale = 1.0
    robust_z = 0.6745 * deviation / scale
    return robust_z


def _load_model_meta() -> Dict[str, Any]:
    if not os.path.exists(MODEL_META_PATH):
        return {"threshold": 3.5}
    with open(MODEL_META_PATH, "r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, dict):
        return {"threshold": 3.5}
    threshold = data.get("threshold", 3.5)
    try:
        threshold = float(threshold)
    except (TypeError, ValueError):
        threshold = 3.5
    data["threshold"] = threshold
    return data


def _save_model_meta(meta: Dict[str, Any]) -> None:
    _ensure_model_dir()
    with open(MODEL_META_PATH, "w", encoding="utf-8") as file:
        json.dump(meta, file, ensure_ascii=False)


def _load_anomaly_pipeline() -> Optional[Pipeline]:
    if not os.path.exists(MODEL_ARTIFACT_PATH):
        return None
    try:
        return joblib.load(MODEL_ARTIFACT_PATH)
    except Exception:
        return None


def _build_training_signature(transactions: List[Transaction]) -> str:
    if not transactions:
        return "0-0"
    max_id = max((t.id for t in transactions if t.id is not None), default=0)
    return f"{len(transactions)}-{max_id}"


def _base_transactions_frame(transactions: List[Transaction]) -> pd.DataFrame:
    df = pd.DataFrame([t.model_dump() for t in transactions])
    df['datetime'] = pd.to_datetime(df['date'] + " " + df['time'], errors='coerce')
    df['hour'] = df['datetime'].dt.hour.fillna(0).astype(int)
    df['day_of_week'] = df['datetime'].dt.dayofweek.fillna(0).astype(int)
    return df


def _build_feature_frame(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()
    work['amount'] = pd.to_numeric(work['amount'], errors='coerce').fillna(0.0)
    work['amount_log'] = np.log1p(work['amount'].astype(float))
    work['category'] = work['category'].astype(str)
    # 금액 비중을 높이기 위해 amount_log를 3배 가중
    work['amount_log_w'] = work['amount_log'] * 3.0
    return work[['amount_log_w', 'hour', 'day_of_week', 'category']]


def _create_pipeline(contamination: float) -> Pipeline:
    preprocessor = ColumnTransformer(
        [
            ("num", StandardScaler(), ['amount_log_w', 'hour', 'day_of_week']),
            ("cat", OneHotEncoder(handle_unknown="ignore"), ['category']),
        ]
    )
    model = IsolationForest(
        n_estimators=200,
        contamination=contamination,
        random_state=42,
    )
    return Pipeline([
        ("prep", preprocessor),
        ("clf", model),
    ])


def train_anomaly_model(transactions: List[Transaction]) -> Dict[str, float]:
    if not transactions:
        meta = _load_model_meta()
        return {"threshold": float(meta.get("threshold", 3.5))}

    df = _base_transactions_frame(transactions)
    df = df.sort_values('datetime')

    amount_series = pd.Series(df['amount'], dtype="float64")
    robust_z = _robust_z_scores(amount_series)
    threshold = float(max(robust_z.quantile(0.97), 3.0)) if len(df) >= 10 else 3.5

    signature = _build_training_signature(transactions)
    meta = _load_model_meta()
    if meta.get("data_signature") == signature and os.path.exists(MODEL_ARTIFACT_PATH):
        meta["threshold"] = threshold
        _save_model_meta(meta)
        return {"threshold": float(meta.get("threshold", 3.5))}

    min_samples = 30
    if len(df) < min_samples:
        meta.update({
            "threshold": threshold,
            "trained": False,
            "trained_samples": len(df),
            "data_signature": signature,
            "trained_at": datetime.utcnow().isoformat(),
            "reason": "insufficient_samples",
        })
        _save_model_meta(meta)
        return {"threshold": float(meta.get("threshold", 3.5))}

    recent_window = min(2000, len(df))
    df = df.tail(recent_window)
    features = _build_feature_frame(df)

    estimated = float((robust_z > 3.0).mean()) if len(robust_z) else 0.03
    contamination = min(max(estimated, 0.01), 0.1)

    pipeline = _create_pipeline(contamination)
    pipeline.fit(features)

    _ensure_model_dir()
    joblib.dump(pipeline, MODEL_ARTIFACT_PATH)

    meta.update({
        "threshold": threshold,
        "trained": True,
        "trained_samples": len(features),
        "data_signature": signature,
        "trained_at": datetime.utcnow().isoformat(),
        "contamination": contamination,
        "model_version": 2,
    })
    _save_model_meta(meta)

    return {"threshold": float(meta.get("threshold", 3.5))}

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

def detect_anomalies(transactions: List[Transaction], user_id: int = 0) -> List[dict]:
    cached = _load_anomaly_cache(user_id)
    if cached is not None:
        return cached
    results = _run_detect_anomalies(transactions)
    _save_anomaly_cache(results, user_id)
    return results


def _run_detect_anomalies(transactions: List[Transaction]) -> List[dict]:
    if len(transactions) < 10:
        return []

    df = _base_transactions_frame(transactions)
    amount_series = pd.Series(df['amount'], dtype="float64")

    # ── 1단계: IsolationForest (학습된 모델 있을 때만) ──────────────
    pipeline = _load_anomaly_pipeline()
    if pipeline is not None:
        features = _build_feature_frame(df)
        if len(features) > 0:
            preds = pipeline.predict(features)
            scores = pipeline.decision_function(features)
            df['if_anomaly'] = (preds == -1).astype(int)
            df['if_score'] = (-scores).astype(float)
        else:
            df['if_anomaly'] = 0
            df['if_score'] = 0.0
    else:
        df['if_anomaly'] = 0
        df['if_score'] = 0.0

    # ── 2단계: 카테고리별 통계 기반 규칙 판정 ────────────────────────
    category_stats = df.groupby('category')['amount'].agg(['mean', 'std', 'count'])
    overall_mean = float(amount_series.mean())
    overall_std = float(amount_series.std()) if not np.isnan(amount_series.std()) else 0.0
    night_mask = (df['hour'] >= 22) | (df['hour'] <= 5)
    night_ratio = float(night_mask.mean()) if len(df) else 0.0

    def is_rule_anomaly(row) -> tuple[bool, list[str]]:
        reasons = []
        amount = float(row['amount'])
        category = str(row['category'])
        hour = int(row['hour'])

        cat_stat = category_stats.loc[category] if category in category_stats.index else None

        # 카테고리별 평균의 3배 초과 (충분한 샘플 있을 때)
        if cat_stat is not None and cat_stat['count'] >= 5:
            cat_mean = float(cat_stat['mean'])
            cat_std = float(cat_stat['std']) if not np.isnan(cat_stat['std']) else 0.0
            if cat_std > 0 and amount > cat_mean + 3 * cat_std:
                reasons.append(f"{category} 평균({int(cat_mean):,}원)보다 {int(amount / cat_mean)}배 큰 지출입니다.")
            elif amount > cat_mean * 4:
                reasons.append(f"{category} 평균({int(cat_mean):,}원) 대비 비정상적으로 큰 금액입니다.")

        # 전체 평균 3sigma 초과
        if overall_std > 0 and amount > overall_mean + 3 * overall_std:
            reasons.append(f"전체 지출 평균({int(overall_mean):,}원) 대비 극단적으로 큰 지출입니다.")

        # 새벽 결제 (평소 야간 소비가 드문 경우만)
        is_night = hour >= 23 or hour <= 4
        if is_night and night_ratio < 0.05:
            reasons.append("평소 거의 없는 새벽 시간대 결제입니다.")

        return len(reasons) > 0, reasons

    df['rule_anomaly'] = False
    df['rule_reasons'] = [[] for _ in range(len(df))]
    for idx in df.index:
        flag, reasons = is_rule_anomaly(df.loc[idx])
        df.at[idx, 'rule_anomaly'] = flag
        df.at[idx, 'rule_reasons'] = reasons

    # ── 3단계: IF + 규칙 OR 결합, 단 IF 단독은 규칙으로 보강 필요 ───
    # IF만 잡혔는데 규칙 근거 없으면 제외 (노이즈 방지)
    df['anomaly'] = df['rule_anomaly'] | (
        (df['if_anomaly'] == 1) & (df['rule_anomaly'])
    )

    # 최대 10건, 최신순
    anomaly_df = df[df['anomaly']].copy()
    anomaly_df = anomaly_df.sort_values('datetime', ascending=False).head(10)

    results = []
    for _, row in anomaly_df.iterrows():
        category = str(row['category'])
        amount = float(row['amount'])
        cat_stat = category_stats.loc[category] if category in category_stats.index else None
        reasons = list(row['rule_reasons']) if row['rule_reasons'] else ["평소 패턴과 다른 소비입니다."]

        results.append({
            "id": row.get('id'),
            "date": str(row.get('date')),
            "category": category,
            "amount": int(amount),
            "description": row.get('description'),
            "reasons": reasons,
            "baseline": {
                "category_avg": int(cat_stat['mean']) if cat_stat is not None else None,
                "overall_avg": int(overall_mean),
                "night_ratio": round(night_ratio, 3),
            },
        })

    return results
