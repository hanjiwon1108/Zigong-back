import random
from datetime import datetime, timedelta
from models.domain import Transaction, User

def generate_dummy_user() -> User:
    return User(
        id=1,
        name="치킨집",
        email="chicken@example.com",
        monthly_income=3000000,
        total_assets=10000000
    )

def generate_dummy_transactions(user_id: int, days: int = 180) -> list[Transaction]:
    categories = ['식비', '배달', '카페', '쇼핑', '교통', '구독 서비스']
    weights = [0.3, 0.2, 0.1, 0.2, 0.15, 0.05]
    
    transactions = []
    base_date = datetime.now() - timedelta(days=days)
    
    t_id = 1
    for day in range(days):
        current_date = base_date + timedelta(days=day)
        daily_count = random.randint(1, 5) # 하루 1~5회 결제
        for _ in range(daily_count):
            hour = random.randint(8, 23)
            minute = random.randint(0, 59)
            trans_date = current_date.strftime("%Y-%m-%d")
            trans_time = f"{hour:02d}:{minute:02d}"
            
            category = random.choices(categories, weights=weights)[0]
            
            if category == '배달':
                amount = random.randint(15, 40) * 1000
                description = random.choice(["배달의민족", "요기요", "쿠팡이츠"])
            elif category == '식비':
                amount = random.randint(8, 20) * 1000
                description = random.choice(["김밥천국", "백반집", "고깃집", "맥도날드"])
            elif category == '카페':
                amount = random.randint(3, 8) * 1000
                description = random.choice(["스타벅스", "메가커피", "이디야", "투썸플레이스"])
            elif category == '쇼핑':
                amount = random.randint(30, 150) * 1000
                description = random.choice(["무신사", "쿠팡", "네이버페이", "에이블리"])
            elif category == '교통':
                amount = random.randint(1, 5) * 1000
                description = random.choice(["지하철", "택시", "버스"])
            else:
                amount = random.randint(5, 15) * 1000
                description = random.choice(["넷플릭스", "유튜브 프리미엄", "스포티파이"])
                
            transactions.append(Transaction(
                id=t_id,
                user_id=user_id,
                date=trans_date,
                time=trans_time,
                category=category,
                amount=amount,
                description=description
            ))
            t_id += 1
            
    return transactions

# 인메모리 스토어 (데이터베이스 대체)
dummy_user = generate_dummy_user()
dummy_transactions = generate_dummy_transactions(dummy_user.id, days=180) # 과거 6개월 치 생성
