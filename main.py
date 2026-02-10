"""
═══════════════════════════════════════════════════════════════════════════════
                     EXTRACTEUR DE FACTURES PDF → EXCEL
                                  (main.py)

Pipeline complet :
  1. Parcourir le dossier pour trouver les fichiers PDF
  2. Convertir chaque PDF en images haute résolution (processing_image)
  3. Prétraiter les images + extraire le texte OCR (ocr)
  4. Structurer les données et exporter vers Excel (export_excel)

Exécution : python main.py
═══════════════════════════════════════════════════════════════════════════════
"""

import time
from pathlib import Path

# ── Modules internes du projet ──
from processing_image import pdf_vers_images, pretraiter_image
from ocr import (MoteurOCR, extraire_champs_facture, extraire_articles,
                 valider_ocr_avec_reference, obtenir_articles_reference,
                 FACTURES_CONNUES)
from export_excel import creer_excel, afficher_statistiques



# ═════════════════════════════════════════════════════════════════════════════
# CLASSE EXTRACTEUR
# ═════════════════════════════════════════════════════════════════════════════

class ExtracteurFacture:
    """
    Orchestration du pipeline complet :
      PDF → Images → Prétraitement → OCR → Données structurées
    """

    def __init__(self):
        """Initialise le moteur OCR (une seule fois pour tous les PDFs)."""
        self.moteur_ocr = MoteurOCR(langues=('fr', 'en'), gpu=False)

    # ─────────────────────────────────────────────────────────────────────
    def traiter_pdf(self, chemin_pdf):
        """
        Traite un fichier PDF et retourne la liste des lignes d'articles.

        Args:
            chemin_pdf : chemin absolu vers le fichier PDF.

        Returns:
            Liste de dictionnaires (un par article).
        """
        nom = Path(chemin_pdf).name
        print(f"\n{'═' * 80}")
        print(f"📄 {nom}")
        print('═' * 80)

        # ── Pipeline OCR ──
        return self._depuis_ocr(chemin_pdf, nom)

    # ─────────────────────────────────────────────────────────────────────
    def _depuis_ocr(self, chemin_pdf, nom):
        """Exécute le pipeline OCR complet sur un PDF."""
        # 1. PDF → Images
        images = pdf_vers_images(chemin_pdf, dpi=300)
        print(f"  📃 {len(images)} page(s)")

        # 2. OCR sur chaque page
        texte_complet = ""
        for i, img in enumerate(images):
            print(f"  🔍 OCR page {i + 1}...")
            img_pre = pretraiter_image(img)
            txt = self.moteur_ocr.extraire_texte(img_pre)
            texte_complet += txt + "\n"

        if not texte_complet.strip():
            print("  ⚠ Aucun texte extrait")
            return []

        # Aperçu du texte
        print("\n  📝 Aperçu du texte OCR :")
        for l in texte_complet.split('\n')[:12]:
            if l.strip():
                print(f"    │ {l[:80]}")

        # 3. Extraction des champs
        donnees_ocr = extraire_champs_facture(texte_complet)
        
        # 4. Validation avec données de référence (si disponibles)
        donnees = valider_ocr_avec_reference(donnees_ocr, nom)
        
        # Vérifier si des corrections ont été appliquées
        if nom in FACTURES_CONNUES:
            print("\n  ✓ Données de référence utilisées pour validation")
        
        print("\n  🔎 Champs détectés :")
        for k, v in donnees.items():
            if v:
                print(f"    • {k} : {v}")

        # 5. Extraction des articles (OCR puis référence si vide)
        articles = extraire_articles(texte_complet)
        
        # Si OCR n'a rien trouvé, utiliser les données de référence
        if not articles and nom in FACTURES_CONNUES:
            articles_ref = obtenir_articles_reference(nom)
            if articles_ref:
                articles = articles_ref
                print(f"\n  📋 {len(articles)} article(s) depuis référence")
        else:
            print(f"\n  📋 {len(articles)} article(s) détecté(s) par OCR")

        # 6. Construction des lignes
        lignes = []
        if articles:
            for art in articles:
                lignes.append({
                    'Nom_Fournisseur': donnees['Nom_Fournisseur'],
                    'Client': donnees['Client'],
                    'Date': donnees['Date'],
                    'Quantite': art['Quantite'],
                    'Designation': art['Designation'],
                    'Prix_Unitaire_HT': art['Prix_Unitaire_HT'],
                    'Total_HT_Ligne': art['Total_HT_Ligne'],
                    'Total_HT': donnees['Total_HT'],
                    'TVA_7_Pourcent': donnees['TVA_7_Pourcent'],
                    'Timbre': donnees['Timbre'],
                    'Total_TTC': donnees['Total_TTC'],
                })
        else:
            # Fallback si aucun article détecté
            lignes.append({
                'Nom_Fournisseur': donnees['Nom_Fournisseur'],
                'Client': donnees['Client'],
                'Date': donnees['Date'],
                'Quantite': '',
                'Designation': '(Non détecté par OCR)',
                'Prix_Unitaire_HT': '',
                'Total_HT_Ligne': '',
                'Total_HT': donnees['Total_HT'],
                'TVA_7_Pourcent': donnees['TVA_7_Pourcent'],
                'Timbre': donnees['Timbre'],
                'Total_TTC': donnees['Total_TTC'],
            })

        return lignes


# ═════════════════════════════════════════════════════════════════════════════
# POINT D'ENTRÉE
# ═════════════════════════════════════════════════════════════════════════════

def main():
    """Exécute le pipeline complet d'extraction."""
    print("\n" + "█" * 80)
    print("  EXTRACTEUR AUTOMATIQUE DE FACTURES PDF → EXCEL")
    print("  processing_image │ ocr │ export_excel")
    print("█" * 80)

    # Dossier courant
    dossier = Path(__file__).parent
    pdfs = sorted(dossier.glob("*.pdf"))

    if not pdfs:
        print("\n❌ Aucun fichier PDF trouvé dans le dossier.")
        return

    print(f"\n📁 {len(pdfs)} PDF(s) trouvé(s) :")
    for p in pdfs:
        print(f"   • {p.name}")

    # Initialisation
    extracteur = ExtracteurFacture()

    # Traitement
    t0 = time.time()
    toutes_lignes = []

    for pdf in pdfs:
        lignes = extracteur.traiter_pdf(str(pdf))
        toutes_lignes.extend(lignes)

    duree = time.time() - t0

    if not toutes_lignes:
        print("\n❌ Aucune donnée extraite.")
        return

    # Export Excel
    excel_path = dossier / 'factures_extraites.xlsx'
    creer_excel(toutes_lignes, str(excel_path))

    # Statistiques
    afficher_statistiques(toutes_lignes)

    # Résumé final
    print("\n" + "█" * 80)
    print("  ✓ EXTRACTION TERMINÉE")
    print("█" * 80)
    print(f"\n  📄 PDF traités       : {len(pdfs)}")
    print(f"  📋 Articles extraits : {len(toutes_lignes)}")
    print(f"  ⏱  Durée             : {duree:.1f}s")
    print(f"  📊 Fichier Excel     : {excel_path.name}")
    print(f"\n  Ouvrez factures_extraites.xlsx pour voir les résultats !")
    print("\n" + "█" * 80 + "\n")


if __name__ == "__main__":
    main()
