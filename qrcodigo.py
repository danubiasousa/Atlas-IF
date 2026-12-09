ECC_POR_BLOCO = [0, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26, 30, 22, 22, 24, 24, 28, 28, 26, 26, 26, 26, 28, 28,
                 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28, 28]
NUM_BLOCOS = [0, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5, 5, 8, 9, 9, 10, 10, 11, 13, 14, 16, 17, 17, 18, 20, 21, 23, 25, 26,
              28, 29, 31, 33, 35, 37, 38, 40, 43, 45, 47, 49]
FORMATO_M = 0


def _mul(x, y):
    z = 0
    for i in reversed(range(8)):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _divisor(grau):
    r = [0] * (grau - 1) + [1]
    raiz = 1
    for _ in range(grau):
        for j in range(grau):
            r[j] = _mul(r[j], raiz)
            if j + 1 < grau:
                r[j] ^= r[j + 1]
        raiz = _mul(raiz, 2)
    return r


def _resto(dados, divisor):
    r = [0] * len(divisor)
    for b in dados:
        fator = b ^ r.pop(0)
        r.append(0)
        for i, c in enumerate(divisor):
            r[i] ^= _mul(c, fator)
    return r


def _modulos_brutos(v):
    r = (16 * v + 128) * v + 64
    if v >= 2:
        n = v // 7 + 2
        r -= (25 * n - 10) * n - 55
        if v >= 7:
            r -= 36
    return r


def _capacidade(v):
    return _modulos_brutos(v) // 8 - ECC_POR_BLOCO[v] * NUM_BLOCOS[v]


def _alinhamentos(v):
    if v == 1:
        return []
    n = v // 7 + 2
    tam = v * 4 + 17
    passo = (v * 8 + n * 3 + 5) // (n * 4 - 4) * 2
    return list(reversed([tam - 7 - i * passo for i in range(n - 1)] + [6]))


class QR:
    def __init__(self, texto):
        dados = texto.encode("utf-8")
        for v in range(1, 41):
            bits_contagem = 8 if v < 10 else 16
            if 4 + bits_contagem + len(dados) * 8 <= _capacidade(v) * 8:
                break
        else:
            raise ValueError("Texto longo demais para um QR Code.")
        self.versao, self.tam = v, v * 4 + 17
        bits = []
        def poe(valor, n):
            bits.extend((valor >> i) & 1 for i in reversed(range(n)))
        poe(0b0100, 4)
        poe(len(dados), bits_contagem)
        for b in dados:
            poe(b, 8)
        cap = _capacidade(v) * 8
        poe(0, min(4, cap - len(bits)))
        poe(0, (-len(bits)) % 8)
        palavras = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
        enchimento = 0xEC
        while len(palavras) < cap // 8:
            palavras.append(enchimento)
            enchimento ^= 0xEC ^ 0x11
        self.m = [[False] * self.tam for _ in range(self.tam)]
        self.funcao = [[False] * self.tam for _ in range(self.tam)]
        self._padroes()
        self._desenhar(self._com_ecc(palavras))
        melhor, mascara = None, 0
        for k in range(8):
            self._mascarar(k)
            self._formato(k)
            p = self._penalidade()
            if melhor is None or p < melhor:
                melhor, mascara = p, k
            self._mascarar(k)
        self._mascarar(mascara)
        self._formato(mascara)

    def _set(self, x, y, escuro):
        self.m[y][x] = bool(escuro)
        self.funcao[y][x] = True

    def _padroes(self):
        t = self.tam
        for i in range(t):
            self._set(6, i, i % 2 == 0)
            self._set(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (t - 4, 3), (3, t - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    x, y = cx + dx, cy + dy
                    if 0 <= x < t and 0 <= y < t:
                        self._set(x, y, max(abs(dx), abs(dy)) not in (2, 4))
        pos = _alinhamentos(self.versao)
        ult = len(pos) - 1
        for i, a in enumerate(pos):
            for j, b in enumerate(pos):
                if (i, j) in ((0, 0), (0, ult), (ult, 0)):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self._set(a + dx, b + dy, max(abs(dx), abs(dy)) != 1)
        self._formato(0)
        if self.versao >= 7:
            r = self.versao
            for _ in range(12):
                r = (r << 1) ^ ((r >> 11) * 0x1F25)
            bits = self.versao << 12 | r
            for i in range(18):
                bit = (bits >> i) & 1
                a, b = t - 11 + i % 3, i // 3
                self._set(a, b, bit)
                self._set(b, a, bit)

    def _formato(self, mascara):
        dado = FORMATO_M << 3 | mascara
        r = dado
        for _ in range(10):
            r = (r << 1) ^ ((r >> 9) * 0x537)
        bits = (dado << 10 | r) ^ 0x5412
        bit = lambda i: (bits >> i) & 1
        t = self.tam
        for i in range(6):
            self._set(8, i, bit(i))
        self._set(8, 7, bit(6))
        self._set(8, 8, bit(7))
        self._set(7, 8, bit(8))
        for i in range(9, 15):
            self._set(14 - i, 8, bit(i))
        for i in range(8):
            self._set(t - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self._set(8, t - 15 + i, bit(i))
        self._set(8, t - 8, True)

    def _com_ecc(self, dados):
        v = self.versao
        nb, ecc = NUM_BLOCOS[v], ECC_POR_BLOCO[v]
        brutos = _modulos_brutos(v) // 8
        curtos = nb - brutos % nb
        tam_curto = brutos // nb
        div = _divisor(ecc)
        blocos, k = [], 0
        for i in range(nb):
            n = tam_curto - ecc + (0 if i < curtos else 1)
            d = dados[k:k + n]
            k += n
            e = _resto(d, div)
            if i < curtos:
                d = d + [0]
            blocos.append(d + e)
        saida = []
        for i in range(len(blocos[0])):
            for j, b in enumerate(blocos):
                if i != tam_curto - ecc or j >= curtos:
                    saida.append(b[i])
        return saida

    def _desenhar(self, dados):
        t, i = self.tam, 0
        direita = t - 1
        while direita >= 1:
            if direita == 6:
                direita = 5
            for vert in range(t):
                for j in range(2):
                    x = direita - j
                    subindo = ((direita + 1) & 2) == 0
                    y = t - 1 - vert if subindo else vert
                    if not self.funcao[y][x] and i < len(dados) * 8:
                        self.m[y][x] = bool((dados[i >> 3] >> (7 - (i & 7))) & 1)
                        i += 1
            direita -= 2

    def _mascarar(self, k):
        regras = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0,
                  lambda x, y: (x + y) % 3 == 0, lambda x, y: (x // 3 + y // 2) % 2 == 0,
                  lambda x, y: x * y % 2 + x * y % 3 == 0, lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0,
                  lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0]
        f = regras[k]
        for y in range(self.tam):
            for x in range(self.tam):
                if not self.funcao[y][x] and f(x, y):
                    self.m[y][x] = not self.m[y][x]

    def _penalidade(self):
        t, m, p = self.tam, self.m, 0
        linhas = m + [[m[y][x] for y in range(t)] for x in range(t)]
        padrao_a = [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0]
        padrao_b = padrao_a[::-1]
        for ln in linhas:
            seq, ant = 0, None
            for c in ln:
                if c == ant:
                    seq += 1
                else:
                    if seq >= 5:
                        p += seq - 2
                    seq, ant = 1, c
            if seq >= 5:
                p += seq - 2
            bits = [int(c) for c in ln]
            for i in range(t - 10):
                if bits[i:i + 11] in (padrao_a, padrao_b):
                    p += 40
        for y in range(t - 1):
            for x in range(t - 1):
                if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                    p += 3
        escuros = sum(map(sum, m))
        total = t * t
        p += ((abs(escuros * 20 - total * 10) + total - 1) // total - 1) * 10
        return p

    def svg(self, borda=4, cor="#0b3d26"):
        lado = self.tam + borda * 2
        caminhos = "".join(f"M{x + borda},{y + borda}h1v1h-1z"
                           for y in range(self.tam) for x in range(self.tam) if self.m[y][x])
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {lado} {lado}" shape-rendering="crispEdges">'
                f'<rect width="100%" height="100%" fill="#fff"/><path d="{caminhos}" fill="{cor}"/></svg>')
