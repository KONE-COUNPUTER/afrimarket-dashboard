"""
Dashboard interactif Streamlit — AfriMarket
Lancer avec : streamlit run dashboard.py
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.io as pio

from data_pipeline import build_dataset
from analysis import (
    performance_globale,
    analyse_categorie,
    analyse_geographique,
    analyse_marketing,
    analyse_clients,
)

st.set_page_config(page_title="AfriMarket — Dashboard Direction", layout="wide", page_icon="📊")
pio.templates.default = "plotly_white"

st.markdown(
    """
    <style>
    .stApp { background: linear-gradient(135deg, #f8fbff 0%, #eef4ff 100%); }
    [data-testid="stSidebar"] { background: linear-gradient(180deg, #0f172a 0%, #111827 100%); }
    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3,
    [data-testid="stSidebar"] label, [data-testid="stSidebar"] .st-bd, [data-testid="stSidebar"] .st-cf,
    [data-testid="stSidebar"] .st-cg { color: #f8fafc; }
    [data-testid="metric-container"] {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 16px;
        padding: 0.8rem 1rem;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.06);
    }
    div[data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden; }
    .block-container { padding-top: 1rem; padding-bottom: 2rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def get_data():
    return build_dataset()


df = get_data()

CHART_KEYS_VILLE = ("chart_geo_ca_ville", "chart_geo_annulation_ville", "chart_geo_croissance_ville")

# ---------------------------------------------------------------------
# Barre latérale : filtres
# ---------------------------------------------------------------------
st.sidebar.title("🎛️ Filtres")

if "villes_filter" not in st.session_state:
    st.session_state["villes_filter"] = list(df["ville"].unique())

# Un clic sur une barre "ville" (onglet Géographie) met à jour la sélection de ce widget
# côté plotly *avant* que le script ne rejoue depuis le début : on peut donc lire l'état
# du clic ici et l'appliquer au filtre, tant que c'est fait avant d'instancier le widget
# "villes_filter" ci-dessous (Streamlit interdit de modifier l'état d'un widget après
# son instanciation dans le même run).
for _chart_key in CHART_KEYS_VILLE:
    _event = st.session_state.get(_chart_key)
    _points = _event.get("selection", {}).get("points", []) if _event else []
    if _points:
        _ville_cliquee = _points[0].get("y")
        if _ville_cliquee:
            st.session_state["villes_filter"] = [_ville_cliquee]

villes = st.sidebar.multiselect("Ville", sorted(df["ville"].unique()), key="villes_filter")
st.sidebar.caption("Astuce : cliquez sur une barre d'un graphique par ville (onglet Géographie) pour filtrer directement dessus.")


def _reset_villes():
    st.session_state["villes_filter"] = list(df["ville"].unique())


st.sidebar.button("Réinitialiser le filtre Ville", on_click=_reset_villes)

categories = st.sidebar.multiselect("Catégorie", sorted(df["categorie"].unique()), default=list(df["categorie"].unique()))
canaux = st.sidebar.multiselect("Canal marketing", sorted(df["canal_marketing"].unique()), default=list(df["canal_marketing"].unique()))

date_min, date_max = df["date_commande"].min(), df["date_commande"].max()
periode = st.sidebar.slider(
    "Période",
    min_value=date_min.to_pydatetime(),
    max_value=date_max.to_pydatetime(),
    value=(date_min.to_pydatetime(), date_max.to_pydatetime()),
    format="YYYY-MM-DD",
)

statuts = st.sidebar.multiselect(
    "Statut de commande", sorted(df["statut_commande"].unique()), default=list(df["statut_commande"].unique())
)

df_f = df[
    df["ville"].isin(villes)
    & df["categorie"].isin(categories)
    & df["canal_marketing"].isin(canaux)
    & df["statut_commande"].isin(statuts)
    & df["date_commande"].between(periode[0], periode[1])
].copy()

st.sidebar.markdown("---")
st.sidebar.caption(f"{len(df_f):,} commandes sélectionnées sur {len(df):,} au total")

# ---------------------------------------------------------------------
# En-tête
# ---------------------------------------------------------------------
st.markdown(
    f"""
    <div style="background: linear-gradient(90deg, #0f172a 0%, #2563eb 100%); border-radius: 18px; padding: 1.2rem 1.4rem; margin-bottom: 1rem; color: white;">
        <div style="font-size: 1.35rem; font-weight: 700;">📊 AfriMarket — Dashboard Direction</div>
        <div style="font-size: 0.95rem; margin-top: 0.25rem; opacity: 0.95;">
            Analyse stratégique des données commerciales • {periode[0].strftime('%d %b %Y')} → {periode[1].strftime('%d %b %Y')}
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if df_f.empty:
    st.warning("Aucune commande ne correspond aux filtres sélectionnés.")
    st.stop()

# ---------------------------------------------------------------------
# KPIs globaux
# ---------------------------------------------------------------------
perf = performance_globale(df_f)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Chiffre d'affaires net", f"{perf['ca_total']:,.0f} u.m.")
c2.metric("Profit net estimé", f"{perf['profit_net_total']:,.0f} u.m.")
c3.metric("Panier moyen", f"{perf['panier_moyen']:,.0f} u.m.")
c4.metric("Taux d'annulation", f"{perf['taux_annulation']:.1%}")
c5.metric("Taux de retour", f"{perf['taux_retour']:.1%}")

st.markdown("---")

tab_cat, tab_geo, tab_mkt, tab_cli = st.tabs(
    ["🏷️ Catégories", "🌍 Géographie", "📣 Marketing", "🧑‍🤝‍🧑 Clients"]
)

# ---------------------------------------------------------------------
# Onglet Catégories
# ---------------------------------------------------------------------
with tab_cat:
    cat_res = analyse_categorie(df_f)
    col1, col2 = st.columns(2)

    with col1:
        data = cat_res["par_categorie"].reset_index()
        fig = px.bar(
            data, x="categorie", y=["ca_total", "profit_total"], barmode="group",
            title="CA net et profit net estimé par catégorie",
            labels={"value": "Montant (u.m.)", "categorie": "Catégorie", "variable": "Indicateur"},
        )
        st.plotly_chart(fig, width="stretch")

    with col2:
        fig = px.bar(
            data, x="categorie", y="taux_retour", color="taux_retour",
            color_continuous_scale="Reds", title="Taux de retour par catégorie",
            labels={"taux_retour": "Taux de retour", "categorie": "Catégorie"},
        )
        fig.update_yaxes(tickformat=".0%")
        st.plotly_chart(fig, width="stretch")

    evo = cat_res["evolution_mensuelle"].reset_index().melt(
        id_vars="mois", var_name="categorie", value_name="ca_net"
    )
    fig = px.line(
        evo, x="mois", y="ca_net", color="categorie", markers=True,
        title="Évolution mensuelle du CA net par catégorie",
        labels={"ca_net": "CA net (u.m.)", "mois": "Mois"},
    )
    st.plotly_chart(fig, width="stretch")

    st.subheader("💡 Question stratégique : quelle catégorie prioriser ou optimiser ?")
    st.info(
        "L'Électronique concentre l'essentiel du CA et du profit, mais aussi le taux de retour "
        "le plus élevé : c'est la catégorie prioritaire à **sécuriser** (qualité, fiabilité "
        "produit) plutôt qu'à faire croître en volume tant que ce taux de retour n'est pas maîtrisé."
    )
    st.dataframe(cat_res["par_categorie"].style.format("{:,.2f}"), width="stretch")

# ---------------------------------------------------------------------
# Onglet Géographie
# ---------------------------------------------------------------------
with tab_geo:
    geo_res = analyse_geographique(df_f)
    col1, col2 = st.columns(2)

    with col1:
        data = geo_res["par_ville"].reset_index().sort_values("ca_total", ascending=True)
        fig = px.bar(
            data, x="ca_total", y="ville", orientation="h",
            title="CA net par ville", labels={"ca_total": "CA net (u.m.)", "ville": ""},
        )
        st.plotly_chart(
            fig, width="stretch", on_select="rerun", selection_mode="points", key="chart_geo_ca_ville"
        )

    with col2:
        data2 = geo_res["par_ville"].reset_index().sort_values("taux_annulation", ascending=True)
        fig = px.bar(
            data2, x="taux_annulation", y="ville", orientation="h", color="taux_annulation",
            color_continuous_scale="Reds", title="Taux d'annulation par ville",
            labels={"taux_annulation": "Taux d'annulation", "ville": ""},
        )
        fig.update_xaxes(tickformat=".0%")
        st.plotly_chart(
            fig, width="stretch", on_select="rerun", selection_mode="points", key="chart_geo_annulation_ville"
        )

    croissance = geo_res["croissance_dernier_mois"].reset_index()
    croissance.columns = ["ville", "croissance"]
    fig = px.bar(
        croissance.sort_values("croissance"), x="croissance", y="ville", orientation="h",
        title="Croissance du CA net (dernier mois vs précédent)",
        labels={"croissance": "Croissance (%)", "ville": ""},
        color="croissance", color_continuous_scale="RdYlGn",
    )
    fig.update_xaxes(tickformat=".0%")
    st.plotly_chart(
        fig, width="stretch", on_select="rerun", selection_mode="points", key="chart_geo_croissance_ville"
    )

    st.subheader("💡 Question stratégique : où devons-nous investir davantage ?")
    st.info(
        "Kinshasa et Abidjan restent les moteurs de CA. Brazzaville et Kinshasa affichent la "
        "plus forte croissance récente : ce sont les marchés à prioriser pour l'investissement. "
        "Douala, en revanche, nécessite d'abord une correction opérationnelle (taux d'annulation "
        "anormal) avant tout investissement additionnel."
    )
    st.dataframe(geo_res["par_ville"].style.format("{:,.2f}"), width="stretch")

# ---------------------------------------------------------------------
# Onglet Marketing
# ---------------------------------------------------------------------
with tab_mkt:
    mkt_res = analyse_marketing(df_f)
    col1, col2 = st.columns(2)

    with col1:
        data = mkt_res["par_canal"].reset_index()
        fig = px.bar(
            data.sort_values("roi", ascending=False), x="canal_marketing", y="roi",
            color="canal_marketing", title="ROI par canal — (Revenus - Coût) / Coût",
            labels={"roi": "ROI", "canal_marketing": "Canal"},
        )
        st.plotly_chart(fig, width="stretch")

    with col2:
        fig = px.scatter(
            data, x="cout_marketing_total", y="ca_total", size="nb_commandes",
            color="canal_marketing", text="canal_marketing",
            title="CA net généré vs coût marketing par canal",
            labels={"cout_marketing_total": "Coût marketing (u.m.)", "ca_total": "CA net (u.m.)"},
        )
        fig.update_traces(textposition="top center")
        st.plotly_chart(fig, width="stretch")

    st.subheader("💡 Question stratégique : quel canal mérite plus de budget ? Lequel réduire ?")
    st.info(
        "Email affiche de très loin le meilleur ROI mais reste marginal en budget : c'est le "
        "canal à développer en priorité. Influenceur a le ROI le plus faible pour un coût "
        "significatif : c'est le premier candidat à une réduction ou renégociation de budget."
    )
    st.dataframe(mkt_res["par_canal"].style.format("{:,.2f}"), width="stretch")

# ---------------------------------------------------------------------
# Onglet Clients
# ---------------------------------------------------------------------
with tab_cli:
    cli_res = analyse_clients(df_f)

    c1, c2, c3 = st.columns(3)
    c1.metric("Clients actifs", f"{cli_res['nb_clients_total']:,}")
    c2.metric("% clients récurrents", f"{cli_res['pct_clients_recurrents']:.1%}")
    c3.metric(
        "Clients générant 80% du CA",
        f"{cli_res['part_clients_pour_80pct_ca']:.1%}",
        help=f"{cli_res['nb_clients_80pct']} clients",
    )

    col1, col2 = st.columns(2)
    with col1:
        par_client_sorted = cli_res["par_client"].sort_values(
            "valeur_vie_client", ascending=False
        ).reset_index(drop=True)
        par_client_sorted["ca_cumule_pct"] = (
            par_client_sorted["valeur_vie_client"].cumsum()
            / par_client_sorted["valeur_vie_client"].sum()
            * 100
        )
        par_client_sorted["client_rank_pct"] = (
            (par_client_sorted.index + 1) / len(par_client_sorted) * 100
        )
        fig = px.line(
            par_client_sorted, x="client_rank_pct", y="ca_cumule_pct",
            title="Analyse Pareto (80/20) de la valeur client",
            labels={"client_rank_pct": "% des clients", "ca_cumule_pct": "% du CA cumulé"},
        )
        fig.add_hline(y=80, line_dash="dash", line_color="red")
        st.plotly_chart(fig, width="stretch")

    with col2:
        seg = cli_res["segmentation"].reset_index()
        fig = px.bar(
            seg, x="segment", y="nb_clients", color="segment",
            title="Segmentation clients (quartiles de valeur vie client)",
            labels={"nb_clients": "Nombre de clients", "segment": "Segment"},
        )
        st.plotly_chart(fig, width="stretch")

    st.subheader("💡 Question stratégique : comment améliorer la rétention ?")
    st.info(
        "Le socle VIP est restreint mais génère l'essentiel du CA : un programme de "
        "fidélisation ciblé sur ce segment (top 25%) protège l'essentiel du chiffre "
        "d'affaires. Le taux de rétention étant homogène entre canaux d'acquisition, l'effort "
        "de rétention doit porter sur l'expérience post-achat plutôt que sur le canal d'origine."
    )
