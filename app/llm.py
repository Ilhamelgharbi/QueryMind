"""LLM client behind one function so the provider can be swapped. (Owner: B)"""


def complete(prompt: str) -> str:
    """Send the prompt to the free LLM API and return the text."""
    raise NotImplementedError
