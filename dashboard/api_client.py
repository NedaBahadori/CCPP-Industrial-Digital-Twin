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
                 transport: httpx.BaseTransport | None = None,) -> None:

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

            if response.is_error:                 # Ø¬Ø²Ø¦ÛŒØ§Øª Ø®Ø·Ø§ÛŒ 5xx Ø±Ø§ Ø¨Ù‡ Ú©Ø§Ø±Ø¨Ø± UI Ù†Ù…Ø§ÛŒØ´ Ù†Ù…ÛŒâ€ŒØ¯Ù‡ÛŒÙ….
                if response.status_code >=500:
                    raise APIError("Ø®Ø·Ø§ÛŒ Ø¯Ø§Ø®Ù„ÛŒ Ø³Ø±ÙˆÛŒØ³ ØªØ­Ù„ÛŒÙ„. Ù„Ø·ÙØ§Ù‹ ØªÛŒÙ… Ù¾Ø´ØªÛŒØ¨Ø§Ù†ÛŒ Ø±Ø§ Ù…Ø·Ù„Ø¹ Ú©Ù†ÛŒØ¯.", status_code=response.status_code,)
                detail=""
                try:
                    body=response.json()
                    raw_detail=body.get("detail")
                    if isinstance (raw_detail, str):
                        detail=raw_detail[:500]
                    elif isinstance(raw_detail, list):
                        detail=";".join(str(item.get("msg", "Ø®Ø·Ø§ÛŒ ÙˆØ±ÙˆØ¯ÛŒ")) for item in raw_detail if isinstance(item, dict))[:500]
                except ValueError:
                    pass

                message = detail or f"Ø¯Ø±Ø®ÙˆØ§Ø³Øª ØªÙˆØ³Ø· API Ø±Ø¯ Ø´Ø¯ ({response.status_code})."
                raise APIError(message, status_code=response.status_code)

            try:
                result=response.json()
            except ValueError as exc:
                raise APIError("Ù¾Ø§Ø³Ø® API ÙØ±Ù…Øª JSON Ù…Ø¹ØªØ¨Ø± Ù†Ø¯Ø§Ø±Ø¯.") from exc

            if not isinstance(result, dict):
                raise APIError("Ø³Ø§Ø®ØªØ§Ø± Ù¾Ø§Ø³Ø® API Ø¨Ø§ Ù‚Ø±Ø§Ø±Ø¯Ø§Ø¯ Ù…ÙˆØ±Ø¯ Ø§Ù†ØªØ¸Ø§Ø± Ø³Ø§Ø²Ú¯Ø§Ø± Ù†ÛŒØ³Øª.")

            return result

        except APIError:
            raise

        except httpx.TimeoutException as exc:
            raise APIError("Ø²Ù…Ø§Ù† Ø§Ù†ØªØ¸Ø§Ø± Ø¨Ø±Ø§ÛŒ Ù¾Ø§Ø³Ø® API ØªÙ…Ø§Ù… Ø´Ø¯.") from exc
        except httpx.RequestError as exc:
            raise APIError("Ø§Ø±ØªØ¨Ø§Ø· Ø¨Ø§ Ø³Ø±ÙˆÛŒØ³ API Ø¨Ø±Ù‚Ø±Ø§Ø± Ù†Ø´Ø¯. Ø¢Ø¯Ø±Ø³ Ùˆ ÙˆØ¶Ø¹ÛŒØª Ø³Ø±ÙˆÛŒØ³ Ø±Ø§ Ø¨Ø±Ø±Ø³ÛŒ Ú©Ù†ÛŒØ¯.") from exc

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

        
                
                
        

















                
