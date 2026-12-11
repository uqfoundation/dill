dill module documentation
=========================

detect module
-------------

.. automodule:: dill.detect
..  :exclude-members: +ismethod, isfunction, istraceback, isframe, iscode, parent, reference, at, parents, children

logger module
-------------

.. automodule:: dill.logger
    :exclude-members: +trace

objtypes module
---------------

.. automodule:: dill.objtypes
..  :exclude-members: +

pointers module
---------------

.. automodule:: dill.pointers
..  :exclude-members: +

session module
--------------

.. automodule:: dill.session
..  :exclude-members: +dump_session, load_session

settings module
---------------

.. automodule:: dill.settings
..  :exclude-members: +

source module
-------------

.. automodule:: dill.source
..  :exclude-members: +

temp module
-----------

.. automodule:: dill.temp
..  :exclude-members: +

Class construction keywords
---------------------------

Python does not retain the keyword arguments from a class statement such as
``class Tagged(Base, tag="x")``. When serializing a class by value, dill cannot
infer those arguments from the class's attributes or hook signature.

A class can explicitly record its reconstruction keywords in a dictionary
named ``__dill_class_kwargs__``::

    class Base:
        def __init_subclass__(cls, *, tag):
            cls.tag = tag

    class Tagged(Base, tag="x"):
        __dill_class_kwargs__ = {"tag": "x"}

The mapping must contain string keys and must not contain ``metaclass``; dill
already saves the class's metaclass. The mapping is read from the class's own
namespace, not inherited from a parent. It is passed to the saved metaclass
(or ``types.new_class`` for classes with original generic bases), so normal
metaclass and ``__init_subclass__`` processing still occurs.

This is an explicit reconstruction contract, not automatic keyword capture.
Classes without the mapping keep the existing behavior, including failures
when a parent hook requires keywords. Values must be serializable and must
be sufficient to recreate the class. Hooks still execute again when loading;
this does not suppress registry updates or other side effects. Keywords or
class namespaces that recursively refer to the class remain subject to the
existing class-recursion limitations. Importable classes saved by reference
do not use this contract. Pickles using the new keyword reconstruction helper
require a dill version that provides that helper.
