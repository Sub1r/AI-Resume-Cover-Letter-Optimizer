import requests


def get_ai_response(prompt):
    url = "http://localhost:11434/api/generate"

    payload = {
        "model": "llama3.2:3b",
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
            url,
            json=payload,
            timeout=60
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