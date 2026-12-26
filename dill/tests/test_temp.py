#!/usr/bin/env python
#
# Author: Mike McKerns (mmckerns @caltech and @uqfoundation)
# Copyright (c) 2008-2016 California Institute of Technology.
# Copyright (c) 2016-2026 The Uncertainty Quantification Foundation.
# License: 3-clause BSD.  The full license text is available at:
#  - https://github.com/uqfoundation/dill/blob/master/LICENSE

import sys
from io import BytesIO
import dill
from dill.temp import dump, dump_source, dumpIO, dumpIO_source
from dill.temp import load, load_source, loadIO, loadIO_source
WINDOWS = sys.platform[:3] == 'win'


f = lambda x: x**2
x = [1,2,3,4,5]

# source code to tempfile
def test_code_to_tempfile():
    if not WINDOWS:  #see: https://bugs.python.org/issue14243
        pyfile = dump_source(f, alias='_f')
        _f = load_source(pyfile)
        assert _f(4) == f(4)

# source code to stream
def test_code_to_stream():
    pyfile = dumpIO_source(f, alias='_f')
    _f = loadIO_source(pyfile)
    assert _f(4) == f(4)

def test_unicode_source_aliases():
    for alias in ('café', 'λ'):
        with dumpIO_source(len, alias=alias) as buffer:
            assert loadIO_source(buffer) is len
            assert loadIO_source(buffer.getvalue()) is len
        if not WINDOWS:  #see: https://bugs.python.org/issue14243
            with dump_source(len, alias=alias) as pyfile:
                assert load_source(pyfile) is len
                assert load_source(pyfile, mode='rb', alias=alias) is len
                assert load_source(pyfile, mode='rb') is len


def test_invalid_source_marker():
    if not WINDOWS:  #see: https://bugs.python.org/issue14243
        with dump_source(len, alias='length') as pyfile:
            pyfile.seek(0)
            pyfile.truncate()
            pyfile.write(b'length = 1\n#INVALID: length\n')
            pyfile.flush()
            for mode in ('r', 'rb'):
                try:
                    load_source(pyfile, mode=mode)
                except IOError as error:
                    assert 'unknown name for code' in str(error)
                else:
                    raise AssertionError('invalid name marker was accepted')


# pickle to tempfile
def test_pickle_to_tempfile():
    if not WINDOWS:  #see: https://bugs.python.org/issue14243
        dumpfile = dump(x)
        _x = load(dumpfile)
        assert _x == x

# pickle to stream
def test_pickle_to_stream():
    dumpfile = dumpIO(x)
    _x = loadIO(dumpfile)
    assert _x == x

def test_load_closes_internal_file():
    import os
    import tempfile
    from unittest.mock import patch

    descriptor, name = tempfile.mkstemp()
    os.close(descriptor)
    opened = []
    original_open = open
    def tracked_open(*args, **kwds):
        file = original_open(*args, **kwds)
        opened.append(file)
        return file
    try:
        for payload in (dill.dumps(x), b''):
            with original_open(name, 'wb') as file:
                file.write(payload)
            errors = []
            with patch('builtins.open', tracked_open):
                try:
                    assert load(name) == x
                except EOFError as error:
                    errors.append(error)
            assert bool(errors) == (payload == b'')
            assert opened[-1].closed
    finally:
        for file in opened:
            file.close()
        os.remove(name)

def test_failed_dump_closes_tempfile():
    import os
    import tempfile
    from unittest.mock import patch

    original_tempfile = tempfile.NamedTemporaryFile
    opened = []
    errors = []

    def tracked_tempfile(*args, **kwds):
        file = original_tempfile(*args, **kwds)
        opened.append(file)
        return file

    class Unpicklable:
        def __reduce__(self):
            raise RuntimeError('cannot serialize')

    try:
        with patch('tempfile.NamedTemporaryFile', tracked_tempfile):
            try:
                dump(Unpicklable())
            except RuntimeError as error:
                errors.append(error)
        assert len(errors) == 1
        assert len(opened) == 1
        assert opened[0].closed
        assert not os.path.exists(opened[0].name)
    finally:
        for file in opened:
            file.close()


def test_buffer_pickle_protocol():
    value = {'a': [1, 2, 3]}
    for protocol in range(dill.HIGHEST_PROTOCOL + 1):
        with dumpIO(value, protocol=protocol) as buffer:
            assert buffer.getvalue() == dill.dumps(value, protocol=protocol)
            assert loadIO(buffer) == value


def test_buffer_unpickle_encoding():
    legacy = b"S'\\xff'\np0\n."
    with BytesIO(legacy) as buffer:
        for source in (legacy, buffer):
            assert loadIO(source, encoding='latin1') == '\xff'
            assert loadIO(source, encoding='bytes') == b'\xff'
        assert not buffer.closed


def test_buffer_unpickle_errors():
    legacy = b"S'\\xff'\np0\n."
    assert loadIO(legacy, errors='replace') == '\ufffd'


### now testing the objects ###
f = lambda x: x**2
def g(x): return f(x) - x

def h(x):
  def g(x): return x
  return g(x) - x 

class Foo(object):
  def bar(self, x):
    return x*x+x
_foo = Foo()

def add(x,y):
  return x+y

# yes, same as 'f', but things are tricky when it comes to pointers
squared = lambda x:x**2

class Bar:
  pass
_bar = Bar()


# test function-type objects that take 2 args
def test_two_arg_functions():
  for obj in [add]:
    pyfile = dumpIO_source(obj, alias='_obj')
    _obj = loadIO_source(pyfile)
    assert _obj(4,2) == obj(4,2)

# test function-type objects that take 1 arg
def test_one_arg_functions():
  for obj in [g, h, squared]:
    pyfile = dumpIO_source(obj, alias='_obj')
    _obj = loadIO_source(pyfile)
    assert _obj(4) == obj(4)

def test_instance_source():
    from tempfile import TemporaryDirectory

    obj = Foo()
    obj.data = b'__main__'
    with dumpIO_source(obj, alias='_obj') as buffer:
        loaded = loadIO_source(buffer)
        assert loaded.data == obj.data
        assert loaded.bar(3) == 12
    with TemporaryDirectory() as directory:
        with dump_source(obj, alias='_obj', dir=directory, delete=False) as pyfile:
            filename = pyfile.name
        assert load_source(filename).data == obj.data

    source = dill.source.dumpsource(obj, alias='_obj', new=True, enclose=False)
    namespace = {'__name__': 'loaded_module'}
    exec(source, namespace)
    assert type(namespace['_obj']) is namespace['Foo']
    assert namespace['_obj'].data == obj.data

# test the rest of the objects
def test_the_rest():
  for obj in [Bar, Foo, Foo.bar, _foo.bar]:
    pyfile = dumpIO_source(obj, alias='_obj')
    _obj = loadIO_source(pyfile)
    assert _obj.__name__ == obj.__name__


if __name__ == '__main__':
    test_code_to_tempfile()
    test_code_to_stream()
    test_unicode_source_aliases()
    test_invalid_source_marker()
    test_pickle_to_tempfile()
    test_pickle_to_stream()
    test_load_closes_internal_file()
    test_failed_dump_closes_tempfile()
    test_buffer_pickle_protocol()
    test_buffer_unpickle_encoding()
    test_buffer_unpickle_errors()
    test_two_arg_functions()
    test_one_arg_functions()
    test_instance_source()
    test_the_rest()
