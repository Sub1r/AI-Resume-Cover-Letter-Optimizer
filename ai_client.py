from typing import Protocol, runtime_checkable

import requests


DEFAULT_OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_MODEL = "llama3.2:3b"
REQUEST_TIMEOUT = 60


@runtime_checkable
class TextGenerator(Protocol):
    """
    Contract for the single raw prompt-in / text-out AI operation the
    application uses outside the rewrite pipeline (for example, the full
    resume analysis prompt).

    Implementations are expected to raise ``RuntimeError`` when the
    underlying AI backend cannot be reached or returns an unusable
    response.
    """

    def generate(self, prompt: str) -> str:
        raise NotImplementedError


class OllamaTextGenerator:
    """
    TextGenerator backed by a local Ollama model.
    """

    def __init__(
        self,
        url: str = DEFAULT_OLLAMA_URL,
        model: str = DEFAULT_MODEL,
        timeout: int = REQUEST_TIMEOUT,
    ):
        self.url = url
        self.model = model
        self.timeout = timeout

    def generate(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False
        }

        print("\n" + "=" * 80)
        print("PROMPT SENT TO OLLAMA")
        print("=" * 80)
        print(prompt)
        print("=" * 80)

        try:
            response = requests.post(
                self.url,
                json=payload,
                timeout=self.timeout
            )

            if response.status_code != 200:
                raise RuntimeError(
                    f"Ollama returned status code {response.status_code}."
                )

            data = response.json()

            print("\n" + "=" * 80)
            print("RAW RESPONSE FROM OLLAMA")
            print("=" * 80)
            print(data)
            print("=" * 80)

            if "response" not in data:
                raise RuntimeError(
                    "Invalid response received from Ollama."
                )

            return data["response"]

        except requests.exceptions.RequestException as e:
            raise RuntimeError(
                "Unable to connect to Ollama."
            ) from e
