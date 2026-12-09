import types


class _AutoStub:
    def __init__(self, *args, **kwargs):
        pass

    def __call__(self, *args, **kwargs):
        return _AutoStub()

    def __getattr__(self, name):
        return _AutoStub()

    def __iter__(self):
        return iter([])

    def __len__(self):
        return 0


def load_module_safe(module_name: str, symbols: list[str]):
    try:
        mod = __import__(module_name, fromlist=symbols)
        return [getattr(mod, s, _AutoStub) for s in symbols]
    except Exception:
        return [_AutoStub for _ in symbols]
