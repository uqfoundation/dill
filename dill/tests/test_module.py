#!/usr/bin/env python
#
# Author: Mike McKerns (mmckerns @caltech and @uqfoundation)
# Copyright (c) 2008-2016 California Institute of Technology.
# Copyright (c) 2016-2027 The Uncertainty Quantification Foundation.
# License: 3-clause BSD.  The full license text is available at:
#  - https://github.com/uqfoundation/dill/blob/master/LICENSE

import sys
import dill
import test_mixins as module
from importlib import reload
dill.settings['recurse'] = True

cached = (module.__cached__ if hasattr(module, "__cached__")
          else module.__file__.split(".", 1)[0] + ".pyc")

module.a = 1234

pik_mod = dill.dumps(module)

module.a = 0

# remove module
del sys.modules[module.__name__]
del module

module = dill.loads(pik_mod)
def test_attributes():
   #assert hasattr(module, "a") and module.a == 1234  #FIXME: -m dill.tests
    assert module.double_add(1, 2, 3) == 2 * module.fx

# Restart, and test use_diff

reload(module)

try:
    dill.use_diff()

    module.a = 1234

    pik_mod = dill.dumps(module)

    module.a = 0

    # remove module
    del sys.modules[module.__name__]
    del module

    module = dill.loads(pik_mod)
    def test_diff_attributes():
        assert hasattr(module, "a") and module.a == 1234
        assert module.double_add(1, 2, 3) == 2 * module.fx

except AttributeError:
    def test_diff_attributes():
        pass

# clean up
import os
if os.path.exists(cached):
    os.remove(cached)
pycache = os.path.join(os.path.dirname(module.__file__), "__pycache__")
if os.path.exists(pycache) and not os.listdir(pycache):
    os.removedirs(pycache)


# test when module is None
import math

def get_lambda(str, **kwarg):
    return eval(str, kwarg, None)

obj = get_lambda('lambda x: math.exp(x)', math=math)

def test_module_is_none():
    assert obj.__module__ is None
    assert dill.copy(obj)(3) == obj(3)


def test_no_builtin_check_for_dill_modules():
    import dill._dill as _dill
    seen = []
    original = _dill._is_builtin_module
    def spy(module):
        seen.append(module.__name__)
        return original(module)
    _dill._is_builtin_module = spy
    try:
        def outer(a):
            def inner(b):
                return a + b
            return inner
        pik = dill.dumps(outer(1))
    finally:
        _dill._is_builtin_module = original
    assert 'dill._dill' not in seen
    assert dill.loads(pik)(2) == 3


def test_synthetic_modules_without_file():
    import types
    import _frozen_importlib
    import dill._dill as _dill

    # Real builtin and frozen modules remain classified as builtin
    assert _dill._is_builtin_module(sys)
    assert _dill._is_builtin_module(_frozen_importlib)
    assert dill.copy(sys) is sys
    assert dill.copy(_frozen_importlib) is _frozen_importlib

    # Unimportable synthetic module without __file__ round-trips by value
    mod = types.ModuleType('dill_synthetic_test_mod')
    mod.X = 42
    assert not _dill._is_builtin_module(mod)
    restored = dill.loads(dill.dumps(mod, byref=False))
    assert isinstance(restored, types.ModuleType)
    assert restored.__name__ == 'dill_synthetic_test_mod'
    assert restored.X == 42

    # Synthetic module colliding with a stdlib module name preserves contents
    fake_types = types.ModuleType('types')
    fake_types.PATCHED = True
    assert not _dill._is_builtin_module(fake_types)
    restored_types = dill.copy(fake_types)
    assert restored_types is not fake_types
    assert restored_types is not types
    assert getattr(restored_types, 'PATCHED', False) is True
    assert not hasattr(types, 'PATCHED')

    # Synthetic module colliding with a C builtin module name preserves contents
    fake_sys = types.ModuleType('sys')
    fake_sys.CUSTOM = 'ok'
    assert not _dill._is_builtin_module(fake_sys)
    restored_sys = dill.copy(fake_sys)
    assert restored_sys is not fake_sys
    assert restored_sys is not sys
    assert getattr(restored_sys, 'CUSTOM', None) == 'ok'


if __name__ == '__main__':
    test_attributes()
    test_diff_attributes()
    test_module_is_none()
    test_no_builtin_check_for_dill_modules()
    test_synthetic_modules_without_file()
