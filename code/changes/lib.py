import sys
from pathlib import Path
R = Path(sys.argv[1]) / "packages"
HERE = Path(__file__).parent

def rep(file, *pairs):
    f = R / file
    s = f.read_bytes().decode("utf-8")
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")
    for p in pairs:
        a, b, n = (*p, 1)[:3]
        c = s.count(a)
        if c != n:
            sys.exit(f"{file}: {c} fois au lieu de {n} : {a[:90]!r}")
        s = s.replace(a, b)
    f.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))

def new(file, text):
    f = R / file
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(text.encode("utf-8"))
