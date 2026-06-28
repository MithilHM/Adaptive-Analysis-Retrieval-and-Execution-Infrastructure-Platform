import os
import time
import asyncio
import random
import urllib.request
import urllib.error
import json
from typing import Dict, Any, AsyncGenerator, List, Optional
from functools import wraps

class CircuitBreakerOpenException(Exception):
    pass

class CircuitBreaker:
    def __init__(self, max_failures=3, reset_timeout=60.0):
        self.max_failures = max_failures
        self.reset_timeout = reset_timeout
        self.failures = 0
        self.last_failure_time = 0
        self.is_open = False

    def record_failure(self):
        self.failures += 1
        self.last_failure_time = time.time()
        if self.failures >= self.max_failures:
            self.is_open = True
            print(f"Circuit breaker tripped! Open for {self.reset_timeout}s.")

    def record_success(self):
        if self.is_open:
            print("Circuit breaker closed (recovered).")
        self.failures = 0
        self.is_open = False

    def can_execute(self):
        if not self.is_open:
            return True
        if time.time() - self.last_failure_time > self.reset_timeout:
            return True # Half-open
        return False

# Global circuit breakers for LLM APIs
cb_gemini = CircuitBreaker()
cb_anthropic = CircuitBreaker()

class AnthropicGateway:
    def __init__(self, api_key: Optional[str] = None):
        self.gemini_key = os.getenv("GEMINI_API_KEY", "")
        anthropic_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        
        self.mock_mode = False
        self.use_gemini = False
        self.model = "claude-sonnet-4-20250514"
        
        # Check if Gemini key is present first
        if self.gemini_key and "your_gemini" not in self.gemini_key.lower() and len(self.gemini_key.strip()) > 5:
            self.use_gemini = True
            self.model = "gemini-2.5-flash-lite"
            self.client = None
            print("Using Gemini API for LLM Gateway.")
        elif anthropic_key and "your_anthropic" not in anthropic_key.lower() and len(anthropic_key.strip()) > 5:
            self.use_gemini = False
            import anthropic
            try:
                self.client = anthropic.AsyncAnthropic(api_key=anthropic_key)
                self.model = "claude-sonnet-4-20250514"
                print("Using Anthropic API for LLM Gateway.")
            except Exception as e:
                print(f"Failed to initialize Anthropic Client: {e}. Running in Mock Mode.")
                self.client = None
                self.mock_mode = True
        else:
            print("No valid API keys found. Running in Mock Mode.")
            self.client = None
            self.mock_mode = True

    async def generate(self, prompt: Dict[str, str], max_tokens: int = 1500) -> Dict[str, Any]:
        if self.mock_mode:
            return await self._generate_mock(prompt)
            
        try:
            if self.use_gemini:
                if not cb_gemini.can_execute():
                    print("Gemini circuit breaker open, falling back to mock.")
                    return await self._generate_mock(prompt)
                res = await self._generate_gemini(prompt, max_tokens)
                cb_gemini.record_success()
                return res

            if not cb_anthropic.can_execute():
                print("Anthropic circuit breaker open, falling back to mock.")
                return await self._generate_mock(prompt)
            # Generate with exponential backoff retry loop
            res = await self.generate_with_retry(prompt, max_tokens)
            cb_anthropic.record_success()
            return res
        except Exception as e:
            if self.use_gemini:
                cb_gemini.record_failure()
            else:
                cb_anthropic.record_failure()
            print(f"API call failed: {e}. Circuit breaker recorded failure. Falling back to mock.")
            return await self._generate_mock(prompt)

    async def _generate_gemini(self, prompt: Dict[str, str], max_tokens: int) -> Dict[str, Any]:
        start_time = time.time()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.gemini_key}"
        
        payload = {
            "systemInstruction": {
                "parts": [
                    {
                        "text": prompt["system"]
                    }
                ]
            },
            "contents": [
                {
                    "parts": [
                        {
                            "text": prompt["user"]
                        }
                    ]
                }
            ],
            "generationConfig": {
                "maxOutputTokens": max_tokens
            }
        }
        
        # Run in executor thread pool since urllib is synchronous
        def call_api():
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                return response.read().decode("utf-8")

        try:
            response_text = await asyncio.to_thread(call_api)
            data = json.loads(response_text)
            content_text = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
            usage = data.get("usageMetadata", {})
            
            latency = (time.time() - start_time) * 1000.0
            return {
                "content": content_text,
                "usage": {
                    "input_tokens": usage.get("promptTokenCount", 0),
                    "output_tokens": usage.get("candidatesTokenCount", 0)
                },
                "latency_ms": latency,
                "model": self.model
            }
        except Exception as e:
            print(f"Gemini API call failed: {e}. Falling back to mock response.")
            return await self._generate_mock(prompt)

    async def generate_with_retry(self, prompt: Dict[str, str], max_tokens: int, max_retries: int = 3) -> Dict[str, Any]:
        base_delay = 1.0
        max_delay = 8.0
        
        start_time = time.time()
        for attempt in range(max_retries):
            try:
                response = await self.client.messages.create(
                    model=self.model,
                    max_tokens=max_tokens,
                    system=prompt["system"],
                    messages=[{"role": "user", "content": prompt["user"]}]
                )
                
                latency = (time.time() - start_time) * 1000.0
                content_text = "".join([block.text for block in response.content if hasattr(block, "text")])
                
                return {
                    "content": content_text,
                    "usage": {
                        "input_tokens": response.usage.input_tokens,
                        "output_tokens": response.usage.output_tokens
                    },
                    "latency_ms": latency,
                    "model": self.model
                }
            except Exception as e:
                # Catch rate limit
                import anthropic
                if isinstance(e, anthropic.RateLimitError):
                    if attempt == max_retries - 1:
                        raise e
                    delay = min(max_delay, base_delay * (2 ** attempt))
                    jitter = random.uniform(0, 0.5)
                    print(f"RateLimitError on LLM Gateway. Retrying in {delay + jitter:.2f} seconds...")
                    await asyncio.sleep(delay + jitter)
                else:
                    raise e

        raise HTTPException(status_code=500, detail="LLM generation retries failed")

    async def generate_stream(self, prompt: Dict[str, str], max_tokens: int = 1500) -> AsyncGenerator[str, None]:
        if self.mock_mode:
            mock_res = await self._generate_mock(prompt)
            content = mock_res["content"]
            chunk_size = 8
            for i in range(0, len(content), chunk_size):
                yield content[i:i+chunk_size]
                await asyncio.sleep(0.04)
            return
            
        if self.use_gemini:
            res = await self._generate_gemini(prompt, max_tokens)
            content = res["content"]
            chunk_size = 12
            for i in range(0, len(content), chunk_size):
                yield content[i:i+chunk_size]
                await asyncio.sleep(0.02)
            return

        async with self.client.messages.stream(
            model=self.model,
            max_tokens=max_tokens,
            system=prompt["system"],
            messages=[{"role": "user", "content": prompt["user"]}]
        ) as stream:
            async for text in stream.text_stream:
                yield text

    async def _generate_mock(self, prompt: Dict[str, str]) -> Dict[str, Any]:
        """Synthesizes mock responses with citations based on user input context."""
        user_prompt = prompt["user"]
        
        # Simple extraction of Document titles and sentences from prompt to mock ground
        import re
        doc_matches = re.findall(r'\[Doc (\d+)\] \(Title: (.*?) \|.*?\n(.*?)\n', user_prompt, re.DOTALL)
        
        citations = []
        doc_details = []
        
        for num, title, content in doc_matches:
            first_sentence = content.split(".")[0] + "."
            doc_details.append((num, title, first_sentence))
            citations.append(f"[Doc {num}]")

        if doc_details:
            paragraphs = []
            
            intro = "Based on the retrieved context, "
            points = []
            for num, title, snippet in doc_details:
                points.append(f"according to {title} [Doc {num}], {snippet.lower().strip('.')}")
            intro += ", and ".join(points) + "."
            paragraphs.append(intro)
            
            summary = (
                f"Specifically, this system leverages these components to satisfy the user request. "
                f"Therefore, citing {', '.join(citations)}, we have grounded evidence to resolve the query successfully."
            )
            paragraphs.append(summary)
            
            content_text = "\n\n".join(paragraphs)
        else:
            content_text = "I am AARE-X, but no context documents were supplied in the prompt. Please provide document context to ground the response."

        await asyncio.sleep(0.4)
        
        input_tok = int(len(user_prompt.split()) * 1.3)
        output_tok = int(len(content_text.split()) * 1.3)
        
        return {
            "content": content_text,
            "usage": {
                "input_tokens": input_tok,
                "output_tokens": output_tok
            },
            "latency_ms": 400.0,
            "model": f"{self.model} (MOCK)"
        }

class HTTPException(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
