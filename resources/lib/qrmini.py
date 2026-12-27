# -*- coding: utf-8 -*-
"""Generatore QR minimale in puro Python (modalita' byte, correzione M, versioni 1-10)
con scrittura PNG tramite zlib. Nessuna dipendenza esterna.
Algoritmo basato sulla specifica ISO/IEC 18004 (struttura ispirata a qrcodegen di Nayuki, MIT)."""
import struct
import zlib

_ECC_PER_BLOCK = [None, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26]
_NUM_BLOCKS = [None, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5]
_FORMAT_BITS_M = 0  # bit di livello M nel formato


def _raw_modules(ver):
    res = (16 * ver + 128) * ver + 64
    if ver >= 2:
        n = ver // 7 + 2
        res -= (25 * n - 10) * n - 55
        if ver >= 7:
            res -= 36
    return res


def _data_codewords(ver):
    return _raw_modules(ver) // 8 - _ECC_PER_BLOCK[ver] * _NUM_BLOCKS[ver]


def _gf_mul(x, y):
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z & 0xFF


def _rs_divisor(degree):
    res = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(len(res)):
            res[j] = _gf_mul(res[j], root)
            if j + 1 < len(res):
                res[j] ^= res[j + 1]
        root = _gf_mul(root, 0x02)
    return res


def _rs_remainder(data, divisor):
    res = [0] * len(divisor)
    for b in data:
        factor = b ^ res.pop(0)
        res.append(0)
        for i, coef in enumerate(divisor):
            res[i] ^= _gf_mul(coef, factor)
    return res


def _align_positions(ver):
    if ver == 1:
        return []
    n = ver // 7 + 2
    step = (ver * 8 + n * 3 + 5) // (n * 4 - 4) * 2
    res = [ver * 4 + 10 - i * step for i in range(n - 1)] + [6]
    return list(reversed(res))


class _QR(object):
    def __init__(self, ver, codewords):
        self.ver = ver
        self.size = ver * 4 + 17
        self.mod = [[False] * self.size for _ in range(self.size)]
        self.func = [[False] * self.size for _ in range(self.size)]
        self._draw_function_patterns()
        allcw = self._add_ecc_interleave(codewords)
        self._draw_codewords(allcw)
        best, best_pen = 0, None
        for m in range(8):
            self._apply_mask(m)
            self._draw_format(m)
            pen = self._penalty()
            if best_pen is None or pen < best_pen:
                best, best_pen = m, pen
            self._apply_mask(m)
        self._apply_mask(best)
        self._draw_format(best)

    def _set(self, x, y, dark):
        self.mod[y][x] = dark
        self.func[y][x] = True

    def _draw_function_patterns(self):
        s = self.size
        for i in range(s):
            self._set(6, i, i % 2 == 0)
            self._set(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (s - 4, 3), (3, s - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    xx, yy = cx + dx, cy + dy
                    if 0 <= xx < s and 0 <= yy < s:
                        d = max(abs(dx), abs(dy))
                        self._set(xx, yy, d not in (2, 4))
        pos = _align_positions(self.ver)
        n = len(pos)
        for i in range(n):
            for j in range(n):
                if (i == 0 and j == 0) or (i == 0 and j == n - 1) or (i == n - 1 and j == 0):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self._set(pos[i] + dx, pos[j] + dy, max(abs(dx), abs(dy)) != 1)
        self._draw_format(0)
        self._draw_version()

    def _draw_format(self, mask):
        data = (_FORMAT_BITS_M << 3) | mask
        rem = data
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = ((data << 10) | rem) ^ 0x5412
        s = self.size
        g = lambda i: ((bits >> i) & 1) != 0
        for i in range(0, 6):
            self._set(8, i, g(i))
        self._set(8, 7, g(6))
        self._set(8, 8, g(7))
        self._set(7, 8, g(8))
        for i in range(9, 15):
            self._set(14 - i, 8, g(i))
        for i in range(0, 8):
            self._set(s - 1 - i, 8, g(i))
        for i in range(8, 15):
            self._set(8, s - 15 + i, g(i))
        self._set(8, s - 8, True)

    def _draw_version(self):
        if self.ver < 7:
            return
        rem = self.ver
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        bits = (self.ver << 12) | rem
        for i in range(18):
            bit = ((bits >> i) & 1) != 0
            a = self.size - 11 + i % 3
            b = i // 3
            self._set(a, b, bit)
            self._set(b, a, bit)

    def _add_ecc_interleave(self, data):
        ver = self.ver
        nblocks = _NUM_BLOCKS[ver]
        ecclen = _ECC_PER_BLOCK[ver]
        raw = _raw_modules(ver) // 8
        nshort = nblocks - raw % nblocks
        shortlen = raw // nblocks
        div = _rs_divisor(ecclen)
        blocks = []
        k = 0
        for i in range(nblocks):
            dlen = shortlen - ecclen + (0 if i < nshort else 1)
            dat = data[k:k + dlen]
            k += dlen
            ecc = _rs_remainder(dat, div)
            if i < nshort:
                dat = dat + [0]
            blocks.append(dat + ecc)
        res = []
        for i in range(len(blocks[0])):
            for j, blk in enumerate(blocks):
                if i != shortlen - ecclen or j >= nshort:
                    res.append(blk[i])
        return res

    def _draw_codewords(self, data):
        s = self.size
        i = 0
        right = s - 1
        while right >= 1:
            if right == 6:
                right = 5
            for vert in range(s):
                for j in range(2):
                    x = right - j
                    upward = ((right + 1) & 2) == 0
                    y = (s - 1 - vert) if upward else vert
                    if not self.func[y][x] and i < len(data) * 8:
                        self.mod[y][x] = ((data[i >> 3] >> (7 - (i & 7))) & 1) != 0
                        i += 1
            right -= 2

    def _apply_mask(self, m):
        fns = [
            lambda x, y: (x + y) % 2 == 0,
            lambda x, y: y % 2 == 0,
            lambda x, y: x % 3 == 0,
            lambda x, y: (x + y) % 3 == 0,
            lambda x, y: (x // 3 + y // 2) % 2 == 0,
            lambda x, y: x * y % 2 + x * y % 3 == 0,
            lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
            lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0,
        ]
        f = fns[m]
        for y in range(self.size):
            for x in range(self.size):
                if not self.func[y][x] and f(x, y):
                    self.mod[y][x] = not self.mod[y][x]

    def _penalty(self):
        s = self.size
        m = self.mod
        pen = 0
        for grid in (m, [list(c) for c in zip(*m)]):
            for row in grid:
                run = 1
                for x in range(1, s):
                    if row[x] == row[x - 1]:
                        run += 1
                        if run == 5:
                            pen += 3
                        elif run > 5:
                            pen += 1
                    else:
                        run = 1
                line = ''.join('1' if v else '0' for v in row)
                for pat in ('10111010000', '00001011101'):
                    start = line.find(pat)
                    while start != -1:
                        pen += 40
                        start = line.find(pat, start + 1)
        for y in range(s - 1):
            for x in range(s - 1):
                c = m[y][x]
                if c == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                    pen += 3
        dark = sum(sum(1 for v in row if v) for row in m)
        total = s * s
        k = (abs(dark * 20 - total * 10) + total - 1) // total - 1
        pen += max(k, 0) * 10
        return pen


def encode(text):
    """Restituisce la matrice (lista di liste di bool, True = scuro)."""
    data = list(text.encode('utf-8'))
    for ver in range(1, 11):
        cap = _data_codewords(ver)
        cc = 8 if ver <= 9 else 16
        if 4 + cc + len(data) * 8 <= cap * 8:
            break
    else:
        raise ValueError('testo troppo lungo per il QR')
    bits = []

    def app(val, n):
        for i in range(n - 1, -1, -1):
            bits.append((val >> i) & 1)
    app(0x4, 4)
    app(len(data), cc)
    for b in data:
        app(b, 8)
    capbits = cap * 8
    app(0, min(4, capbits - len(bits)))
    app(0, (8 - len(bits) % 8) % 8)
    pad = 0xEC
    while len(bits) < capbits:
        app(pad, 8)
        pad ^= 0xEC ^ 0x11
    cws = [int(''.join(str(b) for b in bits[i:i + 8]), 2) for i in range(0, len(bits), 8)]
    return _QR(ver, cws).mod


def png_bytes(matrix, scale=10, border=4):
    n = len(matrix)
    dim = (n + 2 * border) * scale
    rows = []
    for y in range(dim):
        my = y // scale - border
        line = bytearray([0])
        for x in range(dim):
            mx = x // scale - border
            dark = 0 <= mx < n and 0 <= my < n and matrix[my][mx]
            line.extend((0, 0, 0) if dark else (255, 255, 255))
        rows.append(bytes(line))
    raw = b''.join(rows)

    def chunk(tag, body):
        c = struct.pack('>I', len(body)) + tag + body
        return c + struct.pack('>I', zlib.crc32(tag + body) & 0xFFFFFFFF)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', dim, dim, 8, 2, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def solid_png(r, g, b, size=8):
    raw = b''.join(b'\x00' + bytes(bytearray([r, g, b])) * size for _ in range(size))

    def chunk(tag, body):
        c = struct.pack('>I', len(body)) + tag + body
        return c + struct.pack('>I', zlib.crc32(tag + body) & 0xFFFFFFFF)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def save_png(text, path, scale=10, border=4):
    with open(path, 'wb') as f:
        f.write(png_bytes(encode(text), scale, border))
