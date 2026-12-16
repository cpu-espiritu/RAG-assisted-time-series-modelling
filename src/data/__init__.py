"""Shared data loader. Every method gets its data from build_dataset().

Imported lazily so `python3 -m src.data.loader` doesn't load the module twice.
"""

__all__ = ["Dataset", "build_dataset"]


def __getattr__(name):
    if name in __all__:
        from src.data import loader

        return getattr(loader, name)
    raise AttributeError(name)
