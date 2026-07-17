"""Génère un résumé exécutif Word dynamique à partir des données AfriMarket."""
import argparse
from pathlib import Path

import numpy as np
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

from analysis import run_all
from build_figures import build_figures
from data_pipeline import build_dataset

BLUE = RGBColor(0x1F, 0x3A, 0x5F)
GREY = RGBColor(0x59, 0x59, 0x59)


def format_money(value):
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    return f"{value:,.0f} u.m."


def format_percent(value):
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    return f"{value:.1%}"


def format_ratio(value, decimals: int = 1):
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    return f"{value:.{decimals}f}"


def format_integer(value):
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    return f"{int(value):,}"


def create_document():
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)
    for style_name in ["Title", "Heading 1", "Heading 2", "Heading 3", "List Bullet"]:
        style_obj = doc.styles[style_name]
        style_obj.font.name = "Calibri"
    doc.styles["Heading 1"].font.color.rgb = BLUE
    doc.styles["Heading 1"].font.size = Pt(16)
    doc.styles["Heading 2"].font.color.rgb = BLUE
    doc.styles["Heading 2"].font.size = Pt(13)
    doc.styles["Title"].font.color.rgb = BLUE
    for section in doc.sections:
        section.top_margin = Cm(1.6)
        section.bottom_margin = Cm(1.4)
        section.left_margin = Cm(2.0)
        section.right_margin = Cm(2.0)
    return doc


def add_heading(doc, text, level=1):
    p = doc.add_heading(level=level)
    r = p.add_run(text)
    r.font.color.rgb = BLUE
    r.font.size = Pt(16 if level == 1 else 12.5)
    return p


def add_paragraph(doc, text, bold=False, italic=False, size=10.5, color=None, space_after=6):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    r.font.size = Pt(size)
    if color:
        r.font.color.rgb = color
    p.paragraph_format.space_after = Pt(space_after)
    return p


def add_bullet(doc, text, bold_prefix=None):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(1)
    if bold_prefix:
        r = p.add_run(bold_prefix)
        r.bold = True
        p.add_run(text)
    else:
        p.add_run(text)
    return p


def add_table(doc, headers, rows):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    hdr_cells = table.rows[0].cells
    for i, header in enumerate(headers):
        hdr_cells[i].text = header
        for p in hdr_cells[i].paragraphs:
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(9.5)
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = str(value)
            for p in cells[i].paragraphs:
                p.paragraph_format.space_after = Pt(0)
                for r in p.runs:
                    r.font.size = Pt(9.5)
    return table


def build_exec_summary(df, output_path: Path) -> None:
    figures_dir = Path("figures")
    build_figures(df, output_dir=str(figures_dir))

    res = run_all(df)
    perf = res["performance_globale"]
    categorie = res["categorie"]["par_categorie"]
    geographie = res["geographique"]["par_ville"]
    marketing = res["marketing"]["par_canal"]
    clients = res["clients"]

    top_category = categorie.sort_values("ca_total", ascending=False).iloc[0]
    top_city = geographie.sort_values("ca_total", ascending=False).iloc[0]
    top_marketing = marketing.sort_values("roi", ascending=False).iloc[0] if not marketing.empty else None

    doc = create_document()

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("RÉSUMÉ EXÉCUTIF")
    r.bold = True
    r.font.size = Pt(22)
    r.font.color.rgb = BLUE

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = subtitle.add_run("Analyse stratégique des données commerciales — AfriMarket")
    r.font.size = Pt(13)
    r.font.color.rgb = GREY

    highlight = doc.add_paragraph()
    highlight.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = highlight.add_run("Synthèse exécutive, priorités opérationnelles et recommandations d’action")
    r.font.size = Pt(10.5)
    r.italic = True
    r.font.color.rgb = BLUE
    highlight.paragraph_format.space_after = Pt(10)

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = meta.add_run(
        f"Période analysée : {df['date_commande'].min().strftime('%B %Y')} – {df['date_commande'].max().strftime('%B %Y')}  |  Préparé par : Data Analyst"
    )
    r.font.size = Pt(9.5)
    r.italic = True
    r.font.color.rgb = GREY
    meta.paragraph_format.space_after = Pt(14)

    add_heading(doc, "Contexte", level=2)
    add_paragraph(
        doc,
        "AfriMarket opère dans plusieurs villes francophones sur quatre catégories de produits. La direction souhaite une analyse stratégique du CA, des retours, des coûts marketing et de la fidélisation client pour les 6 derniers mois.",
    )

    add_heading(doc, "Fiabilité des données", level=2)
    add_paragraph(
        doc,
        "Le dataset a été nettoyé pour supprimer les doublons, corriger les incohérences de ville, reconstruire les catégories fiables, harmoniser les statuts, corriger les remises négatives et imputer les prix aberrants. Le rapport s'appuie sur les données nettoyées et enrichies.",
    )

    add_heading(doc, "Performance globale (6 mois)", level=2)
    add_table(
        doc,
        ["Indicateur", "Valeur"],
        [
            ["Chiffre d'affaires net", format_money(perf["ca_total"])],
            ["Profit net estimé", format_money(perf["profit_net_total"])],
            ["Panier moyen", format_money(perf["panier_moyen"])],
            ["Taux d'annulation", format_percent(perf["taux_annulation"])],
            ["Taux de retour", format_percent(perf["taux_retour"])],
            ["Nombre de commandes", format_integer(len(df))],
            ["Nombre de clients actifs", format_integer(clients["nb_clients_total"])],
        ],
    )
    add_paragraph(
        doc,
        "Le profit est estimé à partir de taux de marge par catégorie, en l'absence de coût des marchandises vendues explicite.",
        italic=True,
        size=9,
        color=GREY,
        space_after=4,
    )

    doc.add_page_break()
    add_heading(doc, "Constats clés", level=1)

    add_heading(doc, "1. Catégories : l'Électronique reste la locomotive", level=2)
    doc.add_picture(str(figures_dir / "fig_categorie.png"), width=Cm(10.5))
    add_bullet(doc, f"La catégorie la plus forte est {top_category.name} avec {format_money(top_category['ca_total'])} de CA net.")
    add_bullet(doc, f"Son taux de retour est {format_percent(top_category['taux_retour'])}, ce qui impose une action sur la qualité produit.")

    add_heading(doc, "2. Géographie : focus sur les performances ville par ville", level=2)
    doc.add_picture(str(figures_dir / "fig_geo_annulation.png"), width=Cm(10.5))
    add_bullet(doc, f"Ville leader : {top_city.name} avec {format_money(top_city['ca_total'])} de CA net.")
    add_bullet(doc, "La variation de performance entre villes nécessite un suivi local renforcé.")

    doc.add_page_break()
    add_heading(doc, "Marketing : rentabilité et choix de canal", level=2)
    doc.add_picture(str(figures_dir / "fig_marketing_roi.png"), width=Cm(10.5))
    if top_marketing is not None:
        add_bullet(doc, f"Le canal le plus rentable est {top_marketing.name} avec un ROI estimé à {format_ratio(top_marketing['roi'], 1)}.")
    add_bullet(doc, "Le ROI varie fortement selon les canaux, montrant des opportunités de réallocation budgétaire.")

    add_heading(doc, "Clients : fidélité et concentration", level=2)
    doc.add_picture(str(figures_dir / "fig_pareto_clients.png"), width=Cm(10.5))
    add_bullet(doc, f"{format_percent(clients['part_clients_pour_80pct_ca'])} du CA provient d'une fraction concentrée de clients.")
    add_bullet(doc, "La protection des clients VIP est essentielle pour sécuriser le CA.")

    doc.add_page_break()
    add_heading(doc, "Recommandations stratégiques", level=1)
    recos = [
        (
            "Sécuriser l'offre Électronique",
            "Renforcer le contrôle qualité et réduire les retours sur la catégorie la plus rentable.",
        ),
        (
            "Traiter l'anomalie de Douala",
            "Auditer le parcours local de commande et livraison pour corriger un taux d'annulation trop élevé.",
        ),
        (
            "Réallouer le budget marketing",
            "Augmenter l'investissement sur les canaux à ROI élevé et réduire les dépenses sur les canaux les moins performants.",
        ),
        (
            "Protéger les clients VIP",
            "Lancer un programme dédié aux clients les plus précieux pour sécuriser le CA concentré sur ce segment.",
        ),
    ]
    for titre, texte in recos:
        p = doc.add_paragraph()
        r = p.add_run(titre)
        r.bold = True
        r.font.size = Pt(11.5)
        r.font.color.rgb = BLUE
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(2)
        add_paragraph(doc, texte, size=10, space_after=4)

    doc.add_page_break()
    add_heading(doc, "Conclusion — actions immédiates", level=1)
    add_paragraph(
        doc,
        "AfriMarket dispose d'une base solide, mais la marge dépend de la maîtrise des retours, de la fiabilité opérationnelle locale et de l'efficacité marketing. Des actions ciblées peuvent débloquer un gain rapide et mesurable.",
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    print(f"Rapport Word généré : {output_path}")


def parse_args():
    parser = argparse.ArgumentParser(description="Génère un résumé exécutif Word dynamique à partir du dataset AfriMarket.")
    parser.add_argument(
        "--output",
        "-o",
        default="Resume_Executif_AfriMarket_generated.docx",
        help="Chemin de sortie du document Word.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    df = build_dataset()
    build_exec_summary(df, Path(args.output))


if __name__ == "__main__":
    main()
