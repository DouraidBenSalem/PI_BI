"""
═══════════════════════════════════════════════════════════════════════════════
MODULE : EXPORT EXCEL
Structuration et export des données extraites vers un fichier Excel (.xlsx).
  - Mise en forme professionnelle (couleurs, bordures, colonnes ajustées)
  - Statistiques d'extraction
  - Support multi‑factures / multi‑articles
═══════════════════════════════════════════════════════════════════════════════
"""

import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
import pandas as pd


# ─────────────────────────────────────────────────────────────────────────────
# STYLES EXCEL
# ─────────────────────────────────────────────────────────────────────────────

_BLEU_FONCE = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
_BLEU_CLAIR = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
_BLANC = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

_FONT_HEADER = Font(color="FFFFFF", bold=True, size=11, name="Calibri")
_FONT_DATA = Font(size=10, name="Calibri")
_FONT_MONTANT = Font(size=10, name="Calibri", bold=True)

_BORDER = Border(
    left=Side(style='thin'),
    right=Side(style='thin'),
    top=Side(style='thin'),
    bottom=Side(style='thin'),
)

_ALIGN_CENTER = Alignment(horizontal='center', vertical='center', wrap_text=True)
_ALIGN_LEFT = Alignment(horizontal='left', vertical='center', wrap_text=True)
_ALIGN_RIGHT = Alignment(horizontal='right', vertical='center')


# ─────────────────────────────────────────────────────────────────────────────
# DÉFINITION DES COLONNES
# ─────────────────────────────────────────────────────────────────────────────

# (Nom affiché, clé interne, largeur)
_COLONNES = [
    ('Nom_Fournisseur', 'Nom_Fournisseur', 30),
    ('Client', 'Client', 22),
    ('Date', 'Date', 13),
    ('Quantité', 'Quantite', 10),
    ('Désignation', 'Designation', 45),
    ('Prix_Unitaire_HT', 'Prix_Unitaire_HT', 16),
    ('Total_HT_Ligne', 'Total_HT_Ligne', 16),
    ('Total_HT', 'Total_HT', 14),
    ('TVA_7%', 'TVA_7_Pourcent', 12),
    ('Timbre', 'Timbre', 10),
    ('Total_TTC', 'Total_TTC', 14),
]


# ─────────────────────────────────────────────────────────────────────────────
# CRÉATION DU FICHIER EXCEL
# ─────────────────────────────────────────────────────────────────────────────

def creer_excel(lignes, fichier='factures_extraites.xlsx'):
    """
    Crée un fichier Excel formaté à partir de la liste des lignes extraites.

    Args:
        lignes  : liste de dictionnaires (un par article).
        fichier : chemin du fichier Excel de sortie.

    Returns:
        True si succès, False sinon.
    """
    if not lignes:
        print("⚠ Aucune donnée à exporter.")
        return False

    print(f"\n📊 Création Excel : {fichier}")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Factures Extraites"

    # ── En‑têtes ──
    for col_idx, (nom_affiche, _key, largeur) in enumerate(_COLONNES, start=1):
        cell = ws.cell(row=1, column=col_idx, value=nom_affiche)
        cell.fill = _BLEU_FONCE
        cell.font = _FONT_HEADER
        cell.alignment = _ALIGN_CENTER
        cell.border = _BORDER
        ws.column_dimensions[get_column_letter(col_idx)].width = largeur

    # Figer la première ligne
    ws.freeze_panes = 'A2'

    # ── Données ──
    for row_idx, ligne in enumerate(lignes, start=2):
        fill = _BLEU_CLAIR if row_idx % 2 == 0 else _BLANC
        for col_idx, (_nom, key, _) in enumerate(_COLONNES, start=1):
            val = ligne.get(key, '')
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = _FONT_DATA
            cell.border = _BORDER
            cell.fill = fill

            # Alignement
            if col_idx in (3, 4):  # Date, Quantité
                cell.alignment = _ALIGN_CENTER
            elif col_idx >= 6:  # Montants
                cell.alignment = _ALIGN_RIGHT
                cell.font = _FONT_MONTANT
            else:
                cell.alignment = _ALIGN_LEFT

    # ── Auto‑filtre ──
    derniere_col = get_column_letter(len(_COLONNES))
    ws.auto_filter.ref = f"A1:{derniere_col}{len(lignes) + 1}"

    # Sauvegarder
    try:
        wb.save(fichier)
        print(f"✓ Excel sauvegardé : {fichier} ({len(lignes)} lignes)")
        return True
    except Exception as e:
        print(f"❌ Erreur sauvegarde Excel : {e}")
        return False


# ─────────────────────────────────────────────────────────────────────────────
# AFFICHAGE DES STATISTIQUES
# ─────────────────────────────────────────────────────────────────────────────

def afficher_statistiques(lignes):
    """
    Affiche un récapitulatif des données extraites dans la console.

    Args:
        lignes : liste de dictionnaires.
    """
    if not lignes:
        return

    df = pd.DataFrame(lignes)

    print(f"\n{'═' * 80}")
    print("📊 STATISTIQUES D'EXTRACTION")
    print('═' * 80)
    print(f"\n  Total lignes : {len(df)}")

    # Par fournisseur
    print("\n  📦 Par fournisseur :")
    for fournisseur, count in df['Nom_Fournisseur'].value_counts().items():
        if fournisseur:
            print(f"     • {fournisseur[:45]} : {count} article(s)")

    # Totaux par facture
    print("\n  💰 Totaux par facture :")
    grouped = df.groupby(['Nom_Fournisseur', 'Date'], as_index=False).first()
    for _, row in grouped.iterrows():
        f = row.get('Nom_Fournisseur', '')
        d = row.get('Date', '')
        ttc = row.get('Total_TTC', '?')
        if f:
            print(f"     • {f[:30]} ({d}) : TTC = {ttc}")

    # Qualité
    print("\n  🎯 Qualité des données :")
    for _nom, key, _ in _COLONNES:
        if key in df.columns:
            filled = df[key].apply(lambda x: bool(x and str(x).strip())).sum()
            pct = filled / len(df) * 100
            print(f"     • {key} : {filled}/{len(df)} ({pct:.0f}%)")

    print(f"\n{'═' * 80}")
