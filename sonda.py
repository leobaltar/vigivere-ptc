"""Teste: os sites da Câmara de Patrocínio respondem a um robô? Grava o que achar em sonda/."""
import os, re, subprocess, time, urllib.error, urllib.parse, urllib.request, urllib.robotparser
from html.parser import HTMLParser

CAMARA = "https://www.patrocinio.mg.leg.br/"
PORTAL = "http://735c07fc277d.sn.mynetname.net:9595/"
AGENTE = "vigivere-patrocinio (coleta de dados publicos; vigivere@gmail.com)"
INICIO = [CAMARA, PORTAL, PORTAL + "Form/DespesasViagens",
          CAMARA + "processolegislativo/ata-das-reunioes/listas-de-presencas-das-reunioes-de-2025/listas-de-presenca-das-reunioes-ordinarias"]
# o que interessa, em ordem de prioridade
TEMAS = ["presenc", "vereador", "folha", "subsid", "remunera", "servidor", "diaria", "viagen",
         "pauta", "indicac", "projeto", "reunio"]

class Pagina(HTMLParser):
    def __init__(self):
        super().__init__(); self.links, self.textos, self.campos = [], [], []; self.href = None; self.pula = 0
    def handle_starttag(self, t, a):
        a = dict(a)
        if t in ("script", "style"): self.pula += 1
        if t == "a" and a.get("href"): self.href = a["href"]; self.links.append([a["href"], ""])
        if t in ("form", "input", "select", "button", "iframe"):
            self.campos.append(f"{t} " + " ".join(f"{k}={(v or '')[:60]}" for k, v in a.items()
                                                  if k in ("name", "id", "type", "action", "method", "src")))
    def handle_endtag(self, t):
        if t in ("script", "style"): self.pula -= 1
        if t == "a": self.href = None
    def handle_data(self, d):
        d = " ".join(d.split())
        if d and not self.pula:
            self.textos.append(d)
            if self.href: self.links[-1][1] += " " + d

regras = {}
def permitido(url):
    base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(url))
    if base not in regras:
        r = urllib.robotparser.RobotFileParser(base + "/robots.txt")
        try:
            r.read(); regras[base] = r; nota = "lido"
        except Exception as e:
            regras[base] = None; nota = f"não lido ({e})"
        log.append(f"- robots.txt de {base}: {nota}")
    return regras[base] is None or regras[base].can_fetch(AGENTE, url)

def baixar(url):
    url = urllib.parse.quote(url, safe=":/?&=%#+,;@()!'*~")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENTE}), timeout=30) as r:
        return r.status, r.headers.get("Content-Type", ""), r.read(8_000_000), r.url

def tema(texto):
    t = texto.lower()
    for a, b in (("á", "a"), ("ã", "a"), ("ç", "c"), ("é", "e"), ("ê", "e"), ("í", "i"), ("õ", "o"), ("ú", "u")):
        t = t.replace(a, b)
    return next((i for i, p in enumerate(TEMAS) if p in t), None)

os.makedirs("sonda", exist_ok=True)
log = ["# Resultado do teste", ""]
fila = [(-1, 0, u) for u in INICIO]; vistos = set(); n = pdfs = 0; por_tema = {}
while fila and n < 45:
    fila.sort(); _, nivel, url = fila.pop(0)
    if url in vistos: continue
    vistos.add(url)
    if not permitido(url): log.append(f"- BLOQUEADO pelo robots.txt: {url}"); continue
    n += 1
    try:
        status, tipo, corpo, final = baixar(url)
    except Exception as e:
        log.append(f"- {n:02d} FALHOU {url} -> {e}"); continue
    time.sleep(1)
    log.append(f"- {n:02d} OK {status} {tipo} {len(corpo)} bytes {url}")
    if corpo[:4] == b"%PDF":
        pdfs += 1
        open("/tmp/a.pdf", "wb").write(corpo)
        txt = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True).stdout
        aviso = "" if len(txt.strip()) > 100 else "(quase sem texto: provavelmente escaneado)"
        open(f"sonda/{n:02d}.txt", "w").write(f"{url}\n{aviso}\n{txt[:6000]}")
        continue
    if "html" not in tipo: continue
    p = Pagina(); p.feed(corpo.decode("utf-8", "replace"))
    achados = []
    for href, rotulo in p.links:
        alvo = urllib.parse.urljoin(final, href.strip()).split("#")[0]
        if urllib.parse.urlparse(alvo).netloc not in (urllib.parse.urlparse(CAMARA).netloc, urllib.parse.urlparse(PORTAL).netloc):
            continue
        if alvo.lower().endswith(".pdf/view"): alvo = alvo[:-5]
        achados.append(f"{rotulo.strip()[:80]} | {alvo}")
        t = tema(rotulo + " " + alvo)
        # poucos por tema e por nível, para não martelar o site
        if t is not None and nivel < 3 and alvo not in vistos and por_tema.get((t, nivel), 0) < 3:
            por_tema[(t, nivel)] = por_tema.get((t, nivel), 0) + 1
            fila.append((t, nivel + 1, alvo))
    open(f"sonda/{n:02d}.txt", "w").write("\n".join(
        [url, "", "## TEXTO", "\n".join(p.textos)[:4000], "", "## CAMPOS", "\n".join(p.campos[:40]),
         "", "## LINKS", "\n".join(dict.fromkeys(achados))[:6000]]))
log.append(f"\nPáginas tentadas: {n}. PDFs lidos: {pdfs}.")
open("sonda/relatorio.md", "w").write("\n".join(log) + "\n")
print("\n".join(log))
