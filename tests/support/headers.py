"""
:mod:`tests.support.headers` module.

Build compatibility headers for reader tests.

Notes
-----
These fixtures exercise earlier input forms independently of public examples.
"""

# SECTION: FUNCTIONS


def compatibility_header(
    level: int,
) -> str:
    """
    Build the short source header for a previous parser level.

    Parameters
    ----------
    level : int
        Parser feature level exercised by the test.

    Returns
    -------
    str
        Header text for the requested feature level.
    """
    return f'version: 0.{level}'


# !SECTION
