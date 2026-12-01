# pre processamento dos dados do projeto pescar
# le as planilhas originais e gera tabelas agregadas em dados processados
# as planilhas originais nao vao para o github pois tem dados pessoais
# para incluir um ano novo basta colocar as planilhas na pasta dados brutos inscritos
# com o nome da unidade e o ano e rodar python preprocessamento py

import glob
import os
import re
import unicodedata

import numpy as np
import pandas as pd

PASTA_INSCRITOS = "dados/brutos/inscritos"
ARQUIVO_NIGE = "dados/brutos/Controle_NIGE.xlsm"
PASTA_SAIDA = "dados/processados"

# salario minimo de cada ano
SALARIO_MINIMO = {2025: 1518, 2026: 1621}


def sem_acento(texto):
    # deixa o texto maiusculo e sem acento para comparar
    texto = unicodedata.normalize("NFKD", str(texto))
    texto = texto.encode("ascii", "ignore").decode()
    return " ".join(texto.upper().split())


# leitura das planilhas de inscritos

# as planilhas tem layouts diferentes
# cada campo e encontrado por um pedaco do nome da coluna
CAMPOS = {
    "respondeu": "RESPONDEU SOCIOECONOMICO",
    "nascimento": "DATA NASCIMENTO",
    "idade": "IDADE",
    "sexo": "SEXO",
    "bairro": "BAIRRO",
    "cidade": "CIDADE",
    "canal": "COMO VOCE CONHECEU",
    "moradores": "QUANTAS PESSOAS MORAM COM VOCE",
    "renda": "RENDA FAMILIAR MENSAL",
    "moradia": ["QUAL O TIPO DE SUA MORADIA", "A MORADIA E?"],
    "estuda": "VOCE ESTUDA ATUALMENTE",
    "escolaridade": "ATE QUE ANO VOCE ESTUDOU",
    "experiencia": "TRABALHOU COM CARTEIRA ASSINADA",
}


def achar_coluna(colunas, chave):
    chaves = chave if isinstance(chave, list) else [chave]
    for k in chaves:
        for c in colunas:
            if c == k or (k != "IDADE" and c.startswith(k)) or (len(k) > 12 and k in c):
                return c
    return None


def nome_da_unidade(arquivo):
    # pega o nome da unidade e o ano pelo nome do arquivo
    nome = os.path.splitext(os.path.basename(arquivo))[0]
    m = re.match(r"(.+?)\s+(20\d\d)", nome)
    if not m:
        raise ValueError(f"O arquivo \"{os.path.basename(arquivo)}\" precisa ter o nome da unidade e o "
                         "ano no nome, por exemplo \"Banrisul 2027.xlsx\".")
    unidade = " ".join(m.group(1).split())
    unidade = unidade.replace("Instituto lojas Renner", "Instituto Lojas Renner")
    unidade = unidade.replace("Linck máquinas", "Linck Máquinas")
    unidade = unidade.replace("Hub - Serviços de comércio", "Hub - Serviços de Comércio")
    return unidade, int(m.group(2))


def ler_planilha(arquivo):
    # aceita excel (.xlsx, .xlsm, .xls) e csv (separador , ou ; detectado sozinho)
    if arquivo.lower().endswith(".csv"):
        for cod in ("utf-8-sig", "latin-1"):
            try:
                return pd.read_csv(arquivo, sep=None, engine="python", encoding=cod)
            except UnicodeDecodeError:
                continue
    planilhas = pd.read_excel(arquivo, sheet_name=None)
    # algumas planilhas tem uma aba vazia entao usamos a aba com mais linhas
    return max(planilhas.values(), key=len)


def ler_inscritos(arquivos=None):
    # sem lista de arquivos le a pasta dados/brutos/inscritos (uso pelo terminal)
    tabelas = []
    if arquivos is None:
        arquivos = [a for a in glob.glob(os.path.join(PASTA_INSCRITOS, "*"))
                    if a.lower().endswith((".xlsx", ".xlsm", ".xls", ".csv"))]
    for arquivo in sorted(arquivos):
        df = ler_planilha(arquivo)
        df.columns = [sem_acento(c) for c in df.columns]

        novo = pd.DataFrame()
        for campo, chave in CAMPOS.items():
            col = achar_coluna(df.columns, chave)
            novo[campo] = df[col] if col else np.nan

        # algumas planilhas de 2025 tem a pergunta de moradia em outra coluna
        col2 = achar_coluna(df.columns, "A MORADIA E?")
        if col2:
            novo["moradia"] = novo["moradia"].fillna(df[col2])

        unidade, ano = nome_da_unidade(arquivo)
        novo["unidade"] = unidade
        novo["ano"] = ano
        novo["arquivo_origem"] = os.path.basename(arquivo)
        tabelas.append(novo)
        print(f"  {os.path.basename(arquivo):45s} {len(novo):4d} linhas")
    return pd.concat(tabelas, ignore_index=True)


# limpeza e padronizacao

def limpar_experiencia(v):
    v = sem_acento(v)
    if v == "NAO":
        return "Sem experiência"
    if v.startswith("SE SIM") or v == "SIM":
        return "Com experiência"
    return np.nan


CANAIS = {
    "ATRAVES DE AMIGOS": "Amigos",
    "ATRAVES DE PARENTES": "Parentes",
    "ATRAVES DE UM AMIGO QUE JA PARTICIPOU DO PESCAR": "Ex-aluno do Pescar",
    "NO SITE": "Site",
    "NO FACEBOOK": "Facebook",
    "NA ESCOLA": "Escola",
    "CRAS": "CRAS/CREAS",
    "CREAS": "CRAS/CREAS",
    "VOCE E FILHO DE FUNCIONARIO OU TERCEIRIZADO DA EMPRESA": "Filho(a) de funcionário",
    "NO JORNAL": "Jornal",
    "OUTROS": "Outros",
}
GRUPO_CANAL = {
    "Amigos": "Indicação informal", "Parentes": "Indicação informal",
    "Ex-aluno do Pescar": "Indicação informal",
    "Escola": "Institucional (escola, CRAS/CREAS)",
    "CRAS/CREAS": "Institucional (escola, CRAS/CREAS)",
    "Site": "Internet e mídia", "Facebook": "Internet e mídia", "Jornal": "Internet e mídia",
    "Filho(a) de funcionário": "Empresa", "Outros": "Outros",
}

MORADIA = {
    "PROPRIA": "Própria", "FINANCIADA": "Financiada", "ALUGADA": "Alugada",
    "EMPRESTADA": "Emprestada", "OCUPACAO/INVASAO": "Ocupação",
    "INSTITUICAO/ABRIGO": "Abrigo",
}

ESCOLARIDADE = {
    "5º ANO DO ENSINO FUNDAMENTAL": "Até 8º ano EF",
    "6º ANO DO ENSINO FUNDAMENTAL": "Até 8º ano EF",
    "7º ANO DO ENSINO FUNDAMENTAL": "Até 8º ano EF",
    "8º ANO DO ENSINO FUNDAMENTAL": "Até 8º ano EF",
    "9º ANO DO ENSINO FUNDAMENTAL": "9º ano EF",
    "EJA ENSINO FUNDAMENTAL": "EJA",
    "EJA ENSINO MEDIO": "EJA",
    "1º ANO DO ENSINO MEDIO": "1º ano EM",
    "2º ANO DO ENSINO MEDIO": "2º ano EM",
    "3º ANO DO ENSINO MEDIO": "3º ano EM",
    "ENSINO MEDIO CONCLUIDO": "EM concluído",
}


def numero(v):
    # converte o texto da renda em numero
    if pd.isna(v):
        return np.nan
    if isinstance(v, (int, float)):
        return float(v)
    v = re.sub(r"[^0-9,\.]", "", str(v))
    if "." in v and "," in v:  # formato brasileiro 1.234,56
        v = v.replace(".", "")
    elif v.count(".") == 1 and len(v.split(".")[1]) == 3:  # ponto de milhar
        v = v.replace(".", "")
    v = v.replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return np.nan


def faixa_etaria(idade):
    if idade <= 15:
        return "15 ou menos"
    if idade >= 20:
        return "20 ou mais"
    return str(int(idade))


def faixa_renda(sm):
    if pd.isna(sm):
        return np.nan
    if sm <= 0.25:
        return "Até 1/4 SM"
    if sm <= 0.5:
        return "1/4 a 1/2 SM"
    if sm <= 1:
        return "1/2 a 1 SM"
    return "Mais de 1 SM"


def limpar(df):
    df["experiencia"] = df["experiencia"].apply(limpar_experiencia)
    df["respondeu"] = df["respondeu"].map(lambda v: sem_acento(v) == "SIM")
    df["sexo"] = df["sexo"].map({"F": "Feminino", "M": "Masculino"})
    # a coluna idade foi calculada na data da exportacao
    # entao recalculamos a idade no inicio do ano da selecao
    nascimento = pd.to_datetime(df["nascimento"], errors="coerce")
    df["idade"] = df["ano"] - nascimento.dt.year - 1
    df["faixa_etaria"] = df["idade"].apply(faixa_etaria)
    df["moradia"] = df["moradia"].map(lambda v: MORADIA.get(sem_acento(v)))
    escol = {sem_acento(k): v for k, v in ESCOLARIDADE.items()}
    df["escolaridade"] = df["escolaridade"].map(lambda v: escol.get(sem_acento(v)))
    df["estuda"] = df["estuda"].map(lambda v: {"SIM": "Sim", "NAO": "Não"}.get(sem_acento(v)))

    # renda muito alta ou muito baixa e erro de digitacao entao fica vazia
    df["renda"] = df["renda"].apply(numero)
    df.loc[(df["renda"] > 30000) | ((df["renda"] > 0) & (df["renda"] < 100)), "renda"] = np.nan

    # a pergunta de moradores nao conta o proprio jovem
    df["moradores"] = df["moradores"].apply(numero)
    df.loc[df["moradores"] > 20, "moradores"] = np.nan

    # renda per capita em salarios minimos do ano
    df["renda_pc"] = df["renda"] / (df["moradores"] + 1)
    faltando = sorted(set(df["ano"]) - set(SALARIO_MINIMO))
    if faltando:
        print(f"  ATENCAO: inclua o salario minimo de {faltando} em SALARIO_MINIMO "
              "(sem ele a renda em salarios minimos desses anos fica vazia)")
    df["renda_pc_sm"] = df["renda_pc"] / df["ano"].map(SALARIO_MINIMO)
    df["faixa_renda"] = df["renda_pc_sm"].apply(faixa_renda)

    # quem nao respondeu o questionario fica sem perfil
    perfil = ["experiencia", "moradia", "escolaridade", "estuda", "renda_pc_sm", "faixa_renda", "canal"]
    df.loc[~df["respondeu"], perfil] = np.nan

    # mesma pessoa inscrita em mais de uma unidade no mesmo ano
    # como nao tem cpf usamos nascimento sexo bairro e cidade
    chave = ["ano", "nascimento", "sexo", "bairro", "cidade"]
    df["n_unidades"] = df.groupby(chave, dropna=False)["unidade"].transform("nunique")
    df.loc[df["bairro"].isna(), "n_unidades"] = 1
    df["repetido"] = df["n_unidades"] > 1
    return df


# controle nige com vagas matriculados e desistencias

# os nomes das unidades no nige sao diferentes dos nomes dos arquivos
# se o nome no nige tem o texto da esquerda vira a unidade da direita
# a primeira regra que bater e usada
DE_PARA = [
    ("INSTITUTO UNICRED", None),  # turma diferente da unicred
    ("AMBIENTALY", "Ambientaly"),
    ("BANRISUL", "Banrisul"),
    ("ESA", "CJT ESA"),
    ("TRT4", "CJT TRT4"),
    ("CRUZ ALTA", "Consórcio Cruz Alta"),
    ("TUPANCIRETA", "Consórcio Tupanciretã"),
    ("XAVIER KUNST", "Fundação Francisco Xavier Kunst"),
    ("FLEURY", "Grupo Fleury"),
    ("NAVEGANTES", "Grupo Navegantes"),
    ("PANVEL", "Grupo Panvel"),
    ("ILHA DA PINTADA", "Ilha da Pintada"),
    ("INBETTA", "InBetta"),
    ("HORIZONTE", "Instituto Horizonte"),
    ("RENNER", "Instituto Lojas Renner"),
    ("KAIZEN", "Kaizen"),
    ("LINCK", "Linck Máquinas"),
    ("MIDEA", "Midea Carrier"),
    ("PAROQUIA SAO JOSE", "Paróquia São José"),
    ("PROCEMPA", "Procempa"),
    ("REFINARIA", "Refinaria de Petróleo"),
    ("SANTA TERE", "Santa Teresinha"),
    ("SOUL", "Soul"),
    ("SULGAS", "Sulgás"),
    ("TRIBUNAL DE JUSTICA", "Tribunal de Justiça"),
    ("UNICRED", "Unicred"),
    ("UNIMED", "Unimed"),
    ("YARA", "Yara"),
]


def unidade_nige(nome):
    n = sem_acento(nome)
    if n.startswith("HUB"):
        if "ADM" in n:
            return "Hub - Assistente Administrativo"
        if "SCOM" in n or "SER. COM" in n:
            return "Hub - Serviços de Comércio"
        return None
    for texto, unidade in DE_PARA:
        if texto == "ESA":
            if n.endswith(" ESA") or n == "CJT ESA":
                return unidade
            continue
        if texto in n:
            return unidade
    return None


def ler_turmas(arquivo=ARQUIVO_NIGE):
    t = pd.read_excel(arquivo, sheet_name="Controle de Turma", header=1)
    t = t.rename(columns={"Ano Letivo:": "ano", "Nº de Vagas": "vagas",
                          "Nº Matriculados": "matriculados", "Município": "municipio"})
    t["unidade"] = t["Unidade"].apply(unidade_nige)
    t = t[t["unidade"].notna() & (t["ano"] >= min(SALARIO_MINIMO))]
    t["municipio"] = t["municipio"].str.strip().str.title().str.replace(" Do ", " do ")
    t["municipio"] = t["municipio"].replace({"Guaiba": "Guaíba", "Tupaciretã": "Tupanciretã"})
    resumo = t.groupby(["ano", "unidade"]).agg(
        vagas=("vagas", "sum"),
        matriculados=("matriculados", "sum"),
        turmas=("Unidade", "count"),
        status=("Status", lambda s: ", ".join(sorted(set(s)))),
    ).reset_index()
    municipios = t.groupby("unidade")["municipio"].first()
    return resumo, municipios


MESES = ["JANEIRO", "FEVEREIRO", "MARCO", "ABRIL", "MAIO", "JUNHO", "JULHO",
         "AGOSTO", "SETEMBRO", "OUTUBRO", "NOVEMBRO", "DEZEMBRO"]


def ler_desistencias(arquivo=ARQUIVO_NIGE):
    d = pd.read_excel(arquivo, sheet_name="Registro DD", header=1)
    d = d[d["Unidade:"].notna()]  # a primeira linha e um total sem unidade
    d["mes"] = d["Mês"].map(lambda m: MESES.index(sem_acento(m)) + 1 if sem_acento(m) in MESES else np.nan)
    d["motivo"] = d["Motivo"].fillna("Não informado")
    d["unidade"] = d["Unidade:"].apply(unidade_nige)
    d = d.rename(columns={"Ano:": "ano", "Desistência": "desistencias", "Desligado": "desligamentos"})
    d["total"] = d["desistencias"] + d["desligamentos"]
    return d[["ano", "mes", "unidade", "motivo", "desistencias", "desligamentos", "total"]]


# tabelas agregadas sem nenhum dado individual

# coordenadas aproximadas das cidades para o mapa
COORDENADAS = {
    "Porto Alegre": (-30.03, -51.22), "Guaíba": (-30.11, -51.32),
    "Cruz Alta": (-28.64, -53.61), "Tupanciretã": (-29.08, -53.84),
    "Campo Bom": (-29.67, -51.06), "Eldorado do Sul": (-30.08, -51.62),
    "Esteio": (-29.85, -51.18), "Cachoeirinha": (-29.95, -51.09),
    "Canoas": (-29.92, -51.18), "Caxias do Sul": (-29.17, -51.18),
    "Alvorada": (-29.99, -51.08), "Rio Grande": (-32.04, -52.10),
}


def tabela_unidades(df, turmas, municipios):
    g = df.groupby(["ano", "unidade"])
    u = pd.DataFrame({
        "inscritos": g.size(),
        "responderam": g["respondeu"].sum(),
        "sem_exp": g["experiencia"].apply(lambda s: (s == "Sem experiência").sum()),
        "com_exp": g["experiencia"].apply(lambda s: (s == "Com experiência").sum()),
        "repetidos": g["repetido"].sum(),
        "idade_media": g["idade"].mean().round(1),
        "renda_pc_mediana": g["renda_pc"].median().round(0),
    }).reset_index()
    u = u.merge(turmas, on=["ano", "unidade"], how="left")
    u["pct_sem_exp"] = (100 * u["sem_exp"] / (u["sem_exp"] + u["com_exp"])).round(1)
    u["inscritos_por_vaga"] = (u["inscritos"] / u["vagas"]).round(1)
    u["pct_repetidos"] = (100 * u["repetidos"] / u["inscritos"]).round(1)
    u["municipio"] = u["unidade"].map(municipios)
    u["lat"] = u["municipio"].map(lambda m: COORDENADAS.get(m, (np.nan, np.nan))[0])
    u["lon"] = u["municipio"].map(lambda m: COORDENADAS.get(m, (np.nan, np.nan))[1])
    return u


def tabela_perfil(df):
    # contagem por unidade ano experiencia e categoria
    df = df.assign(experiencia=df["experiencia"].fillna("Não informado"))
    partes = []
    for var in ["faixa_etaria", "sexo", "faixa_renda", "moradia", "escolaridade", "estuda"]:
        c = df.groupby(["ano", "unidade", "experiencia", var]).size().reset_index(name="n")
        c = c.rename(columns={var: "categoria"})
        c["variavel"] = var
        partes.append(c)
    return pd.concat(partes, ignore_index=True)


def tabela_canais(df):
    # uma linha por canal citado pois a pergunta aceita mais de uma resposta
    c = df[df["canal"].notna()].copy()
    c["experiencia"] = c["experiencia"].fillna("Não informado")
    c["canal"] = c["canal"].astype(str).str.split("|")
    c = c.explode("canal")
    c["canal"] = c["canal"].map(lambda v: CANAIS.get(sem_acento(v), "Outros"))
    c["grupo"] = c["canal"].map(GRUPO_CANAL)
    c["ate_meio_sm"] = c["renda_pc_sm"] <= 0.5
    c["renda_informada"] = c["renda_pc_sm"].notna()
    return c.groupby(["ano", "unidade", "canal", "grupo", "experiencia"]).agg(
        n=("canal", "size"),
        renda_informada=("renda_informada", "sum"),
        ate_meio_sm=("ate_meio_sm", "sum"),
    ).reset_index()


def tabela_renda(df):
    # quartis da renda per capita para os boxplots
    linhas = []
    base = df[df["renda_pc_sm"].notna() & df["experiencia"].notna()]
    for ano in [*sorted(base["ano"].unique()), "Todos"]:
        b1 = base if ano == "Todos" else base[base["ano"] == ano]
        for unidade in [*sorted(b1["unidade"].unique()), "Todas"]:
            b2 = b1 if unidade == "Todas" else b1[b1["unidade"] == unidade]
            for exp, b3 in b2.groupby("experiencia"):
                if len(b3) < 5:
                    continue
                q = b3["renda_pc_sm"].quantile([0.05, 0.25, 0.5, 0.75, 0.95]).round(3)
                linhas.append([str(ano), unidade, exp, len(b3), *q.values])
    return pd.DataFrame(linhas, columns=["ano", "unidade", "experiencia", "n",
                                         "p05", "q1", "mediana", "q3", "p95"])


def tabela_completude(df):
    campos = ["experiencia", "sexo", "idade", "renda_pc_sm", "moradia", "escolaridade", "estuda", "canal"]
    return (df.groupby("ano")[campos].apply(lambda g: g.notna().mean() * 100).round(1)
              .reset_index().melt(id_vars="ano", var_name="campo", value_name="pct_preenchido"))


def processar(arquivos_inscritos, arquivo_nige=None, municipios=None, salarios=None):
    # usado pelo dashboard quando a Fundacao envia as planilhas de Excel pela tela.
    # tudo acontece na memoria: nenhum dado individual e salvo.
    # devolve as mesmas tabelas agregadas que o terminal salva em dados/processados/
    if salarios:
        SALARIO_MINIMO.update({int(k): v for k, v in salarios.items()})
    df = limpar(ler_inscritos(arquivos_inscritos))
    origem = df.groupby(["ano", "unidade"])["arquivo_origem"].first()
    vazio_turmas = pd.DataFrame({"ano": pd.Series(dtype="int64"), "unidade": pd.Series(dtype=object),
                                 "vagas": pd.Series(dtype=float), "matriculados": pd.Series(dtype=float),
                                 "turmas": pd.Series(dtype=float), "status": pd.Series(dtype=object)})
    turmas, munis = (ler_turmas(arquivo_nige) if arquivo_nige else (vazio_turmas, pd.Series(dtype=str)))
    if municipios is not None:
        munis = pd.concat([munis, pd.Series(municipios)]).groupby(level=0).first()
    tabelas = {
        "unidades": tabela_unidades(df, turmas, munis),
        "perfil": tabela_perfil(df),
        "canais": tabela_canais(df),
        "renda": tabela_renda(df),
        "completude": tabela_completude(df),
    }
    tabelas["unidades"]["arquivo"] = [origem.get((a, u), "") for a, u in
                                      zip(tabelas["unidades"]["ano"], tabelas["unidades"]["unidade"])]
    if arquivo_nige:
        tabelas["desistencias"] = ler_desistencias(arquivo_nige)
    return tabelas


if __name__ == "__main__":
    print("Lendo planilhas de inscritos...")
    df = limpar(ler_inscritos())
    turmas, municipios = ler_turmas()
    desist = ler_desistencias()

    os.makedirs(PASTA_SAIDA, exist_ok=True)
    tabela_unidades(df, turmas, municipios).to_csv(f"{PASTA_SAIDA}/unidades.csv", index=False)
    tabela_perfil(df).to_csv(f"{PASTA_SAIDA}/perfil.csv", index=False)
    tabela_canais(df).to_csv(f"{PASTA_SAIDA}/canais.csv", index=False)
    tabela_renda(df).to_csv(f"{PASTA_SAIDA}/renda.csv", index=False)
    tabela_completude(df).to_csv(f"{PASTA_SAIDA}/completude.csv", index=False)
    desist.to_csv(f"{PASTA_SAIDA}/desistencias.csv", index=False)

    print(f"\n{len(df)} inscrições de {df['unidade'].nunique()} unidades "
          f"({', '.join(str(a) for a in sorted(df['ano'].unique()))})")
    print(f"Tabelas salvas em {PASTA_SAIDA}/")
