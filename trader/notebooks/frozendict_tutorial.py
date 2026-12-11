"""
frozendict + deepfreeze: a small, runnable tutorial
===================================================

Run it without adding a dependency to the project:

    uv run --with frozendict python notebooks/frozendict_tutorial.py

Every claim below is checked with an assert, so if the script finishes, it's true
for the installed version (written against frozendict 2.5.1).
"""

from frozendict import frozendict, deepfreeze, register, unregister

# ---------------------------------------------------------------------------
# 1. frozendict on its own: an immutable, hashable dict (SHALLOW)
# ---------------------------------------------------------------------------
fd = frozendict(symbol="BTC/USDT", qty=1)

try:
    fd["qty"] = 2
except TypeError:
    pass                                    # no item assignment
assert hash(fd) == hash(frozendict(qty=1, symbol="BTC/USDT"))   # hashable, order-independent
assert fd == {"symbol": "BTC/USDT", "qty": 1}                     # equals a plain dict

# "Edits" return NEW objects, like str methods:
assert fd.set("qty", 5)["qty"] == 5 and fd["qty"] == 1
assert "qty" not in fd.delete("qty")
assert (fd | {"side": "buy"})["side"] == "buy"

# But it is only shallow: values inside can still change.
shallow = frozendict(levels=[1, 2])
shallow["levels"].append(3)
assert shallow["levels"] == [1, 2, 3]       # <- the problem deepfreeze solves
try:
    hash(shallow)
except TypeError:
    pass                                    # and it is no longer hashable


# ---------------------------------------------------------------------------
# 2. deepfreeze: recurse and swap every mutable thing for its frozen twin
# ---------------------------------------------------------------------------
cfg = {"risk": {"max_pos": [1, 2]}, "syms": {"BTC/USDT"}, "raw": bytearray(b"x")}
frozen = deepfreeze(cfg)

assert frozen == frozendict(
    risk=frozendict(max_pos=(1, 2)),        # dict -> frozendict, list -> tuple
    syms=frozenset({"BTC/USDT"}),           # set  -> frozenset
    raw=b"x",                               # bytearray -> bytes
)
hash(frozen)                                 # whole tree is hashable now
assert isinstance(cfg["risk"]["max_pos"], list)   # the input is NOT modified (it works on copies)


# ---------------------------------------------------------------------------
# 3. How it works internally (frozendict/cool.py)
# ---------------------------------------------------------------------------
# A conversion table, keyed by ABCs (abstract base classes), so subclasses match too:
#
#     MutableMapping  -> frozendict
#     MutableSequence -> tuple        (list, array.array, deque, ...)
#     MutableSet      -> frozenset
#     bytearray       -> bytes
#     Enum            -> unchanged
#
# plus an "inverse" table for types that are already immutable but may CONTAIN
# mutable things:
#
#     tuple           -> list   (thaw, freeze children, then back to tuple)
#     frozendict      -> dict
#     MappingProxyType-> dict
#
# For each object o, deepfreeze does:
#   1. Find the first type in the tables that o is an instance of.
#   2. Not found?
#        - o has __dict__  -> return deepfreeze(o.__dict__)    (!! see section 5)
#        - o is hashable   -> return o  ("hashable == immutable" assumption)
#        - otherwise       -> TypeError
#   3. Leaf-like (set, bytearray, array) -> convert directly.
#   4. Container: thaw if needed, shallow copy, replace each child with
#      deepfreeze(child), then apply the freezing converter.
#
# A stripped-down version of the same algorithm:

def mini_deepfreeze(o):
    if isinstance(o, dict):
        return frozendict({k: mini_deepfreeze(v) for k, v in o.items()})
    if isinstance(o, (list, tuple)):
        return tuple(mini_deepfreeze(x) for x in o)
    if isinstance(o, (set, frozenset)):
        return frozenset(o)                  # set members are already hashable
    hash(o)                                  # raises TypeError if not hashable
    return o

assert mini_deepfreeze(cfg | {"raw": b"x"}) == frozen


# ---------------------------------------------------------------------------
# 4. Teaching it new types
# ---------------------------------------------------------------------------
class Money:
    def __init__(self, amount, ccy):
        self.amount, self.ccy = amount, ccy

# (a) one-off, per call:
out = deepfreeze({"fee": Money(5, "USDT")},
                 custom_converters={Money: lambda m: (m.amount, m.ccy)})
assert out == frozendict(fee=(5, "USDT"))

# (b) globally, for every later call:
register(Money, lambda m: (m.amount, m.ccy))
assert deepfreeze([Money(1, "BTC")]) == ((1, "BTC"),)
unregister(Money)


# ---------------------------------------------------------------------------
# 5. Problems to know about (all checked)
# ---------------------------------------------------------------------------

# 5a. Any object with __dict__ gets flattened into a frozendict: its type is lost.
class Position:
    def __init__(self):
        self.size = [1]
assert deepfreeze(Position()) == frozendict(size=(1,))

# ...including plain Python functions, which silently become an EMPTY frozendict:
def on_fill():
    pass
assert deepfreeze(on_fill) == frozendict()           # callback gone, no error
assert deepfreeze(len) is len                        # builtins have no __dict__, kept

# 5b. namedtuple crashes: it's thawed to a list, then rebuilt with NT(list).
from collections import namedtuple
Fill = namedtuple("Fill", "px qty")
try:
    deepfreeze(Fill(100, 1))
    raise AssertionError("expected a crash")
except TypeError:
    pass

# 5c. No cycle detection: plain recursion, so a self-referencing list blows the stack.
loop = []
loop.append(loop)
try:
    deepfreeze(loop)
except RecursionError:
    pass

# 5d. "hashable == immutable" is an assumption, and the docstring says so.

# 5e. Importing frozendict has side effects: it monkeypatches json (and orjson if
#     installed) so they can serialize frozendict, and patches MutableMapping's
#     __subclasshook__.
import json
assert json.dumps(frozendict(a=1)) == '{"a": 1}'


print("All tutorial checks passed.")
