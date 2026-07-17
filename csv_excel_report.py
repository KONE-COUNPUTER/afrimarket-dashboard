"""Génère un rapport Excel de statistiques descriptives à partir d'un fichier CSV.

Usage:
    python csv_excel_report.py input.csv --output rapport.xlsx

Le rapport Excel contient plusieurs feuilles :
- Summary : statistiques globales et métadonnées
- Numeric_Stats : résumé des variables numériques
- Categorical_Stats : fréquences des variables catégorielles
- Missing_Values : compte des valeurs manquantes
- Sample_Data : aperçu des premières lignes
- Correlation : matrice de corrélation pour les variables numériques
"""

import argparse
import os
import sys
from datetime import datetime

import pandas as pd


def load_csv(path: str) -> pd.DataFrame:
    """Charge un fichier CSV en DataFrame pandas."""
    return pd.read_csv(path, low_memory=False)


def numeric_statistics(df: pd.DataFrame) -> pd.DataFrame:
    """Calcule des statistiques descriptives pour les colonnes numériques."""
    numeric = df.select_dtypes(include=["number"])
    if numeric.empty:
        return pd.DataFrame()
    stats = numeric.describe().T
    stats["missing"] = numeric.isna().sum()
    stats["unique"] = numeric.nunique(dropna=True)
    stats["skewness"] = numeric.skew(numeric_only=True)
    stats["kurtosis"] = numeric.kurtosis(numeric_only=True)
    return stats[
        ["count", "missing", "unique", "mean", "std", "min", "25%", "50%", "75%", "max", "skewness", "kurtosis"]
    ]


def categorical_statistics(df: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    """Calcule des fréquences pour les colonnes non numériques."""
    categorical = df.select_dtypes(include=["string", "category", "bool"])
    if categorical.empty:
        return pd.DataFrame()

    result = []
    for col in categorical.columns:
        counts = categorical[col].value_counts(dropna=False).head(top_n)
        pct = counts / len(df) * 100
        frame = pd.DataFrame(
            {
                "column": col,
                "value": counts.index.astype(str),
                "count": counts.values,
                "percent": pct.values,
            }
        )
        result.append(frame)

    return pd.concat(result, ignore_index=True) if result else pd.DataFrame()


def missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """Retourne le compte et le pourcentage de valeurs manquantes par colonne."""
    missing = df.isna().sum()
    missing_pct = missing / len(df) * 100
    result = pd.DataFrame({"missing_count": missing, "missing_percent": missing_pct})
    return result.sort_values("missing_count", ascending=False)


def correlation_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """Calcule la matrice de corrélation pour les colonnes numériques."""
    numeric = df.select_dtypes(include=["number"])
    if numeric.empty:
        return pd.DataFrame()
    return numeric.corr()


def build_summary(df: pd.DataFrame, file_path: str) -> pd.DataFrame:
    """Construit un DataFrame de récapitulatif global des données."""
    total_rows = len(df)
    total_columns = len(df.columns)
    types = df.dtypes.astype(str).value_counts().rename_axis("dtype").reset_index(name="count")

    summary = pd.DataFrame(
        [
            ["Source CSV", file_path],
            ["Date du rapport", datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
            ["Nombre de lignes", total_rows],
            ["Nombre de colonnes", total_columns],
            ["Colonnes numériques", len(df.select_dtypes(include=["number"]).columns)],
            ["Colonnes catégorielles / texte", len(df.select_dtypes(include=["string", "category", "bool"]).columns)],
            ["Colonnes avec valeurs manquantes", (df.isna().any()).sum()],
            ["Total de valeurs manquantes", int(df.isna().sum().sum())],
            ["Pourcentage de lignes avec au moins une valeur manquante", f"{df.isna().any(axis=1).mean():.2%}"],
        ],
        columns=["Métrique", "Valeur"],
    )

    type_summary = types.copy()
    type_summary.columns = ["Type de données", "Nombre de colonnes"]
    type_summary = type_summary.reset_index(drop=True)

    type_summary_sheet = type_summary
    type_summary_sheet.index.name = None

    return summary, type_summary_sheet


def write_dashboard_sheet(
    workbook,
    df: pd.DataFrame,
    summary: pd.DataFrame,
    numeric_stats: pd.DataFrame,
    missing: pd.DataFrame,
    categorical_stats: pd.DataFrame,
) -> None:
    """Ajoute une feuille Dashboard avec un aperçu et des graphiques intégrés."""
    worksheet = workbook.add_worksheet("Dashboard")

    title_format = workbook.add_format({"bold": True, "font_size": 14})
    header_format = workbook.add_format({"bold": True, "bg_color": "#4F81BD", "font_color": "#FFFFFF"})
    percent_format = workbook.add_format({"num_format": "0.00%"})
    integer_format = workbook.add_format({"num_format": "#,##0"})
    text_format = workbook.add_format({"text_wrap": True})

    worksheet.set_column("A:A", 32)
    worksheet.set_column("B:B", 18)
    worksheet.set_column("C:C", 18)
    worksheet.set_column("D:D", 18)
    worksheet.set_column("F:F", 18)
    worksheet.set_column("G:G", 18)

    worksheet.write("A1", "Dashboard des statistiques", title_format)
    worksheet.write("A3", "Métrique", header_format)
    worksheet.write("B3", "Valeur", header_format)

    for row, record in enumerate(summary.itertuples(index=False), start=3):
        worksheet.write(row, 0, record[0], text_format)
        worksheet.write(row, 1, record[1], text_format)

    chart_start = 3
    if not numeric_stats.empty:
        worksheet.write("A12", "Moyenne des variables numériques", header_format)
        worksheet.write("A13", "Variable", header_format)
        worksheet.write("B13", "Moyenne", header_format)
        for row, (name, values) in enumerate(numeric_stats["mean"].items(), start=13):
            worksheet.write(row, 0, name)
            worksheet.write(row, 1, values, integer_format)

        numeric_chart = workbook.add_chart({"type": "column"})
        numeric_chart.add_series(
            {
                "name": "Moyenne",
                "categories": ["Dashboard", 13, 0, 12 + len(numeric_stats), 0],
                "values": ["Dashboard", 13, 1, 12 + len(numeric_stats), 1],
                "fill": {"color": "#4F81BD"},
            }
        )
        numeric_chart.set_title({"name": "Moyenne des variables numériques"})
        numeric_chart.set_x_axis({"name": "Variable"})
        numeric_chart.set_y_axis({"name": "Valeur moyenne"})
        worksheet.insert_chart("D13", numeric_chart, {"x_scale": 1.2, "y_scale": 1.2})
        chart_start = max(chart_start, 13 + len(numeric_stats) + 3)

    if not missing.empty:
        missing_top = missing.head(12).reset_index()
        worksheet.write(chart_start, 0, "Top colonnes avec valeurs manquantes", header_format)
        worksheet.write(chart_start + 1, 0, "Colonne", header_format)
        worksheet.write(chart_start + 1, 1, "Valeurs manquantes", header_format)
        for row, record in enumerate(missing_top.itertuples(index=False), start=chart_start + 2):
            worksheet.write(row, 0, record[0])
            worksheet.write(row, 1, record[1], integer_format)

        missing_chart = workbook.add_chart({"type": "column"})
        missing_chart.add_series(
            {
                "name": "Valeurs manquantes",
                "categories": ["Dashboard", chart_start + 2, 0, chart_start + 1 + len(missing_top), 0],
                "values": ["Dashboard", chart_start + 2, 1, chart_start + 1 + len(missing_top), 1],
                "fill": {"color": "#C0504D"},
            }
        )
        missing_chart.set_title({"name": "Valeurs manquantes par colonne"})
        missing_chart.set_x_axis({"name": "Colonne"})
        missing_chart.set_y_axis({"name": "Nombre de valeurs manquantes"})
        worksheet.insert_chart(chart_start, 3, missing_chart, {"x_scale": 1.2, "y_scale": 1.2})
        chart_start = max(chart_start, chart_start + len(missing_top) + 4)

    if not categorical_stats.empty:
        first_cat = categorical_stats["column"].iloc[0]
        top_categories = categorical_stats[categorical_stats["column"] == first_cat].head(8)
        start_row = chart_start + 3
        worksheet.write(start_row, 0, f"Top modalités pour {first_cat}", header_format)
        worksheet.write(start_row + 1, 0, "Modèle", header_format)
        worksheet.write(start_row + 1, 1, "Count", header_format)
        for row, record in enumerate(top_categories.itertuples(index=False), start=start_row + 2):
            worksheet.write(row, 0, record[1])
            worksheet.write(row, 1, record[2], integer_format)

        pie_chart = workbook.add_chart({"type": "pie"})
        pie_chart.add_series(
            {
                "name": f"Répartition {first_cat}",
                "categories": ["Dashboard", start_row + 2, 0, start_row + 1 + len(top_categories), 0],
                "values": ["Dashboard", start_row + 2, 1, start_row + 1 + len(top_categories), 1],
            }
        )
        pie_chart.set_title({"name": f"Top {first_cat}"})
        worksheet.insert_chart(start_row + 1, 3, pie_chart, {"x_scale": 1.2, "y_scale": 1.2})


def write_dashboard_sheet_v2(
    workbook,
    df: pd.DataFrame,
    numeric_stats: pd.DataFrame,
    categorical_stats: pd.DataFrame,
) -> None:
    """Ajoute une seconde feuille Dashboard avec top 5 numériques et 3 variables catégorielles."""
    worksheet = workbook.add_worksheet("Dashboard_2")

    title_format = workbook.add_format({"bold": True, "font_size": 14})
    header_format = workbook.add_format({"bold": True, "bg_color": "#4F81BD", "font_color": "#FFFFFF"})
    integer_format = workbook.add_format({"num_format": "#,##0"})
    text_format = workbook.add_format({"text_wrap": True})

    worksheet.set_column("A:A", 32)
    worksheet.set_column("B:B", 22)
    worksheet.set_column("C:C", 22)
    worksheet.set_column("D:D", 22)
    worksheet.set_column("F:F", 22)
    worksheet.set_column("G:G", 22)

    worksheet.write("A1", "Dashboard complémentaire", title_format)
    worksheet.write("A3", "Analyse des 5 variables numériques les plus marquantes", header_format)

    if not numeric_stats.empty:
        top5_numeric = numeric_stats.copy()
        if "mean" in top5_numeric.columns:
            top5_numeric = top5_numeric.assign(mean_abs=top5_numeric["mean"].abs())
            top5_numeric = top5_numeric.sort_values("mean_abs", ascending=False).head(5)
        else:
            top5_numeric = top5_numeric.head(5)

        worksheet.write("A4", "Variable", header_format)
        worksheet.write("B4", "Moyenne", header_format)
        for row, (name, values) in enumerate(top5_numeric["mean"].items(), start=4):
            worksheet.write(row, 0, name)
            worksheet.write(row, 1, values, integer_format)

        top5_chart = workbook.add_chart({"type": "column"})
        top5_chart.add_series(
            {
                "name": "Moyenne",
                "categories": ["Dashboard_2", 4, 0, 3 + len(top5_numeric), 0],
                "values": ["Dashboard_2", 4, 1, 3 + len(top5_numeric), 1],
                "fill": {"color": "#5B9BD5"},
            }
        )
        top5_chart.set_title({"name": "Top 5 des variables numériques par moyenne"})
        top5_chart.set_x_axis({"name": "Variable"})
        top5_chart.set_y_axis({"name": "Moyenne"})
        worksheet.insert_chart("D4", top5_chart, {"x_scale": 1.2, "y_scale": 1.2})

    start_row = 4 + len(top5_numeric) + 4
    if not categorical_stats.empty:
        cats = categorical_stats["column"].unique()[:3]
        for idx, col_name in enumerate(cats):
            top_values = categorical_stats[categorical_stats["column"] == col_name].head(6).reset_index(drop=True)
            section_row = start_row + idx * 12
            worksheet.write(section_row, 0, f"Top modalités pour {col_name}", header_format)
            worksheet.write(section_row + 1, 0, "Modalité", header_format)
            worksheet.write(section_row + 1, 1, "Count", header_format)
            for row, record in enumerate(top_values.itertuples(index=False), start=section_row + 2):
                worksheet.write(row, 0, record[1])
                worksheet.write(row, 1, record[2], integer_format)

            cat_chart = workbook.add_chart({"type": "column"})
            cat_chart.add_series(
                {
                    "name": col_name,
                    "categories": ["Dashboard_2", section_row + 2, 0, section_row + 1 + len(top_values), 0],
                    "values": ["Dashboard_2", section_row + 2, 1, section_row + 1 + len(top_values), 1],
                }
            )
            cat_chart.set_title({"name": f"Top modalités - {col_name}"})
            cat_chart.set_x_axis({"name": "Modalité"})
            cat_chart.set_y_axis({"name": "Count"})
            chart_col = 3 if idx % 2 == 0 else 6
            worksheet.insert_chart(section_row + 1, chart_col, cat_chart, {"x_scale": 1.1, "y_scale": 1.1})


def write_excel_report(
    df: pd.DataFrame,
    output_path: str,
    csv_path: str,
    sample_size: int = 10,
    top_n_categories: int = 10,
) -> None:
    """Écrit un rapport Excel contenant les analyses descriptives."""
    numeric_stats = numeric_statistics(df)
    categorical_stats = categorical_statistics(df, top_n=top_n_categories)
    missing = missing_values(df)
    correlation = correlation_matrix(df)
    summary, dtype_summary = build_summary(df, csv_path)
    sample_data = df.head(sample_size)

    engine = "xlsxwriter"
    with pd.ExcelWriter(output_path, engine=engine) as writer:
        summary.to_excel(writer, sheet_name="Summary", index=False)
        dtype_summary.to_excel(writer, sheet_name="Summary", startrow=len(summary) + 3, index=False)
        numeric_stats.to_excel(writer, sheet_name="Numeric_Stats")
        categorical_stats.to_excel(writer, sheet_name="Categorical_Stats", index=False)
        missing.to_excel(writer, sheet_name="Missing_Values")
        correlation.to_excel(writer, sheet_name="Correlation")
        sample_data.to_excel(writer, sheet_name="Sample_Data", index=False)

        workbook = writer.book
        write_dashboard_sheet(workbook, df, summary, numeric_stats, missing, categorical_stats)
        write_dashboard_sheet_v2(workbook, df, numeric_stats, categorical_stats)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Génère un rapport Excel de statistiques descriptives à partir d'un fichier CSV."
    )
    parser.add_argument("csv_file", help="Chemin vers le fichier CSV à analyser.")
    parser.add_argument(
        "--output",
        "-o",
        default="rapport_statistiques.xlsx",
        help="Chemin de sortie du rapport Excel (par défaut rapport_statistiques.xlsx).",
    )
    parser.add_argument(
        "--sample-size",
        type=int,
        default=10,
        help="Nombre de lignes à inclure dans la feuille Sample_Data.",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=10,
        help="Nombre de modalités à afficher par colonne catégorielle.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    csv_path = args.csv_file
    if not os.path.exists(csv_path):
        print(f"Erreur : le fichier CSV n'existe pas : {csv_path}", file=sys.stderr)
        return 1

    print(f"Chargement de {csv_path}...")
    df = load_csv(csv_path)
    print(f"{len(df)} lignes et {len(df.columns)} colonnes chargées.")

    output_path = args.output
    write_excel_report(
        df,
        output_path,
        csv_path=csv_path,
        sample_size=args.sample_size,
        top_n_categories=args.top_n,
    )

    print(f"Rapport Excel généré : {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
