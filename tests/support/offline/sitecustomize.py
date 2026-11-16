"""Test-only: no command a test starts reaches the real team service, nor a real provider through the proxy.

`safe_home` puts this folder first on the `PYTHONPATH` of the test session, which the driver carries into
every command it starts (`routemark_driver._run`), so Python imports this file as each such process starts.
It changes nothing until `routemark.organisations` is imported, and then only where that module sends:
`SERVICE` is an address on this machine's loopback where nothing listens, so a connection is refused at
once and nothing leaves. Not in a process that has pytest loaded: the session's own workers are started
with the same `PYTHONPATH`, and in them a test that wants a service puts a stand-in there in its own process
(`routemark_driver.in_this_process`). A process started with `-I` (the package's own sender) reads no
`PYTHONPATH`: the tests that connect a machine hold that sender's lock, as they always have.

The same for `routemark.proxy` (ROU-186): in such a process its connection to a provider is one to `NOWHERE`'s
address, refused at once, so a sandboxed run a test drives through the command line can never carry a key, a
synthetic one included, to a real provider. A test that forwards through the proxy runs the command in its own
process with a stand-in as the connection.

Never raises: a process that cannot use this goes on exactly as it would have without it.
"""

import sys

NOWHERE = "https://127.0.0.1:1"

try:
    import importlib.abc
    import importlib.machinery

    class _Offline(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path, target=None):
            if name not in ("routemark.organisations", "routemark.proxy"):
                return None
            spec = importlib.machinery.PathFinder.find_spec(name, path)
            if spec is None or spec.loader is None or not hasattr(spec.loader, "exec_module"):
                return spec
            runs = spec.loader.exec_module

            def exec_module(module):
                runs(module)
                # Not in a test session's own process (pytest's workers start with this PYTHONPATH too):
                # there a test puts its own stand-in where the service is, or asserts the real address.
                if "_pytest" not in sys.modules:
                    if name == "routemark.organisations":
                        module.SERVICE = NOWHERE
                    else:
                        import http.client

                        def _to_nowhere(_host, _port):
                            return http.client.HTTPConnection("127.0.0.1", 1, timeout=5)

                        module._to_the_upstream = _to_nowhere

            spec.loader.exec_module = exec_module
            return spec

    sys.meta_path.insert(0, _Offline())
except Exception:  # noqa: BLE001
    pass
