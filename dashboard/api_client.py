from __future__ import annotations

import os
from typing import Any

import httpx

class APIError(RuntimeError):
    """Sanitized error raised for API communication failures."""    
    def __init__(self, message:str, status_code:int|None = None):
        super().__init__(message)
        self.status_code=status_code

class CCPPApiClient:
    def __init__(self, base_url:str, token:str|None=None, timeout_seconds:float=10.0, 
                 transport:http.BaseTransport|None = None,) -> None:

        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout= httpx.Timeout(timeout_seconds, connect=2.0, pool=2.0,)
        self.transport=transport

    @classmethod
    def from_env(cls)-> "CCPPApiClient":
        base_url=os.getenv("CCPP_API_BASE_URL", "http://localhost:8000")
        token=os.getenv("CCPP_API_TOKEN") or None
        return cls(base_url=base_url, token=token)

    def _request(self, method:str, path:str, json_body:dict[str, Any] | None = None,) -> dict[str, Any]:
        
        headers: dict[str, str]={}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        try:
            with httpx.Client(base_url=self.base_url, headers=headers, timeout=self.timeout, transport=self.transport,) as client:
                response=client.request(method, url=path, json=json_body,)

            if response.is_error:                 # جزئیات خطای 5xx را به کاربر UI نمایش نمی‌دهیم.
                if response.status_code >=500:
                    raise APIError("خطای داخلی سرویس تحلیل. لطفاً تیم پشتیبانی را مطلع کنید.", status_code=response.status_code,)
                detail=""
                try:
                    body=response.json()
                    raw_detail=body.get("detail")
                    if isinstance (raw_detail, str):
                        detail=raw_detail[:500]
                    elif isinstance(raw_detail, list):
                        detail=";".join(str(item.get("msg", "خطای ورودی")) for item in raw_detail if isinstance(item, dict))[:500]
                except ValueError:
                    pass

                message = detail or f"درخواست توسط API رد شد ({response.status_code})."
                raise APIError(message, status_code=response.status_code)

            try:
                result=response.json()
            except ValueError as exc:
                raise APIError("پاسخ API فرمت JSON معتبر ندارد.") from exc

            if not isinstance(result, dict):
                raise APIError("ساختار پاسخ API با قرارداد مورد انتظار سازگار نیست.")

            return result

        except APIError:
            raise

        except httpx.TimeoutException as exc:
            raise APIError("زمان انتظار برای پاسخ API تمام شد.") from exc
        except httpx.RequestError as exc:
            raise APIError("ارتباط با سرویس API برقرار نشد. آدرس و وضعیت سرویس را بررسی کنید.") from exc

    def health(self)-> dict[str, Any]:
        return self._request("GET", "/health")

    def predict(self, telemetry:dict[str, float])-> dict[str, Any]:
        return self._request("POST", "/predict", json_body=telemetry)
            
    def diagnose(self, payload:dict[str, float])-> dict[str, Any]:
        return self._request("POST", "/diagnose", json_body=payload)

    def simulate(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/simulate/what-if", json_body=payload)

    def sensitivity(self, telemetry: dict[str, float]) -> dict[str, Any]:
        return self._request("POST", "/analyze/sensitivity", json_body=telemetry,)

    def predict_batch(self, records: list[dict[str, float]]) -> dict[str, Any]:
        return self._request("POST", "/predict/batch", json_body={"records": records},)

        
                
                
        

















                