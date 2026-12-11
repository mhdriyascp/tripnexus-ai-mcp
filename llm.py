"""Construct a LangChain chat model with get_llm(provider, model)."""

import os

from langchain_core.language_models import BaseChatModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

# The base installation includes Gemini and Groq. Load optional adapters
# when installed so the planner can also use Ollama and OpenRouter.
try:
    from langchain_ollama import ChatOllama
except ModuleNotFoundError as error:
    if error.name != "langchain_ollama":
        raise
    ChatOllama = None

try:
    from langchain_openai import ChatOpenAI
except ModuleNotFoundError as error:
    if error.name != "langchain_openai":
        raise
    ChatOpenAI = None


MODELS = {
    "gemini": (
        "gemini-3.8-flash",
        "gemini-3.8-pro",
        "gemini-3.6-flash",
    ),
    "groq": (
        "allam-2-7b",
        "llama-3.3-70b-versatile",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
        "openai/gpt-oss-safeguard-20b",
        "qwen/qwen3.8-27b",
    ),
    "openrouter": (
        "openrouter/free",
        "google/gemini-2.5-flash",
        "google/gemma-4-26b-a4b-it:free",
        "google/gemma-4-31b-it:free",
        "liquid/lfm-3-1.7b:free",
        "meta/muse-ember-1.1:free",
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "nvidia/nemotron-3.5-lightning:free",
        "nvidia/nemotron-3.5-super-vl:free",
        "particle-ai/particle-1:free",
        "recursive/flint-v1.1:free",
        "scaledown/toolcall:free",
        "~recursive/flint-latest:free",
    ),
    "ollama": ("llama3.2:3b", "qwen3.5:4b"),
}


def get_llm(provider: str, model: str) -> BaseChatModel:
    """Build a chat client for an exact model ID in the provider's catalogue.

    For example, get_llm("groq", "allam-2-7b") reads GROQ_API_KEY.
    Gemini reads GOOGLE_API_KEY, and OpenRouter reads OPENROUTER_API_KEY.
    Ollama connects to OLLAMA_BASE_URL or the local server on port 11434.
    """
    provider = provider.strip().lower()
    if provider not in MODELS:
        raise ValueError(
            f"Unknown provider {provider!r}. Choose from {', '.join(MODELS)}."
        )
    if model not in MODELS[provider]:
        raise ValueError(
            f"Unknown model {model!r} for {provider}. Choose from {', '.join(MODELS[provider])}."
        )

    if provider == "gemini":
        return ChatGoogleGenerativeAI(model=model)
    if provider == "groq":
        return ChatGroq(model=model)
    if provider == "ollama":
        if ChatOllama is None:
            raise ImportError("Install langchain-ollama to use Ollama.")
        return ChatOllama(
            model=model, base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        )

    # OpenRouter uses the OpenAI chat protocol with its own endpoint and key.
    if ChatOpenAI is None:
        raise ImportError("Install langchain-openai to use OpenRouter.")
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise ValueError("Set OPENROUTER_API_KEY to use OpenRouter.")
    return ChatOpenAI(model=model, base_url="https://openrouter.ai/api/v1", api_key=key)
