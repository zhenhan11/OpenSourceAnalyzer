import json
import sqlite3
import unittest
from unittest.mock import patch

from analyze import OUT
from collect import history, relative
from metrics import inspect_source, ranks, spearman


class Rules(unittest.TestCase):
    def test_no_execution(self):
        self.assertFalse(inspect_source("raise RuntimeError").issues)

    def test_syntax(self):
        with self.assertRaises(SyntaxError):
            inspect_source("def bad(")

    def test_params(self):
        index = inspect_source("async def f(a, /, b, c, *args, d, **kw): pass")
        self.assertEqual(index.issues, [dict(name="f", rule="params", value=6, line=1)])

    def test_boundary(self):
        src = "def f(a,b,c,d,e):\n" + "    pass\n"*49
        self.assertEqual(inspect_source(src).issues, [])
        self.assertEqual(inspect_source(src+"    pass\n").issues[0]["value"], 51)

    def test_scope(self):
        idx = inspect_source("def f():\n def g():\n  if a and b or c: pass\n return g")
        self.assertEqual([(f["name"],f["cc"]) for f in idx.functions],[("f",1),("f.g",4)])

    def test_elif(self):
        idx = inspect_source("def f():\n if a: pass\n elif b: pass\n else:\n  if c: pass")
        self.assertEqual(idx.functions[0]["depth"],2)
        self.assertEqual(idx.functions[0]["cc"],4)

    def test_loop(self):
        src = "def f():\n" + "".join(" "*i+"while x:\n" for i in range(1,6)) + "      pass"
        self.assertEqual(inspect_source(src).issues[0]["rule"],"depth")

    def test_match(self):
        src = "def f(x):\n match x:\n  case 1 if a: pass\n  case _: pass"
        self.assertEqual(inspect_source(src).functions[0]["cc"],3)

    def test_exception(self):
        src = "try: pass\nexcept Exception: pass\nexcept: pass"
        self.assertEqual(inspect_source(src).issues[0]["line"],3)

    def test_class(self):
        src = "class A:\n" + "".join(f" async def f{i}(self): pass\n" for i in range(21))
        self.assertEqual(inspect_source(src).issues[0]["rule"],"methods")

    def test_cc(self):
        src = "def f():\n" + " if a: pass\n"*10
        self.assertEqual(inspect_source(src).issues[0]["rule"],"cc")

    def test_comprehension(self):
        self.assertEqual(inspect_source("def f(): return [x for x in a if x]").functions[0]["cc"],3)


class Data(unittest.TestCase):
    def test_package_filter(self):
        for path in ["test/x.py", "src/pkg/vendor/x.py", "src/pkg/a.txt", "pkg/tests/x.py"]:
            self.assertIsNone(relative(path,"pkg"))
        self.assertEqual(relative("src/pkg/a.py","pkg"),relative("pkg/a.py","pkg"))

    def test_ranks(self):
        self.assertEqual(ranks([9,1,1,5]),[4,1.5,1.5,3])
        self.assertEqual(spearman([9,1,1],[0,1,1]),-1)
        self.assertIsNone(spearman([1,1],[0,1]))

    def test_history(self):
        end = 1735689600
        raw = (f"@@{end}\tA\0\n0\t0\t\0pkg/a.py\0src/pkg/a.py\0"
               f"@@{end-1}\tB\0\n2\t1\tpkg/a.py\0"
               f"@@{end-365*86400}\tA\0\n3\t1\tpkg/a.py\0").encode()
        with patch("collect.git",return_value=raw):
            m,a,h,add,delete=history(None,None,end,"pkg")
        self.assertEqual((sum(m.values()),len(a),h["a.py"],add,delete),(2,2,1,2,1))

    def test_snapshot_totals(self):
        data = json.loads((OUT/"data.json").read_text(encoding="utf8"))
        self.assertEqual(sum(len(g["versions"]) for g in data.values()),30)
        for g in data.values():
            for v in g["versions"]:
                s=v["summary"]
                self.assertEqual(s["issues"],sum(f["issues"] for f in v["files"]))
                self.assertEqual(s["functions"],len(v["functions"]))
                self.assertEqual(s["loc"],sum(f["loc"] for f in v["files"]))
                self.assertEqual(s["commits"],sum(v["months"].values()))
                self.assertEqual(s["density"],round(s["issues"]*1000/s["loc"],3))
                self.assertEqual(s["issues"],len(v["issues"]))

    def test_database(self):
        db = sqlite3.connect((OUT/"study.sqlite").as_uri()+"?mode=ro",uri=True)
        try:
            for key in ["issues","functions","files"]:
                self.assertEqual(db.execute(f"select sum({key}) from versions").fetchone(),
                                 db.execute(f"select count(*) from {key}").fetchone())
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()

