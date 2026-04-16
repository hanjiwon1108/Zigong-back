# Zigong Backend

자공(Zigong) 서비스의 백엔드 API 서버입니다.
FastAPI 기반으로 사용자 정보, 거래 내역, 소비 패턴 분석, 이상 지출 탐지 API를 제공합니다.

## 1. 기술 스택

- Python 3.12
- FastAPI
- Uvicorn
- Pandas / NumPy
- scikit-learn

## 2. 기능 개요

- 사용자 정보 조회
- 사용자 거래 내역 조회 (최신순 정렬)
- 소비 패턴 분석
  - 충동 소비 비율 산출
  - 소비 유형 분류 (충동형/균형형/계획형)
  - 1년/3년/5년 자산 예측
- 이상 지출 탐지
  - Isolation Forest 기반으로 비정상 결제 탐지

## 3. API 목록

기본 URL: `http://localhost:8000`

- `GET /`
  - 서버 상태 확인
- `GET /api/user/{user_id}`
  - 사용자 정보 반환
- `GET /api/transactions/{user_id}`
  - 사용자 거래 내역 반환 (날짜/시간 내림차순)
- `GET /api/user/{user_id}/analytics`
  - 소비 분석 결과 반환
- `GET /api/user/{user_id}/anomalies`
  - 이상 소비 탐지 결과 반환

FastAPI 문서:

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## 4. 설치 및 실행

`backend` 폴더에서 실행합니다.

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## 5. 프로젝트 구조

```text
backend/
  main.py
  requirements.txt
  data/
    dummy_generator.py
  models/
    domain.py
  services/
    ai_analytics.py
```

## 6. 데이터 흐름

1. `data/dummy_generator.py`에서 더미 사용자/거래 데이터 제공
2. `main.py`에서 라우팅 및 API 응답 처리
3. `services/ai_analytics.py`에서 분석/탐지 로직 수행
4. `models/domain.py`의 Pydantic 모델로 응답 형식 보장

## 7. CORS 정책

현재 개발 편의를 위해 모든 Origin(`*`) 허용 상태입니다.
운영 환경에서는 허용 도메인을 제한하는 것을 권장합니다.

## 8. 의존성 관리

의존성은 `requirements.txt`에서 관리합니다.
패키지 변경 시 아래와 같이 고정 버전을 갱신합니다.

```bash
pip freeze > requirements.txt
```

## 9. 개발 시 주의사항

- `venv/`는 Git 추적 대상이 아닙니다.
- 모델/스키마 변경 시 프론트 응답 구조와 함께 검토합니다.
- 분석 로직 변경 시 샘플 데이터로 회귀 검증을 권장합니다.

## 10. Git 커밋 컨벤션

아래 타입을 기준으로 커밋합니다.

- `feat`: 새로운 기능 추가
- `fix`: 버그 수정
- `docs`: 문서 관련
- `style`: 스타일 변경
- `refactor`: 코드 리팩토링
- `test`: 테스트 관련 코드
- `build`: 빌드 관련 파일 수정
- `ci`: CI 설정 파일 수정
- `perf`: 성능 개선
- `chore`: 그 외 자잘한 수정
