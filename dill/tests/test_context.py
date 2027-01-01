#!/usr/bin/env python
#
# Author: Mike McKerns (mmckerns @caltech and @uqfoundation)
# Copyright (c) 2026-2027 The Uncertainty Quantification Foundation.
# License: 3-clause BSD.  The full license text is available at:
#  - https://github.com/uqfoundation/dill/blob/master/LICENSE

import dill
dill.settings['recurse'] = True

def _runsafe(f):
    def factory(*args, **kwds):
        try:
            return f(*args, **kwds)
        except RuntimeError:
            return None
    return factory

@_runsafe
def _current_context():
    "return the current context, if found in memory"
    # create a sentinel to fingerprint the current context
    from dill._dill import ContextVarType, ContextType
    contextvar = ContextVarType('SENTINEL', default=None)

    # force a full flush of the local execution frame state
    try:
        raise ValueError()
    except ValueError:
        # keep a reference to the traceback object alive in this scope
        import sys
        _tb = sys.exc_info()[2]

        # apply a distinct mutation to the current context
        unique_marker = object()
        token = contextvar.set(unique_marker)

        try:
            # query gc for all Context objects
            from gc import get_objects
            for obj in get_objects():
                if isinstance(obj, ContextType):
                    # check if it is the live reference with the unique_marker
                    if obj.get(contextvar) is unique_marker:
                        return obj
        finally:
            # cleanup the structural side effects
            contextvar.reset(token)
            del _tb  # prevent reference cycles involving the traceback

    raise RuntimeError("Could not locate current Context")


import _contextvars as cv
v1 = cv.ContextVar('v1', default=0)
v2 = cv.ContextVar('v2')


def test_contextvar(local=False):
    import _contextvars as cv
    if local:
        v1 = cv.ContextVar('v1', default=0)
        v2 = cv.ContextVar('v2')
    else:
        v1 = globals().get('v1')
        v2 = globals().get('v2')
    for vi in [v1,v2]:
        vi_ = dill.copy(vi)
        # contextvar attributes are copied
        assert vi.name == vi_.name
        assert ('default=' in repr(vi)) == ('default=' in repr(vi_))
        # global contextvar is returned on copy
        if local: #XXX: local should be found?
            assert vi.name == vi_.name
        else: assert vi is vi_


def test_context(local=False):
    import _contextvars as cv
    if local:
        v1 = cv.ContextVar('v1', default=0)
        v2 = cv.ContextVar('v2')
    else:
        v1 = globals().get('v1')
        v2 = globals().get('v2')
    c1 = cv.copy_context()
    c2 = _current_context()
    t1 = c2.run(v1.set, 1)
    t2 = c2.run(v2.set, 2)
    t3 = c2.run(v2.set, 3)
    c3 = cv.copy_context()
    t4 = c3.run(v1.set, 4)

    for t in (t1, t2, t3, t4):
        t_ = dill.copy(t)
        # token attributes are copied
        assert t.old_value is t_.old_value
        assert t.var is t.var

    for c in (c1, c2, c3):
        c_ = dill.copy(c) #XXX: local: _create_contextvar -> is new not global?
        f = lambda x: sorted((i.name,v) for i,v in x.items())
        for (k,v),(k_,v_) in zip(f(c_),f(c)):
            # context items {name:contextvar} are copied
            if local: #XXX: local should be found?
                assert k == k_
            else: assert k is k_
            assert v is v_

    t5 = dill.copy(t1)
    try: # t1 is from v1 in c2
       c1.run(v1.reset, t5)
       assert False
    except ValueError:
       assert True
    try: # t1 is from v1 in c2
       c3.run(v1.reset, t5)
       assert False
    except ValueError:
       assert True
    #try: # t1 is from v1 in c2
    #   c2.run(v1.reset, t5)
    #   assert True
    #XXX: for module-level contextvar: token t5 is new and not from c2
    #XXX: for function-level contextvar: is v1 new and not global v1?
    #except ValueError as e:
    #   raise e
    #   assert False
    t6 = dill.copy(t2)
    try: # t2 is from v2 in c2
       c1.run(v2.reset, t6)
       assert False
    except ValueError:
       assert True
    try: # t2 is from v2 in c2
       c3.run(v2.reset, t6)
       assert False
    except ValueError:
       assert True
    #try: # t2 is from v2 in c2
    #   c2.run(v2.reset, t6)
    #   assert True
    #XXX: for module-level contextvar: token t6 is new and not from c2
    #XXX: for function-level contextvar: is v2 new and not global v2?
    #except ValueError as e:
    #   raise e
    #   assert False

    for c in (c1, c2, c3):
        c_ = dill.copy(c) #XXX: local: _create_contextvar -> is new not global?
        f = lambda x: sorted((i.name,v) for i,v in x.items())
        for (k,v),(k_,v_) in zip(f(c_),f(c)):
            # context items {name:contextvar} are copied
            if local: #XXX: local should be found?
                assert k == k_
            else: assert k is k_
            assert v is v_


def test_localcontextvar():
    test_contextvar(local=True)

def test_localcontext():
    test_context(local=True)


if __name__ == '__main__':
    test_contextvar()
    test_context()
    test_localcontextvar()
    test_localcontext()
