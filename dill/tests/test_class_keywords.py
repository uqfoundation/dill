"""Explicit reconstruction keywords for classes serialized by value (#846)."""
import dill
from typing import Generic, TypeVar


def check_roundtrips():
    count = 0
    for protocol in range(dill.HIGHEST_PROTOCOL + 1):
        for recurse in (False, True):
            class Base:
                def __init_subclass__(cls, **kwargs):
                    cls.kw = kwargs

            class Stored(Base, extra=5):
                __dill_class_kwargs__ = {'extra': 5}

            class StrictBase:
                def __init_subclass__(cls, *, tag):
                    cls.tag = tag

            class Tagged(StrictBase, tag='x'):
                __dill_class_kwargs__ = {'tag': 'x'}

            class Meta(type):
                def __new__(mcls, name, bases, ns, *, token=None):
                    result = super().__new__(mcls, name, bases, ns)
                    result.token = token
                    return result

            class WithMeta(metaclass=Meta, token='meta'):
                __dill_class_kwargs__ = {'token': 'meta'}

            T = TypeVar('T')
            class Typed(Generic[T]):
                def __init_subclass__(cls, *, tag=None, **kwargs):
                    super().__init_subclass__(**kwargs)
                    cls.tag = tag

            class Concrete(Typed[int], tag='generic'):
                __dill_class_kwargs__ = {'tag': 'generic'}

            # An inherited mapping describes its owner, not future subclasses.
            class Child(Stored):
                pass

            for original, attr, expected in (
                (Stored, 'kw', {'extra': 5}),
                (Tagged, 'tag', 'x'),
                (WithMeta, 'token', 'meta'),
                (Concrete, 'tag', 'generic'),
                (Child, 'kw', {}),
            ):
                restored = dill.loads(dill.dumps(original, protocol=protocol, recurse=recurse))
                assert restored is not original
                assert getattr(restored, attr) == expected
                assert restored.__name__ == original.__name__
                count += 1
    return count


def check_invalid():
    count = 0
    for value in (None, [], {1: 'bad'}, {'metaclass': type}):
        class Invalid:
            __dill_class_kwargs__ = value
        try:
            dill.dumps(Invalid)
        except (TypeError, ValueError) as error:
            assert '__dill_class_kwargs__' in str(error)
        else:
            raise AssertionError('invalid class keywords accepted')
        count += 1
    return count


def test_class_keywords():
    assert check_roundtrips() == (dill.HIGHEST_PROTOCOL + 1) * 2 * 5


def test_required_keyword():
    class Base:
        def __init_subclass__(cls, *, tag):
            cls.tag = tag

    class Tagged(Base, tag='required'):
        __dill_class_kwargs__ = {'tag': 'required'}

    assert dill.loads(dill.dumps(Tagged)).tag == 'required'


def test_invalid_class_keywords():
    assert check_invalid() == 4


if __name__ == '__main__':
    test_required_keyword()
    print('required keyword regression: passed')
    print('roundtrip cases:', check_roundtrips())
    print('invalid metadata cases:', check_invalid())
