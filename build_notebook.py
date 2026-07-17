"""Construit le notebook Jupyter final à partir de cellules markdown/code."""
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

def md(text):
    cells.append(nbf.v4.new_markdown_cell(text))

def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip("\n")))

# ======================================================================
md("""\
# AfriMarket — Analyse stratégique des données commerciales

**Data Analyst :** Analyse réalisée pour la Direction Générale
**Période couverte :** Juillet 2025 — Décembre 2025 (6 mois d'activité)
**Objectif :** produire une analyse fiable et actionnable pour éclairer les décisions
business de la direction, à partir d'un dataset brut contenant des incohérences,
doublons, erreurs de saisie et valeurs aberrantes.

## Sommaire
1. Audit & compréhension des données
2. Data Cleaning
3. Feature Engineering
4. Analyses (performance globale, catégories, géographie, marketing, clients)
5. Conclusion & recommandations stratégiques
""")

code("""\
# --- Imports & configuration ---
import warnings
warnings.filterwarnings("ignore")

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
import plotly.express as px

sns.set_theme(style="whitegrid", palette="deep")
plt.rcParams["figure.dpi"] = 110
pd.set_option("display.max_columns", None)
pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

RAW_FILE = "afrimarket_dataset_senior.csv"
""")

# ======================================================================
md("""\
## 1. Audit & compréhension des données

On commence par charger le fichier brut **tel que livré**, sans aucune correction,
afin d'objectiver précisément les problèmes de qualité avant de décider comment
les traiter.
""")

code("""\
df_raw = pd.read_csv(RAW_FILE)
print(f"Dimensions : {df_raw.shape[0]} lignes x {df_raw.shape[1]} colonnes")
df_raw.head()
""")

code("""\
# Structure et types de données
df_raw.info()
""")

code("""\
# Valeurs manquantes explicites (NaN)
df_raw.isnull().sum()
""")

md("""\
Aucun `NaN` explicite n'est présent. Cela ne signifie pas que les données sont
propres : le dataset contient des valeurs *aberrantes* qui jouent le rôle de
valeurs manquantes déguisées (voir ci-dessous), et qui sont bien plus difficiles
à repérer qu'un simple `NaN`.
""")

code("""\
# Doublons exacts
print(f"Lignes strictement dupliquées : {df_raw.duplicated().sum()}")
df_raw[df_raw.duplicated(keep=False)].sort_values("id_commande").head(4)
""")

code("""\
# Incohérences catégorielles : villes
print("Villes uniques :", df_raw['ville'].nunique())
df_raw['ville'].value_counts()
""")

md("""\
> **Problème détecté :** `Kinshassa` (605 lignes) est une faute d'orthographe de
> `Kinshasa`. Les deux libellés désignent la même ville et doivent être fusionnés.
""")

code("""\
# Incohérences catégorielles : catégories de produit
print("Catégories uniques :", df_raw['categorie'].nunique())
df_raw['categorie'].value_counts()
""")

code("""\
# La valeur "electronique" (minuscule, sans accent) est-elle vraiment
# de l'électronique ? On vérifie via le préfixe du nom de produit,
# qui est un champ fiable (ex: "Produit_Mode_9" -> catégorie Mode).
suspect = df_raw[df_raw['categorie'] == 'electronique']
suspect['nom_produit'].str.extract(r'Produit_([A-Za-zÀ-ÿ]+)_')[0].value_counts()
""")

md("""\
> **Problème critique détecté :** la valeur `"electronique"` n'est **pas** une
> simple variante de casse d'`"Électronique"` : elle touche des produits des
> **4 catégories** indifféremment (606 lignes). C'est une valeur corrompue /
> un bug de saisie généralisé. Le nom du produit, lui, est fiable à 100% et
> sera utilisé comme source de vérité pour reconstruire la catégorie.
""")

code("""\
# Statuts de commande : cohérence de casse
df_raw['statut_commande'].value_counts()
""")

md("`\"retournée\"` est en minuscule alors que `\"Livrée\"` et `\"Annulée\"` sont capitalisés : simple incohérence de casse à corriger.")

code("""\
# Valeurs numériques aberrantes
num_cols = ['prix_unitaire', 'quantite', 'remise', 'cout_livraison', 'cout_marketing']
df_raw[num_cols].describe()
""")

code("""\
print(f"Prix unitaire négatif  : {(df_raw.prix_unitaire < 0).sum()} lignes")
print(f"Quantité == 0          : {(df_raw.quantite == 0).sum()} lignes")
print(f"Remise négative        : {(df_raw.remise < 0).sum()} lignes")
""")

code("""\
# Les prix négatifs suivent-ils un pattern exploitable ?
df_raw.loc[df_raw.prix_unitaire < 0, 'prix_unitaire'].value_counts().head(5)
""")

md("""\
> **Prix négatifs :** 610 des 632 valeurs négatives valent exactement **-50.00**
> (une valeur "sentinelle" d'erreur système), sans rapport avec le prix réel des
> produits (qui va de ~25 pour la Beauté à ~400 pour l'Électronique). Ce n'est
> donc pas une simple inversion de signe : ces valeurs doivent être traitées
> comme manquantes puis imputées par la médiane de la vraie catégorie du produit.
""")

code("""\
# Les remises négatives suivent-elles un pattern exploitable ?
df_raw.loc[df_raw.remise < 0, 'remise'].describe()
""")

md("""\
> **Remises négatives :** à l'inverse, les 614 remises négatives valent **toutes
> exactement -0.10**, avec un écart-type quasi nul. C'est la signature typique
> d'une **simple erreur de signe** sur une remise de 10%, parfaitement cohérente
> avec la plage normale des remises (0% à 30%). On peut donc corriger en prenant
> la valeur absolue, sans perte d'information.
""")

code("""\
# Les quantités nulles sont-elles liées aux commandes annulées (logique métier
# possible) ou sont-elles des erreurs de saisie généralisées ?
pd.crosstab(df_raw['quantite'] == 0, df_raw['statut_commande'], normalize='columns')
""")

md("""\
> **Quantités nulles :** la proportion de quantité=0 est quasi identique quel
> que soit le statut de la commande (~6% partout). Ce n'est donc **pas**
> expliqué par les annulations : il s'agit d'erreurs de saisie généralisées.
> Une commande de 0 article n'a pas de sens économique : ces lignes seront
> supprimées.
""")

md("""\
### Résumé d'audit

| Problème | Ampleur | Décision de traitement |
|---|---|---|
| Doublons exacts | 100 lignes | Suppression |
| Ville mal orthographiée (`Kinshassa`) | 605 lignes | Correction du libellé |
| Catégorie corrompue (`electronique`) | 606 lignes | Reconstruction depuis le nom produit |
| Casse incohérente des statuts | 826 lignes | Harmonisation |
| Remises négatives (erreur de signe) | 614 lignes | Valeur absolue |
| Prix négatifs (valeur sentinelle -50) | 632 lignes | Imputation par médiane de catégorie |
| Quantités nulles | 608 lignes | Suppression |

Ces règles sont implémentées de façon centralisée et testée dans le module
`data_pipeline.py`, utilisé à la fois par ce notebook et par le dashboard
Streamlit, afin de garantir une seule source de vérité pour le nettoyage.
""")

# ======================================================================
md("""\
## 2. Data Cleaning

On applique maintenant les règles de nettoyage identifiées ci-dessus pour
produire `df_clean`.
""")

code("""\
from data_pipeline import clean

df_clean = clean(df_raw)

print(f"Avant nettoyage : {df_raw.shape[0]} lignes")
print(f"Après nettoyage : {df_clean.shape[0]} lignes  "
      f"({df_raw.shape[0] - df_clean.shape[0]} lignes supprimées)")
""")

code("""\
# Vérification post-nettoyage : plus aucune incohérence
print("Villes :", sorted(df_clean['ville'].unique()))
print("Catégories :", sorted(df_clean['categorie'].unique()))
print("Statuts :", sorted(df_clean['statut_commande'].unique()))
print("Prix min :", df_clean['prix_unitaire'].min())
print("Remise min :", df_clean['remise'].min())
print("Quantité min :", df_clean['quantite'].min())
""")

# ======================================================================
md("""\
## 3. Feature Engineering

### Hypothèse business documentée
Le dataset ne fournit pas le coût des marchandises vendues (COGS), indispensable
pour calculer une marge réelle. On applique donc des **taux de marge brute par
catégorie basés sur des repères sectoriels usuels de l'e-commerce** (marge plus
faible sur l'électronique, plus élevée sur la mode/beauté). *Ces taux devront
être validés/affinés avec la Finance dès que le coût réel des produits sera
disponible.*

| Catégorie | Taux de marge brute assumé |
|---|---|
| Électronique | 18% |
| Mode | 45% |
| Beauté | 50% |
| Maison | 30% |

### Variables créées
- `chiffre_affaires` : prix x quantité x (1 - remise)
- `ca_net` : chiffre d'affaires reconnu uniquement sur les commandes **Livrées**
  (une commande annulée/retournée ne génère pas de revenu final)
- `indicateur_retour`, `indicateur_annulation`
- `marge_brute`, `profit_net` (marge brute - coûts logistique et marketing)
- `mois`
- `nombre_commandes_par_client`
- `valeur_vie_client` (CLV simplifiée = somme du CA net par client)
""")

code("""\
from data_pipeline import engineer_features

df_clean = engineer_features(df_clean)
df_clean[["chiffre_affaires", "ca_net", "marge_brute", "profit_net",
          "mois", "nombre_commandes_par_client", "valeur_vie_client"]].head()
""")

# ======================================================================
md("## 4. Analyses demandées par la direction")

md("### 4.1 Performance globale")

code("""\
from analysis import performance_globale

perf = performance_globale(df_clean)
for cle, valeur in perf.items():
    if isinstance(valeur, float) and valeur < 1:
        print(f"{cle:22s} : {valeur:.2%}")
    else:
        print(f"{cle:22s} : {valeur:,.2f}")
""")

code("""\
fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))

sns.histplot(df_clean.loc[df_clean.statut_commande == "Livrée", "chiffre_affaires"],
             bins=40, kde=True, ax=axes[0], color="#4C72B0")
axes[0].set_title("Distribution du panier moyen (commandes livrées)")
axes[0].set_xlabel("Chiffre d'affaires par commande")

statuts = df_clean["statut_commande"].value_counts(normalize=True) * 100
sns.barplot(x=statuts.index, y=statuts.values, ax=axes[1], palette="deep")
axes[1].set_title("Répartition des commandes par statut (%)")
axes[1].set_ylabel("% des commandes")
for i, v in enumerate(statuts.values):
    axes[1].text(i, v + 0.5, f"{v:.1f}%", ha="center")

plt.tight_layout()
plt.show()
""")

md("### 4.2 Analyse par catégorie")

code("""\
from analysis import analyse_categorie

cat_res = analyse_categorie(df_clean)
cat_res["par_categorie"]
""")

code("""\
fig, axes = plt.subplots(1, 3, figsize=(16, 4.5))

data = cat_res["par_categorie"].reset_index()
sns.barplot(data=data, x="categorie", y="ca_total", ax=axes[0], palette="deep")
axes[0].set_title("CA net par catégorie")
axes[0].set_ylabel("CA net (unité monétaire)")

sns.barplot(data=data, x="categorie", y="profit_total", ax=axes[1], palette="deep")
axes[1].set_title("Profit net estimé par catégorie")

sns.barplot(data=data, x="categorie", y="taux_retour", ax=axes[2], palette="rocket")
axes[2].set_title("Taux de retour par catégorie")
axes[2].yaxis.set_major_formatter(mticker.PercentFormatter(xmax=1))

plt.tight_layout()
plt.show()
""")

code("""\
# Évolution mensuelle du CA par catégorie
cat_res["evolution_mensuelle"].plot(figsize=(11, 5), marker="o")
plt.title("Évolution mensuelle du CA net par catégorie")
plt.ylabel("CA net")
plt.xlabel("Mois")
plt.legend(title="Catégorie")
plt.tight_layout()
plt.show()
""")

code("""\
# Heatmap : taux de retour croisé catégorie x ville
pivot_retour = df_clean.pivot_table(
    index="categorie", columns="ville", values="indicateur_retour", aggfunc="mean"
)
plt.figure(figsize=(10, 4.5))
sns.heatmap(pivot_retour, annot=True, fmt=".0%", cmap="Reds")
plt.title("Taux de retour par catégorie x ville")
plt.tight_layout()
plt.show()
""")

md("""\
**Question stratégique — quelle catégorie prioriser ou optimiser ?**
Voir section Conclusion & recommandations pour l'analyse complète.
""")

md("### 4.3 Analyse géographique")

code("""\
from analysis import analyse_geographique

geo_res = analyse_geographique(df_clean)
geo_res["par_ville"]
""")

code("""\
fig, axes = plt.subplots(1, 2, figsize=(14, 4.5))

data = geo_res["par_ville"].reset_index()
sns.barplot(data=data, y="ville", x="ca_total", ax=axes[0], palette="deep")
axes[0].set_title("CA net par ville")

sns.barplot(data=data, y="ville", x="taux_annulation", ax=axes[1], palette="rocket")
axes[1].set_title("Taux d'annulation par ville")
axes[1].xaxis.set_major_formatter(mticker.PercentFormatter(xmax=1))

plt.tight_layout()
plt.show()
""")

code("""\
# Croissance du CA net entre le dernier mois et le mois précédent, par ville
geo_res["croissance_dernier_mois"].plot(kind="bar", figsize=(9, 4.5), color="#4C72B0")
plt.title("Croissance du CA net (dernier mois vs mois précédent) par ville")
plt.ylabel("Croissance (%)")
plt.gca().yaxis.set_major_formatter(mticker.PercentFormatter(xmax=1))
plt.axhline(0, color="black", linewidth=0.8)
plt.tight_layout()
plt.show()
""")

md("""\
> **Signal opérationnel fort :** Douala affiche un taux d'annulation de **12,9%**,
> contre 0 à 0,3% dans toutes les autres villes. Ce n'est pas une variation
> normale — cela mérite une investigation opérationnelle immédiate (paiement,
> livraison, fraude locale...).

**Question stratégique — où investir davantage ?** Voir Conclusion & recommandations.
""")

md("### 4.4 Analyse marketing")

code("""\
from analysis import analyse_marketing

mkt_res = analyse_marketing(df_clean)
mkt_res["par_canal"]
""")

code("""\
fig = px.bar(
    mkt_res["par_canal"].reset_index(),
    x="canal_marketing", y="roi", color="canal_marketing",
    title="ROI par canal marketing — ROI = (Revenus - Coût marketing) / Coût marketing",
    labels={"roi": "ROI", "canal_marketing": "Canal"},
    text_auto=".1f",
)
fig.update_layout(showlegend=False)
fig.show()
""")

code("""\
fig, ax1 = plt.subplots(figsize=(10, 5))
data = mkt_res["par_canal"].reset_index()

x = np.arange(len(data))
width = 0.35
ax1.bar(x - width/2, data["ca_total"], width, label="CA net généré", color="#4C72B0")
ax1.bar(x + width/2, data["cout_marketing_total"], width, label="Coût marketing", color="#DD8452")
ax1.set_xticks(x)
ax1.set_xticklabels(data["canal_marketing"])
ax1.set_ylabel("Montant")
ax1.set_title("CA net généré vs coût marketing, par canal")
ax1.legend()
plt.tight_layout()
plt.show()
""")

md("**Question stratégique — quel canal mérite plus de budget ? lequel réduire ?** Voir Conclusion & recommandations.")

md("### 4.5 Analyse clients")

code("""\
from analysis import analyse_clients

cli_res = analyse_clients(df_clean)
print(f"Nombre total de clients        : {cli_res['nb_clients_total']}")
print(f"% de clients récurrents        : {cli_res['pct_clients_recurrents']:.1%}")
print(f"Part des clients générant 80% du CA : {cli_res['part_clients_pour_80pct_ca']:.1%} "
      f"({cli_res['nb_clients_80pct']} clients)")
""")

code("""\
cli_res["top_10_clients"]
""")

code("""\
cli_res["segmentation"]
""")

code("""\
# Courbe de Pareto (règle des 80/20)
par_client_sorted = cli_res["par_client"].sort_values("valeur_vie_client", ascending=False).reset_index()
par_client_sorted["ca_cumule_pct"] = (
    par_client_sorted["valeur_vie_client"].cumsum() / par_client_sorted["valeur_vie_client"].sum() * 100
)
par_client_sorted["client_rank_pct"] = (par_client_sorted.index + 1) / len(par_client_sorted) * 100

fig, ax = plt.subplots(figsize=(9, 5))
ax.plot(par_client_sorted["client_rank_pct"], par_client_sorted["ca_cumule_pct"],
        color="#4C72B0", linewidth=2)
ax.axhline(80, color="red", linestyle="--", linewidth=1, label="80% du CA")
ax.axvline(cli_res["part_clients_pour_80pct_ca"] * 100, color="red", linestyle="--", linewidth=1)
ax.set_xlabel("% des clients (triés par valeur décroissante)")
ax.set_ylabel("% du CA net cumulé")
ax.set_title("Analyse Pareto (80/20) de la valeur client")
ax.legend()
plt.tight_layout()
plt.show()
""")

code("""\
segmentation = cli_res["segmentation"]
plt.figure(figsize=(8, 5))
sns.barplot(x=segmentation.index, y=segmentation["nb_clients"], palette="deep")
plt.title("Nombre de clients par segment (quartiles de valeur vie client)")
plt.ylabel("Nombre de clients")
plt.tight_layout()
plt.show()
""")

md("**Question stratégique — comment améliorer la rétention ?** Voir Conclusion & recommandations.")

# ======================================================================
md("""\
## 5. Conclusion & recommandations stratégiques

*(Le détail complet des 5 recommandations et de la conclusion business figure
dans le résumé exécutif fourni séparément — `Resume_Executif_AfriMarket.docx` —
et dans le dashboard Streamlit interactif pour l'exploration en libre-service.)*

**En synthèse :**
- L'Électronique domine le CA (71%) mais concentre aussi le taux de retour
  le plus élevé (15,3%) : c'est la catégorie à surveiller en priorité.
- Douala présente un taux d'annulation anormal (12,9%) qui doit être investigué
  opérationnellement sans attendre.
- Email est le canal le plus rentable de très loin (ROI ≈ 197) mais reste
  sous-exploité en volume ; Influenceur affiche le ROI le plus faible (≈ 18).
- 31% des clients génèrent 80% du chiffre d'affaires : la fidélisation de ce
  socle VIP est un levier de croissance prioritaire.
""")

nb["cells"] = cells
nbf.write(nb, "Analyse_AfriMarket.ipynb")
print("Notebook créé : Analyse_AfriMarket.ipynb")
