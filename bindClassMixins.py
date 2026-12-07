from types import FunctionType


def replaceFunction(function, namespace):
    closure = None
    if function.__closure__ is not None:
        closure = tuple(
            (lambda value: lambda: value)(
                replaceFunction(cell.cell_contents, namespace)
                if isinstance(cell.cell_contents, FunctionType)
                else cell.cell_contents).__closure__[0]
            for cell in function.__closure__)
    bound = FunctionType(
        function.__code__, namespace, function.__name__,
        function.__defaults__, closure)
    bound.__kwdefaults__ = function.__kwdefaults__
    bound.__annotations__ = function.__annotations__
    bound.__doc__ = function.__doc__
    return bound


def bindClassMixins(application, namespace):
    bases = {
        base
        for directBase in application.__bases__
        for base in directBase.__mro__
        if base is not object}
    for base in bases:
        if base.__module__.startswith(("tkinter", "_tkinter")):
            continue
        for name, method in tuple(vars(base).items()):
            if not callable(method) or hasattr(method, "__code__") is False:
                continue
            setattr(base, name, replaceFunction(method, namespace))
