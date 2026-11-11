# Projeto Pescar — Visualização de Dados

Trabalho da disciplina 98H07-04 Visualização de Dados (PUCRS, 2026/2).
Dashboard para apoiar a Fundação Projeto Pescar a acompanhar se a seleção está
atraindo jovens **sem experiência profissional**, qual o perfil desses jovens e
por quais canais eles chegam às unidades.

**Grupo:** Caihan Garcia, Pedro da Costa Peccolo, Pedro Passero Veit

**Dashboard online:** _(colocar aqui o link do Streamlit Cloud)_

## Perguntas de negócio

1. Os jovens sem experiência profissional são maioria entre os inscritos de todas
   as unidades? Como essa proporção mudou de 2025 para 2026? As unidades mais
   concorridas atraem menos esse público?
2. Qual o perfil socioeconômico dos inscritos sem experiência (idade, renda
   familiar per capita, moradia, escolaridade), como ele difere entre unidades e
   em relação a quem já trabalhou?
3. Por quais canais os jovens chegam ao Pescar em cada unidade, e os canais
   institucionais (CRAS/CREAS, escola) trazem um público mais vulnerável que a
   indicação informal (amigos, parentes)?

## Estrutura

```
app.py                  dashboard (Streamlit + Plotly)
preprocessamento.py     lê as planilhas originais e gera as tabelas agregadas
dados/brutos/           planilhas originais (NÃO vão para o GitHub - LGPD)
dados/processados/      tabelas agregadas usadas pelo dashboard
img/                    logo da Fundação
```

## Como rodar

```bash
pip install -r requirements.txt

# 1. (só quando houver dados novos) coloque as planilhas em dados/brutos/
#    - dados/brutos/inscritos/<Unidade> <Ano>.xlsx
#    - dados/brutos/Controle_NIGE.xlsm
python preprocessamento.py

# 2. dashboard
streamlit run app.py
```

## Pré-processamento (resumo)

- As 53 planilhas de inscritos têm 15 layouts diferentes (26 a 39 colunas). Cada
  campo é encontrado pelo nome da coluna, sem depender da posição.
- Idade recalculada pela data de nascimento (a coluna "Idade" foi calculada na
  data da exportação).
- Renda familiar: valores impossíveis (acima de R$ 30 mil ou entre R$ 1 e R$ 99)
  são descartados. Renda per capita = renda ÷ (moradores + 1), em salários
  mínimos do ano (R$ 1.518 em 2025 e R$ 1.621 em 2026).
- "Como conheceu o Pescar" aceita várias respostas: cada canal citado é contado.
- Inscrições da mesma pessoa em mais de uma unidade no mesmo ano são
  identificadas por data de nascimento + sexo + bairro + cidade (não há CPF).
- Os nomes das unidades no Controle NIGE são diferentes dos nomes dos arquivos;
  a ligação é feita pela tabela `DE_PARA` em `preprocessamento.py`.
- Só tabelas agregadas (contagens e quartis) são salvas em `dados/processados/`.
  Nenhum dado individual vai para o repositório.

Para incluir um novo ano basta colocar as planilhas novas com o mesmo padrão de
nome e rodar `python preprocessamento.py` de novo. Se aparecer uma unidade nova
no NIGE com nome diferente, é só acrescentar uma linha na lista `DE_PARA`.

## Publicação

O dashboard é publicado no [Streamlit Community Cloud](https://streamlit.io/cloud)
(gratuito): New app → este repositório → arquivo principal `app.py`.
