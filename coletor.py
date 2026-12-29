"""Fase 1: vereadores, remuneração e diárias do Portal da Transparência. Grava dados.json."""
import csv, datetime, io, json, re, time, unicodedata, urllib.parse, urllib.request, http.cookiejar
from html.parser import HTMLParser

PORTAL = "http://735c07fc277d.sn.mynetname.net:9595/Form/"
AGENTE = "vigivere-patrocinio (coleta de dados publicos; vigivere@gmail.com)"
MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
diag = []

def sem(s): return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower().strip()

class Form(HTMLParser):
    def __init__(self, html):
        super().__init__(); self.campos = {}; self.opcoes = {}; self.tabelas = []
        self.sel = self.op = self.cel = None; self.feed(html)
    def handle_starttag(self, t, a):
        a = dict(a); nome = a.get("name")
        if t == "input" and nome and a.get("type", "text") in ("hidden", "text"): self.campos[nome] = a.get("value") or ""
        elif t == "select": self.sel = nome; self.opcoes[nome] = []
        elif t == "option" and self.sel:
            self.op = [a.get("value"), ""]; self.opcoes[self.sel].append(self.op)
            if "selected" in a or self.sel not in self.campos: self.campos[self.sel] = a.get("value") or ""
        elif t == "table": self.tabelas.append([])
        elif t == "tr" and self.tabelas: self.tabelas[-1].append([])
        elif t in ("td", "th") and self.tabelas and self.tabelas[-1]: self.cel = []
    def handle_endtag(self, t):
        if t == "select": self.sel = None
        elif t == "option": self.op = None
        elif t in ("td", "th") and self.cel is not None:
            self.tabelas[-1][-1].append(" ".join(" ".join(self.cel).split())); self.cel = None
    def handle_data(self, d):
        if self.op: self.op[1] += d.strip()
        if self.cel is not None: self.cel.append(d)

def pedir(pagina, dados=None):
    corpo = urllib.parse.urlencode(dados).encode() if dados else None
    r = web.open(urllib.request.Request(PORTAL + pagina, corpo, {"User-Agent": AGENTE}), timeout=60)
    b = r.read(); time.sleep(1)
    try: texto = b.decode("utf-8-sig")
    except UnicodeDecodeError: texto = b.decode("latin-1")
    return r.headers.get("Content-Type", "") + r.headers.get("Content-Disposition", ""), texto

def consulta(pagina, **escolhas):
    """escolhas: fim do nome do campo -> texto da opção. Devolve linhas como dicionários."""
    f = Form(pedir(pagina)[1]); dados = dict(f.campos)
    for sufixo, texto in escolhas.items():
        nome = next(n for n in f.opcoes if n.endswith(sufixo))
        dados[nome] = next(v for v, t in f.opcoes[nome] if sem(t) == sem(texto))
    base = "ctl00$MainContent$"
    html = pedir(pagina, {**dados, base + "imgPesquisar": "Pesquisar"})[1]
    g = Form(html); dados.update({k: v for k, v in g.campos.items() if k.startswith("__")})
    tipo, texto = pedir(pagina, {**dados, base + "btnCSV.x": "5", base + "btnCSV.y": "5"})
    if "html" not in tipo and not texto.lstrip().startswith("<"):
        sep = ";" if texto.split("\n")[0].count(";") else ","
        linhas = list(csv.reader(io.StringIO(texto), delimiter=sep))
    else:  # sem CSV: usa a maior tabela da tela
        linhas = max(g.tabelas, key=len, default=[])
    linhas = [l for l in linhas if any(l)]
    if not linhas: return []
    cab = [c.strip() for c in linhas[0]]
    diag.append({"pagina": pagina, "consulta": escolhas, "colunas": cab, "linhas": len(linhas) - 1})
    return [{k: v.strip() for k, v in zip(cab, l) if "cpf" not in sem(k)} for l in linhas[1:]]

def coluna(linha, *pistas):
    for p in pistas:
        for k in linha:
            if p in sem(k): return k

def dinheiro(s):
    s = re.sub(r"[^\d,.-]", "", s or "")
    if "," in s: s = s.replace(".", "").replace(",", ".")
    try: return float(s)
    except ValueError: return 0.0

def principal():
    hoje = datetime.date.today(); erros = []; vereadores = {}; pagos = []; diarias = []
    for ano in range(2025, hoje.year + 1):
        try:
            for l in consulta("Servidores", drpAno=str(ano), DataInicial="Janeiro", DataFinal="Dezembro",
                              drpSituacao="Todos", drpTipoContrato="CARGO ELETIVO"):
                k = coluna(l, "nome", "servidor")
                cargo = sem(" ".join(l.values()))
                if k and "prefeito" not in cargo: vereadores[sem(l[k])] = l[k]
        except Exception as e: erros.append(f"servidores {ano}: {e!r}")
    for ano in range(2025, hoje.year + 1):
        for m, mes in enumerate(MESES, 1):
            if (ano, m) > (hoje.year, hoje.month): break
            for tipo in ("Mensal", "13º Salário"):
                try:
                    for l in consulta("RemuneracaoServidores", drpAno=str(ano), drpMes=mes, drpTipoPagamento=tipo):
                        k = coluna(l, "nome", "servidor"); v = coluna(l, "bruto", "provento", "remunera", "salario", "total", "valor")
                        if k and v and sem(l[k]) in vereadores:
                            pagos.append({"nome": vereadores[sem(l[k])], "mes": f"{ano}-{m:02d}", "tipo": tipo,
                                          "valor": dinheiro(l[v]), "coluna": v})
                except Exception as e: erros.append(f"remuneração {mes}/{ano} {tipo}: {e!r}")
        try:
            for l in consulta("DespesasViagens", drpAno=str(ano), DataInicial="Janeiro", DataFinal="Dezembro"):
                k = coluna(l, "favorecido", "credor", "nome", "servidor", "fornecedor")
                v = coluna(l, "pago", "valor")
                if k and v:
                    achou = next((n for s, n in vereadores.items() if s in sem(l[k])), None)
                    if achou: diarias.append({"nome": achou, "ano": ano, "valor": dinheiro(l[v]),
                                              "detalhes": {a: b for a, b in l.items() if b}})
        except Exception as e: erros.append(f"diárias {ano}: {e!r}")
    json.dump({"diagnostico": diag, "erros": erros}, open("diagnostico.json", "w"), ensure_ascii=False, indent=1)
    if not vereadores or not pagos:
        raise SystemExit("Coleta incompleta: mantive os dados anteriores. Veja diagnostico.json")
    json.dump({"atualizado": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
               "conferido": False, "falhas": len(erros), "vereadores": sorted(vereadores.values()),
               "pagos": pagos, "diarias": diarias}, open("dados.json", "w"), ensure_ascii=False)

if __name__ == "__main__": principal()
