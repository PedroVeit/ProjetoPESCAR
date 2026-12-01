# dashboard do projeto pescar
# para rodar use: streamlit run app.py
#
# os dados vem dos arquivos CSV de dados/processados/ (gerados pelo preprocessamento.py).
# cada tabela pode estar em um arquivo unico (ex.: unidades.csv) ou em arquivos por ano
# (ex.: unidades_2027.csv). os anos disponiveis no painel saem dos proprios CSVs,
# entao um ano novo aparece sozinho, sem mudar este codigo.

import glob
import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Pescar em Dados", page_icon="img/icone_pescar.png", layout="wide")

PASTA = "dados/processados"
TABELAS = ["unidades", "perfil", "canais", "renda", "completude", "desistencias"]

# cores do manual de identidade visual da Fundacao (MIV 2026)
AZUL = "#004E89"     # azul Pescar: sem experiencia (publico prioritario)
LARANJA = "#EC720A"  # laranja Pescar: com experiencia
AMARELO = "#FDC800"
VERMELHO = "#E3312D"
CINZA = "#9AA0A6"    # nao informado / outros
CORES_EXP = {"Sem experiência": AZUL, "Com experiência": LARANJA, "Não informado": CINZA}
ESCALA = [[0, "#F2F6FA"], [0.5, "#7FA6C8"], [1, AZUL]]  # mapas de calor
FONTE = "Open Sans, Droid Sans, Arial, sans-serif"       # Droid Sans = fonte secundaria do MIV

ORDEM = {
    "faixa_etaria": ["15 ou menos", "16", "17", "18", "19", "20 ou mais"],
    "faixa_renda": ["Até 1/4 SM", "1/4 a 1/2 SM", "1/2 a 1 SM", "Mais de 1 SM"],
    "moradia": ["Própria", "Financiada", "Alugada", "Emprestada", "Ocupação", "Abrigo"],
    "escolaridade": ["Até 8º ano EF", "9º ano EF", "1º ano EM", "2º ano EM", "3º ano EM", "EM concluído", "EJA"],
    "estuda": ["Sim", "Não"],
    "sexo": ["Feminino", "Masculino"],
}
NOMES = {
    "faixa_etaria": "Idade (anos)", "faixa_renda": "Renda familiar por pessoa", "moradia": "Tipo de moradia",
    "escolaridade": "Escolaridade", "estuda": "Estuda atualmente", "sexo": "Sexo",
}
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]


# leitura dos CSVs

def tabela_do_arquivo(nome_arquivo):
    # descobre de qual tabela e o CSV pelo comeco do nome (ex.: canais_2027.csv -> canais)
    base = os.path.basename(nome_arquivo).lower()
    for t in TABELAS:
        if base.startswith(t):
            return t
    return None


@st.cache_data
def ler_pasta():
    dados = {}
    for nome in TABELAS:
        partes = []
        for arq in sorted(glob.glob(os.path.join(PASTA, f"{nome}*.csv"))):
            df = pd.read_csv(arq)
            df["arquivo"] = os.path.basename(arq)
            partes.append(df)
        dados[nome] = pd.concat(partes, ignore_index=True)
    return dados


def substituir(dados, novas):
    # coloca as tabelas novas no lugar dos mesmos anos (o ano enviado substitui o que existia)
    for t, df in novas.items():
        df = df.copy()
        df["ano"] = df["ano"].astype(str)
        anos_novos = set(df["ano"]) - {"Todos"}
        atual = dados[t]
        if t == "renda":
            # "Todos" so continua valendo se nenhum dos anos dele foi trocado
            for arq in set(atual.loc[atual["ano"] == "Todos", "arquivo"]):
                if set(atual.loc[(atual["arquivo"] == arq) & (atual["ano"] != "Todos"), "ano"]) & anos_novos:
                    atual = atual[~((atual["arquivo"] == arq) & (atual["ano"] == "Todos"))]
            if set(atual["ano"]) - anos_novos - {"Todos"}:
                df = df[df["ano"] != "Todos"]
        dados[t] = pd.concat([atual[~atual["ano"].isin(anos_novos)], df], ignore_index=True)
    return dados


def juntar_csvs(dados, enviados):
    # CSVs ja processados enviados pela tela (ex.: unidades_2027.csv)
    erros, novas = [], {}
    for f in enviados:
        t = tabela_do_arquivo(f.name)
        if t is None:
            erros.append(f"{f.name}: o nome deve começar com {', '.join(TABELAS)}.")
            continue
        df = pd.read_csv(f)
        faltam = set(dados[t].columns) - {"arquivo"} - set(df.columns)
        if faltam:
            erros.append(f"{f.name}: faltam as colunas {', '.join(sorted(faltam))}.")
            continue
        df["arquivo"] = f.name
        novas[t] = pd.concat([novas[t], df]) if t in novas else df
    return substituir(dados, novas), erros


@st.cache_data(show_spinner="Lendo e tratando as planilhas de Excel...")
def processar_excel(arquivos, nige, municipios, salarios):
    # roda o mesmo pre-processamento do terminal, na memoria, com os arquivos enviados pela tela
    import tempfile
    import preprocessamento as pp
    with tempfile.TemporaryDirectory() as pasta:
        caminhos = []
        for nome, conteudo in arquivos:
            c = os.path.join(pasta, nome)
            with open(c, "wb") as f:
                f.write(conteudo)
            caminhos.append(c)
        c_nige = None
        if nige:
            c_nige = os.path.join(pasta, nige[0])
            with open(c_nige, "wb") as f:
                f.write(nige[1])
        tabelas = pp.processar(caminhos, c_nige, municipios, salarios)
    for t, df in tabelas.items():
        if "arquivo" not in df.columns or t != "unidades":
            df["arquivo"] = "planilhas enviadas"
    return tabelas


def anos_dos_nomes(nomes):
    import preprocessamento as pp
    anos, erros = set(), []
    for n in nomes:
        try:
            anos.add(pp.nome_da_unidade(n)[1])
        except (ValueError, AttributeError) as e:
            erros.append(str(e))
    return anos, erros


def zip_csvs(dados, anos_zip):
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for t, df in dados.items():
            parte = df[df["ano"].isin(anos_zip)].drop(columns=["arquivo"], errors="ignore")
            if len(parte):
                z.writestr(f"{t}_{'_'.join(sorted(anos_zip))}.csv", parte.to_csv(index=False))
    return buf.getvalue()


def cores_anos(anos):
    # um tom de azul por ano: o mais recente e o azul Pescar, os anteriores ficam mais claros
    claros = ["#C9DBEC", "#9DBCDA", "#6E9CC5", "#3F79AE", AZUL]
    anos = sorted(anos)
    tons = claros[-len(anos):] if len(anos) <= len(claros) else \
        px.colors.sample_colorscale([[0, "#C9DBEC"], [1, AZUL]], [i / (len(anos) - 1) for i in range(len(anos))])
    return dict(zip(anos, tons))


def layout(fig, altura=420, legenda=None):
    fig.update_layout(height=altura, margin=dict(l=10, r=10, t=50, b=10),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0,
                                  title=dict(text=f"<b>{legenda}:</b> " if legenda else "")),
                      plot_bgcolor="white", font=dict(size=13, family=FONTE),
                      hoverlabel=dict(font_size=13))
    grade = not (fig.data and fig.data[0].type == "heatmap")
    fig.update_xaxes(showgrid=grade, gridcolor="#eeeeee")
    fig.update_yaxes(showgrid=False)
    return fig


def pct(parte, total):
    return round(100 * parte / total, 1) if total else 0


def num(v):
    return f"{int(v):,}".replace(",", ".")


# barra lateral: logo, arquivos CSV e filtros

st.sidebar.image("img/logo_pescar_50anos.png", width="stretch")

st.sidebar.header("Dados")
d = {k: v.copy() for k, v in ler_pasta().items()}
for t in d:
    d[t]["ano"] = d[t]["ano"].astype(str)
erros = []

with st.sidebar.expander("Carregar planilhas de Excel", expanded=True):
    st.caption("Envie as planilhas de inscrição exportadas, com o nome da unidade e o ano no nome "
               "do arquivo (ex.: Banrisul 2027.xlsx). O painel trata os dados sozinho.")
    xls = st.file_uploader("Planilhas de inscrição", type=["xlsx", "xlsm", "xls", "csv"],
                           accept_multiple_files=True, key="xls")
    nige = st.file_uploader("Controle NIGE (opcional, para vagas e desistências)",
                            type=["xlsm", "xlsx"], key="nige")
    if xls:
        import preprocessamento as pp
        anos_xls, erros_nome = anos_dos_nomes([f.name for f in xls])
        erros += erros_nome
        salarios = {}
        for a in sorted(anos_xls - set(pp.SALARIO_MINIMO)):
            salarios[a] = st.number_input(f"Salário mínimo de {a} (R$)", min_value=500.0, step=1.0,
                                          value=float(max(pp.SALARIO_MINIMO.values())), key=f"sm{a}",
                                          help="Usado para calcular a renda per capita em salários mínimos.")
        if not erros_nome:
            try:
                municipios = d["unidades"].dropna(subset=["municipio"]).groupby("unidade")["municipio"].first()
                novas = processar_excel(tuple((f.name, f.getvalue()) for f in xls),
                                        (nige.name, nige.getvalue()) if nige else None,
                                        municipios.to_dict(), salarios)
                d = substituir(d, novas)
                anos_txt = ", ".join(str(a) for a in sorted(anos_xls))
                st.success(f"{len(xls)} planilha(s) carregada(s): anos {anos_txt}.")
                st.download_button("Baixar dados tratados (CSV)", zip_csvs(d, {str(a) for a in anos_xls}),
                                   f"pescar_dados_{'_'.join(str(a) for a in sorted(anos_xls))}.zip",
                                   "application/zip",
                                   help="Os dados enviados valem só enquanto esta página estiver aberta. "
                                        "Para deixar fixo no painel, coloque estes CSVs na pasta "
                                        "dados/processados do projeto.")
            except Exception as e:  # mostra o problema em vez de quebrar o painel
                erros.append(f"Não foi possível ler as planilhas: {e}")

with st.sidebar.expander("Adicionar CSV já tratado"):
    enviados = st.file_uploader(
        "CSVs gerados pelo painel ou pelo preprocessamento.py", type="csv", accept_multiple_files=True,
        help="O nome do arquivo precisa começar com o nome da tabela, por exemplo unidades_2027.csv, "
             "perfil_2027.csv, canais_2027.csv. Se o ano já existir, o arquivo substitui esse ano.")
    if enviados:
        d, erros_csv = juntar_csvs(d, enviados)
        erros += erros_csv
for e in erros:
    st.sidebar.error(e)

anos_disp = sorted(d["unidades"]["ano"].unique())
COR_ANO = cores_anos(anos_disp)
arquivo_do_ano = d["unidades"].groupby("ano")["arquivo"].agg(
    lambda s: s.iloc[0] if s.nunique() == 1 else f"{s.nunique()} planilhas enviadas").to_dict()

with st.sidebar.expander("Arquivos carregados"):
    resumo = pd.concat([d[t].groupby("arquivo")["ano"].apply(lambda s: ", ".join(sorted(set(s))))
                        .reset_index().assign(tabela=t) for t in TABELAS])
    st.dataframe(resumo.rename(columns={"arquivo": "Arquivo", "ano": "Anos", "tabela": "Tabela"})
                 [["Tabela", "Arquivo", "Anos"]], hide_index=True, width="stretch")

st.sidebar.header("Filtros")
anos = st.sidebar.multiselect(
    "Anos da seleção", anos_disp, default=anos_disp,
    format_func=lambda a: f"{a} · {arquivo_do_ano.get(a, '')}",
    help="Cada ano vem de um arquivo CSV (o nome aparece ao lado). Deixe vazio para ver todos.")
if not anos:
    anos = anos_disp

todas = sorted(d["unidades"]["unidade"].unique())
unidades = st.sidebar.multiselect("Unidades", todas, placeholder="Todas as unidades",
                                  help="Deixe vazio para ver todas. Selecione algumas para comparar.")
if not unidades:
    unidades = todas

st.sidebar.caption("Os filtros valem para todas as abas. Passe o mouse sobre os gráficos para ver "
                   "os valores e clique nos itens da legenda para mostrar ou esconder uma série.")


def filtrar(df):
    return df[df["ano"].isin(anos) & df["unidade"].isin(unidades)]


U = filtrar(d["unidades"])
P = filtrar(d["perfil"])
C = filtrar(d["canais"])
txt_anos = " e ".join([", ".join(anos[:-1]), anos[-1]]) if len(anos) > 1 else anos[0]

# titulo e abas
c_logo, c_tit = st.columns([1, 14], vertical_alignment="center")
c_logo.image("img/icone_pescar.png", width=64)
c_tit.title("Pescar em Dados")
st.markdown(f"Inscrições nas unidades do Projeto Pescar do RS (seleções de {txt_anos}). "
            "O foco é saber se a seleção atrai **jovens sem experiência profissional** "
            "(prioridade da Fundação), quem são esses jovens e por onde eles chegam.")

abas = st.tabs(["Visão geral", "1. Experiência e concorrência", "2. Perfil dos inscritos",
                "3. Canais de chegada", "Sobre os dados"])

# aba visao geral (todos os numeros saem dos CSVs carregados)
with abas[0]:
    # comparacao automatica com o ano anterior quando so um ano esta selecionado
    ant = None
    if len(anos) == 1 and anos_disp.index(anos[0]) > 0:
        ano_ant = anos_disp[anos_disp.index(anos[0]) - 1]
        ant = d["unidades"][(d["unidades"]["ano"] == ano_ant) & d["unidades"]["unidade"].isin(unidades)]

    def kpis(df):
        inform = df["sem_exp"].sum() + df["com_exp"].sum()
        cv = df[df["vagas"] > 0]
        return {
            "insc": df["inscritos"].sum(), "unid": df["unidade"].nunique(), "vagas": df["vagas"].sum(),
            "ipv": round(cv["inscritos"].sum() / cv["vagas"].sum(), 1) if len(cv) else None,
            "sem": pct(df["sem_exp"].sum(), inform), "rep": pct(df["repetidos"].sum(), df["inscritos"].sum()),
        }

    k_at = kpis(U)
    k_an = kpis(ant) if ant is not None and len(ant) else None

    def delta(chave, fmt="{:+,.0f}", sufixo=""):
        if not k_an or k_an[chave] is None or k_at[chave] is None:
            return None
        return (fmt.format(k_at[chave] - k_an[chave]) + sufixo).replace(",", ".")

    if k_an:
        st.caption(f"Setas: diferença em relação a {ano_ant}.")
    sem_vaga = sorted({f"{r.unidade} {r.ano}" for r in U[~(U["vagas"] > 0)].itertuples()})
    k = st.columns(6)
    k[0].metric("Inscrições", num(k_at["insc"]), delta("insc"))
    k[1].metric("Unidades", k_at["unid"], delta("unid"))
    k[2].metric("Vagas (NIGE)", num(k_at["vagas"]), delta("vagas"))
    k[3].metric("Inscritos por vaga", k_at["ipv"] if k_at["ipv"] is not None else "-",
                delta("ipv", "{:+.1f}"), delta_color="off",
                help="Inscrições ÷ vagas, só nas unidades com vagas no NIGE."
                     + (f" Sem vagas no NIGE: {', '.join(sem_vaga)}." if sem_vaga else ""))
    k[4].metric("Sem experiência", f"{k_at['sem']}%", delta("sem", "{:+.1f}", " p.p."),
                help="% de quem respondeu se já trabalhou com carteira assinada ou estágio.")
    k[5].metric("Inscritos em +1 unidade", f"{k_at['rep']}%", delta("rep", "{:+.1f}", " p.p."),
                delta_color="inverse",
                help="Mesma data de nascimento, sexo, bairro e cidade em mais de uma unidade no mesmo ano.")

    st.subheader("Evolução entre os anos",
                 help="Como ler: cada barra é um ano. A altura da barra mostra as inscrições e o número "
                      "dentro dela é a % de inscritos sem experiência. Usa todos os anos dos CSVs, "
                      "respeitando o filtro de unidades.")
    ev = d["unidades"][d["unidades"]["unidade"].isin(unidades)].groupby("ano").agg(
        inscritos=("inscritos", "sum"), sem=("sem_exp", "sum"), com=("com_exp", "sum"),
        unidades=("unidade", "nunique")).reset_index()
    ev["% sem experiência"] = (100 * ev["sem"] / (ev["sem"] + ev["com"])).round(1)
    fig = px.bar(ev, x="ano", y="inscritos", color="ano", color_discrete_map=COR_ANO,
                 text=ev["% sem experiência"].map(lambda v: f"{v:.1f}".replace(".", ",") + "% sem experiência"),
                 hover_data={"unidades": True, "% sem experiência": True, "ano": False},
                 labels={"ano": "Ano da seleção", "inscritos": "Inscrições"})
    fig.update_traces(textposition="inside", insidetextanchor="end", textfont_color="white")
    fig = layout(fig, 300)
    fig.update_layout(showlegend=False)
    fig.update_xaxes(type="category", showgrid=False)
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns([1, 1])
    with c1:
        st.subheader("Onde estão as unidades",
                     help="Como ler: cada círculo é uma cidade com unidade do Pescar. Quanto maior o "
                          "círculo, mais inscrições. Passe o mouse para ver as unidades da cidade.")
        mapa = U.dropna(subset=["lat", "lon"]).groupby(["municipio", "lat", "lon"]).agg(
            inscritos=("inscritos", "sum"),
            unidades=("unidade", lambda s: ", ".join(sorted(set(s))))).reset_index()
        fig = px.scatter_map(mapa, lat="lat", lon="lon", size="inscritos", size_max=45,
                             hover_name="municipio",
                             hover_data={"inscritos": True, "unidades": True, "lat": False, "lon": False},
                             labels={"inscritos": "Inscrições", "unidades": "Unidades"},
                             color_discrete_sequence=[AZUL], zoom=5.4,
                             center={"lat": -30.2, "lon": -52.3}, map_style="carto-positron")
        fig.update_layout(height=430, margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, width="stretch")
        st.caption("Tamanho do círculo = número de inscrições na cidade.")
    with c2:
        st.subheader("Inscrições por unidade",
                     help="Como ler: barras empilhadas por ano. O comprimento total é a soma das "
                          "inscrições da unidade nos anos selecionados.")
        t = U.groupby(["unidade", "ano"])[["inscritos", "vagas"]].sum().reset_index()
        ordem_u = t.groupby("unidade")["inscritos"].sum().sort_values().index.tolist()
        fig = px.bar(t, x="inscritos", y="unidade", color="ano", orientation="h",
                     hover_data={"vagas": True}, color_discrete_map=COR_ANO,
                     category_orders={"unidade": ordem_u, "ano": anos},
                     labels={"inscritos": "Inscrições", "unidade": "", "ano": "Ano", "vagas": "Vagas"})
        st.plotly_chart(layout(fig, 430 + 8 * len(ordem_u), "Ano da seleção"), width="stretch")

    D = d["desistencias"]
    D = D[D["ano"].isin(anos)]
    if len(D):
        ini = D.sort_values(["ano", "mes"]).iloc[0]
        st.subheader("Quando acontecem as desistências e desligamentos",
                     help="Como ler: cada célula é um mês de um ano. O número é a quantidade de saídas; "
                          "quanto mais escura, mais saídas. Células vazias = sem registro.")
        st.caption("Registro DD do Controle NIGE. Mostra todas as unidades da Fundação "
                   "(não só as do RS), pois o registro vale para a rede toda.")
        if st.checkbox("Mostrar só as unidades selecionadas no filtro"):
            D = D[D["unidade"].isin(unidades)]
        c1, c2 = st.columns([3, 2])
        with c1:
            cal = D.pivot_table(index="ano", columns="mes", values="total", aggfunc="sum").reindex(
                columns=range(1, 13))
            texto = cal.map(lambda v: "" if pd.isna(v) else str(int(v))).values
            fig = go.Figure(go.Heatmap(z=cal.values, x=MESES, y=cal.index, colorscale=ESCALA,
                                       text=texto, texttemplate="%{text}",
                                       hovertemplate="%{x}/%{y}: %{z} saídas<extra></extra>",
                                       xgap=3, ygap=3, colorbar=dict(title="Saídas<br>no mês")))
            fig.update_yaxes(type="category", title="Ano")
            st.plotly_chart(layout(fig, 120 + 70 * len(cal)), width="stretch")
            st.caption(f"O registro começa em {MESES[int(ini['mes']) - 1].lower()} de {ini['ano']}.")
        with c2:
            m = D.groupby("motivo")["total"].sum().reset_index().sort_values("total")
            fig = px.bar(m, x="total", y="motivo", orientation="h", text="total",
                         color_discrete_sequence=[AZUL],
                         labels={"total": "Saídas (desistências + desligamentos)", "motivo": ""},
                         title="Motivo informado")
            st.plotly_chart(layout(fig, 120 + 70 * max(2, len(cal))), width="stretch")

# aba pergunta 1
with abas[1]:
    st.markdown("**Pergunta 1.** Os jovens sem experiência profissional são maioria entre os "
                "inscritos de todas as unidades? Como isso mudou de um ano para o outro? "
                "As unidades mais concorridas atraem menos esse público?")

    st.subheader("Sem e com experiência em cada unidade",
                 help="Como ler: cada barra soma 100% dos inscritos que responderam a pergunta. Azul = "
                      "nunca trabalhou (público prioritário), laranja = já trabalhou. A linha tracejada "
                      "marca 50%: se o azul passa dela, sem experiência é maioria.")
    t = U.groupby("unidade")[["sem_exp", "com_exp"]].sum()
    t = (100 * t.div(t.sum(axis=1), axis=0)).round(1).sort_values("sem_exp").reset_index()
    t = t.rename(columns={"sem_exp": "Sem experiência", "com_exp": "Com experiência"})
    longo = t.melt(id_vars="unidade", var_name="Experiência", value_name="%")
    fig = px.bar(longo, x="%", y="unidade", color="Experiência", orientation="h",
                 color_discrete_map=CORES_EXP, text="%",
                 labels={"unidade": "", "%": "% dos inscritos que responderam"},
                 category_orders={"unidade": list(t["unidade"]),
                                  "Experiência": ["Sem experiência", "Com experiência"]})
    fig.update_traces(texttemplate="%{text:.0f}%", textposition="inside", marker_line_color="white",
                      marker_line_width=1.5)
    fig.add_vline(x=50, line_dash="dash", line_color="black",
                  annotation_text="50% = maioria", annotation_position="top")
    st.plotly_chart(layout(fig, 300 + 18 * len(t), "Experiência profissional do inscrito"), width="stretch")
    st.caption(f"Anos: {txt_anos}. % calculado sobre quem respondeu \"Já trabalhou com carteira "
               "assinada ou estágio?\". Unidades ordenadas da menor para a maior proporção sem experiência.")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Comparação entre dois anos",
                     help="Como ler: cada linha é uma unidade. O círculo vazado é o ano base e o "
                          "círculo cheio é o ano comparado. Linha vermelha = a proporção sem experiência "
                          "caiu; verde = subiu. As unidades estão ordenadas pela variação.")
        if len(anos_disp) < 2:
            st.info("Carregue CSVs de pelo menos dois anos para comparar.")
        else:
            s1, s2 = st.columns(2)
            ano_a = s1.selectbox("Ano base", anos_disp, index=len(anos_disp) - 2, key="ano_base")
            ano_b = s2.selectbox("Comparar com", anos_disp, index=len(anos_disp) - 1, key="ano_comp")
            base = d["unidades"][d["unidades"]["unidade"].isin(unidades)]
            w = base.pivot_table(index="unidade", columns="ano", values="pct_sem_exp")
            if ano_a == ano_b:
                st.warning("Escolha dois anos diferentes.")
            elif not {ano_a, ano_b} <= set(w.columns) or w[[ano_a, ano_b]].dropna().empty:
                st.info("Nenhuma das unidades selecionadas tem dados nos dois anos escolhidos.")
            else:
                w = w[[ano_a, ano_b]].dropna()
                w["dif"] = w[ano_b] - w[ano_a]
                w = w.sort_values("dif").reset_index()
                fig = go.Figure()
                for nome, cor, filtro in [("Caiu", VERMELHO, w["dif"] < 0), ("Subiu", "#2E9E5B", w["dif"] >= 0)]:
                    xs, ys = [], []
                    for _, r in w[filtro].iterrows():
                        xs += [r[ano_a], r[ano_b], None]
                        ys += [r["unidade"], r["unidade"], None]
                    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=cor, width=3),
                                             name=f"{nome} de {ano_a} para {ano_b}", hoverinfo="skip"))
                fig.add_trace(go.Scatter(x=w[ano_a], y=w["unidade"], mode="markers", name=f"{ano_a} (base)",
                                         marker=dict(size=11, color="white", line=dict(color=AZUL, width=2)),
                                         hovertemplate="%{y}<br>" + ano_a + ": %{x:.1f}%<extra></extra>"))
                fig.add_trace(go.Scatter(x=w[ano_b], y=w["unidade"], mode="markers", name=ano_b,
                                         marker=dict(size=11, color=AZUL, line=dict(color="white", width=1)),
                                         customdata=w["dif"],
                                         hovertemplate="%{y}<br>" + ano_b + ": %{x:.1f}%<br>variação: "
                                                       "%{customdata:+.1f} p.p.<extra></extra>"))
                fig.update_xaxes(title="% de inscritos sem experiência")
                fig = layout(fig, 340 + 18 * len(w))
                fig.update_yaxes(autorange="reversed")
                st.plotly_chart(fig, width="stretch")
                caiu = int((w["dif"] < 0).sum())
                st.caption(f"{len(w)} unidades com dados nos dois anos: {caiu} caíram e {len(w) - caiu} "
                           "subiram. Este gráfico usa os anos escolhidos acima, não o filtro da barra lateral.")
    with c2:
        st.subheader("Concorrência x público sem experiência",
                     help="Como ler: cada bolha é uma unidade em um ano. Mais à direita = mais inscritos "
                          "por vaga (mais concorrida); mais acima = mais jovens sem experiência. Bolhas "
                          "maiores têm mais inscrições. A cor indica o ano.")
        s = U.dropna(subset=["inscritos_por_vaga"])
        fig = px.scatter(s, x="inscritos_por_vaga", y="pct_sem_exp", size="inscritos", color="ano",
                         hover_name="unidade", color_discrete_map=COR_ANO, size_max=30,
                         category_orders={"ano": anos},
                         hover_data={"vagas": True, "inscritos": True, "ano": True},
                         labels={"inscritos_por_vaga": "Inscritos por vaga (concorrência)",
                                 "pct_sem_exp": "% sem experiência", "ano": "Ano",
                                 "vagas": "Vagas", "inscritos": "Inscrições"})
        fig.update_traces(marker=dict(line=dict(color="white", width=1.5)))
        st.plotly_chart(layout(fig, 400 + 18 * 10, "Ano da seleção"), width="stretch")
        textos = []
        for ano, g in s.groupby("ano"):
            if len(g) > 3:
                textos.append(f"{ano}: r = {g['inscritos_por_vaga'].corr(g['pct_sem_exp']):.2f}")
        legenda = "Tamanho da bolha = número de inscrições."
        if textos:
            legenda += (" Correlação de Pearson: " + " | ".join(textos) + ". Valor negativo = "
                        "unidades mais concorridas têm menos jovens sem experiência.")
        st.caption(legenda)

# aba pergunta 2
with abas[2]:
    st.markdown("**Pergunta 2.** Qual o perfil socioeconômico dos inscritos sem experiência "
                "(idade, renda familiar per capita, moradia, escolaridade), como ele difere "
                "entre unidades e em relação a quem já trabalhou?")

    st.subheader("Sem experiência x com experiência",
                 help="Como ler: em cada gráfico, as barras azuis somam 100% dos jovens sem experiência e "
                      "as laranjas somam 100% dos que já trabalharam. Assim dá para comparar os dois "
                      "grupos mesmo eles tendo tamanhos diferentes.")
    PP = P[P["experiencia"] != "Não informado"]
    variaveis = ["faixa_etaria", "faixa_renda", "moradia", "escolaridade"]
    linha = st.columns(2) + st.columns(2)
    for i, var in enumerate(variaveis):
        t = PP[PP["variavel"] == var].groupby(["experiencia", "categoria"])["n"].sum().reset_index()
        t["%"] = (100 * t["n"] / t.groupby("experiencia")["n"].transform("sum")).round(1)
        fig = px.bar(t, x="categoria", y="%", color="experiencia", barmode="group",
                     color_discrete_map=CORES_EXP, hover_data={"n": True},
                     category_orders={"categoria": ORDEM[var],
                                      "experiencia": ["Sem experiência", "Com experiência"]},
                     labels={"categoria": "", "experiencia": "Experiência", "n": "Pessoas",
                             "%": "% do grupo"}, title=NOMES[var])
        fig.update_traces(marker_line_color="white", marker_line_width=1.5)
        fig = layout(fig, 340, "Experiência")
        fig.update_layout(legend=dict(y=-0.25, yanchor="top"))
        fig.update_xaxes(showgrid=False, type="category")
        fig.update_yaxes(showgrid=True, gridcolor="#eeeeee", ticksuffix="%")
        linha[i].plotly_chart(fig, width="stretch")
    st.caption("Renda per capita = renda familiar ÷ (moradores + o próprio jovem), em salários "
               "mínimos (SM) do ano de cada seleção.")

    st.subheader("Renda per capita por unidade",
                 help="Como ler: a caixa mostra onde está a metade do meio dos inscritos (do 1º ao 3º "
                      "quartil), o traço dentro dela é a mediana e as linhas vão de 5% a 95%. Quanto "
                      "mais à esquerda, mais pobre. As linhas pontilhadas marcam 1/4 e 1/2 salário mínimo.")
    R = d["renda"]
    # "Todos" so vale para os anos do mesmo arquivo em que ele foi calculado
    arq_todos = set(R.loc[R["ano"] == "Todos", "arquivo"])
    anos_todos = sorted(set(R.loc[(R["ano"] != "Todos") & R["arquivo"].isin(arq_todos), "ano"]))
    if len(anos) == 1:
        ano_r, nota = anos[0], ""
    elif set(anos) == set(anos_todos) and (R["ano"] == "Todos").any():
        ano_r, nota = "Todos", " \"Todos\" junta todos os anos."
    else:
        ano_r = anos[-1]
        nota = (f" Com mais de um ano selecionado, este gráfico mostra o ano mais recente ({ano_r}), "
                "pois os quartis não podem ser somados entre anos.")
    R = R[(R["ano"] == ano_r) & R["unidade"].isin(unidades + ["Todas"])]
    ordem = R[R["experiencia"] == "Sem experiência"].sort_values("mediana")["unidade"].tolist()
    fig = go.Figure()
    for exp in ["Sem experiência", "Com experiência"]:
        r = R[R["experiencia"] == exp].set_index("unidade").reindex(ordem).dropna().reset_index()
        fig.add_trace(go.Box(y=r["unidade"], q1=r["q1"], median=r["mediana"], q3=r["q3"],
                             lowerfence=r["p05"], upperfence=r["p95"], name=exp, orientation="h",
                             marker_color=CORES_EXP[exp], line_width=1.5))
    fig.update_layout(boxmode="group")
    for x, txt in [(0.25, "1/4 SM"), (0.5, "1/2 SM (CadÚnico)")]:
        fig.add_vline(x=x, line_dash="dot", line_color="gray", annotation_text=txt,
                      annotation_position="bottom right")
    fig.update_xaxes(title="Renda per capita (em salários mínimos)")
    st.plotly_chart(layout(fig, 300 + 30 * len(ordem), "Experiência"), width="stretch")
    st.caption(f"Ano mostrado: {ano_r}. \"Todas\" junta todas as unidades. Ordenado pela mediana dos "
               f"sem experiência.{nota}")

    st.subheader("Faixa de renda dos jovens sem experiência, por unidade",
                 help="Como ler: cada linha é uma unidade e soma 100%. O número em cada célula é a % "
                      "dos jovens sem experiência daquela unidade naquela faixa de renda. Quanto mais "
                      "escura, maior a parcela.")
    t = P[(P["variavel"] == "faixa_renda") & (P["experiencia"] == "Sem experiência")]
    t = t.pivot_table(index="unidade", columns="categoria", values="n", aggfunc="sum").fillna(0)
    t = t[[c for c in ORDEM["faixa_renda"] if c in t.columns]]
    t = (100 * t.div(t.sum(axis=1), axis=0)).round(0).sort_values(t.columns[0])
    fig = go.Figure(go.Heatmap(z=t.values, x=t.columns, y=t.index, colorscale=ESCALA,
                               text=t.values, texttemplate="%{text:.0f}%", xgap=2, ygap=2,
                               hovertemplate="%{y}<br>%{x}: %{z:.0f}% dos sem experiência<extra></extra>",
                               colorbar=dict(title="% dos<br>sem exp.")))
    fig.update_xaxes(side="top", title="Renda familiar por pessoa (SM = salário mínimo)")
    st.plotly_chart(layout(fig, 280 + 20 * len(t)), width="stretch")
    st.caption(f"Anos: {txt_anos}. Ordenado pela proporção na faixa mais pobre (até 1/4 SM).")

# aba pergunta 3
with abas[3]:
    st.markdown("**Pergunta 3.** Por quais canais os jovens chegam ao Pescar em cada unidade, e os "
                "canais institucionais (CRAS/CREAS, escola) trazem um público mais vulnerável "
                "(sem experiência, menor renda per capita) que a indicação informal?")
    st.caption("A pergunta \"Como você conheceu o Pescar?\" aceita mais de uma resposta, então "
               "aqui contamos citações (um jovem pode contar em dois canais).")

    st.subheader("Canais citados em cada unidade",
                 help="Como ler: cada linha é uma unidade e soma 100% das citações. O número é a % das "
                      "citações daquela unidade que foram para cada canal. Colunas ordenadas do canal "
                      "mais citado para o menos citado.")
    t = C.pivot_table(index="unidade", columns="canal", values="n", aggfunc="sum").fillna(0)
    t = t[t.sum().sort_values(ascending=False).index]
    t = (100 * t.div(t.sum(axis=1), axis=0)).round(0)
    fig = go.Figure(go.Heatmap(z=t.values, x=t.columns, y=t.index, colorscale=ESCALA,
                               text=t.values, texttemplate="%{text:.0f}%", xgap=2, ygap=2,
                               hovertemplate="%{y}<br>%{x}: %{z:.0f}% das citações<extra></extra>",
                               colorbar=dict(title="% das<br>citações")))
    fig = layout(fig, 280 + 20 * len(t))
    fig.update_xaxes(side="top", title="Canal citado")
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Anos: {txt_anos}.")

    c1, c2 = st.columns([3, 2])
    with c1:
        st.subheader("Qual canal traz o público mais vulnerável",
                     help="Como ler: cada bolha é um canal. Mais à direita = mais jovens sem experiência; "
                          "mais acima = mais jovens com renda de até meio salário mínimo por pessoa. As "
                          "linhas pontilhadas são a média de todos os inscritos, então o canto superior "
                          "direito é o público mais vulnerável. Bolhas maiores têm mais citações.")
        g = C.groupby(["canal", "grupo"]).apply(lambda x: pd.Series({
            "citações": x["n"].sum(),
            "% sem experiência": pct(x.loc[x["experiencia"] == "Sem experiência", "n"].sum(),
                                     x.loc[x["experiencia"] != "Não informado", "n"].sum()),
            "% até 1/2 SM": pct(x["ate_meio_sm"].sum(), x["renda_informada"].sum()),
        }), include_groups=False).reset_index()
        g = g[g["citações"] >= 10]
        g["tipo"] = g["grupo"].str.startswith("Institucional").map(
            {True: "Institucional (escola, CRAS/CREAS)", False: "Outros canais"})
        fig = px.scatter(g, x="% sem experiência", y="% até 1/2 SM", size="citações", text="canal",
                         color="tipo", size_max=40,
                         color_discrete_map={"Institucional (escola, CRAS/CREAS)": AZUL,
                                             "Outros canais": CINZA},
                         hover_data={"citações": True, "tipo": False},
                         labels={"% até 1/2 SM": "% com renda até 1/2 SM por pessoa"})
        fig.update_traces(textposition="top center", marker=dict(line=dict(color="white", width=1.5)))
        for tr in fig.data:
            tr.textposition = ["bottom center" if c in ("Site", "Parentes") else "top center" for c in tr.text]
        tot = C[C["experiencia"] != "Não informado"]
        media_x = pct(tot.loc[tot["experiencia"] == "Sem experiência", "n"].sum(), tot["n"].sum())
        media_y = pct(C["ate_meio_sm"].sum(), C["renda_informada"].sum())
        fig.add_vline(x=media_x, line_dash="dot", line_color="gray",
                      annotation_text=f"média: {media_x}% sem exp.", annotation_position="top left")
        fig.add_hline(y=media_y, line_dash="dot", line_color="gray",
                      annotation_text=f"média: {media_y}% até 1/2 SM", annotation_position="bottom right")
        fig = layout(fig, 470, "Tipo de canal")
        if len(g):
            fig.update_xaxes(range=[g["% sem experiência"].min() - 2.5, g["% sem experiência"].max() + 2])
        st.plotly_chart(fig, width="stretch")
        st.caption("Canais com menos de 10 citações no filtro atual não aparecem.")
    with c2:
        st.subheader("Grupos de canais por ano",
                     help="Como ler: para cada grupo de canais, uma barra por ano com a % das citações "
                          "daquele ano. Compare as barras do mesmo grupo para ver o que mudou.")
        t = filtrar(d["canais"]).groupby(["ano", "grupo"])["n"].sum().reset_index()
        t["%"] = (100 * t["n"] / t.groupby("ano")["n"].transform("sum")).round(1)
        fig = px.bar(t, x="%", y="grupo", color="ano", barmode="group", orientation="h",
                     color_discrete_map=COR_ANO, text="%", hover_data={"n": True},
                     labels={"grupo": "", "ano": "Ano", "%": "% das citações do ano", "n": "Citações"},
                     category_orders={"ano": anos,
                                      "grupo": ["Indicação informal", "Internet e mídia",
                                                "Institucional (escola, CRAS/CREAS)", "Empresa", "Outros"]})
        fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside", cliponaxis=False)
        fig = layout(fig, 470, "Ano da seleção")
        if len(t):
            fig.update_xaxes(range=[0, t["%"].max() * 1.2])
        st.plotly_chart(fig, width="stretch")
        st.caption("Informal = amigos, parentes, ex-alunos. Internet e mídia = site, Facebook, jornal.")

# aba sobre os dados
with abas[4]:
    base_u = d["unidades"]
    n_planilhas = base_u[["ano", "unidade"]].drop_duplicates().shape[0]
    sem_quest = pct((base_u["inscritos"] - base_u["responderam"]).sum(), base_u["inscritos"].sum())
    c1, c2 = st.columns([1, 1])
    with c1:
        st.subheader("De onde vêm os dados")
        st.markdown(f"""
- **Planilhas de inscritos**: uma por unidade e ano ({n_planilhas} combinações de unidade e ano,
  anos {", ".join(anos_disp)}). O pré-processamento encontra cada campo pelo nome da coluna,
  porque as planilhas têm layouts diferentes.
- **Controle NIGE**: vagas e matriculados por turma (aba *Controle de Turma*) e
  desistências/desligamentos (aba *Registro DD*). Os nomes das unidades no NIGE
  são diferentes dos nomes dos arquivos e foram ligados por uma tabela de-para.
- **Tratamentos principais**: idade recalculada pela data de nascimento; renda
  com valores impossíveis removidos; renda per capita em salários mínimos;
  canais com resposta múltipla separados; inscrições repetidas em mais de uma
  unidade identificadas (sem CPF, por aproximação).
- **LGPD**: o dashboard usa só tabelas agregadas (contagens). Nenhum dado
  individual (nome, nascimento, bairro, escola) está no repositório.
""")
        st.subheader("Como incluir um ano novo")
        st.markdown("""
**Pelo próprio painel (sem instalar nada):**

1. Na barra lateral, abra **Carregar planilhas de Excel**.
2. Envie as planilhas de inscrição do ano. O nome de cada arquivo precisa ter a unidade e o
   ano, por exemplo `Banrisul 2027.xlsx`. Se quiser vagas e desistências, envie também o
   Controle NIGE.
3. Se o ano for novo, informe o salário mínimo dele. O painel trata os dados e o ano aparece
   nos filtros e nas comparações.
4. Para deixar o ano fixo no painel, clique em **Baixar dados tratados (CSV)** e coloque os
   arquivos na pasta `dados/processados/` do projeto. Os dados enviados pela tela valem só
   enquanto a página estiver aberta, e nenhum dado pessoal é salvo.

**Pelo terminal:** coloque as planilhas em `dados/brutos/inscritos/` e rode
`python preprocessamento.py`.
""")
    with c2:
        st.subheader("Preenchimento dos campos (%)",
                     help="Como ler: cada célula é a % de inscritos daquele ano que responderam aquele "
                          "campo. Quanto mais escura, mais completa a informação.")
        comp = d["completude"].copy()
        comp["campo"] = comp["campo"].replace({
            "experiencia": "Experiência", "sexo": "Sexo", "idade": "Idade", "renda_pc_sm": "Renda per capita",
            "moradia": "Moradia", "escolaridade": "Escolaridade", "estuda": "Estuda", "canal": "Canal"})
        t = comp.pivot_table(index="campo", columns="ano", values="pct_preenchido")
        fig = go.Figure(go.Heatmap(z=t.values, x=t.columns.astype(str), y=t.index, colorscale=ESCALA,
                                   zmin=0, zmax=100, text=t.values, texttemplate="%{text:.0f}%",
                                   hovertemplate="%{y} em %{x}: %{z:.1f}% preenchido<extra></extra>",
                                   xgap=2, ygap=2, colorbar=dict(title="%<br>preenchido")))
        fig.update_xaxes(type="category", side="top", title="Ano")
        st.plotly_chart(layout(fig, 360), width="stretch")
        st.caption(f"Cerca de {sem_quest:.0f}% dos inscritos não responderam o questionário "
                   "socioeconômico, por isso experiência, renda e canal têm menos respostas.")

    st.subheader("Tabela por unidade e ano")
    tabela = U[["ano", "unidade", "municipio", "inscritos", "vagas", "matriculados", "inscritos_por_vaga",
                "pct_sem_exp", "renda_pc_mediana", "pct_repetidos", "arquivo"]].rename(columns={
        "ano": "Ano", "unidade": "Unidade", "municipio": "Município", "inscritos": "Inscrições",
        "vagas": "Vagas", "matriculados": "Matriculados", "inscritos_por_vaga": "Inscritos/vaga",
        "pct_sem_exp": "% sem exp.", "renda_pc_mediana": "Renda per capita mediana (R$)",
        "pct_repetidos": "% em +1 unidade", "arquivo": "Arquivo CSV"})
    st.dataframe(tabela, width="stretch", hide_index=True)
    st.download_button("Baixar tabela (CSV)", tabela.to_csv(index=False).encode("utf-8"),
                       "pescar_unidades.csv", "text/csv")
