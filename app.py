# dashboard do projeto pescar
# para rodar use streamlit run app py

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Pescar em Dados", page_icon="img/logo_pescar.png", layout="wide")

# cores fixas para cada categoria em todos os graficos
AZUL = "#1F6FB2"     # sem experiência
LARANJA = "#E07010"  # com experiência
CINZA = "#9AA0A6"    # não informado
CORES_EXP = {"Sem experiência": AZUL, "Com experiência": LARANJA, "Não informado": CINZA}
CORES_ANO = {"2025": "#8FB8DE", "2026": "#004E89"}

ORDEM = {
    "faixa_etaria": ["15 ou menos", "16", "17", "18", "19", "20 ou mais"],
    "faixa_renda": ["Até 1/4 SM", "1/4 a 1/2 SM", "1/2 a 1 SM", "Mais de 1 SM"],
    "moradia": ["Própria", "Financiada", "Alugada", "Emprestada", "Ocupação", "Abrigo"],
    "escolaridade": ["Até 8º ano EF", "9º ano EF", "1º ano EM", "2º ano EM", "3º ano EM", "EM concluído", "EJA"],
    "estuda": ["Sim", "Não"],
    "sexo": ["Feminino", "Masculino"],
}
NOMES = {
    "faixa_etaria": "Idade", "faixa_renda": "Renda per capita", "moradia": "Moradia",
    "escolaridade": "Escolaridade", "estuda": "Estuda atualmente", "sexo": "Sexo",
}


@st.cache_data
def carregar():
    pasta = "dados/processados/"
    dados = {}
    for nome in ["unidades", "perfil", "canais", "renda", "completude", "desistencias"]:
        dados[nome] = pd.read_csv(pasta + nome + ".csv")
    for nome in ["unidades", "perfil", "canais", "desistencias"]:
        dados[nome]["ano"] = dados[nome]["ano"].astype(str)
    return dados


def layout(fig, altura=420):
    fig.update_layout(height=altura, margin=dict(l=10, r=10, t=40, b=10),
                      legend=dict(orientation="h", y=1.08, x=0, title=None),
                      plot_bgcolor="white", font=dict(size=13))
    grade = not (fig.data and fig.data[0].type == "heatmap")
    fig.update_xaxes(showgrid=grade, gridcolor="#eeeeee")
    fig.update_yaxes(showgrid=False)
    return fig


def pct(parte, total):
    return round(100 * parte / total, 1) if total else 0


d = carregar()

# filtros da barra lateral
st.sidebar.image("img/logo_pescar.png", width="stretch")
st.sidebar.header("Filtros")
anos_disp = sorted(d["unidades"]["ano"].unique())
opcao_ano = st.sidebar.radio("Ano da seleção", anos_disp + ["Todos"], index=len(anos_disp))
anos = anos_disp if opcao_ano == "Todos" else [opcao_ano]

todas = sorted(d["unidades"]["unidade"].unique())
unidades = st.sidebar.multiselect("Unidades", todas, placeholder="Todas as unidades",
                                  help="Deixe vazio para ver todas. Selecione algumas para comparar.")
if not unidades:
    unidades = todas

st.sidebar.caption("Os filtros valem para todas as abas. Passe o mouse sobre os "
                   "gráficos para ver os valores.")


def filtrar(df):
    return df[df["ano"].isin(anos) & df["unidade"].isin(unidades)]


U = filtrar(d["unidades"])
P = filtrar(d["perfil"])
C = filtrar(d["canais"])

# titulo e abas
st.title("Pescar em Dados")
st.markdown("Inscrições nas unidades do Projeto Pescar do RS (seleções de 2025 e 2026). "
            "O foco é saber se a seleção atrai **jovens sem experiência profissional** "
            "(prioridade da Fundação), quem são esses jovens e por onde eles chegam.")

abas = st.tabs(["Visão geral", "1. Experiência e concorrência", "2. Perfil dos inscritos",
                "3. Canais de chegada", "Sobre os dados"])

# aba visao geral
with abas[0]:
    inform = U["sem_exp"].sum() + U["com_exp"].sum()
    k = st.columns(6)
    k[0].metric("Inscrições", f"{U['inscritos'].sum():,}".replace(",", "."))
    k[1].metric("Unidades", U["unidade"].nunique())
    k[2].metric("Vagas (NIGE)", f"{int(U['vagas'].sum()):,}".replace(",", "."))
    com_vaga = U[U["vagas"] > 0]
    ipv = round(com_vaga["inscritos"].sum() / com_vaga["vagas"].sum(), 1) if len(com_vaga) else "-"
    k[3].metric("Inscritos por vaga", ipv,
                help="Só unidades com vagas no NIGE (Tribunal de Justiça 2025 não tem turma no NIGE).")
    k[4].metric("Sem experiência", f"{pct(U['sem_exp'].sum(), inform)}%")
    k[5].metric("Inscritos em +1 unidade", f"{pct(U['repetidos'].sum(), U['inscritos'].sum())}%",
                help="Mesma data de nascimento, sexo, bairro e cidade em mais de uma unidade no mesmo ano.")

    c1, c2 = st.columns([1, 1])
    with c1:
        st.subheader("Onde estão as unidades")
        mapa = U.groupby(["municipio", "lat", "lon"]).agg(
            inscritos=("inscritos", "sum"),
            unidades=("unidade", lambda s: ", ".join(sorted(set(s))))).reset_index()
        fig = px.scatter_map(mapa, lat="lat", lon="lon", size="inscritos", size_max=45,
                             hover_name="municipio", hover_data={"inscritos": True, "unidades": True,
                                                                 "lat": False, "lon": False},
                             color_discrete_sequence=[AZUL], zoom=5.4,
                             center={"lat": -30.2, "lon": -52.3}, map_style="carto-positron")
        fig.update_layout(height=430, margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, width="stretch")
        st.caption("Tamanho do círculo = número de inscrições na cidade da unidade.")
    with c2:
        st.subheader("Inscrições por unidade")
        t = U.groupby("unidade")[["inscritos", "vagas"]].sum().reset_index().sort_values("inscritos")
        fig = px.bar(t, x="inscritos", y="unidade", orientation="h", text="inscritos",
                     hover_data={"vagas": True}, color_discrete_sequence=[AZUL],
                     labels={"inscritos": "Inscrições", "unidade": ""})
        fig.update_traces(textposition="outside", cliponaxis=False)
        st.plotly_chart(layout(fig, 430 + 8 * len(t)), width="stretch")

    st.subheader("Quando acontecem as desistências e desligamentos")
    st.caption("Registro DD do Controle NIGE. Mostra todas as unidades da Fundação "
               "(não só as do RS), pois o registro vale para a rede toda.")
    D = d["desistencias"]
    D = D[D["ano"].isin(anos)]
    if st.checkbox("Mostrar só as unidades selecionadas no filtro"):
        D = D[D["unidade"].isin(unidades)]
    c1, c2 = st.columns([3, 2])
    with c1:
        meses = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
        cal = D.pivot_table(index="ano", columns="mes", values="total", aggfunc="sum").reindex(columns=range(1, 13))
        texto = cal.map(lambda v: "" if pd.isna(v) else str(int(v))).values
        fig = go.Figure(go.Heatmap(z=cal.values, x=meses, y=cal.index, colorscale="Blues",
                                   text=texto, texttemplate="%{text}",
                                   hovertemplate="%{x}/%{y}: %{z} saídas<extra></extra>",
                                   xgap=3, ygap=3, colorbar=dict(title="Saídas")))
        fig.update_yaxes(type="category")
        st.plotly_chart(layout(fig, 260), width="stretch")
        st.caption("Calendário mês a mês (células vazias = sem registro; o registro começou em "
                   "junho de 2025). Cor mais escura = mais saídas no mês.")
    with c2:
        m = D.groupby("motivo")["total"].sum().reset_index().sort_values("total")
        fig = px.bar(m, x="total", y="motivo", orientation="h", text="total",
                     color_discrete_sequence=[AZUL], labels={"total": "Saídas", "motivo": ""})
        st.plotly_chart(layout(fig, 260), width="stretch")

# aba pergunta 1
with abas[1]:
    st.markdown("**Pergunta 1.** Os jovens sem experiência profissional são maioria entre os "
                "inscritos de todas as unidades? Como isso mudou de 2025 para 2026? "
                "As unidades mais concorridas atraem menos esse público?")

    st.subheader("Sem e com experiência em cada unidade")
    t = U.groupby("unidade")[["sem_exp", "com_exp"]].sum()
    t = (100 * t.div(t.sum(axis=1), axis=0)).round(1).sort_values("sem_exp").reset_index()
    t = t.rename(columns={"sem_exp": "Sem experiência", "com_exp": "Com experiência"})
    longo = t.melt(id_vars="unidade", var_name="Experiência", value_name="%")
    fig = px.bar(longo, x="%", y="unidade", color="Experiência", orientation="h",
                 color_discrete_map=CORES_EXP, text="%", labels={"unidade": ""},
                 category_orders={"unidade": list(t["unidade"])})
    fig.update_traces(texttemplate="%{text:.0f}%", textposition="inside", marker_line_color="white",
                      marker_line_width=1.5)
    fig.add_vline(x=50, line_dash="dash", line_color="black",
                  annotation_text="50% (maioria)", annotation_position="top")
    st.plotly_chart(layout(fig, 300 + 18 * len(t)), width="stretch")
    st.caption("% calculado sobre quem respondeu a pergunta \"Já trabalhou com carteira "
               "assinada ou estágio?\". Unidades ordenadas da menor para a maior proporção.")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("O que mudou de 2025 para 2026")
        base = d["unidades"][d["unidades"]["unidade"].isin(unidades)]
        w = base.pivot_table(index="unidade", columns="ano", values="pct_sem_exp").dropna()
        if {"2025", "2026"} <= set(w.columns):
            w["dif"] = w["2026"] - w["2025"]
            w = w.sort_values("dif").reset_index()
            fig = go.Figure()
            for _, r in w.iterrows():
                fig.add_trace(go.Scatter(x=[r["2025"], r["2026"]], y=[r["unidade"]] * 2, mode="lines",
                                         line=dict(color="#cccccc", width=2), showlegend=False,
                                         hoverinfo="skip"))
            for ano in ["2025", "2026"]:
                fig.add_trace(go.Scatter(x=w[ano], y=w["unidade"], mode="markers", name=ano,
                                         marker=dict(size=11, color=CORES_ANO[ano],
                                                     line=dict(color="white", width=1.5)),
                                         customdata=w["dif"],
                                         hovertemplate="%{y}<br>" + ano + ": %{x:.1f}%<br>"
                                                       "variação: %{customdata:+.1f} p.p.<extra></extra>"))
            fig.update_xaxes(title="% sem experiência")
            fig = layout(fig, 300 + 18 * len(w))
            fig.update_yaxes(autorange="reversed")
            st.plotly_chart(fig, width="stretch")
            st.caption("Só unidades com dados nos dois anos (este gráfico ignora o filtro de ano). "
                       "Ordenado pela variação: no topo, as que mais perderam jovens sem experiência.")
        else:
            st.info("Selecione unidades que têm dados em 2025 e 2026.")
    with c2:
        st.subheader("Concorrência x público sem experiência")
        s = U.dropna(subset=["inscritos_por_vaga"])
        fig = px.scatter(s, x="inscritos_por_vaga", y="pct_sem_exp", size="inscritos", color="ano",
                         hover_name="unidade", color_discrete_map=CORES_ANO, size_max=30,
                         hover_data={"vagas": True, "inscritos": True, "ano": False},
                         labels={"inscritos_por_vaga": "Inscritos por vaga",
                                 "pct_sem_exp": "% sem experiência", "ano": "Ano"})
        fig.update_traces(marker=dict(line=dict(color="white", width=1.5)))
        st.plotly_chart(layout(fig, 300 + 18 * 15), width="stretch")
        textos = []
        for ano, g in s.groupby("ano"):
            if len(g) > 3:
                textos.append(f"{ano}: r = {g['inscritos_por_vaga'].corr(g['pct_sem_exp']):.2f}")
        legenda = "Cada bolha é uma unidade em um ano (tamanho = inscrições)."
        if textos:
            legenda += (" Correlação de Pearson: " + " | ".join(textos) + ". Valor negativo = "
                        "unidades mais concorridas têm menos jovens sem experiência.")
        st.caption(legenda)

# aba pergunta 2
with abas[2]:
    st.markdown("**Pergunta 2.** Qual o perfil socioeconômico dos inscritos sem experiência "
                "(idade, renda familiar per capita, moradia, escolaridade), como ele difere "
                "entre unidades e em relação a quem já trabalhou?")

    st.subheader("Sem experiência x com experiência")
    st.caption("Cada gráfico mostra a distribuição (%) dentro de cada grupo, então os dois "
               "grupos podem ser comparados mesmo tendo tamanhos diferentes.")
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
                     labels={"categoria": "", "experiencia": ""}, title=NOMES[var])
        fig.update_traces(marker_line_color="white", marker_line_width=1.5)
        fig = layout(fig, 320)
        fig.update_xaxes(showgrid=False, type="category")
        fig.update_yaxes(showgrid=True, gridcolor="#eeeeee")
        linha[i].plotly_chart(fig, width="stretch")
    st.caption("Renda per capita = renda familiar ÷ (moradores + o próprio jovem), em salários "
               "mínimos do ano (R$ 1.518 em 2025 e R$ 1.621 em 2026).")

    st.subheader("Renda per capita por unidade")
    R = d["renda"]
    ano_r = "Todos" if opcao_ano == "Todos" else opcao_ano
    R = R[(R["ano"].astype(str) == ano_r) & R["unidade"].isin(unidades + ["Todas"])]
    ordem = (R[R["experiencia"] == "Sem experiência"].sort_values("mediana")["unidade"].tolist())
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
    fig.update_xaxes(title="Renda per capita (salários mínimos)")
    st.plotly_chart(layout(fig, 300 + 30 * len(ordem)), width="stretch")
    st.caption("Caixa = 50% do meio (do 1º ao 3º quartil), traço = mediana, linhas = de 5% a 95%. "
               "\"Todas\" junta todas as unidades. Ordenado pela mediana dos sem experiência.")

    st.subheader("Faixa de renda dos jovens sem experiência, por unidade")
    t = P[(P["variavel"] == "faixa_renda") & (P["experiencia"] == "Sem experiência")]
    t = t.pivot_table(index="unidade", columns="categoria", values="n", aggfunc="sum").fillna(0)
    t = t[ORDEM["faixa_renda"]]
    t = (100 * t.div(t.sum(axis=1), axis=0)).round(0).sort_values("Até 1/4 SM")
    fig = go.Figure(go.Heatmap(z=t.values, x=t.columns, y=t.index, colorscale="Blues",
                               text=t.values, texttemplate="%{text:.0f}%", xgap=2, ygap=2,
                               hovertemplate="%{y}<br>%{x}: %{z:.0f}%<extra></extra>",
                               colorbar=dict(title="%")))
    st.plotly_chart(layout(fig, 250 + 20 * len(t)), width="stretch")
    st.caption("Cada linha soma 100%. Ordenado pela proporção na faixa mais pobre (até 1/4 SM).")

# aba pergunta 3
with abas[3]:
    st.markdown("**Pergunta 3.** Por quais canais os jovens chegam ao Pescar em cada unidade, e os "
                "canais institucionais (CRAS/CREAS, escola) trazem um público mais vulnerável "
                "(sem experiência, menor renda per capita) que a indicação informal?")
    st.caption("A pergunta \"Como você conheceu o Pescar?\" aceita mais de uma resposta, então "
               "aqui contamos citações (um jovem pode contar em dois canais).")

    st.subheader("Canais citados em cada unidade")
    t = C.pivot_table(index="unidade", columns="canal", values="n", aggfunc="sum").fillna(0)
    t = t[t.sum().sort_values(ascending=False).index]
    t = (100 * t.div(t.sum(axis=1), axis=0)).round(0)
    fig = go.Figure(go.Heatmap(z=t.values, x=t.columns, y=t.index, colorscale="Blues",
                               text=t.values, texttemplate="%{text:.0f}", xgap=2, ygap=2,
                               hovertemplate="%{y}<br>%{x}: %{z:.0f}% das citações<extra></extra>",
                               colorbar=dict(title="% das<br>citações")))
    fig = layout(fig, 250 + 20 * len(t))
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(fig, width="stretch")
    st.caption("Cada linha soma 100%. Colunas ordenadas do canal mais citado para o menos citado.")

    c1, c2 = st.columns([3, 2])
    with c1:
        st.subheader("Qual canal traz o público mais vulnerável")
        g = C.groupby(["canal", "grupo"]).apply(lambda x: pd.Series({
            "citações": x["n"].sum(),
            "% sem experiência": pct(x.loc[x["experiencia"] == "Sem experiência", "n"].sum(),
                                     x.loc[x["experiencia"] != "Não informado", "n"].sum()),
            "% até 1/2 SM": pct(x["ate_meio_sm"].sum(), x["renda_informada"].sum()),
        }), include_groups=False).reset_index()
        g = g[g["citações"] >= 10]
        g["institucional"] = g["grupo"].str.startswith("Institucional").map(
            {True: "Institucional (escola, CRAS/CREAS)", False: "Outros canais"})
        fig = px.scatter(g, x="% sem experiência", y="% até 1/2 SM", size="citações", text="canal",
                         color="institucional", size_max=40,
                         color_discrete_map={"Institucional (escola, CRAS/CREAS)": AZUL,
                                             "Outros canais": CINZA},
                         hover_data={"citações": True, "institucional": False})
        fig.update_traces(textposition="top center", marker=dict(line=dict(color="white", width=1.5)))
        # alguns nomes ficam embaixo para nao encostar nos outros
        for tr in fig.data:
            tr.textposition = ["bottom center" if c in ("Site", "Parentes") else "top center" for c in tr.text]
        tot = C[C["experiencia"] != "Não informado"]
        media_x = pct(tot.loc[tot["experiencia"] == "Sem experiência", "n"].sum(), tot["n"].sum())
        media_y = pct(C["ate_meio_sm"].sum(), C["renda_informada"].sum())
        fig.add_vline(x=media_x, line_dash="dot", line_color="gray")
        fig.add_hline(y=media_y, line_dash="dot", line_color="gray",
                      annotation_text="média geral", annotation_position="bottom right")
        fig = layout(fig, 450)
        fig.update_xaxes(range=[g["% sem experiência"].min() - 2.5, g["% sem experiência"].max() + 2])
        st.plotly_chart(fig, width="stretch")
        st.caption("Canais mais para cima e à direita trazem mais jovens de baixa renda e sem "
                   "experiência. Canais com menos de 10 citações no filtro atual não aparecem.")
    with c2:
        st.subheader("Grupos de canais por ano")
        t = filtrar(d["canais"]).groupby(["ano", "grupo"])["n"].sum().reset_index()
        t["%"] = (100 * t["n"] / t.groupby("ano")["n"].transform("sum")).round(1)
        fig = px.bar(t, x="%", y="grupo", color="ano", barmode="group", orientation="h",
                     color_discrete_map=CORES_ANO, text="%", hover_data={"n": True},
                     labels={"grupo": "", "ano": "Ano"},
                     category_orders={"grupo": ["Indicação informal", "Internet e mídia",
                                                "Institucional (escola, CRAS/CREAS)", "Empresa", "Outros"]})
        fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside", cliponaxis=False)
        fig = layout(fig, 450)
        fig.update_xaxes(range=[0, t["%"].max() * 1.2])
        st.plotly_chart(fig, width="stretch")
        st.caption("Informal = amigos, parentes, ex-alunos. Internet e mídia = site, Facebook, jornal.")

# aba sobre os dados
with abas[4]:
    c1, c2 = st.columns([1, 1])
    with c1:
        st.subheader("De onde vêm os dados")
        st.markdown("""
- **Planilhas de inscritos**: uma por unidade e ano (53 arquivos, 2025 e 2026).
  Em 2025 algumas unidades usaram um questionário diferente (até 39 colunas);
  o pré-processamento encontra cada campo pelo nome da coluna.
- **Controle NIGE**: vagas e matriculados por turma (aba *Controle de Turma*) e
  desistências/desligamentos (aba *Registro DD*). Os nomes das unidades no NIGE
  são diferentes dos nomes dos arquivos e foram ligados por uma tabela de-para.
- **Tratamentos principais**: idade recalculada pela data de nascimento; renda
  com valores impossíveis removidos; renda per capita em salários mínimos;
  canais com resposta múltipla separados; inscrições repetidas em mais de uma
  unidade identificadas (sem CPF, por aproximação).
- **LGPD**: o dashboard usa só tabelas agregadas (contagens). Nenhum dado
  individual (nome, nascimento, bairro, escola) está no repositório.
- **Novos anos**: basta colocar as planilhas novas em `dados/brutos/inscritos/`
  com o nome `<Unidade> <Ano>.xlsx` e rodar `python preprocessamento.py`.
""")
    with c2:
        st.subheader("Preenchimento dos campos (%)")
        comp = d["completude"].copy()
        comp["campo"] = comp["campo"].replace({
            "experiencia": "Experiência", "sexo": "Sexo", "idade": "Idade", "renda_pc_sm": "Renda per capita",
            "moradia": "Moradia", "escolaridade": "Escolaridade", "estuda": "Estuda", "canal": "Canal"})
        t = comp.pivot(index="campo", columns="ano", values="pct_preenchido")
        fig = go.Figure(go.Heatmap(z=t.values, x=t.columns.astype(str), y=t.index, colorscale="Blues",
                                   zmin=0, zmax=100, text=t.values, texttemplate="%{text:.0f}%",
                                   xgap=2, ygap=2, colorbar=dict(title="%")))
        fig.update_xaxes(type="category")
        st.plotly_chart(layout(fig, 340), width="stretch")
        st.caption("Cerca de 17% dos inscritos não responderam o questionário socioeconômico, "
                   "por isso experiência, renda e canal têm menos respostas.")

    st.subheader("Tabela por unidade e ano")
    tabela = U[["ano", "unidade", "municipio", "inscritos", "vagas", "matriculados", "inscritos_por_vaga",
                "pct_sem_exp", "renda_pc_mediana", "pct_repetidos"]].rename(columns={
        "ano": "Ano", "unidade": "Unidade", "municipio": "Município", "inscritos": "Inscrições",
        "vagas": "Vagas", "matriculados": "Matriculados", "inscritos_por_vaga": "Inscritos/vaga",
        "pct_sem_exp": "% sem exp.", "renda_pc_mediana": "Renda per capita mediana (R$)",
        "pct_repetidos": "% em +1 unidade"})
    st.dataframe(tabela, width="stretch", hide_index=True)
    st.download_button("Baixar tabela (CSV)", tabela.to_csv(index=False).encode("utf-8"),
                       "pescar_unidades.csv", "text/csv")
