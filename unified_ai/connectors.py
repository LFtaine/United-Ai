from dataclasses import dataclass
import httpx

@dataclass
class Result:
    text: str
    tokens_in: int = 0
    tokens_out: int = 0

class RateLimited(Exception):
    def __init__(self, retry_after=60):
        self.retry_after = retry_after

class ProviderError(Exception):
    pass

class Connector:
    provider = ""
    def complete(self, model, system, prompt, api_key) -> Result:
        raise NotImplementedError
    def _post(self, url, headers, body):
        try:
            r = httpx.post(url, headers=headers, json=body, timeout=120)
        except httpx.HTTPError as e:
            raise ProviderError(f"{self.provider} network error: {type(e).__name__}")
        if r.status_code == 429:
            try:
                ra = int(r.headers.get("retry-after", 60))
            except ValueError:
                ra = 60
            raise RateLimited(ra)
        if r.status_code >= 400:  # body deliberately not included (no secret leakage)
            raise ProviderError(f"{self.provider} HTTP {r.status_code}")
        return r.json()

class AnthropicConnector(Connector):
    provider = "anthropic"
    def complete(self, model, system, prompt, api_key):
        j = self._post("https://api.anthropic.com/v1/messages",
                       {"x-api-key": api_key, "anthropic-version": "2023-06-01"},
                       {"model": model, "max_tokens": 2048, "system": system,
                        "messages": [{"role": "user", "content": prompt}]})
        u = j.get("usage", {})
        return Result(j["content"][0]["text"], u.get("input_tokens", 0), u.get("output_tokens", 0))

class OpenAIConnector(Connector):
    provider = "openai"
    url = "https://api.openai.com/v1/chat/completions"
    def complete(self, model, system, prompt, api_key):
        j = self._post(self.url,
                       {"Authorization": f"Bearer {api_key}"},
                       {"model": model, "messages": [{"role": "system", "content": system},
                                                     {"role": "user", "content": prompt}]})
        u = j.get("usage", {})
        return Result(j["choices"][0]["message"].get("content") or "", u.get("prompt_tokens", 0), u.get("completion_tokens", 0))

class NvidiaConnector(OpenAIConnector):  # NVIDIA hosted API is OpenAI-compatible
    provider = "nvidia"
    url = "https://integrate.api.nvidia.com/v1/chat/completions"

class GeminiConnector(Connector):
    provider = "gemini"
    def complete(self, model, system, prompt, api_key):
        j = self._post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                       {"x-goog-api-key": api_key},
                       {"systemInstruction": {"parts": [{"text": system}]},
                        "contents": [{"parts": [{"text": prompt}]}]})
        u = j.get("usageMetadata", {})
        return Result(j["candidates"][0]["content"]["parts"][0]["text"],
                      u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0))

def default_connectors():
    return {c.provider: c for c in (AnthropicConnector(), OpenAIConnector(), GeminiConnector(), NvidiaConnector())}
