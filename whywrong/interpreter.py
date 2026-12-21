"""A tiny, safe interpreter for wrong rules.

Rules (ours and the AI's) are written in a small subset of Python. They are
never passed to exec() or eval(). We parse the text, refuse anything outside
the subset, then walk the tree ourselves with hard limits on steps, number size
and list length. There is no access to imports, attributes, files or network.
"""
import ast
import math
import operator

MAX_SOURCE = 2500
MAX_STEPS = 3000
MAX_INT = 10**12
MAX_LIST = 64
# Large constants are how a rule would "cheat" by memorising the student's sums.
ALLOWED_CONSTANTS = set(range(0, 11)) | {100, 1000, 10000}


class RuleError(Exception):
    """The rule is not allowed, or failed while running."""


def _digits(n, width=0):
    if n < 0:
        raise RuleError("digits() needs a number that is not negative")
    out = []
    while n:
        n, d = divmod(n, 10)
        out.append(d)
    while len(out) < max(1, min(width, MAX_LIST)):
        out.append(0)
    return out


def _number(ds):
    total = 0
    for d in reversed(ds):
        total = total * 10 + d
    return total


def _range(*args):
    r = range(*args)
    if len(r) > MAX_LIST:
        raise RuleError("loop is too long")
    return list(r)


def _whole_numbers(*lists):
    for xs in lists:
        if not isinstance(xs, list) or not all(isinstance(x, int) for x in xs):
            raise RuleError("this helper needs lists of whole numbers")


def _reversed(xs):
    _whole_numbers(xs)
    return xs[::-1]


def _zip(*lists):
    _whole_numbers(*lists)
    return [list(t) for t in zip(*lists)]


def _enumerate(xs):
    _whole_numbers(xs)
    return [[i, x] for i, x in enumerate(xs)]


def _int(x):
    if not isinstance(x, int):
        raise RuleError("int() needs a whole number")
    return int(x)


FUNCTIONS = {
    "digits": _digits, "number": _number, "range": _range, "len": len,
    "min": min, "max": max, "abs": abs, "sum": sum,
    "gcd": math.gcd, "lcm": math.lcm, "int": _int, "divmod": lambda a, b: list(divmod(a, b)),
    "reversed": _reversed, "zip": _zip, "enumerate": _enumerate,
}

BINARY = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
}
COMPARE = {
    ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
    ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
}
ALLOWED_NODES = (
    ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.Assign,
    ast.AugAssign, ast.If, ast.For, ast.While, ast.Break, ast.Continue, ast.Pass,
    ast.Expr, ast.BinOp, ast.UnaryOp, ast.USub, ast.Not, ast.BoolOp, ast.And,
    ast.Or, ast.Compare, ast.Call, ast.Name, ast.Load, ast.Store, ast.Constant,
    ast.List, ast.Tuple, ast.Subscript, ast.IfExp, *BINARY, *COMPARE,
)


class _Return(Exception):
    def __init__(self, value):
        self.value = value


class _Break(Exception):
    pass


class _Continue(Exception):
    pass


class Rule:
    """A checked rule that can be run on a question."""

    def __init__(self, source, n_args):
        self.source = source.strip()
        if len(self.source) > MAX_SOURCE:
            raise RuleError("rule is too long")
        try:
            tree = ast.parse(self.source)
        except (SyntaxError, ValueError, RecursionError, MemoryError) as e:
            raise RuleError(f"not valid code: {e}") from None
        body = tree.body
        if len(body) != 1 or not isinstance(body[0], ast.FunctionDef):
            raise RuleError("must be exactly one function")
        self.fn = body[0]
        # The only attribute we accept is name.append(x), and only when it is called
        self.appends = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Attribute) and n.func.attr == "append"
                        and isinstance(n.func.value, ast.Name) and len(n.args) == 1 and not n.keywords}
        a = self.fn.args
        if (self.fn.name != "rule" or self.fn.decorator_list or self.fn.returns
                or a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs
                or a.defaults or len(a.args) != n_args):
            raise RuleError(f"must be a plain function rule(...) with {n_args} inputs")
        for node in ast.walk(tree):
            self._check(node)
        self.params = [x.arg for x in a.args]

    def _check(self, node):
        if id(node) in self.appends:
            return
        if isinstance(node, ast.Attribute):
            raise RuleError(f".{node.attr} is not allowed; the only list method is out.append(x)")
        if not isinstance(node, ALLOWED_NODES):
            raise RuleError(f"{type(node).__name__} is not allowed")
        if isinstance(node, ast.FunctionDef) and node is not self.fn:
            raise RuleError("nested functions are not allowed")
        if isinstance(node, ast.Constant):
            v = node.value
            if isinstance(v, str):
                return  # only usable as a docstring; _eval refuses strings
            if not isinstance(v, (bool, int)) or v not in ALLOWED_CONSTANTS:
                raise RuleError(f"constant {v!r} is not allowed")
        if isinstance(node, ast.Call) and id(node.func) not in self.appends:
            if (not isinstance(node.func, ast.Name) or node.keywords
                    or node.func.id not in FUNCTIONS):
                name = node.func.id if isinstance(node.func, ast.Name) else "that"
                raise RuleError(f"{name}() is not one of the listed helper functions")
        if isinstance(node, (ast.For, ast.While)) and node.orelse:
            raise RuleError("loop else is not allowed")

    def run(self, args):
        self.steps = 0
        env = dict(zip(self.params, args))
        try:
            self._block(self.fn.body, env)
        except _Return as r:
            return r.value
        except RuleError:
            raise
        except (_Break, _Continue):
            raise RuleError("break or continue outside a loop") from None
        except (ArithmeticError, LookupError, TypeError, ValueError, RecursionError) as e:
            raise RuleError(f"failed while running: {e}") from None
        raise RuleError("the rule returned nothing")

    def _tick(self):
        self.steps += 1
        if self.steps > MAX_STEPS:
            raise RuleError("the rule ran for too long")

    def _block(self, body, env):
        for s in body:
            self._statement(s, env)

    def _statement(self, s, env):
        self._tick()
        if isinstance(s, ast.Return):
            raise _Return(self._eval(s.value, env) if s.value else None)
        if isinstance(s, ast.Assign):
            value = self._eval(s.value, env)
            for t in s.targets:
                self._assign(t, value, env)
        elif isinstance(s, ast.AugAssign):
            # Same checks as ordinary arithmetic
            self._assign(s.target, self._binary(
                s.op, self._eval(s.target, env), self._eval(s.value, env)), env)
        elif isinstance(s, ast.If):
            self._block(s.body if self._eval(s.test, env) else s.orelse, env)
        elif isinstance(s, ast.For):
            for item in list(self._eval(s.iter, env)):
                self._assign(s.target, item, env)
                if self._loop_body(s.body, env):
                    break
        elif isinstance(s, ast.While):
            while self._eval(s.test, env):
                if self._loop_body(s.body, env):
                    break
        elif isinstance(s, ast.Break):
            raise _Break
        elif isinstance(s, ast.Continue):
            raise _Continue
        elif isinstance(s, ast.Expr):
            if not isinstance(s.value, ast.Constant):
                self._eval(s.value, env)

    def _loop_body(self, body, env):
        self._tick()
        try:
            self._block(body, env)
        except _Break:
            return True
        except _Continue:
            pass
        return False

    def _assign(self, target, value, env):
        if isinstance(target, ast.Name):
            env[target.id] = value
        elif isinstance(target, (ast.Tuple, ast.List)):
            values = list(value)
            if len(values) != len(target.elts):
                raise RuleError("wrong number of values to unpack")
            for t, v in zip(target.elts, values):
                self._assign(t, v, env)
        elif isinstance(target, ast.Subscript):
            if not isinstance(value, int):
                raise RuleError("lists can only hold whole numbers")
            self._eval(target.value, env)[self._eval(target.slice, env)] = value
        else:
            raise RuleError("cannot assign to that")

    def _eval(self, n, env):
        self._tick()
        if isinstance(n, ast.Constant):
            if isinstance(n.value, str):
                raise RuleError("text is not allowed")
            return n.value
        if isinstance(n, ast.Name):
            if n.id not in env:
                raise RuleError(f"unknown name {n.id}")
            return env[n.id]
        if isinstance(n, ast.BinOp):
            return self._binary(n.op, self._eval(n.left, env), self._eval(n.right, env))
        if isinstance(n, ast.UnaryOp):
            v = self._eval(n.operand, env)
            return (not v) if isinstance(n.op, ast.Not) else -v
        if isinstance(n, ast.BoolOp):
            stop = isinstance(n.op, ast.Or)
            v = not stop
            for x in n.values:
                v = self._eval(x, env)
                if bool(v) == stop:
                    break
            return v
        if isinstance(n, ast.Compare):
            left = self._eval(n.left, env)
            for op, right_node in zip(n.ops, n.comparators):
                right = self._eval(right_node, env)
                if not COMPARE[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(n, ast.IfExp):
            return self._eval(n.body if self._eval(n.test, env) else n.orelse, env)
        if isinstance(n, (ast.List, ast.Tuple)):
            items = [self._eval(x, env) for x in n.elts]
            if not all(isinstance(x, int) for x in items):
                raise RuleError("lists can only hold whole numbers")
            return items
        if isinstance(n, ast.Subscript):
            return self._eval(n.value, env)[self._eval(n.slice, env)]
        if isinstance(n, ast.Call) and id(n.func) in self.appends:
            xs, x = self._eval(n.func.value, env), self._eval(n.args[0], env)
            if not isinstance(xs, list) or not isinstance(x, int):
                raise RuleError("append works on a list and adds one whole number")
            xs.append(x)
            self._limit(xs)
            return 0
        if isinstance(n, ast.Call):
            return self._limit(FUNCTIONS[n.func.id](*[self._eval(a, env) for a in n.args]))
        raise RuleError("not allowed")

    def _binary(self, op, left, right):
        if isinstance(left, list) or isinstance(right, list):
            if isinstance(op, ast.Mult) and isinstance(left, list) and isinstance(right, int):
                if len(left) * right > MAX_LIST:  # check before building it
                    raise RuleError("list got too long")
            elif not (isinstance(op, ast.Add) and isinstance(left, list) and isinstance(right, list)):
                raise RuleError("to add one number to a list use out = out + [x] or out.append(x)")
        return self._limit(BINARY[type(op)](left, right))

    @staticmethod
    def _limit(v):
        if isinstance(v, int) and abs(v) > MAX_INT:
            raise RuleError("number got too large")
        if isinstance(v, list) and len(v) > MAX_LIST:
            raise RuleError("list got too long")
        return v
