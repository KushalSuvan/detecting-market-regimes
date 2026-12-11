"""deep_freeze: recursively turn a nested structure into an immutable, hashable one.

    dict / Mapping   -> frozendict
    list / tuple     -> tuple
    set / frozenset  -> frozenset
    bytearray        -> bytes
    other hashable   -> unchanged (int, str, float, None, Enum, frozen dataclass, ...)
    other            -> TypeError (refuse rather than silently leave something mutable)

Cycles raise ValueError. Inputs are never modified.
"""

import builtins
from collections.abc import Mapping, Set

if hasattr(builtins, "frozendict"):  # Python 3.15+ (PEP 814)
    frozendict = builtins.frozendict
else:

    class frozendict(Mapping):
        """Minimal immutable, hashable mapping (stand-in for the 3.15 builtin)."""

        __slots__ = ("_d", "_h")

        def __init__(self, *args, **kwargs):
            object.__setattr__(self, "_d", dict(*args, **kwargs))
            object.__setattr__(self, "_h", None)

        def __getitem__(self, key):
            return self._d[key]

        def __iter__(self):
            return iter(self._d)

        def __len__(self):
            return len(self._d)

        def __hash__(self):
            if self._h is None:
                object.__setattr__(self, "_h", hash(frozenset(self._d.items())))
            return self._h

        def __eq__(self, other):
            return isinstance(other, Mapping) and self._d == dict(other.items())

        def __setattr__(self, name, value):
            raise AttributeError("frozendict is immutable")

        def __repr__(self):
            return f"frozendict({self._d!r})"


_SCALARS = (int, float, complex, bool, str, bytes, type(None))


def deep_freeze(obj):
    return _freeze(obj, set())


def _freeze(obj, seen: set):
    if isinstance(obj, _SCALARS):
        return obj

    oid = id(obj)
    if oid in seen:
        raise ValueError("deep_freeze: cyclic reference")
    seen.add(oid)
    try:
        if isinstance(obj, Mapping):
            return frozendict({_freeze(k, seen): _freeze(v, seen) for k, v in obj.items()})
        if isinstance(obj, (list, tuple)):
            return tuple(_freeze(x, seen) for x in obj)
        if isinstance(obj, Set):
            return frozenset(_freeze(x, seen) for x in obj)
        if isinstance(obj, bytearray):
            return bytes(obj)
    finally:
        seen.discard(oid)

    try:
        hash(obj)
    except TypeError:
        raise TypeError(f"deep_freeze: don't know how to freeze {type(obj).__name__}") from None
    return obj
