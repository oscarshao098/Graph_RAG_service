# services/api_service.py
import time

def fetch_from_external_api(payload: dict) -> list[dict]:
    keyword = payload.get("keyword")

    # 示意：外部 API 呼叫
    # 你實際會用 requests/httpx，含 timeout、重試策略、rate limit
    time.sleep(1)

    return [
        {"source": "api", "keyword": keyword, "items": [1, 2, 3]}
    ]
