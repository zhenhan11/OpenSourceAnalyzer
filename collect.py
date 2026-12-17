"""Read pinned snapshots and their reachable history without a checkout."""
from collections import Counter
from datetime import datetime, timezone, timedelta
import io
from pathlib import Path
import re
import subprocess

from metrics import average, inspect_source, spearman

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".cache"


def git(repo, *args, stdin=None):
    return subprocess.run(["git", "-C", str(repo), *args], input=stdin,
                          stdout=subprocess.PIPE, check=True).stdout


def prepare(project):
    slug = project["repo"]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", slug) or ".." in slug:
        raise ValueError("仓库格式应为 GitHub owner/repository")
    path = CACHE / (slug.lower().replace("/", "--") + ".git")
    CACHE.mkdir(exist_ok=True)
    if not path.exists():
        subprocess.run(["git", "clone", "--bare", f"https://github.com/{slug}.git", str(path)],
                       check=True)
    return path


def relative(path, package):
    for prefix in (package + "/", "src/" + package + "/"):
        if path.startswith(prefix) and path.endswith(".py"):
            name = path[len(prefix):]
            if not set(name.split("/")[:-1]) & {"tests", "test", "vendor", "_vendor", "vendored"}:
                return name
    return None


def sources(repo, sha, package):
    files = []
    for entry in git(repo, "ls-tree", "-rz", sha).split(b"\0"):
        if not entry:
            continue
        meta, path = entry.decode("utf8", "surrogateescape").split("\t", 1)
        mode, _, oid = meta.split()
        if mode.startswith("100") and relative(path, package):
            files.append((path, oid))
    if not files:
        raise ValueError(f"{sha} 找不到包 {package}")
    request = "".join(oid + "\n" for _, oid in files).encode()
    stream = io.BytesIO(git(repo, "cat-file", "--batch", stdin=request))
    for path, oid in files:
        actual, kind, size = stream.readline().split()
        if actual.decode() != oid or kind != b"blob":
            raise ValueError(path)
        data = stream.read(int(size))
        if stream.read(1) != b"\n":
            raise ValueError("不完整的 Git 对象")
        yield path, data


def history(repo, sha, end, package):
    start = end - 365 * 86400
    log = git(repo, "-c", "core.quotepath=false", "log", "--no-merges", "-M", "-z",
              "--format=@@%ct%x09%aN", "--numstat", sha).decode("utf8", "replace")
    months, authors, hits = Counter(), Counter(), Counter()
    adds = deletes = 0
    active = False
    records = iter(log.split("\0"))
    for row in records:
        row = row.removeprefix("\n")
        if row.startswith("@@"):
            timestamp, _, author = row[2:].partition("\t")
            stamp = int(timestamp)
            active = start < stamp <= end
            if active:
                months[datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m")] += 1
                authors[author] += 1
        elif row:
            a, d, path = row.split("\t", 2)
            if not path:  # With -z and -M, a rename has two extra NUL-separated paths.
                next(records)
                path = next(records)
                if a == d == "0":
                    continue
            if not active:
                continue
            name = relative(path, package)
            if name:
                hits[name] += 1
                if a.isdigit():
                    adds += int(a)
                    deletes += int(d)
    for i in range(366):
        day = datetime.fromtimestamp(end, timezone.utc) - timedelta(days=i)
        months.setdefault(day.strftime("%Y-%m"), 0)
    return months, authors, hits, adds, deletes


def snapshot(repo, project, tag):
    if not re.fullmatch(r"[\w.+-]+", tag):
        raise ValueError(tag)
    sha = git(repo, "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}").decode().strip()
    stamp = int(git(repo, "show", "-s", "--format=%ct", sha))
    package = project["package"]
    months, authors, hits, adds, deletes = history(repo, sha, stamp, package)
    files, funcs, issues = [], [], []
    for path, source in sources(repo, sha, package):
        index = inspect_source(source, path)
        name = relative(path, package)
        files.append(dict(path=path, loc=len(source.splitlines()), classes=index.classes,
                          functions=len(index.functions), changes=hits[name], issues=len(index.issues),
                          cc=average(f["cc"] for f in index.functions)))
        funcs.extend(dict(path=path, **f) for f in index.functions)
        issues.extend(dict(path=path, **issue) for issue in index.issues)
    pairs = [f for f in files if f["cc"] is not None]
    loc = sum(f["loc"] for f in files)
    result = dict(tag=tag, sha=sha, date=datetime.fromtimestamp(stamp, timezone.utc).date().isoformat(),
                  loc=loc, files=len(files), classes=sum(f["classes"] for f in files),
                  functions=len(funcs), cc=average(f["cc"] for f in funcs),
                  length=average(f["lines"] for f in funcs),
                  issues=len(issues), density=round(1000*len(issues)/loc, 3) if loc else None,
                  commits=sum(months.values()), authors=len(authors), added=adds, deleted=deletes,
                  n=len(pairs), rho=spearman([f["changes"] for f in pairs], [f["cc"] for f in pairs]))
    return dict(summary=result, files=files, functions=funcs, issues=issues,
                months=dict(sorted(months.items())), top=authors.most_common(5))
