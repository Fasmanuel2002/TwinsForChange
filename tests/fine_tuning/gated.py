"""Access to the gated google/gemma-3-4b-it files.

Locally a failed download skips the test; in CI (the `CI` variable is set by GitHub
Actions) it fails, so a token without licence access cannot give a green run of skips.
"""

import os

import pytest


def from_hub(load):
    """Call `load()`; on a download error skip locally and fail in CI."""
    try:
        return load()
    except OSError as error:  # huggingface_hub's gated/offline errors subclass OSError
        message = f"google/gemma-3-4b-it not reachable: {error}"
        if os.environ.get("CI"):
            pytest.fail(message)
        pytest.skip(message)
