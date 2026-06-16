import os
import time
import asyncio
import random
from typing import Dict, Any, AsyncGenerator, List, Optional
import anthropic

class AnthropicGateway:
    def __init__(self, api_key: Optional[str] = None):
        key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        self.model = "claude-sonnet-4-20250514"
        
        # Check if key is placeholder or empty to enable Mock Mode
        is_placeholder = "your_anthropic" in key.lower() or not key.strip()
        if is_placeholder:
            print("Anthropic API key is missing or placeholder. Running in Mock Mode.")
            self.client = None
            self.mock_mode = True
        else:
            try:
                self.client = anthropic.AsyncAnthropic(api_key=key)
                self.mock_mode = False
            except Exception as e:
                print(f"Failed to initialize Anthropic Client: {e}. Running in Mock Mode.")
                self.client = None
                self.mock_mode = True

    async def generate(self, prompt: Dict[str, str], max_tokens: int = 1500) -> Dict[str, Any]:
        if self.mock_mode:
            return await self._generate_mock(prompt)

        # Generate with exponential backoff retry loop
        return await self.generate_with_retry(prompt, max_tokens)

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
            except anthropic.RateLimitError as e:
                # 429 Rate limit error, retry with backoff + jitter
                if attempt == max_retries - 1:
                    raise e
                delay = min(max_delay, base_delay * (2 ** attempt))
                jitter = random.uniform(0, 0.5)
                print(f"RateLimitError on LLM Gateway. Retrying in {delay + jitter:.2f} seconds...")
                await asyncio.sleep(delay + jitter)
            except Exception as e:
                # Catch other API errors and raise
                raise e

        raise HTTPException(status_code=500, detail="LLM generation retries failed")

    async def generate_stream(self, prompt: Dict[str, str], max_tokens: int = 1500) -> AsyncGenerator[str, None]:
        if self.mock_mode:
            # Yield mock text chunks asynchronously
            mock_res = await self._generate_mock(prompt)
            content = mock_res["content"]
            # Split into chunks of ~5 characters
            chunk_size = 8
            for i in range(0, len(content), chunk_size):
                yield content[i:i+chunk_size]
                await asyncio.sleep(0.04)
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
            # Clean summary sentence
            first_sentence = content.split(".")[0] + "."
            doc_details.append((num, title, first_sentence))
            citations.append(f"[Doc {num}]")

        # Synthesize a grounded response based on document snippets found
        if doc_details:
            paragraphs = []
            
            # Paragraph 1: Mention documents
            intro = "Based on the retrieved context, "
            points = []
            for num, title, snippet in doc_details:
                points.append(f"according to {title} [Doc {num}], {snippet.lower().strip('.')}")
            intro += ", and ".join(points) + "."
            paragraphs.append(intro)
            
            # Paragraph 2: Deduction/Summary
            summary = (
                f"Specifically, this system leverages these components to satisfy the user request. "
                f"Therefore, citing {', '.join(citations)}, we have grounded evidence to resolve the query successfully."
            )
            paragraphs.append(summary)
            
            content_text = "\n\n".join(paragraphs)
        else:
            content_text = "I am AARE-X, but no context documents were supplied in the prompt. Please provide document context to ground the response."

        # Simulate small delay for CPU inference
        await asyncio.sleep(0.4)
        
        # Estimate mock tokens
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
