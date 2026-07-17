"""
Pipeline de nettoyage et de feature engineering pour le dataset AfriMarket.

Ce module est la source unique de vérité pour la préparation des données :
il est importé à la fois par le notebook d'analyse et par le dashboard
Streamlit, afin de garantir que les deux s'appuient exactement sur les
mêmes règles de nettoyage.
"""

import re
import numpy as np
import pandas as pd

RAW_FILE = "afrimarket_dataset_senior.csv"

# Hypothèse business documentée : le dataset ne fournit pas de coût des
# marchandises vendues (COGS). On applique donc des taux de marge brute
# différenciés par catégorie, basés sur des repères sectoriels usuels de
# l'e-commerce (l'électronique a des marges faibles, la mode/beauté des
# marges élevées). Ces taux doivent être validés/affinés par la Finance.
TAUX_MARGE_BRUTE = {
    "Électronique": 0.18,
    "Mode": 0.45,
    "Beauté": 0.50,
    "Maison": 0.30,
}

VILLE_CORRECTIONS = {
    "Kinshassa": "Kinshasa",
}

STATUT_CORRECTIONS = {
    "livrée": "Livrée",
    "retournée": "Retournée",
    "annulée": "Annulée",
}


def load_raw(path: str = RAW_FILE) -> pd.DataFrame:
    """Charge le dataset brut tel que fourni par la direction."""
    return pd.read_csv(path)


def _categorie_depuis_nom_produit(nom_produit: str) -> str:
    """Déduit la vraie catégorie à partir du nom du produit.

    Le champ `categorie` brut contient une valeur corrompue ("electronique",
    minuscule et sans accent) qui ne correspond PAS uniquement à des
    produits électroniques : elle apparaît sur des produits des 4
    catégories. Le nom du produit ("Produit_Mode_9", "Produit_Électronique_36"...)
    est en revanche fiable à 100% et sert donc de référence canonique.
    """
    match = re.match(r"Produit_([A-Za-zÀ-ÿ]+)_", nom_produit)
    if not match:
        return np.nan
    token = match.group(1)
    mapping = {
        "mode": "Mode",
        "électronique": "Électronique",
        "electronique": "Électronique",
        "beauté": "Beauté",
        "beaute": "Beauté",
        "maison": "Maison",
    }
    return mapping.get(token.lower(), token)


def clean(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Applique l'ensemble des règles de nettoyage et retourne df_clean.

    Règles appliquées (justifiées par l'audit exploratoire, voir notebook) :
    1. Suppression des doublons exacts (100 commandes dupliquées à l'identique).
    2. Villes mal orthographiées ("Kinshassa" -> "Kinshasa").
    3. Catégorie reconstruite depuis le nom du produit (corrige la valeur
       corrompue "electronique" qui touche les 4 catégories).
    4. Statuts de commande harmonisés en casse (Livrée / Retournée / Annulée).
    5. Remises négatives : 614 lignes ont une remise strictement égale à
       -0.10 (écart-type quasi nul), signature typique d'une simple erreur
       de signe -> on prend la valeur absolue plutôt que de supprimer la ligne.
    6. Prix négatifs : 610/632 valent exactement -50.00 (valeur sentinelle
       d'erreur, sans lien avec le prix réel du produit) -> on les traite
       comme manquants et on impute par la médiane de la catégorie réelle.
    7. Quantités nulles (608 lignes, ~6%) : ne sont pas corrélées à
       l'annulation de commande (répartition proportionnelle sur tous les
       statuts) -> ce sont des erreurs de saisie, on supprime ces lignes
       car aucune commande ne peut porter sur 0 article.
    8. Date de commande normalisée en type datetime.
    """
    df = df_raw.copy()

    # 1. Doublons exacts
    df = df.drop_duplicates()

    # 2. Villes
    df["ville"] = df["ville"].replace(VILLE_CORRECTIONS)

    # 3. Catégorie reconstruite depuis le nom du produit (source fiable)
    df["categorie"] = df["nom_produit"].apply(_categorie_depuis_nom_produit)

    # 4. Statuts de commande
    df["statut_commande"] = (
        df["statut_commande"].str.lower().map(STATUT_CORRECTIONS).fillna(df["statut_commande"])
    )

    # 5. Remises négatives : erreur de signe -> valeur absolue
    df["remise"] = df["remise"].abs()

    # 6. Prix aberrants (négatifs) -> imputation par médiane de la catégorie
    df.loc[df["prix_unitaire"] < 0, "prix_unitaire"] = np.nan
    df["prix_unitaire"] = df["prix_unitaire"].fillna(
        df.groupby("categorie")["prix_unitaire"].transform("median")
    )

    # 7. Quantités nulles -> commandes invalides, supprimées
    df = df[df["quantite"] > 0].copy()

    # 8. Dates
    df["date_commande"] = pd.to_datetime(df["date_commande"])

    df = df.reset_index(drop=True)
    return df


def engineer_features(df_clean: pd.DataFrame) -> pd.DataFrame:
    """Ajoute les variables métier demandées par la direction sur df_clean."""
    df = df_clean.copy()

    # Chiffre d'affaires brut de la ligne (avant remise appliquée sur le prix)
    df["chiffre_affaires"] = df["prix_unitaire"] * df["quantite"] * (1 - df["remise"])

    # Indicateurs de statut
    df["indicateur_retour"] = (df["statut_commande"] == "Retournée").astype(int)
    df["indicateur_annulation"] = (df["statut_commande"] == "Annulée").astype(int)

    # CA net reconnu : seules les commandes réellement livrées génèrent du
    # revenu final ; une commande annulée ou retournée ne doit pas être
    # comptée dans le CA business, mais ses coûts restent réels.
    df["ca_net"] = np.where(df["statut_commande"] == "Livrée", df["chiffre_affaires"], 0.0)

    # Marge brute et profit net estimés (voir hypothèse TAUX_MARGE_BRUTE)
    df["taux_marge_brute"] = df["categorie"].map(TAUX_MARGE_BRUTE)
    df["marge_brute"] = df["ca_net"] * df["taux_marge_brute"]
    df["profit_net"] = df["marge_brute"] - df["cout_livraison"] - df["cout_marketing"]

    # Temporalité
    df["mois"] = df["date_commande"].dt.to_period("M").astype(str)

    # Comportement client
    df["nombre_commandes_par_client"] = df.groupby("id_client")["id_commande"].transform("count")
    df["valeur_vie_client"] = df.groupby("id_client")["ca_net"].transform("sum")

    return df


def build_dataset(path: str = RAW_FILE) -> pd.DataFrame:
    """Pipeline complet : brut -> propre -> enrichi."""
    return engineer_features(clean(load_raw(path)))


if __name__ == "__main__":
    df_final = build_dataset()
    df_final.to_csv("afrimarket_dataset_clean.csv", index=False)
    print(f"df_clean généré : {df_final.shape[0]} lignes, {df_final.shape[1]} colonnes")
