from types import FunctionType


def bindModuleFunctions(namespace, functions):
    for name in functions:
        function = namespace[name]
        if not isinstance(function, FunctionType):
            continue
        bound = FunctionType(
            function.__code__, namespace, function.__name__,
            function.__defaults__, function.__closure__)
        bound.__kwdefaults__ = function.__kwdefaults__
        bound.__annotations__ = function.__annotations__
        bound.__doc__ = function.__doc__
        namespace[name] = bound

