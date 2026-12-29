"""Le mot dessiné au milieu de la page et le nom de notre thème sont dans le programme compilé (WebAssembly).

On ne touche pas à son code : on ajoute à la fin de ses données quelques morceaux qui se posent par-dessus les anciens au démarrage.
Chaque valeur d'origine est cherchée et doit être trouvée une seule fois : une autre version d'OpenCode est donc refusée, pas abîmée.
"""
import struct


def _leb(d, i):
    r = s = 0
    while True:
        b = d[i]; i += 1; r |= (b & 127) << s; s += 7
        if not b & 128:
            return r, i


def _uleb(n):
    out = bytearray()
    while True:
        out.append(n & 127 | (128 if n > 127 else 0)); n >>= 7
        if not n:
            return bytes(out)


def _sleb(n):
    out = bytearray()
    while True:
        b = n & 127; n >>= 7
        end = n == 0 and not b & 64 or n == -1 and b & 64
        out.append(b | (0 if end else 128))
        if end:
            return bytes(out)


def _sections(d):
    i = 8
    while i < len(d):
        n, j = _leb(d, i + 1)
        yield d[i], i, j, n
        i = j + n


def _memory(d, j):
    count, i = _leb(d, j)
    mem = bytearray()
    for _ in range(count):
        assert d[i] == 0 and d[i + 1] == 0x41
        a, k = _leb(d, i + 2)
        assert d[k] == 0x0B
        n, i = _leb(d, k + 1)
        if len(mem) < a + n:
            mem.extend(bytes(a + n - len(mem)))
        mem[a:a + n] = d[i:i + n]
        i += n
    return mem


# x, y, largeur, hauteur, teinte faible ; dans les 234 x 42 unités du mot d'origine, qui en compte 40
_O = lambda x: [(x, 6, 24, 6, 0), (x, 12, 6, 24, 0), (x + 18, 12, 6, 24, 0), (x + 6, 30, 12, 6, 0), (x + 6, 18, 12, 12, 1)]
_WORD = [
    (12, 12, 24, 18, 1), (21, 0, 6, 6, 0), (6, 6, 36, 6, 0), (6, 30, 36, 6, 0), (6, 12, 6, 18, 0), (36, 12, 6, 18, 0),                  # la tête et l'antenne
    (0, 15, 3, 12, 0), (45, 15, 3, 12, 0), (12, 36, 6, 6, 0), (16, 16, 5, 9, 0), (27, 16, 5, 9, 0),                                   # oreilles, bulle, yeux
    (60, 6, 24, 6, 0), (60, 12, 6, 24, 0), (78, 12, 6, 12, 0), (66, 18, 12, 6, 0), (66, 30, 18, 6, 0), (66, 24, 18, 6, 1),            # e
    (90, 0, 6, 36, 0), (96, 30, 18, 6, 0),                                                                                            # l
    *_O(120),
    (150, 0, 6, 36, 0), (156, 6, 18, 6, 0), (168, 12, 6, 24, 0), (156, 30, 12, 6, 0), (156, 18, 12, 12, 1),                           # b
    *_O(180),
    (210, 0, 6, 36, 0), (216, 6, 18, 6, 0), (216, 30, 18, 6, 0)]                                                                      # t
WORD = _WORD + [(0, 0, 0, 0, 0)] * (40 - len(_WORD))


def patch(data: bytes) -> bytes:
    where = {k: (at, j, n) for k, at, j, n in _sections(data) if k in (11, 12)}
    mem = _memory(data, where[11][1])

    def only(what: bytes, name: str) -> int:
        i = mem.find(what)
        if i < 0 or mem.find(what, i + 1) >= 0:
            raise SystemExit(f"Cette page n'est pas celle attendue : {name}.")
        return i

    pair = lambda a, n: struct.pack("<II", a, n)
    rect = lambda r: struct.pack("<4fI", *r)
    word = only(rect((0, 6, 24, 6, 0)) + rect((0, 12, 6, 24, 0)) + rect((18, 12, 6, 24, 0)), "le mot dessiné")
    theme = only(b"espressoEspresso", "le thème à remplacer")
    row = only(pair(theme, 8) + pair(theme + 8, 8), "la ligne du thème")
    over = [(word, b"".join(map(rect, WORD))), (theme, b"elobotEloBot"), (row, pair(theme, 6) + pair(theme + 6, 6)),
            (only(b"\0OpenCode\0", "le titre") + 1, b"EloBot  ")]

    at, j, n = where[11]
    count, i = _leb(data, j)
    more = b"".join(b"\0\x41" + _sleb(a) + b"\x0b" + _uleb(len(b)) + b for a, b in over)
    body = _uleb(count + len(over)) + data[i:j + n] + more
    out = data[:at] + b"\x0b" + _uleb(len(body)) + body + data[j + n:]
    at, j, n = where[12]
    size = _uleb(count + len(over))
    return out[:at] + b"\x0c" + _uleb(len(size)) + size + out[j + n:]
