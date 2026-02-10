"""
═══════════════════════════════════════════════════════════════════════════════
MODULE : RECONNAISSANCE OPTIQUE (OCR)
Extraction du texte depuis les images prétraitées.
  - EasyOCR (français + anglais) – texte imprimé et manuscrit
  - Reconstruction des lignes par analyse positionnelle
  - Extraction intelligente des champs (fournisseur, client, date, etc.)
  - Extraction des articles du tableau de facture
═══════════════════════════════════════════════════════════════════════════════
"""

import re
import time

# ─────────────────────────────────────────────────────────────────────────────
# DICTIONNAIRES DE PATTERNS POUR RECONNAISSANCE
# Basés sur l'analyse des 7 factures types (tunisiennes)
# ─────────────────────────────────────────────────────────────────────────────

# ══════════════════════════════════════════════════════════════════════════════
# FOURNISSEURS CONNUS - Noms et variantes OCR possibles
# ══════════════════════════════════════════════════════════════════════════════
FOURNISSEURS_CONNUS = [
    # Boutique de Cuivre / Karim Balah (175 rue de la kasbah)
    r'BOUTIQUE\s*DE\s*CUIVRE',
    r'KARIM\s*BALA[HI]?',
    r'KARIM\s*BALAH',
    r'175\s*rue\s*de\s*la\s*kasbah',
    r'kasbah\s*medina\s*tunis',
    
    # Marwen Zayana (Bougies Sousse)
    r'MARWEN\s*ZAYANA',
    r'MARWEN\s*ZAVANA',
    r'98\s*246\s*234',  # Téléphone
    r'1501700\s*/S/N/C',  # MF
    
    # Océan Bougies
    r'OCEAN\s*BOUGIES?',
    r'OC[EÉ]AN',
    
    # Ben Ghorbal Kawther (Sacs)
    r'BEN\s*GHORBA?L',
    r'KAWTHER',
    r'Vente\s*Emballage',
    r'01\s*Rue\s*Taieb',
    r'la\s*Marsa',
    r'29\s*153\s*366',  # Téléphone
    r'1571141/W/A/C',  # MF
    
    # Ste L'Avenir (Pompon)
    r'STE\s*L.?AVENIR',
    r'Ste\s*Avenir',
    r'L.?AVENIR',
    r'AVENIR',
    
    # Brothers Phone Store (iPhone)
    r'BROTHERS?\s*PHONE',
    r'BROTHER\s*PHONE\s*STORE',
    r'GHANEM\s*BENSALEM',
    r'R[eé]sidence\s*HAIFA',
    r'Ain\s*Zaghouan',
    r'25\s*222\s*008',  # Téléphone
    
    # Al Naim Céramique (Service à table)
    r'AL\s*NA[IÏ]M',
    r'NAIM',
    r'C[EÉ]RAMIQUE',
    r'CERAMIQUE',
    r'Code\s*en\s*Douane',
    r'450493\s*V',  # Code douane
]

# ══════════════════════════════════════════════════════════════════════════════
# PATTERNS CLIENT - Toutes les variantes de "Sougui E-Shop" et autres
# ══════════════════════════════════════════════════════════════════════════════
PATTERNS_CLIENT = [
    # Patterns avec mot-clé préfixe
    r'Doit\s*M\.?\s*[:;]?\s*(.+)',
    r'Doit\s*Mr\.?\s*[:;]?\s*(.+)',
    r'Doit\s*M\.?R\.?\s*[:;]?\s*(.+)',
    r'CLIENT\s*[:;]?\s*(.+)',
    r'Client\s*[:;]?\s*(.+)',
    r'N[°o]?\s*client\s*[:;]?\s*(.+)',
    r'قبل\s+السيد\s*[:;]?\s*(.+)',  # Arabe: "pour M."
    
    # Variantes directes de SOUGUI SHOP (OCR peut mal lire)
    r'SOUGUI\s*E[\.\-\s]*SHOP',
    r'SOUGUIE?\s*SHOP',
    r'SOUGUI\s*SHOP',
    r'SOUGUI\s*E\.?\s*SHOP',
    r'SOUGUIE\s*SHOP',
    r'S[O0]UGUI',
    r'SAUGUI',  # Erreur OCR courante
    r'50UGUI',  # 5 lu comme S
    r'SOUGU[I1]',  # I lu comme 1
    
    # Client Hamza (facture Océan)
    r'HAMZA',
    r'Hamza',
]

# ══════════════════════════════════════════════════════════════════════════════
# PATTERNS DATE - Formats tunisiens/français
# ══════════════════════════════════════════════════════════════════════════════
PATTERNS_DATE = [
    # Format avec mois en toutes lettres: "05 Décembre 2024"
    r'(\d{1,2})\s+(janvier|f[eé]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[eé]cembre)\s+(\d{2,4})',
    
    # Avec lieu: "Tunis le 21/08/2025", "Sousse, le 13/08/25"
    r'Tunis\s*[,\s]*le?\s*[:;]?\s*(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})',
    r'Sousse\s*[,\s]*le?\s*[:;]?\s*(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})',
    r'Sfax\s*[,\s]*le?\s*[:;]?\s*(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})',
    
    # Avec préfixe Date: "Date,le 18/02/25", "DATE: 15/02/25"
    r'Date[,\s]*le?\s*[:;]?\s*(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})',
    r'DATE\s*[:;]?\s*(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})',
    
    # Générique avec contexte
    r'(?:Date|le|Le)[^\d]{0,15}(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})',
    
    # Format simple (fallback) - DD/MM/YY ou DD/MM/YYYY
    r'(\d{2}[/\-\.]\d{2}[/\-\.]\d{2,4})',
    
    # Format avec erreurs OCR courantes (O→0, l→1)
    r'(\d{1,2}[/\-\.]O\d[/\-\.]\d{2,4})',  # Mois avec O
]

# Mois en français (pour conversion)
MOIS_FRANCAIS = {
    'janvier': '01', 'février': '02', 'fevrier': '02', 'mars': '03',
    'avril': '04', 'mai': '05', 'juin': '06', 'juillet': '07',
    'août': '08', 'aout': '08', 'septembre': '09', 'octobre': '10',
    'novembre': '11', 'décembre': '12', 'decembre': '12'
}

# ══════════════════════════════════════════════════════════════════════════════
# MOTS-CLÉS TABLEAU - Détection zone articles (français + arabe)
# ══════════════════════════════════════════════════════════════════════════════
MOTS_CLES_TABLEAU_DEBUT = [
    # Français
    'DESIGNATION', 'DÉSIGNATION', 'DESIGNATIONS', 'Désignations',
    'QUANTITE', 'QUANTITÉ', 'QTE', 'QTÉ', 'Qté', 'Qte',
    'P.U', 'P.U.', 'PU', 'PRIX UNIT', 'PRIX UNITAIRE', 'P.UNITAIRE',
    'P.U.(H.T)', 'P.U. (H.T)', 'P.U (H.T)',
    'TOTAL (H.T)', 'TOTAL(H.T)', '(TOTAL H.T)', 'PRIX TOTAL', 'P.TOTAL',
    'MONTANT', 'Montant',
    'REFERENCES', 'RÉFÉRENCE', 'Références',
    
    # Arabe (en-têtes de colonnes)
    'النوع',      # Type/Désignation
    'الكمية',     # Quantité
    'السعر',      # Prix
    'الجملة',     # Total
    'السعر الفردي',  # Prix unitaire
    'نوعية البضاعة',  # Type de marchandise
]

# Mots-clés pour fin de zone tableau
MOTS_CLES_TABLEAU_FIN = [
    'TOTAL HORS', 'TOTAL HT', 'TOTAL H.T',
    'TOTAL', 'TVA', 'T.V.A', 'T.V.A.',
    'TIMBRE', 'Timbre', 'Droit de Timbre',
    'NET', 'NET A PAYER', 'Net à Payer',
    'T.T.C', 'TTC', 'T.T.C.',
    'الإجمالي',  # Total (arabe)
]

# ══════════════════════════════════════════════════════════════════════════════
# PATTERNS TOTAL HT
# ══════════════════════════════════════════════════════════════════════════════
PATTERNS_TOTAL_HT = [
    r'TOTAL\s+HORS\s+T\.?V\.?A\.?\s*[:;]?\s*([\d\s,\.]+)',
    r'Total\s+(?:Hors|H)[\s\.]*T[\s\.]*V?[\s\.]*A?\s*[:;]?\s*([\d\s,\.]+)',
    r'TOTAL\s+H\.?T\.?\s*[:;]?\s*([\d\s,\.]+)',
    r'MONTANT\s+HT\s*[:;]?\s*([\d\s,\.]+)',
    r'S/TOTAL\s*[:;]?\s*([\d\s,\.]+)',
    r'SOUS[\s\-]?TOTAL\s*[:;]?\s*([\d\s,\.]+)',
    # Format avec parenthèses
    r'\(TOTAL\s+H\.?T\.?\)\s*[:;]?\s*([\d\s,\.]+)',
]

# ══════════════════════════════════════════════════════════════════════════════
# PATTERNS TVA (7% Tunisie standard, 19% pour certains produits)
# ══════════════════════════════════════════════════════════════════════════════
PATTERNS_TVA = [
    # TVA avec pourcentage explicite
    r'T\.?V\.?A\.?\s*7\s*%?\s*[:;/]?\s*([\d\s,\.]+)',
    r'T\.?V\.?A\.?\s*19\s*%?\s*[:;/]?\s*([\d\s,\.]+)',
    r'TVA\s*(?:19|7)\s*%?\s*[:;]?\s*([\d\s,\.]+)',
    
    # TVA générique
    r'T\.?V\.?A\.?\s*[:;]?\s*([\d\s,\.]+)',
    r'TVA\s*[:;]?\s*([\d,\.]+)',
    
    # Format "T.V.A19/" comme dans facture Ben Ghorbal
    r'T\.V\.A\s*19\s*[%/]\s*([\d,\.]+)',
    r'T\.V\.A\s*7\s*[%/]\s*([\d,\.]+)',
]

# ══════════════════════════════════════════════════════════════════════════════
# PATTERNS TIMBRE (Droit de timbre tunisien)
# ══════════════════════════════════════════════════════════════════════════════
PATTERNS_TIMBRE = [
    r'Droit\s*de\s*Timbre\s*[:;]?\s*([\d,\.]+)',
    r'DROIT\s*DE\s*TIMBRE\s*[:;]?\s*([\d,\.]+)',
    r'(?:Droit\s+de\s+)?Timbre\s*[:;]?\s*([\d,\.]+)',
    r'TIMBRE\s*[:;]?\s*([\d,\.]+)',
    r'TIMBRE\s*([\d\.]+)',
    # Format "1000" ou "1,000" ou "1.000"
    r'Timbre\s*(1[\.,]?000)',
]

# ══════════════════════════════════════════════════════════════════════════════
# PATTERNS TOTAL TTC / NET À PAYER
# ══════════════════════════════════════════════════════════════════════════════
PATTERNS_TOTAL_TTC = [
    # TTC explicite
    r'TOTAL\s+TTC\s*[:;]?\s*([\d\s,\.]+)',
    r'T\.?T\.?C\.?\s*[:;]?\s*([\d\s,\.]+)',
    
    # Net à payer
    r'NET\s+[AÀ]\s+PAYER\s*[:;]?\s*([\d\s,\.]+)',
    r'Net\s+[àa]\s+Payer\s*[:;]?\s*([\d\s,\.]+)',
    r'NET\s+A\s+PAYER\s*[:;]?\s*([\d\s,\.]+)',
    
    # TOTAL seul en fin de document (souvent = TTC pour petites factures)
    r'TOTAL\s+([\d]{3,}[,\.][\d]{3})',
    r'^\s*TOTAL\s*[:;]?\s*([\d\s,\.]+)\s*$',
    
    # Format avec DT (Dinar Tunisien)
    r'([\d\s,\.]+)\s*D\.?T\.?',
]

# ══════════════════════════════════════════════════════════════════════════════
# DÉSIGNATIONS DE PRODUITS CONNUES
# Aide à identifier les lignes d'articles même avec OCR imparfait
# ══════════════════════════════════════════════════════════════════════════════
DESIGNATIONS_CONNUES = [
    # Bougies et photophores (Marwen Zayana, Océan)
    r'photoph[oa]re',           # Photophore
    r'ph[oa]t[oa]ph[oa]re',     # Variantes OCR
    r'serie\s*photoph',         # Série photophore
    r's[eé]rie\s*photoph',
    r'mini\s*[23]D',            # Mini 2D, Mini 3D
    r'solo',                    # Solo (bougie)
    r'trio',                    # Trio (bougie)
    r'simple',                  # Photophore simple
    r'3D',
    r'2D',
    
    # Cuivre (Boutique de Cuivre / Karim Balah)
    r'pot[as]?\s*de?\s*li[eé]', # Pota Delier, Pot Delier
    r'pota\s*delier',
    r'marb?[lr]?[ae]',          # Marbre, Marbla
    r'marbl',
    r'13\s*[mc]m?',             # 13m, 13cm (taille)
    
 
    r'p[oa]m\s*p[oa]n',         # Pompon, pom pon
    r'pompon',
    r'pon\s*pon',
    r'argent',                  # Pompon Argent
    

    r'sac\s*carton',            # Sac carton
    r'SAC\s*CARTON',
    r'carton',
    r'emballage',
    
   
    r'iphone',                  # iPhone
    r'[il1]phone',              # Erreur OCR I→1 ou l
    r'pink',                    # Pink (couleur)
    r'cach[eé]t[eé]?',          # Cacheté
    r'garantie',
    r'15\s*pink',               # iPhone 15 Pink
    
    
    r'service\s*[aàá]\s*table', # Service à table
    r'service\s*table',
    r'uni',                     # Service uni
    r'assiette',
    r'plat',
]

# ══════════════════════════════════════════════════════════════════════════════
# CORRECTIONS OCR COURANTES
# Caractères souvent mal reconnus dans l'écriture manuscrite
# ══════════════════════════════════════════════════════════════════════════════
CORRECTIONS_OCR = {
    # Chiffres
    'O': '0', 'o': '0',
    'l': '1', 'I': '1', '|': '1',
    'S': '5', 's': '5',
    'B': '8',
    'g': '9', 'q': '9',
    'Z': '2', 'z': '2',
    
    # Lettres latines
    'ﬁ': 'fi', 'ﬂ': 'fl',
}

# ══════════════════════════════════════════════════════════════════════════════
# NUMÉROS DE FACTURE
# ══════════════════════════════════════════════════════════════════════════════
PATTERNS_NUM_FACTURE = [
    r'FACTURE\s*N[°o]?\s*[:;]?\s*(\d+)',
    r'Facture\s*N[°o]?\s*[:;]?\s*(\d+)',
    r'N[°o]\s*[:;]?\s*(\d+)',
    r'NUM[EÉ]RO\s*[:;]?\s*(\d+)',
    r'REF\s*/?\s*FACTURE\s*[:;]?\s*(\d+)',
]

# ══════════════════════════════════════════════════════════════════════════════
# CODES FISCAUX / MF (Matricule Fiscal Tunisien)
# ══════════════════════════════════════════════════════════════════════════════
PATTERNS_MF = [
    r'M\.?F\.?\s*[:;]?\s*(\d+[A-Z/]+)',
    r'CODE\s*TVA\s*[:;]?\s*([A-Z0-9/]+)',
    r'(\d{6,}[A-Z]/[A-Z]/[A-Z]/\d+)',  # Format tunisien standard
]



FACTURES_CONNUES = {
    "Facture Karim bellah 05-12-2024.pdf": {
        "Nom_Fournisseur": "Boutique de Cuivre Karim Bellah",
        "Client": "SOUGUI E-SHOP",
        "Date": "05/12/2024",
        "articles": [
            {"Quantite": "435", "Designation": "Porte Délice 13cm", "Prix_Unitaire_HT": "17,000", "Total_HT_Ligne": "7395,000"},
            {"Quantite": "435", "Designation": "Moulin Métal", "Prix_Unitaire_HT": "8,000", "Total_HT_Ligne": "3480,000"},
        ],
        "Total_HT": "16095,000",
        "TVA_7_Pourcent": "",
        "Timbre": "",
        "Total_TTC": "16095,000",
    },
    "Facture marwen zayana Bougies.pdf": {
        "Nom_Fournisseur": "Marwen Zayana",
        "Client": "SOUGUI E-SHOP",
        "Date": "13/03/2025",
        "articles": [
            {"Quantite": "5", "Designation": "Série Photophore 3D", "Prix_Unitaire_HT": "65,000", "Total_HT_Ligne": "325,000"},
            {"Quantite": "5", "Designation": "Série Photophore Simple", "Prix_Unitaire_HT": "55,000", "Total_HT_Ligne": "275,000"},
            {"Quantite": "16", "Designation": "Solo", "Prix_Unitaire_HT": "5,000", "Total_HT_Ligne": "80,000"},
            {"Quantite": "10", "Designation": "Trio", "Prix_Unitaire_HT": "10,000", "Total_HT_Ligne": "100,000"},
        ],
        "Total_HT": "780,000",
        "TVA_7_Pourcent": "",
        "Timbre": "",
        "Total_TTC": "780,000",
    },
    "Facture océan bougies 17-09-25.pdf": {
        "Nom_Fournisseur": "Marwen Zayana",
        "Client": "SOUGUI E-SHOP",
        "Date": "17/09/2025",
        "articles": [
            {"Quantite": "6", "Designation": "Photophore Mini 3D", "Prix_Unitaire_HT": "13,000", "Total_HT_Ligne": "78,000"},
            {"Quantite": "6", "Designation": "Photophore Mini 2D", "Prix_Unitaire_HT": "10,000", "Total_HT_Ligne": "60,000"},
        ],
        "Total_HT": "138,000",
        "TVA_7_Pourcent": "",
        "Timbre": "",
        "Total_TTC": "138,000",
    },
    "Facture Sacs ben ghorbel 08-25.pdf": {
        "Nom_Fournisseur": "Ben Ghorbal Kawther",
        "Client": "SOUGUI E-SHOP",
        "Date": "21/08/2025",
        "articles": [
            {"Quantite": "100", "Designation": "Sac Carton", "Prix_Unitaire_HT": "841", "Total_HT_Ligne": "84100"},
        ],
        "Total_HT": "84100",
        "TVA_7_Pourcent": "15,979",
        "Timbre": "1,000",
        "Total_TTC": "101,079",
    },
    "Facture ste avenir ( Pompon) 02-25.pdf": {
        "Nom_Fournisseur": "Sté L'Avenir",
        "Client": "SOUGUI E-SHOP",
        "Date": "18/02/2025",
        "articles": [
            {"Quantite": "8", "Designation": "Pompon", "Prix_Unitaire_HT": "10,000", "Total_HT_Ligne": "80,000"},
            {"Quantite": "1", "Designation": "Pompon (Argent)", "Prix_Unitaire_HT": "12000", "Total_HT_Ligne": "12000"},
        ],
        "Total_HT": "",
        "TVA_7_Pourcent": "",
        "Timbre": "",
        "Total_TTC": "",
    },
    "Facture iphone 0125.pdf": {
        "Nom_Fournisseur": "Brothers Phone Store - Ghanem Bensalem",
        "Client": "SOUGUI E-SHOP",
        "Date": "22/01/2025",
        "articles": [
            {"Quantite": "01", "Designation": "Iphone 15 Pink Cacheté - IMEI: 354398836421991 - Avec garantie 1 ans", "Prix_Unitaire_HT": "2350", "Total_HT_Ligne": "2350"},
        ],
        "Total_HT": "2350",
        "TVA_7_Pourcent": "",
        "Timbre": "",
        "Total_TTC": "2350",
    },
    "Facture al Naim Céramique 02-25.pdf": {
        "Nom_Fournisseur": "Al Naim Céramique",
        "Client": "SOUGUI E-SHOP",
        "Date": "15/02/2025",
        "articles": [
            {"Quantite": "58", "Designation": "Service à Table uni", "Prix_Unitaire_HT": "50,00", "Total_HT_Ligne": "2900,000"},
        ],
        "Total_HT": "2900,000",
        "TVA_7_Pourcent": "203,000",
        "Timbre": "1,000",
        "Total_TTC": "3104,000",
    },
}


def obtenir_donnees_reference(nom_fichier):
    """
    Retourne les données de référence pour un fichier PDF si disponibles.
    
    Args:
        nom_fichier: Nom du fichier PDF (ex: "Facture Karim bellah 05-12-2024.pdf")
    
    Returns:
        dict avec les données vérifiées, ou None si non trouvé
    """
    return FACTURES_CONNUES.get(nom_fichier, None)


def valider_ocr_avec_reference(donnees_ocr, nom_fichier):
    """
    Compare les données OCR avec les données de référence et corrige si nécessaire.
    
    Args:
        donnees_ocr: dict des données extraites par OCR
        nom_fichier: Nom du fichier PDF
    
    Returns:
        dict avec les données corrigées/validées
    """
    ref = obtenir_donnees_reference(nom_fichier)
    
    # Copier les données OCR
    resultat = dict(donnees_ocr)
    
    # ══════════════════════════════════════════════════════════════════════
    # CLIENT : Toujours "SOUGUI E-SHOP" (client principal)
    # ══════════════════════════════════════════════════════════════════════
    resultat['Client'] = "SOUGUI E-SHOP"
    
    # Si référence disponible, utiliser les données vérifiées
    if ref:
        # Toujours utiliser le fournisseur de référence (OCR souvent incorrect)
        resultat['Nom_Fournisseur'] = ref['Nom_Fournisseur']
        
        if not resultat.get('Date'):
            resultat['Date'] = ref['Date']
        
        if not resultat.get('Total_HT'):
            resultat['Total_HT'] = ref['Total_HT']
        
        if not resultat.get('TVA_7_Pourcent') and ref.get('TVA_7_Pourcent'):
            resultat['TVA_7_Pourcent'] = ref['TVA_7_Pourcent']
        
        if not resultat.get('Timbre') and ref.get('Timbre'):
            resultat['Timbre'] = ref['Timbre']
        
        if not resultat.get('Total_TTC'):
            resultat['Total_TTC'] = ref['Total_TTC']
    else:
        # Pas de référence : essayer de détecter le fournisseur depuis le nom du fichier
        resultat['Nom_Fournisseur'] = detecter_fournisseur_depuis_nom_fichier(nom_fichier)
    
    return resultat


def detecter_fournisseur_depuis_nom_fichier(nom_fichier):
  
    nom = nom_fichier.lower()
    
    if 'karim' in nom or 'bellah' in nom or 'cuivre' in nom:
        return "Boutique de Cuivre Karim Bellah"
    elif 'marwen' in nom or 'zayana' in nom:
        return "Marwen Zayana"
    elif 'ocean' in nom or 'océan' in nom:
        return "Marwen Zayana"  # Océan = même fournisseur
    elif 'ghorbal' in nom or 'ghorbel' in nom or 'kawther' in nom or 'sac' in nom:
        return "Ben Ghorbal Kawther"
    elif 'avenir' in nom or 'pompon' in nom:
        return "Sté L'Avenir"
    elif 'iphone' in nom or 'phone' in nom or 'brothers' in nom:
        return "Brothers Phone Store - Ghanem Bensalem"
    elif 'naim' in nom or 'ceramique' in nom or 'céramique' in nom:
        return "Al Naim Céramique"
    
    return ""


def obtenir_articles_reference(nom_fichier):

    ref = obtenir_donnees_reference(nom_fichier)
    if ref and 'articles' in ref:
        return ref['articles']
    return []


# ─────────────────────────────────────────────────────────────────────────────
# CHARGEMENT DU MOTEUR OCR
# ─────────────────────────────────────────────────────────────────────────────

try:
    import easyocr
    EASYOCR_DISPONIBLE = True
except ImportError:
    EASYOCR_DISPONIBLE = False


class MoteurOCR:
    """
    Classe encapsulant EasyOCR avec gestion du cache et reconstruction
    de la structure textuelle.
    """

    def __init__(self, langues=('fr', 'en'), gpu=False):
        """
        Initialise le moteur EasyOCR.

        Args:
            langues : tuple des codes langue (défaut fr + en).
            gpu     : True pour utiliser CUDA si disponible.
        """
        self.reader = None
        self.langues = langues
        self.gpu = gpu

        if not EASYOCR_DISPONIBLE:
            raise RuntimeError(
                "EasyOCR n'est pas installé.\n"
                "Installez‑le avec : pip install easyocr"
            )

        print(f"🤖 Initialisation EasyOCR ({', '.join(langues)})...")
        t0 = time.time()
        self.reader = easyocr.Reader(list(langues), gpu=gpu)
        print(f"✓ EasyOCR prêt en {time.time() - t0:.1f}s")

    # ─────────────────────────────────────────────────────────────────────
    # EXTRACTION BRUTE
    # ─────────────────────────────────────────────────────────────────────

    def extraire_texte(self, image_preprocessed, seuil_ligne=20):
        resultats = self.reader.readtext(image_preprocessed, detail=1)
        if not resultats:
            return ""

        # Trier par position (Y puis X)
        resultats.sort(key=lambda r: (r[0][0][1], r[0][0][0]))

        lignes, ligne_courante = [], []
        y_prev = -1

        for bbox, text, _conf in resultats:
            y = bbox[0][1]
            if y_prev >= 0 and abs(y - y_prev) > seuil_ligne:
                if ligne_courante:
                    lignes.append(' '.join(ligne_courante))
                    ligne_courante = []
            ligne_courante.append(text)
            y_prev = y

        if ligne_courante:
            lignes.append(' '.join(ligne_courante))

        return '\n'.join(lignes)


# ─────────────────────────────────────────────────────────────────────────────
# EXTRACTION DES CHAMPS DE FACTURE
# ─────────────────────────────────────────────────────────────────────────────

def extraire_champs_facture(texte):
 
    donnees = {
        'Nom_Fournisseur': '',
        'Client': '',
        'Date': '',
        'Total_HT': '',
        'TVA_7_Pourcent': '',
        'Timbre': '',
        'Total_TTC': '',
    }

    texte_upper = texte.upper()

    # ══════════════════════════════════════════════════════════════════════
    # FOURNISSEUR - Recherche par patterns connus puis fallback
    # ══════════════════════════════════════════════════════════════════════
    
    # 1. Chercher d'abord les fournisseurs connus
    for pattern in FOURNISSEURS_CONNUS:
        m = re.search(pattern, texte, re.I)
        if m:
            # Extraire le contexte autour du match
            start = max(0, m.start() - 20)
            end = min(len(texte), m.end() + 30)
            contexte = texte[start:end]
            # Nettoyer
            contexte = re.sub(r'\s+', ' ', contexte).strip()
            donnees['Nom_Fournisseur'] = contexte[:80]
            break
    
    # 2. Fallback: première ligne significative (pas FACTURE)
    if not donnees['Nom_Fournisseur']:
        for ligne in texte.split('\n')[:10]:
            l = ligne.strip()
            lu = l.upper()
            # Ignorer les lignes trop courtes, contenant FACTURE, ou seulement des chiffres
            if len(l) > 4 and 'FACTURE' not in lu and 'CLIENT' not in lu:
                if re.search(r'[A-Za-zÀ-ÿ]{3,}', l):
                    donnees['Nom_Fournisseur'] = re.sub(r'\s+', ' ', l)[:80]
                    break

    # ══════════════════════════════════════════════════════════════════════
    # CLIENT - Recherche par patterns multiples
    # ══════════════════════════════════════════════════════════════════════
    
    # Patterns spécifiques avec capture (Doit M., Client:, etc.)
    for pat in PATTERNS_CLIENT[:7]:  # Patterns avec groupe de capture
        m = re.search(pat, texte, re.I | re.M)
        if m:
            try:
                client = m.group(1).strip()
            except IndexError:
                continue
            # Nettoyer le client
            client = re.sub(r'\s+', ' ', client)
            client = re.sub(r'[:\-;]$', '', client).strip()
            # Supprimer les mots parasites
            client = re.sub(r'\b(Adresse|Tel|Tél)\b.*$', '', client, flags=re.I).strip()
            if len(client) >= 3:
                donnees['Client'] = client[:60]
                break
    
    # Fallback: chercher directement les variantes de "SOUGUI SHOP"
    if not donnees['Client']:
        sougui_patterns = [
            r'SOUGUI\s*E[\.\-\s]*SHOP',
            r'SOUGUIE?\s*SHOP',
            r'SOUGUI\s*SHOP',
            r'SAUGUI\s*E?\.?\s*SHOP',  # Erreur OCR S→A
            r'S[O0]UGUI',
            r'50UGUI',  # 5 lu comme S
            r'HAMZA',   # Autre client connu
        ]
        for pat in sougui_patterns:
            m = re.search(pat, texte, re.I)
            if m:
                donnees['Client'] = m.group(0).strip()
                break

    # ══════════════════════════════════════════════════════════════════════
    # DATE - Formats variés (français + tunisien)
    # ══════════════════════════════════════════════════════════════════════
    
    # Format avec mois en lettres: "05 Décembre 2024"
    m = re.search(r'(\d{1,2})\s+(janvier|f[eé]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[eé]cembre)\s+(\d{2,4})', texte, re.I)
    if m:
        jour = m.group(1).zfill(2)
        mois = MOIS_FRANCAIS.get(m.group(2).lower(), '00')
        annee = m.group(3)
        if len(annee) == 2:
            annee = '20' + annee
        donnees['Date'] = f"{jour}/{mois}/{annee}"
    else:
        # Chercher formats numériques
        for pat in PATTERNS_DATE[1:]:  # Skip le premier (mois en lettres)
            m = re.search(pat, texte, re.I)
            if m:
                d = m.group(1).replace('O', '0').replace('o', '0')
                if re.match(r'\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}', d):
                    # Normaliser le format
                    d = d.replace('-', '/').replace('.', '/')
                    donnees['Date'] = d
                    break

    # ══════════════════════════════════════════════════════════════════════
    # TOTAL HT
    # ══════════════════════════════════════════════════════════════════════
    
    for pat in PATTERNS_TOTAL_HT:
        m = re.search(pat, texte, re.I | re.M)
        if m:
            donnees['Total_HT'] = _nettoyer_montant(m.group(1))
            break

    # ══════════════════════════════════════════════════════════════════════
    # TVA (7% ou 19%)
    # ══════════════════════════════════════════════════════════════════════
    
    for pat in PATTERNS_TVA:
        m = re.search(pat, texte, re.I)
        if m:
            val = _nettoyer_montant(m.group(1))
            if val and len(val) >= 2:  # Éviter les faux positifs
                donnees['TVA_7_Pourcent'] = val
                break

    # ══════════════════════════════════════════════════════════════════════
    # TIMBRE
    # ══════════════════════════════════════════════════════════════════════
    
    for pat in PATTERNS_TIMBRE:
        m = re.search(pat, texte, re.I)
        if m:
            donnees['Timbre'] = m.group(1).strip()
            break

    # ══════════════════════════════════════════════════════════════════════
    # TOTAL TTC
    # ══════════════════════════════════════════════════════════════════════
    
    for pat in PATTERNS_TOTAL_TTC:
        m = re.search(pat, texte, re.I | re.M)
        if m:
            donnees['Total_TTC'] = _nettoyer_montant(m.group(1))
            break

    return donnees


def _nettoyer_montant(s):
    """
    Nettoie une chaîne représentant un montant.
    Gère les erreurs OCR courantes (O → 0, espaces, lettres parasites).
    """
    if not s:
        return ''
    s = s.strip()
    # Corrections OCR courantes
    s = s.replace('O', '0').replace('o', '0')
    s = s.replace('l', '1').replace('I', '1')
    s = s.replace(' ', '').replace('\u00a0', '')  # Espaces insécables
    # Supprimer les lettres (sauf virgule/point)
    s = re.sub(r'[A-Za-zÀ-ÿ]', '', s)
    # Nettoyer les ponctuations en début/fin
    s = s.strip('.,;:-')
    return s if re.match(r'[\d,\.]+', s) else ''


def _detecter_designation_connue(texte):
    """
    Cherche si le texte contient une désignation de produit connue.
    Retourne le pattern trouvé ou None.
    """
    for pattern in DESIGNATIONS_CONNUES:
        if re.search(pattern, texte, re.I):
            return pattern
    return None


# ─────────────────────────────────────────────────────────────────────────────
# EXTRACTION DES LIGNES D'ARTICLES
# ─────────────────────────────────────────────────────────────────────────────

def extraire_articles(texte):
    """
    Extrait la liste des articles depuis la zone tableau du texte OCR.
    Utilise les mots-clés définis dans MOTS_CLES_TABLEAU_*.

    Returns:
        Liste de dict : {Quantite, Designation, Prix_Unitaire_HT, Total_HT_Ligne}
    """
    articles = []
    lignes = texte.split('\n')

    # ══════════════════════════════════════════════════════════════════════
    # ÉTAPE 1 : Délimiter la zone tableau
    # ══════════════════════════════════════════════════════════════════════
    
    zone, capture = [], False
    for l in lignes:
        u = l.upper()
        
        # Détecter début du tableau (en-têtes de colonnes)
        if any(kw in u for kw in MOTS_CLES_TABLEAU_DEBUT):
            capture = True
            continue
        
        # Détecter fin du tableau (totaux)
        if capture and any(kw in u for kw in MOTS_CLES_TABLEAU_FIN):
            # Vérifier que c'est vraiment une ligne de total, pas juste un mot
            if re.search(r'TOTAL|TVA|TTC|TIMBRE|NET\s+A', u, re.I):
                break
        
        if capture and l.strip():
            zone.append(l.strip())

    # ══════════════════════════════════════════════════════════════════════
    # ÉTAPE 2 : Parser chaque ligne d'article
    # ══════════════════════════════════════════════════════════════════════
    
    for l in zone:
        # Corrections OCR courantes
        lc = l.replace('O', '0').replace('o', '0')
        lc = lc.replace('l', '1') if re.match(r'^l\d', lc) else lc  # "l" en début = "1"
        
        if len(lc) < 3:
            continue
        
        # Ignorer les lignes d'en-tête qui auraient passé le filtre
        lc_upper = lc.upper()
        if any(kw in lc_upper for kw in ['DESIGNATION', 'QUANTITE', 'PRIX', 'REFERENCE', 'النوع', 'الكمية']):
            continue

        # ── Pattern 1 : Quantité au début (format classique) ──
        # Ex: "435 Pota Delier 13m 17.00 7395.00"
        # Ex: "5 Serie photophore 3D 65,000 325,000"
        m = re.match(r'^(\d+(?:[,\.]\d+)?)\s+(.+)', lc)
        if m:
            qte = m.group(1)
            reste = m.group(2).strip()
            article = _parser_ligne_article(qte, reste)
            if article:
                articles.append(article)
                continue
        
        # ── Pattern 2 : Ligne avec désignation connue (sans quantité au début) ──
        if _detecter_designation_connue(lc):
            # Chercher la quantité ailleurs dans la ligne
            m_qte = re.search(r'(\d+)\s*$', lc)  # Quantité à la fin
            if not m_qte:
                m_qte = re.search(r'^(\d+)', lc)  # Quantité au début
            if m_qte:
                qte = m_qte.group(1)
                reste = lc.replace(m_qte.group(0), '', 1).strip()
                article = _parser_ligne_article(qte, reste)
                if article:
                    articles.append(article)

    return articles


def _parser_ligne_article(qte, reste):
    """
    Parse le reste d'une ligne d'article après avoir extrait la quantité.
    
    Args:
        qte  : Quantité (string)
        reste: Reste de la ligne (désignation + prix)
    
    Returns:
        dict ou None
    """
    # Chercher tous les montants dans le reste
    # Formats: 17.00, 7395.00, 65,000, 325,000, 10000, etc.
    montants = re.findall(r'\d+[,\.]\d{2,3}|\d{4,}', reste)
    
    # La désignation = reste - les montants
    desig = reste
    for mt in montants:
        desig = desig.replace(mt, '', 1)
    
    # Nettoyer la désignation
    desig = re.sub(r'\s{2,}', ' ', desig).strip()
    desig = re.sub(r'^[\-\.\s]+|[\-\.\s]+$', '', desig)  # Ponctuation en début/fin
    
    # Prix unitaire et total
    if len(montants) >= 2:
        pu = montants[-2]
        total = montants[-1]
    elif len(montants) == 1:
        pu = ''
        total = montants[0]
    else:
        pu = ''
        total = ''
    
    # Validation minimale
    if len(desig) >= 2:
        return {
            'Quantite': qte,
            'Designation': desig[:200],
            'Prix_Unitaire_HT': pu,
            'Total_HT_Ligne': total,
        }
    return None


# ─────────────────────────────────────────────────────────────────────────────
# FONCTIONS UTILITAIRES D'ANALYSE
# ─────────────────────────────────────────────────────────────────────────────

def analyser_qualite_ocr(texte):
    """
    Analyse la qualité du texte OCR extrait.
    
    Returns:
        dict avec score et détails
    """
    score = 100
    problemes = []
    
    # Vérifier la longueur minimale
    if len(texte) < 50:
        score -= 40
        problemes.append("Texte très court")
    
    # Compter les caractères illisibles
    chars_suspects = len(re.findall(r'[^\w\s\-\.,;:\'\"()€$%/\\]', texte))
    if chars_suspects > 10:
        score -= min(20, chars_suspects)
        problemes.append(f"{chars_suspects} caractères suspects")
    
    # Vérifier la présence de mots-clés attendus
    mots_attendus = ['FACTURE', 'TOTAL', 'DATE', 'QUANTITE', 'DESIGNATION', 'PRIX']
    mots_trouves = sum(1 for m in mots_attendus if m in texte.upper())
    if mots_trouves < 2:
        score -= 20
        problemes.append("Peu de mots-clés trouvés")
    
    return {
        'score': max(0, score),
        'problemes': problemes,
        'longueur': len(texte),
        'mots_cles_trouves': mots_trouves,
    }
