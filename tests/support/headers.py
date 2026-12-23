"""Build reader compatibility inputs separately from public examples."""


def compatibility_header(
    level: int,
) -> str:
    """Return the short source header used by a previous parser level."""
    return f'version: 0.{level}'
