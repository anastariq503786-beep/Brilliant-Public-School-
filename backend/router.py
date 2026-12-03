import re
from typing import Any, Callable, Dict, List, Optional, Tuple


class ResponseData:
    """Represents a structured HTTP response from a route handler."""

    def __init__(
        self,
        body: Any,
        status: int = 200,
        content_type: str = "application/json; charset=utf-8",
        headers: Optional[Dict[str, str]] = None,
    ):
        self.body = body
        self.status = status
        self.content_type = content_type
        self.headers = headers or {}


class Router:
    """Minimal regex-based HTTP route dispatcher."""

    def __init__(self) -> None:
        self._routes: List[Tuple[str, re.Pattern[str], Callable[..., Any]]] = []

    def add(self, method: str, pattern: str, handler: Callable[..., Any]) -> None:
        regex_parts = ["^"]
        pos = 0
        for match in re.finditer(r"<(?:(int|str):)?([a-zA-Z_][a-zA-Z0-9_]*)>", pattern):
            regex_parts.append(re.escape(pattern[pos : match.start()]))
            param_type = match.group(1) or "str"
            param_name = match.group(2)
            if param_type == "int":
                regex_parts.append(f"(?P<{param_name}>[0-9]+)")
            else:
                regex_parts.append(f"(?P<{param_name}>[^/]+)")
            pos = match.end()
        regex_parts.append(re.escape(pattern[pos:]))
        regex_parts.append("$")
        compiled = re.compile("".join(regex_parts))
        self._routes.append((method.upper(), compiled, handler))

    def get(self, pattern: str):
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self.add("GET", pattern, fn)
            return fn

        return decorator

    def post(self, pattern: str):
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self.add("POST", pattern, fn)
            return fn

        return decorator

    def put(self, pattern: str):
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self.add("PUT", pattern, fn)
            return fn

        return decorator

    def delete(self, pattern: str):
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self.add("DELETE", pattern, fn)
            return fn

        return decorator

    def resolve(self, method: str, path: str) -> Tuple[Optional[Callable[..., Any]], Dict[str, str]]:
        method = method.upper()
        for route_method, compiled, handler in self._routes:
            if route_method == method:
                m = compiled.match(path)
                if m:
                    return handler, m.groupdict()
        return None, {}


router = Router()
