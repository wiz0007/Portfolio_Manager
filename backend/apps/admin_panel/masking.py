"""Sensitive customer financial identifier masking utilities."""


def mask_identifier(value: str, visible_tail: int = 4) -> str:
    """Mask sensitive customer identifiers, preserving only trailing characters."""
    if not value:
        return ''
    text = str(value).strip()
    if len(text) <= visible_tail:
        return '*' * len(text)
    return f"{'*' * min(8, len(text) - visible_tail)}{text[-visible_tail:]}"
