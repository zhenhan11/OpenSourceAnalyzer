"""Optional independent checks for the course report. Requires scipy."""
import ast
import json

from scipy.stats import spearmanr

from collect import ROOT, prepare, sources


def sensitivity(group, version, package):
    s = version["summary"]
    rows = version["functions"]
    lengths = [sum(f["lines"] > n for f in rows) for n in (40, 50, 60)]
    flags = 0
    for path, source in sources(prepare(group), s["sha"], package):
        for node in ast.walk(ast.parse(source, filename=path)):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(node) is not None:
                span = node.end_lineno - node.lineno + 1
                doc = node.body[0].end_lineno - node.body[0].lineno + 1
                if span > 50 and span - doc <= 50:
                    flags += 1
                    if node.name == "test_client":
                        print(path, node.name, node.lineno, span, doc)
    print(s["tag"], ">40/50/60", lengths, "drop after excluding docstrings", flags)


if __name__ == "__main__":
    data = json.loads((ROOT/"results/data.json").read_text(encoding="utf8"))
    config = json.loads((ROOT/"projects.json").read_text(encoding="utf8"))
    checked = 0
    for name, group in data.items():
        for version in group["versions"]:
            rows = [f for f in version["files"] if f["cc"] is not None]
            coeff = spearmanr([f["changes"] for f in rows], [f["cc"] for f in rows]).statistic
            assert abs(coeff - version["summary"]["rho"]) < .000051, name
            checked += 1
        for version in (group["versions"][0], group["versions"][-1]):
            sensitivity(group, version, config[name]["package"])
    print(checked, "coefficients verified")

