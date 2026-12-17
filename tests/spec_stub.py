"""A stand-in for api.bisedd.com driven by openapi.json. It refuses any request the spec does not describe: unknown
method or path, an id that does not match the path pattern, a missing bearer key, a query parameter or header the
operation does not declare, a body content type it does not accept, a missing required field or a field the schema
does not have. Answers are built from the response schema. GET /__last returns the last request it saw (for tests)."""
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

SPEC = json.load(open(sys.argv[2] if len(sys.argv) > 2 else "openapi.json"))
KEY = "sk_test_placeholder"
LAST = {}


def resolve(node):
    while isinstance(node, dict) and "$ref" in node:
        cur = SPEC
        for part in node["$ref"].lstrip("#/").split("/"):
            cur = cur[part]
        node = cur
    return node


def routes():
    out = []
    for path, item in SPEC["paths"].items():
        rx = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", path) + "$")
        for method, op in item.items():
            out.append((method.upper(), rx, path, op))
    return out


ROUTES = routes()


def example(schema, depth=0):
    s = resolve(schema)
    if "const" in s:
        return s["const"]
    if "enum" in s:
        return s["enum"][0]
    t = s.get("type")
    if isinstance(t, list):
        t = next((x for x in t if x != "null"), "null")
    if t == "object" or "properties" in s:
        if depth > 3:
            return {}
        return {k: example(v, depth + 1) for k, v in s.get("properties", {}).items()}
    if t == "array":
        return []
    if t == "integer":
        return 0
    if t == "boolean":
        return False
    if t == "string":
        m = re.match(r"^\^(\w+)_\[0-9a-f\]\{32\}\$$", s.get("pattern", ""))
        return m.group(1) + "_" + "0" * 32 if m else ""
    return None


def type_ok(value, schema):
    s = resolve(schema)
    if "const" in s:
        return value == s["const"]
    if "enum" in s:
        return value in s["enum"]
    t = s.get("type")
    types = t if isinstance(t, list) else [t] if t else []
    if not types:
        return True
    py = {"integer": int, "string": str, "boolean": bool, "array": list, "object": dict, "null": type(None)}
    return any(isinstance(value, py[x]) and not (x == "integer" and isinstance(value, bool)) for x in types)


def check_object(body, schema, where, problems):
    s = resolve(schema)
    for req in s.get("required", []):
        if req not in body:
            problems.append("%s missing %s" % (where, req))
    props = s.get("properties", {})
    for k, v in body.items():
        if k not in props:
            problems.append("%s unknown field %s" % (where, k))
        elif not type_ok(v, props[k]):
            problems.append("%s.%s has the wrong type" % (where, k))
        elif isinstance(v, dict) and "properties" in resolve(props[k]):
            check_object(v, props[k], where + "." + k, problems)
        elif isinstance(v, list) and "items" in resolve(props[k]):
            for i, item in enumerate(v):
                if isinstance(item, dict):
                    check_object(item, resolve(props[k])["items"], "%s.%s[%d]" % (where, k, i), problems)


class Stub(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def answer(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_any(self, method):
        url = urlsplit(self.path)
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0") or 0))
        if method == "GET" and url.path == "/__last":
            return self.answer(200, LAST)
        match = next(((p, op, m.groupdict()) for (mm, rx, p, op) in ROUTES if mm == method and (m := rx.match(url.path))), None)
        if not match:
            return self.answer(400, {"error": {"type": "stub", "message": "not in openapi.json: %s %s" % (method, url.path)}})
        path, op, args = match
        problems = []
        params = op.get("parameters", [])
        declared = {(x["in"], x["name"].lower()): resolve(x) for x in params}
        for name, value in args.items():
            schema = declared.get(("path", name), {}).get("schema", {})
            if "pattern" in schema and not re.match(schema["pattern"], value):
                problems.append("path %s does not match %s" % (name, schema["pattern"]))
        query = dict(parse_qsl(url.query))
        for name in query:
            if ("query", name.lower()) not in declared:
                problems.append("query %s not declared" % name)
        if "Idempotency-Key" in self.headers and ("header", "idempotency-key") not in declared:
            problems.append("Idempotency-Key not declared")
        secured = op.get("security", SPEC.get("security")) != []
        if secured and self.headers.get("Authorization") != "Bearer " + KEY:
            problems.append("Authorization")
        if not secured and "Authorization" in self.headers:
            problems.append("key sent to an open endpoint")
        body, ctype = None, (self.headers.get("Content-Type") or "").split(";")[0].strip()
        rb = op.get("requestBody")
        if rb:
            content = resolve(rb)["content"]
            if ctype not in content:
                problems.append("content type %s not accepted" % ctype)
            elif ctype == "application/json":
                body = json.loads(raw or b"{}")
                check_object(body, content[ctype]["schema"], "body", problems)
            elif ctype == "multipart/form-data":
                names = re.findall(rb'; name="([^"]+)"', raw)
                body = {"multipart": sorted(n.decode() for n in names)}
                props = resolve(content[ctype]["schema"]).get("properties", {})
                problems += ["multipart unknown field %s" % n for n in body["multipart"] if n not in props]
        elif raw:
            problems.append("body sent to an operation without one")
        LAST.clear()
        LAST.update({"operationId": op["operationId"], "method": method, "path": url.path, "query": query, "body": body,
                     "idempotency_key": self.headers.get("Idempotency-Key"), "content_type": ctype,
                     "user_agent": self.headers.get("User-Agent")})
        if problems:
            return self.answer(400, {"error": {"type": "stub", "message": "; ".join(problems)}})
        if args.get("id", "").endswith("f" * 32):
            return self.answer(404, {"error": {"type": "invalid_request_error", "code": "resource_missing", "message": "No such object", "param": "id"}})
        schema = resolve(op["responses"]["200"])["content"]["application/json"]["schema"]
        out = example(schema)
        if isinstance(out, dict) and out.get("object") == "list":
            item = resolve(resolve(schema)["properties"]["data"]["items"])
            first = "starting_after" not in query
            prefix = {"/v1/checkout/sessions": "cs", "/v1/payments": "py", "/v1/slips": "sv"}[path]
            out["data"] = [dict(example(item), id="%s_%032x" % (prefix, n + (0 if first else 2))) for n in (1, 2)]
            out["has_more"] = first
        self.answer(200, out)

    def do_GET(self):
        self.handle_any("GET")

    def do_POST(self):
        self.handle_any("POST")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Stub).serve_forever()
