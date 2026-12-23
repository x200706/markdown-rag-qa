import time
from collections.abc import Iterator

import httpx
from google import genai
from google.genai import types, errors
from services.errors import AppError

# Gemma 會先思考再回答，難題可能超過一分鐘；整題（含重試）最多等這麼久
TOTAL_SECONDS = 120
# 免費額度常遇到短暫忙線，等一下再試。逾時不重試：再等一輪通常也一樣久
BUSY_CODES = (500, 502, 503)
RETRY_DELAYS = (2, 4, 8, 15)


def _stream(api_key: str, model: str, prompt: str) -> Iterator[str]:
    """一段一段吐出模型寫的字；已經開始寫之後就不再重試，免得內容重複。"""
    deadline = time.monotonic() + TOTAL_SECONDS
    for delay in (*RETRY_DELAYS, None):
        remaining = max(10, int(deadline - time.monotonic()))  # Gemini API 不接受低於 10 秒的上限
        started = False
        try:
            with genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=remaining * 1000)) as client:
                for part in client.models.generate_content_stream(model=model, contents=prompt):
                    if time.monotonic() > deadline:
                        raise httpx.ReadTimeout("total time limit")
                    if part.text:
                        started = True
                        yield part.text
            return
        except errors.APIError as error:
            if started or error.code not in BUSY_CODES or delay is None or time.monotonic() + delay + 10 > deadline:
                raise
            time.sleep(delay)


class GeminiService:
    def generate_stream(self, prompt: str, api_key: str, model: str) -> Iterator[str]:
        """每次吐出「到目前為止的完整回答」。"""
        if not api_key.strip():
            raise AppError("請先輸入 Gemini API Key。")
        if not model.strip():
            raise AppError("請填入 Gemini 模型 ID。")
        try:
            # Key/client are request-local. Never log exceptions or provider bodies.
            answer = ""
            for text in _stream(api_key.strip(), model.strip(), prompt):
                answer += text
                # Defensive redaction even if a provider unexpectedly echoes the key.
                yield answer.replace(api_key.strip(), "[REDACTED]")
            if not answer.strip():
                raise AppError("模型沒有回傳文字，可能因安全限制或回應為空；請換個問題。")
        except AppError:
            raise
        except errors.APIError as error:
            code = error.code
            if code in (401, 403):
                message = "Gemini API Key 無效或權限不足，請確認 Key 與模型存取權限。"
            elif code == 429:
                message = "Gemini 配額已用完或請求過於頻繁，請稍後重試並檢查 AI Studio 配額。"
            elif code == 404:
                message = "找不到模型，請確認模型 ID 及此 Key 可使用的模型。"
            elif code == 400:
                message = "Gemini 請求無效，請確認 API Key、模型 ID 或縮短問題。"
            elif code == 504:
                message = "模型想太久，超過時間上限；請再試一次，或把問題拆小一點。"
            else:
                message = "Gemini 服務暫時無法使用，請稍後重試。"
            raise AppError(message) from None
        except httpx.TimeoutException:
            raise AppError("模型想太久，超過時間上限；請再試一次，或把問題拆小一點。") from None
        except Exception:
            raise AppError("Gemini 連線失敗，請確認網路、API Key 與模型設定，再稍後重試。") from None
