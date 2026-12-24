#!/usr/bin/env python
#
# Author: Mike McKerns (mmckerns @caltech and @uqfoundation)
# Copyright (c) 2019-2026 The Uncertainty Quantification Foundation.
# License: 3-clause BSD.  The full license text is available at:
#  - https://github.com/uqfoundation/dill/blob/master/LICENSE

import functools
import dill
import sys
dill.settings['recurse'] = True


def function_a(a):
    return a


def function_b(b, b1):
    return b + b1


def function_c(c, c1=1):
    return c + c1


def function_d(d, d1, d2=1):
    """doc string"""
    return d + d1 + d2

function_d.__module__ = 'a module'


exec('''
def function_e(e, *e1, e2=1, e3=2):
    return e + sum(e1) + e2 + e3''')

globalvar = 0

@functools.lru_cache(None)
def function_with_cache(x):
    global globalvar
    globalvar += x
    return globalvar


def function_with_unassigned_variable():
    if False:
        value = None
    return (lambda: value)


def test_issue_510():
    # A very bizzare use of functions and methods that pickle doesn't get
    # correctly for odd reasons.
    class Foo:
        def __init__(self):
                def f2(self):
                        return self
                self.f2 = f2.__get__(self)

    import dill, pickletools
    f = Foo()
    f1 = dill.copy(f)
    assert f1.f2() is f1


def test_functions():
    dumped_func_a = dill.dumps(function_a)
    assert dill.loads(dumped_func_a)(0) == 0

    dumped_func_b = dill.dumps(function_b)
    assert dill.loads(dumped_func_b)(1,2) == 3

    dumped_func_c = dill.dumps(function_c)
    assert dill.loads(dumped_func_c)(1) == 2
    assert dill.loads(dumped_func_c)(1, 2) == 3

    dumped_func_d = dill.dumps(function_d)
    assert dill.loads(dumped_func_d).__doc__ == function_d.__doc__
    assert dill.loads(dumped_func_d).__module__ == function_d.__module__
    assert dill.loads(dumped_func_d)(1, 2) == 4
    assert dill.loads(dumped_func_d)(1, 2, 3) == 6
    assert dill.loads(dumped_func_d)(1, 2, d2=3) == 6

    function_with_cache(1)
    globalvar = 0
    dumped_func_cache = dill.dumps(function_with_cache)
    assert function_with_cache(2) == 3
    assert function_with_cache(1) == 1
    assert function_with_cache(3) == 6
    assert function_with_cache(2) == 3

    empty_cell = function_with_unassigned_variable()
    cell_copy = dill.loads(dill.dumps(empty_cell))
    assert 'empty' in str(cell_copy.__closure__[0])
    try:
        cell_copy()
    except Exception:
        # this is good
        pass
    else:
        raise AssertionError('cell_copy() did not read an empty cell')

    exec('''
dumped_func_e = dill.dumps(function_e)
assert dill.loads(dumped_func_e)(1, 2) == 6
assert dill.loads(dumped_func_e)(1, 2, 3) == 9
assert dill.loads(dumped_func_e)(1, 2, e2=3) == 8
assert dill.loads(dumped_func_e)(1, 2, e2=3, e3=4) == 10
assert dill.loads(dumped_func_e)(1, 2, 3, e2=4) == 12
assert dill.loads(dumped_func_e)(1, 2, 3, e2=4, e3=5) == 15''')

def test_code_object():
    import warnings
    from dill._dill import ALL_CODE_PARAMS, CODE_PARAMS, CODE_VERSION, _create_code
    code = function_c.__code__
    warnings.filterwarnings('ignore', category=DeprecationWarning) # issue 597
    LNOTAB = getattr(code, 'co_lnotab', b'')
    if warnings.filters: del warnings.filters[0]
    fields = {f: getattr(code, 'co_'+f) for f in CODE_PARAMS}
    fields.setdefault('posonlyargcount', 0)         # python >= 3.8
    fields.setdefault('lnotab', LNOTAB)             # python <= 3.9
    fields.setdefault('linetable', b'')             # python >= 3.10
    fields.setdefault('qualname', fields['name'])   # python >= 3.11
    fields.setdefault('exceptiontable', b'')        # python >= 3.11
    fields.setdefault('endlinetable', None)         # python == 3.11a
    fields.setdefault('columntable', None)          # python == 3.11a

    for version, _, params in ALL_CODE_PARAMS:
        args = tuple(fields[p] for p in params.split())
        try:
            _create_code(*args)
            if version >= (3,10):
                _create_code(fields['lnotab'], *args)
        except Exception as error:
            raise Exception("failed to construct code object with format version {}".format(version)) from error

def _toplevel_decorator(fct):
    @functools.wraps(fct)
    def inner(x):
        return fct(x) + 1
    return inner


@_toplevel_decorator
def decorated_toplevel(x):
    return x


def test_qualname_preserved():
    def my_decorator(fct):
        def inner(*args):
            return fct(*args) + 1
        inner.__name__ = fct.__name__
        inner.__qualname__ = fct.__qualname__
        return inner

    def wraps_decorator(fct):
        @functools.wraps(fct)
        def inner(*args):
            return fct(*args) + 2
        return inner

    @my_decorator
    def decorated_local(x):
        return x

    @wraps_decorator
    def decorated_wraps_local(x):
        return x

    # Simulate top-level functions in __main__ where __name__ == __qualname__
    ns = {'__name__': '__main__', 'functools': functools}
    exec('''
def my_decorator(fct):
    def inner(*args):
        return fct(*args) + 1
    inner.__name__ = fct.__name__
    inner.__qualname__ = fct.__qualname__
    return inner

def wraps_decorator(fct):
    @functools.wraps(fct)
    def inner(*args):
        return fct(*args) + 2
    return inner

@my_decorator
def main_manual(x):
    return x

@wraps_decorator
def main_wraps(x):
    return x

def main_renamed(x):
    return x
main_renamed.__name__ = 'main_alias'
main_renamed.__qualname__ = 'main_alias'
''', ns)

    cases = [
        (decorated_toplevel, 'decorated_toplevel', 'decorated_toplevel', 2),
        (decorated_local, 'decorated_local', decorated_local.__qualname__, 2),
        (decorated_wraps_local, 'decorated_wraps_local', decorated_wraps_local.__qualname__, 3),
        (ns['main_manual'], 'main_manual', 'main_manual', 2),
        (ns['main_wraps'], 'main_wraps', 'main_wraps', 3),
        (ns['main_renamed'], 'main_alias', 'main_alias', 1),
    ]

    for recurse in (False, True):
        for fn, expected_name, expected_qualname, expected_val in cases:
            for copy_fn in (
                dill.loads(dill.dumps(fn, recurse=recurse)),
                dill.copy(fn, recurse=recurse),
            ):
                assert copy_fn.__name__ == expected_name
                assert copy_fn.__qualname__ == expected_qualname
                assert copy_fn(1) == expected_val


if __name__ == '__main__':
    test_functions()
    test_issue_510()
    test_code_object()
    test_qualname_preserved()
