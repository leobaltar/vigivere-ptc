"""Diagnóstico da remuneração: grava só a estrutura das respostas, com os dados mascarados."""
import os, re, urllib.parse
import coletor as c

B = "ctl00$MainContent$"
def mascara(s): return re.sub(r"\d", "9", re.sub(r"[^\W\d_]", "x", s))
def resumo(tipo, texto):
    f = c.Form(texto); saida = [f"tipo: {tipo} | tamanho: {len(texto)}"]
    if texto.lstrip().startswith("<"):
        for t in f.tabelas:
            if t: saida.append(f"tabela com {len(t)} linhas; 1a: {t[0]}; 2a mascarada: {[mascara(x) for x in t[1]] if len(t) > 1 else None}")
        limpo = re.sub(r"(?s)<(script|style|table|select|head)\b.*?</\1>", " ", texto)
        limpo = " ".join(re.sub(r"<[^>]+>", " ", limpo).split())
        i = limpo.find("Consultar Remunera"); saida.append("texto: " + limpo[max(i, 0):][:700])
        saida.append("nomes: " + ", ".join(sorted(set(re.findall(r'name="(ctl00\$MainContent\$[^"]+)"', texto)))[:40]))
        saida.append("postbacks: " + ", ".join(re.findall(r"__doPostBack\(&#39;([^&]+)&#39;", texto)[:10]))
    else:
        l = texto.splitlines()
        saida += [f"{len(l)} linhas; cabecalho: {l[0] if l else ''}"] + [mascara(x) for x in l[1:3]]
    return "\n".join(saida)

pag = "RemuneracaoServidores"; rel = []
for ano, mes in (("2026", "Novembro"), ("2025", "Março")):
    try:
        f = c.Form(c.pedir(pag)[1]); d = dict(f.campos)
        for suf, txt in (("drpAno", ano), ("drpMes", mes), ("drpTipoPagamento", "Mensal")):
            n = next(n for n in f.opcoes if n.endswith(suf))
            d[n] = next(v for v, t in f.opcoes[n] if c.sem(t) == c.sem(txt))
        rel.append(f"\n## {mes}/{ano} opcoes={f.opcoes}\nenviado={ {k: v for k, v in d.items() if not k.startswith('__')} }")
        csv = {B + "btnCSV.x": "5", B + "btnCSV.y": "5"}
        rel.append("### CSV direto\n" + resumo(*c.pedir(pag, {**d, **csv})))
        tipo, html = c.pedir(pag, {**d, B + "imgPesquisar": "Pesquisar"})
        rel.append("### Pesquisar\n" + resumo(tipo, html))
        d2 = {**d, **{k: v for k, v in c.Form(html).campos.items() if k.startswith("__")}}
        rel.append("### CSV depois de pesquisar\n" + resumo(*c.pedir(pag, {**d2, **csv})))
    except Exception as e:
        rel.append(f"ERRO {mes}/{ano}: {e!r}")
os.makedirs("sonda", exist_ok=True)
open("sonda/remuneracao.txt", "w").write("\n".join(rel))

# --- API oficial de Dados Abertos da Câmara ---
import json, time, urllib.request
SITE = "https://www.patrocinio.mg.leg.br"
def abrir(url):
    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": c.AGENTE}), timeout=60)
    b = r.read(); time.sleep(1)
    return r.url, r.headers.get("Content-Type", ""), b.decode("utf-8-sig", "replace")

api = []
try:
    final, tipo, texto = abrir(SITE + "/DadosAbertos/download/dados-abertos.json")
    api.append(f"indice: {final} | {tipo} | {len(texto)} caracteres")
    indice = json.loads(texto)
    api.append(json.dumps(indice, ensure_ascii=False, indent=1))
    for a in indice["arquivos"]:
        if a.get("ano") in (None, 2026):
            try:
                _, tipo, t = abrir(urllib.parse.urljoin(SITE + "/", a["url"]))
                api.append(f"\n## {a['nome']} | {tipo}\n" + "\n".join(t.splitlines()[:6])[:2500])
            except Exception as e:
                api.append(f"{a['nome']} FALHOU {e!r}")
except Exception as e:
    api.append(f"FALHOU: {e!r}\n" + (texto[:300] if "texto" in dir() else ""))
open("sonda/api.txt", "w").write("\n".join(api))
