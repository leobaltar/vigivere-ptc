"""Teste: procura o total pago aos vereadores nas consultas de despesa do Portal."""
import os, re
import coletor as c

rel = []
for pag in ("DespesaComPessoal", "Despesas"):
    try:
        f = c.Form(c.pedir(pag)[1])
        rel.append(f"\n## {pag}\ncampos: { {n: [t for _, t in o][:14] for n, o in f.opcoes.items()} }")
    except Exception as e:
        rel.append(f"\n## {pag}: não abriu: {e!r}")
        continue
    for ano in (2025, 2026):
        try:
            linhas = c.consulta(pag, drpAno=str(ano), DataInicial="Janeiro", DataFinal="Dezembro")
            achadas = [l for l in linhas
                       if re.search(r"subsid|vereador|3\.?1\.?90\.?11", c.sem(" ".join(l.values())))]
            rel.append(f"{ano}: {len(linhas)} linhas, {len(achadas)} sobre subsídios; "
                       f"colunas: {list(linhas[0]) if linhas else []}")
            for l in (achadas or linhas)[:12]:
                rel.append(re.sub(r"\d{3}\.\d{3}\.\d{3}-\d{2}", "***", str(l))[:700])
        except Exception as e:
            rel.append(f"{ano}: ERRO {e!r}")

os.makedirs("sonda", exist_ok=True)
open("sonda/folha.txt", "w", encoding="utf-8").write("\n".join(rel))
