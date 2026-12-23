from google import genai
from google.genai import types, errors
from services.errors import AppError


class GeminiService:
    def generate(self, prompt: str, api_key: str, model: str) -> str:
        if not api_key.strip():
            raise AppError("請先輸入 Gemini API Key。")
        if not model.strip():
            raise AppError("請填入 Gemini 模型 ID。")
        try:
            # Key/client are request-local. Never log exceptions or provider bodies.
            with genai.Client(api_key=api_key.strip(), http_options=types.HttpOptions(timeout=60000)) as client:
                response = client.models.generate_content(model=model.strip(), contents=prompt)
                answer = response.text
            if not answer or not answer.strip():
                raise AppError("模型沒有回傳文字，可能因安全限制或回應為空；請換個問題。")
            # Defensive redaction even if a provider unexpectedly echoes the key.
            return answer.replace(api_key.strip(), "[REDACTED]")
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
            else:
                message = "Gemini 服務暫時無法使用，請稍後重試。"
            raise AppError(message) from None
        except Exception:
            raise AppError("Gemini 連線失敗，請確認網路、API Key 與模型設定，再稍後重試。") from None
