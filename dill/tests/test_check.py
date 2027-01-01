#!/usr/bin/env python
#
# Author: Mike McKerns (mmckerns @caltech and @uqfoundation)
# Copyright (c) 2008-2016 California Institute of Technology.
# Copyright (c) 2016-2026 The Uncertainty Quantification Foundation.
# License: 3-clause BSD.  The full license text is available at:
#  - https://github.com/uqfoundation/dill/blob/master/LICENSE

from dill import check
import sys

from dill.temp import capture


#FIXME: this doesn't catch output... it's from the internal call
def raise_check(func, **kwds):
    try:
        with capture('stdout') as out:
            check(func, **kwds)
    except Exception:
        e = sys.exc_info()[1]
        raise AssertionError(str(e))
    else:
        assert 'Traceback' not in out.getvalue()
    finally:
        out.close()


f = lambda x:x**2


def test_simple(verbose=None):
    raise_check(f, verbose=verbose)


def test_recurse(verbose=None):
    raise_check(f, recurse=True, verbose=verbose)


def test_byref(verbose=None):
    raise_check(f, byref=True, verbose=verbose)


def test_protocol(verbose=None):
    raise_check(f, protocol=True, verbose=verbose)


def test_python(verbose=None):
    raise_check(f, python=None, verbose=verbose)


def test_python_path_with_spaces():
    import dill
    import os
    import subprocess
    import tempfile
    import venv
    from pathlib import Path

    with tempfile.TemporaryDirectory(prefix='dill check ') as directory:
        venv.EnvBuilder(with_pip=False, system_site_packages=True).create(directory)
        executable = Path(directory) / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        site_packages = subprocess.check_output(
            [str(executable), '-c', 'import sysconfig; print(sysconfig.get_path("purelib"))'], text=True
        ).strip()
        (Path(site_packages) / 'dill-test.pth').write_text(
            str(Path(dill.__file__).resolve().parent.parent) + '\n', encoding='utf-8'
        )
        code = "import dill; dill.check(lambda x: x**2, python=%r, verbose=True)" % str(executable)
        output = subprocess.check_output([sys.executable, '-c', code], text=True)
        assert 'SUCCESS' in output
        assert 'LOAD FAILED' not in output


class _Big(object):
    # Pickles to a payload large enough to have exceeded the OS's
    # command-line argument length limit under the old embed-in-argv
    # approach.
    def __init__(self, n):
        self.data = list(range(n))

    def __repr__(self):
        return '_Big(%d)' % len(self.data)


def test_large_object(verbose=None):
    # Regression test for check() embedding the pickled object's repr() in
    # a "-c" command string: a large enough object used to exceed the OS's
    # command-line argument length limit instead of being piped over stdin.
    raise_check(_Big(200000), verbose=verbose)


def test_check_output():
    import subprocess
    from unittest.mock import patch

    run = subprocess.run
    for verbose in (False, True):
        results = []

        def capture_run(*args, **kwds):
            result = run(*args, stdout=subprocess.PIPE, **kwds)
            results.append(result)
            return result

        with capture('stdout') as output:
            with patch('subprocess.run', side_effect=capture_run):
                check('quiet-check-marker', verbose=verbose)

        assert len(results) == 1
        assert results[0].returncode == 0
        assert results[0].stdout.splitlines() == (
            [b'quiet-check-marker'] if verbose else []
        )
        assert output.getvalue().splitlines() == (
            ['SUCCESS'] if verbose else []
        )


def test_quiet_check_loads_object():
    import subprocess
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'loaded'
        code = (
            "import dill; from pathlib import Path; "
            "obj = type('Marker', (), {'__reduce__': lambda self: "
            "(Path(%r).write_text, ('loaded',))})(); "
            "dill.check(obj, verbose=False)"
        ) % str(path)
        output = subprocess.check_output([sys.executable, '-c', code], text=True)
        assert path.read_text() == 'loaded'
        assert output == ''


#TODO: test incompatible versions
#TODO: test dump failure
#TODO: test load failure


if __name__ == '__main__':
    test_simple()
    test_recurse()
    test_byref()
    test_protocol()
    test_python()
    test_python_path_with_spaces()
    test_large_object()
    test_check_output()
    test_quiet_check_loads_object()
