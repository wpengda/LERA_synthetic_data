"""One function for calling LLMs from five providers.

    from config.config import call_llm_api
    text = call_llm_api("gemini-4-neon", user_prompt="Hello")

The provider is worked out from the model name:

    gpt-...                      OpenAI
    claude-...                   Anthropic
    gemini-...                   Google Gemini
    vendor/model                 Together AI
    openrouter:vendor/model      OpenRouter

OpenRouter and Together both use vendor/model names, so OpenRouter models need
the "openrouter:" prefix. The same prefix form works for every provider.

API keys are read from the .env file in the project folder.
"""
import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# Every provider except Anthropic accepts requests in the OpenAI format.
PROVIDERS = {
    "openai": {"key": "OPENAI_API_KEY", "base_url": None},
    "anthropic": {"key": "ANTHROPIC_API_KEY", "base_url": None},
    "openrouter": {"key": "OPENROUTER_API_KEY", "base_url": "https://openrouter.ai/api/v1"},
    "gemini": {"key": "GEMINI_API_KEY",
               "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/"},
    "together": {"key": "TOGETHER_API_KEY", "base_url": "https://api.together.ai/v1"},
}

TIMEOUT = 900                  # seconds; reasoning models can take several minutes
ANTHROPIC_MAX_TOKENS = 32000   # Anthropic requires a limit; it includes thinking tokens


def split_model_name(model_name):
    """Return (provider, name used by that provider). Provider is None if unknown."""
    prefix, colon, rest = model_name.partition(":")
    if colon and prefix in PROVIDERS:
        return prefix, rest
    if "/" in model_name:
        return "together", model_name
    for start, provider in [("gpt-", "openai"), ("claude-", "anthropic"), ("gemini-", "gemini")]:
        if model_name.startswith(start):
            return provider, model_name
    return None, model_name


def get_model_provider(model_name):
    return split_model_name(model_name)[0]


def find_key(variable):
    """Read a key. Upper and lower case do not matter (Anthropic_API_key also works)."""
    for name, value in os.environ.items():
        if name.upper() == variable.upper() and value.strip():
            return value.strip()
    raise ValueError(f"{variable} was not found. Add it to the .env file.")


@lru_cache(maxsize=None)
def openai_client(base_url, api_key):
    from openai import OpenAI
    return OpenAI(base_url=base_url, api_key=api_key, timeout=TIMEOUT, max_retries=5)


@lru_cache(maxsize=None)
def anthropic_client(api_key):
    from anthropic import Anthropic
    return Anthropic(api_key=api_key, timeout=TIMEOUT, max_retries=5)


def call_llm(model_name, user_prompt, system_prompt=None, temperature=None,
             reasoning_effort=None, max_tokens=None, base_url=None, api_key_env=None):
    """Send one request. Returns (response text, model name reported by the provider).

    temperature: leave as None for models that do not accept it. Gemini 4 ignores it,
        and recent Claude models return an error.
    reasoning_effort: "low", "medium", "high", ... None uses the model's default.
    base_url, api_key_env: only for other services in the OpenAI format, such as a
        model on your own computer.
    """
    if base_url:
        provider, name = "custom", model_name
        api_key = find_key(api_key_env) if api_key_env else "not-needed"
    else:
        provider, name = split_model_name(model_name)
        if provider is None:
            raise ValueError(f"Unknown provider for '{model_name}'. Write it as provider:model, "
                             f"with one of: {', '.join(PROVIDERS)}.")
        base_url = PROVIDERS[provider]["base_url"]
        api_key = find_key(api_key_env or PROVIDERS[provider]["key"])

    if provider == "anthropic":
        text, returned, stop = _ask_anthropic(name, user_prompt, system_prompt, temperature,
                                              reasoning_effort, max_tokens, api_key)
    else:
        text, returned, stop = _ask_openai_format(provider, name, user_prompt, system_prompt, temperature,
                                                  reasoning_effort, max_tokens, base_url, api_key)

    # A cut-off answer can still look like valid data, so it counts as a failure
    if stop in ("length", "max_tokens"):
        raise RuntimeError(f"{model_name}: the response was cut off at the token limit")
    if not text or not text.strip():
        raise RuntimeError(f"{model_name}: empty response (stop reason: {stop})")
    return text.strip(), returned


def call_llm_api(model_name, user_prompt, system_prompt=None, **settings):
    """Same as call_llm, but returns only the text."""
    return call_llm(model_name, user_prompt, system_prompt, **settings)[0]


def _ask_openai_format(provider, name, user_prompt, system_prompt, temperature,
                       reasoning_effort, max_tokens, base_url, api_key):
    messages = [{"role": "system", "content": system_prompt}] if system_prompt else []
    messages.append({"role": "user", "content": user_prompt})
    settings = {}
    if temperature is not None:
        settings["temperature"] = temperature
    if reasoning_effort is not None:
        settings["reasoning_effort"] = reasoning_effort
    if max_tokens is not None:
        settings["max_completion_tokens" if provider == "openai" else "max_tokens"] = max_tokens
    reply = openai_client(base_url, api_key).chat.completions.create(
        model=name, messages=messages, **settings)
    if not reply.choices:   # OpenRouter can report an error this way
        raise RuntimeError(f"{name}: no answer returned ({getattr(reply, 'error', None)})")
    choice = reply.choices[0]
    return choice.message.content, reply.model, choice.finish_reason


def _ask_anthropic(name, user_prompt, system_prompt, temperature,
                   reasoning_effort, max_tokens, api_key):
    settings, extra = {}, {}
    if system_prompt:
        settings["system"] = system_prompt
    # Sent through extra_body because newer SDK versions have no temperature argument
    if temperature is not None:
        extra["temperature"] = temperature
    if reasoning_effort is not None:
        extra["output_config"] = {"effort": reasoning_effort}
    # Streaming avoids timeouts on long answers
    with anthropic_client(api_key).messages.stream(
            model=name, max_tokens=max_tokens or ANTHROPIC_MAX_TOKENS,
            messages=[{"role": "user", "content": user_prompt}],
            extra_body=extra or None, **settings) as stream:
        reply = stream.get_final_message()
    text = "".join(block.text for block in reply.content if block.type == "text")
    return text, reply.model, reply.stop_reason
