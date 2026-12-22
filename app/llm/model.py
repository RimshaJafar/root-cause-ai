import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()


def get_model(max_tokens: int = 1024):
    api_key = os.getenv("GROQ_API_KEY")
    model_name = os.getenv(
        "GROQ_MODEL",
        "openai/gpt-oss-120b",
    )

    if not api_key:
        raise ValueError(
            "GROQ_API_KEY is missing. Check your .env file."
        )

    return ChatGroq(
        model=model_name,
        api_key=api_key,
        temperature=0,
        max_retries=3,
        max_tokens=max_tokens,
    )