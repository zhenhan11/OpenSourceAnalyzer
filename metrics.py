"""Function-scoped metrics. No imports or execution of the target project."""
import ast
from collections import Counter
from statistics import mean, correlation

LIMITS = dict(lines=50, params=5, depth=4, cc=10, methods=20, bare=0)
LABELS = dict(lines="长函数", params="参数过多", depth="嵌套过深",
              cc="复杂度偏高", methods="大类", bare="裸 except")
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
LOOPS = (ast.For, ast.AsyncFor, ast.While)
TRIES = (ast.Try, ast.TryStar)


class Body(ast.NodeVisitor):
    """Count branches, stopping at the boundary of each lexical scope."""
    def __init__(self):
        self.cc, self.depth, self.level = 1, 0, 0

    def visit(self, node):
        if isinstance(node, (*FUNCTIONS, ast.ClassDef, ast.Lambda)):
            return
        if isinstance(node, (ast.If, *LOOPS, ast.IfExp, ast.ExceptHandler)):
            self.cc += 1
        elif isinstance(node, ast.BoolOp):
            self.cc += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            self.cc += 1 + len(node.ifs)
        elif isinstance(node, ast.match_case):
            self.cc += int(not (isinstance(node.pattern, ast.MatchAs)
                                and node.pattern.pattern is None))
            self.cc += int(node.guard is not None)

        nested = isinstance(node, (ast.If, *LOOPS, *TRIES, ast.With, ast.AsyncWith, ast.Match))
        self.level += nested
        self.depth = max(self.depth, self.level)
        # In AST, an elif is an If inside orelse, but it is not more deeply indented.
        if isinstance(node, ast.If):
            self.visit(node.test)
            for item in node.body:
                self.visit(item)
            for item in node.orelse:
                aligned = isinstance(item, ast.If) and item.col_offset == node.col_offset
                self.level -= aligned
                self.visit(item)
                self.level += aligned
        else:
            self.generic_visit(node)
        self.level -= nested


class Index(ast.NodeVisitor):
    def __init__(self):
        self.names, self.functions, self.issues = [], [], []
        self.classes = 0

    def check(self, node, **values):
        for key, value in values.items():
            if value > LIMITS[key]:
                self.issues.append(dict(line=node.lineno, name=".".join(self.names) or "<module>",
                                        rule=key, value=value))

    def visit_FunctionDef(self, node):
        self.names.append(node.name)
        args = node.args
        count = (len(args.posonlyargs) + len(args.args) + len(args.kwonlyargs)
                 + bool(args.vararg) + bool(args.kwarg))
        body = Body()
        for statement in node.body:
            body.visit(statement)
        values = dict(lines=node.end_lineno - node.lineno + 1, params=count,
                      depth=body.depth, cc=body.cc)
        self.functions.append(dict(name=".".join(self.names), line=node.lineno, **values))
        self.check(node, **values)
        self.generic_visit(node)
        self.names.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        self.names.append(node.name)
        self.classes += 1
        self.check(node, methods=sum(isinstance(item, FUNCTIONS) for item in node.body))
        self.generic_visit(node)
        self.names.pop()

    def visit_ExceptHandler(self, node):
        if node.type is None:
            self.check(node, bare=1)
        self.generic_visit(node)


def inspect_source(source, path="<sample>"):
    result = Index()
    result.visit(ast.parse(source, filename=path))
    return result


def average(values):
    values = list(values)
    return round(mean(values), 4) if values else None


def ranks(values):
    places, pos = {}, 1
    for value, count in sorted(Counter(values).items()):
        places[value] = pos + (count - 1) / 2
        pos += count
    return [places[v] for v in values]


def spearman(x, y):
    if len(x) != len(y):
        raise ValueError("样本未配对")
    if len(set(x)) < 2 or len(set(y)) < 2:
        return None
    return round(correlation(ranks(x), ranks(y)), 4)

