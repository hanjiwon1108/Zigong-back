import os
import urllib.request
import urllib.parse
import json
import ssl
import threading
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

FSS_AUTH = os.getenv("FSS_AUTH_KEY", "")
BASE_URL = "https://finlife.fss.or.kr/finlifeapi"
CACHE_TTL = timedelta(hours=6)
REQUEST_TIMEOUT = 30

_cache: dict = {}
_cache_lock = threading.Lock()
_ssl_ctx = ssl.create_default_context()
_ssl_ctx.check_hostname = False
_ssl_ctx.verify_mode = ssl.CERT_NONE


def _get(endpoint: str, params: dict) -> dict:
    url = f"{BASE_URL}/{endpoint}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, context=_ssl_ctx, timeout=REQUEST_TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _fetch(endpoint: str, top_fin_grp_no: str = "020000") -> list:
    key = endpoint
    now = datetime.now()
    with _cache_lock:
        cached = _cache.get(key)
        if cached and now - cached["ts"] < CACHE_TTL:
            return cached["data"]
        # 캐시가 만료됐어도 FSS가 불안정할 수 있으니 stale 데이터를 즉시 반환하고 백그라운드 갱신
        stale = cached["data"] if cached else None

    if stale is not None:
        threading.Thread(target=_refresh_cache, args=(endpoint, top_fin_grp_no), daemon=True).start()
        return stale

    # 캐시가 아예 없으면 동기로 한 번 시도, 실패 시 빈 배열
    try:
        return _refresh_cache(endpoint, top_fin_grp_no)
    except Exception as e:
        logger.warning(f"FSS {endpoint} 로드 실패 (빈 배열 반환): {e}")
        return []


def _refresh_cache(endpoint: str, top_fin_grp_no: str = "020000") -> list:
    base_list, option_list = [], []
    page = 1
    while True:
        data = _get(endpoint, {"auth": FSS_AUTH, "topFinGrpNo": top_fin_grp_no, "pageNo": page})
        result = data.get("result", {})
        base_list.extend(result.get("baseList", []))
        option_list.extend(result.get("optionList", []))
        if page >= result.get("max_page_no", 1):
            break
        page += 1

    options_by_code: dict = {}
    for opt in option_list:
        code = opt["fin_prdt_cd"]
        options_by_code.setdefault(code, []).append(opt)

    merged = []
    for prod in base_list:
        code = prod["fin_prdt_cd"]
        opts = options_by_code.get(code, [])
        best_opt = max(opts, key=lambda o: o.get("intr_rate") or 0) if opts else None
        merged.append({**prod, "best_option": best_opt, "options": opts})

    with _cache_lock:
        _cache[endpoint] = {"ts": datetime.now(), "data": merged}
    logger.info(f"FSS {endpoint} 캐시 갱신 완료 ({len(merged)}개)")
    return merged


def get_saving_products() -> list:
    return _fetch("savingProductsSearch.json")


def get_deposit_products() -> list:
    return _fetch("depositProductsSearch.json")


def warm_cache() -> None:
    """서버 시작 시 백그라운드에서 FSS 캐시를 미리 채웁니다."""
    def _warm():
        for name, fn in [("적금", get_saving_products), ("예금", get_deposit_products)]:
            try:
                fn()
                logger.info(f"FSS {name} 캐시 워밍 완료")
            except Exception as e:
                logger.warning(f"FSS {name} 캐시 워밍 실패: {e}")
    threading.Thread(target=_warm, daemon=True).start()
