"""
Calculs des indicateurs métier demandés par la direction, à partir du
dataset enrichi (voir data_pipeline.build_dataset). Ce module ne fait que
du calcul (pas de visualisation) afin d'être réutilisable par le notebook,
le dashboard Streamlit et la génération du résumé exécutif.
"""

import pandas as pd


# ---------------------------------------------------------------------
# 4.1 Performance globale
# ---------------------------------------------------------------------
def performance_globale(df: pd.DataFrame) -> dict:
    nb_commandes = len(df)
    ca_total = df["ca_net"].sum()
    profit_total = df["profit_net"].sum()
    panier_moyen = df.loc[df["statut_commande"] == "Livrée", "chiffre_affaires"].mean()
    taux_annulation = (df["statut_commande"] == "Annulée").mean()
    taux_retour = (df["statut_commande"] == "Retournée").mean()
    return {
        "nb_commandes": nb_commandes,
        "ca_total": ca_total,
        "profit_net_total": profit_total,
        "panier_moyen": panier_moyen,
        "taux_annulation": taux_annulation,
        "taux_retour": taux_retour,
    }


# ---------------------------------------------------------------------
# 4.2 Analyse par catégorie
# ---------------------------------------------------------------------
def analyse_categorie(df: pd.DataFrame) -> dict:
    par_categorie = df.groupby("categorie").agg(
        ca_total=("ca_net", "sum"),
        marge_totale=("marge_brute", "sum"),
        profit_total=("profit_net", "sum"),
        nb_commandes=("id_commande", "count"),
        taux_retour=("indicateur_retour", "mean"),
    ).sort_values("ca_total", ascending=False)

    evolution_mensuelle = (
        df.groupby(["mois", "categorie"])["ca_net"].sum().unstack("categorie").fillna(0)
    )
    return {"par_categorie": par_categorie, "evolution_mensuelle": evolution_mensuelle}


# ---------------------------------------------------------------------
# 4.3 Analyse géographique
# ---------------------------------------------------------------------
def analyse_geographique(df: pd.DataFrame) -> dict:
    par_ville = df.groupby("ville").agg(
        ca_total=("ca_net", "sum"),
        profit_total=("profit_net", "sum"),
        taux_annulation=("indicateur_annulation", "mean"),
        nb_commandes=("id_commande", "count"),
    ).sort_values("ca_total", ascending=False)

    ca_mensuel_ville = df.groupby(["mois", "ville"])["ca_net"].sum().unstack("ville").fillna(0)
    croissance_mensuelle = (
        ca_mensuel_ville.pct_change().fillna(0).iloc[-1].sort_values(ascending=False)
    )

    return {
        "par_ville": par_ville,
        "ca_mensuel_ville": ca_mensuel_ville,
        "croissance_dernier_mois": croissance_mensuelle,
    }


# ---------------------------------------------------------------------
# 4.4 Analyse marketing
# ---------------------------------------------------------------------
def analyse_marketing(df: pd.DataFrame) -> dict:
    par_canal = df.groupby("canal_marketing").agg(
        ca_total=("ca_net", "sum"),
        cout_marketing_total=("cout_marketing", "sum"),
        nb_commandes=("id_commande", "count"),
    )
    par_canal["roi"] = (
        par_canal["ca_total"] - par_canal["cout_marketing_total"]
    ) / par_canal["cout_marketing_total"]

    # Taux de rétention par canal d'ACQUISITION : parmi les clients dont la
    # toute première commande provient de ce canal, quelle part repasse
    # commande (peu importe le canal utilisé ensuite) ? Plus discriminant
    # qu'un taux de rétention calculé au niveau des commandes.
    premiere_commande = df.sort_values("date_commande").groupby("id_client").first()
    retention_client = df.groupby("id_client")["nombre_commandes_par_client"].first() > 1
    premiere_commande["est_recurrent"] = premiere_commande.index.map(retention_client)
    taux_retention = premiere_commande.groupby("canal_marketing")["est_recurrent"].mean()
    par_canal["taux_retention_acquisition"] = taux_retention
    par_canal = par_canal.sort_values("roi", ascending=False)
    return {"par_canal": par_canal}


# ---------------------------------------------------------------------
# 4.5 Analyse clients
# ---------------------------------------------------------------------
def analyse_clients(df: pd.DataFrame) -> dict:
    nb_clients_total = df["id_client"].nunique()
    par_client = df.groupby("id_client").agg(
        nb_commandes=("id_commande", "count"),
        valeur_vie_client=("ca_net", "sum"),
    ).sort_values("valeur_vie_client", ascending=False)

    pct_clients_recurrents = (par_client["nb_commandes"] > 1).mean()

    # Analyse Pareto 80/20 : quelle part des clients génère 80% du CA
    par_client_sorted = par_client.sort_values("valeur_vie_client", ascending=False).copy()
    par_client_sorted["ca_cumule_pct"] = (
        par_client_sorted["valeur_vie_client"].cumsum() / par_client_sorted["valeur_vie_client"].sum()
    )
    nb_clients_80pct = (par_client_sorted["ca_cumule_pct"] <= 0.80).sum() + 1
    part_clients_pour_80pct_ca = nb_clients_80pct / len(par_client_sorted)

    top_10_clients = par_client.head(10)

    # Segmentation simple par quartiles de valeur vie client
    par_client["segment"] = pd.qcut(
        par_client["valeur_vie_client"].rank(method="first"),
        q=4,
        labels=["Occasionnels", "Réguliers", "Fidèles", "VIP"],
    )
    segmentation = par_client.groupby("segment", observed=True).agg(
        nb_clients=("valeur_vie_client", "count"),
        ca_moyen=("valeur_vie_client", "mean"),
        commandes_moyennes=("nb_commandes", "mean"),
    )

    return {
        "nb_clients_total": nb_clients_total,
        "pct_clients_recurrents": pct_clients_recurrents,
        "part_clients_pour_80pct_ca": part_clients_pour_80pct_ca,
        "nb_clients_80pct": nb_clients_80pct,
        "top_10_clients": top_10_clients,
        "segmentation": segmentation,
        "par_client": par_client,
    }


def run_all(df: pd.DataFrame) -> dict:
    return {
        "performance_globale": performance_globale(df),
        "categorie": analyse_categorie(df),
        "geographique": analyse_geographique(df),
        "marketing": analyse_marketing(df),
        "clients": analyse_clients(df),
    }
