"""
Photo Batch Pro
================

Base Model: Shared model behavior for future domain objects.
"""


class BaseModel:
    """
    A base model class for domain entities.
    """

    def __init__(self) -> None:
        self._data = {}

    def to_dict(self) -> dict:
        """Returns the model data as a dictionary."""
        return dict(self._data)
