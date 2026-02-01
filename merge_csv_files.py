import pandas as pd
import os
import glob
from pathlib import Path

# Dictionnaire de mapping pour normaliser les noms de colonnes
COLUMN_MAPPING = {
    # Total final
    'total_ttc': 'montant_final',
    'total': 'montant_final',
    'montant_ttc': 'montant_final',
    'net_a_payer': 'montant_final',
    'montant ttc': 'montant_final',
    'net a payer': 'montant_final',
    
    # Total HT
    'total_ht': 'total_ht',
    'montant_ht': 'total_ht',
    'total hors taxe': 'total_ht',
    'montant ht': 'total_ht',
    
    # TVA
    'tva': 'tva',
    
    # Timbre
    'timbre': 'timbre',
    
    # Société
    'societe': 'societe',
    
    # Adresse
    'adresse': 'adresse',
    
    # Date
    'date': 'date',
    'date emise a': 'date',
    
    # Numéro de facture
    'num_facture': 'num_facture',
    'facture number': 'num_facture',
    'numero_facture': 'num_facture',
    'facture num': 'num_facture',
    'n° facture': 'num_facture',
    'nº facture': 'num_facture',
    
    # Identifiant fiscal
    'matricule_fiscale': 'identifiant_fiscal',
    'identification': 'identifiant_fiscal',
    'matricule': 'identifiant_fiscal',
    'code_tva': 'identifiant_fiscal',
    'matricule_fiscale ': 'identifiant_fiscal',  # avec espace
    'matricule fiscale': 'identifiant_fiscal',
    'matricule fiscale ': 'identifiant_fiscal',
    
    # Description/Designation
    'designation': 'description',
    'description': 'description',
    'produit': 'description',
    
    # Référence/Code
    'reference': 'reference',
    'code': 'reference',
    
    # Quantité
    'quantite': 'quantite',
    'quantity': 'quantite',
    'nbre colis': 'quantite',
    'nbre_colis': 'quantite',
    
    # Prix unitaire HT
    'pu_ht': 'prix_unitaire_ht',
    'prix ht': 'prix_unitaire_ht',
    'pu': 'prix_unitaire_ht',
    
    # Remise
    'remise': 'remise',
    
    # Colonnes supplémentaires de transaf
    'tht': 'total_ht',
    'ttc': 'montant_final',
}

def detect_separator(file_path):
    """Détecte le séparateur utilisé dans le fichier CSV"""
    # Essayer de lire avec différents encodages
    encodings = ['utf-8', 'latin-1', 'iso-8859-1', 'cp1252']
    for encoding in encodings:
        try:
            with open(file_path, 'r', encoding=encoding) as f:
                first_line = f.readline()
                if ';' in first_line:
                    return ';'
                return ','
        except:
            continue
    return ','

def normalize_column_names(df):
    """Normalise les noms de colonnes selon le mapping"""
    # Convertir les noms de colonnes en minuscules et supprimer les espaces
    df.columns = df.columns.str.lower().str.strip()
    
    # Appliquer le mapping
    df = df.rename(columns=COLUMN_MAPPING)
    
    # Supprimer les colonnes dupliquées (garder la première occurrence)
    df = df.loc[:, ~df.columns.duplicated()]
    
    # Supprimer les colonnes indésirables
    columns_to_drop = ['total_remise', 'total remise', 'prix_total', 'prix total', 'fichier_source']
    for col in columns_to_drop:
        if col in df.columns:
            df = df.drop(columns=[col])
    
    return df

def clean_tva_column(df):
    """Nettoie la colonne TVA (enlève le % si présent)"""
    if 'tva' in df.columns:
        df['tva'] = df['tva'].astype(str).str.replace('%', '').str.strip()
        # Convertir en numérique si possible
        try:
            df['tva'] = pd.to_numeric(df['tva'], errors='coerce')
        except:
            pass
    return df

def merge_csv_files(input_folder, output_file='merged_output.csv'):
    """
    Fusionne tous les fichiers CSV du dossier en un seul fichier
    
    Args:
        input_folder: Chemin du dossier contenant les fichiers CSV
        output_file: Nom du fichier de sortie (par défaut: merged_output.csv)
    """
    # Récupérer tous les fichiers CSV du dossier
    csv_files = glob.glob(os.path.join(input_folder, '*.csv'))
    
    # Exclure le fichier de sortie s'il existe déjà
    output_path = os.path.join(input_folder, output_file)
    csv_files = [f for f in csv_files if os.path.abspath(f) != os.path.abspath(output_path)]
    
    if not csv_files:
        print("Aucun fichier CSV trouvé dans le dossier.")
        return
    
    print(f"Nombre de fichiers CSV trouvés : {len(csv_files)}")
    
    all_dataframes = []
    
    for file_path in csv_files:
        try:
            print(f"\nTraitement de : {os.path.basename(file_path)}")
            
            # Détecter le séparateur
            separator = detect_separator(file_path)
            
            # Lire le fichier CSV avec plusieurs encodages possibles
            encodings = ['utf-8', 'utf-8-sig', 'latin-1', 'iso-8859-1', 'cp1252', 'windows-1252']
            df = None
            for encoding in encodings:
                try:
                    df = pd.read_csv(file_path, sep=separator, encoding=encoding)
                    print(f"  - Encodage utilisé : {encoding}")
                    break
                except UnicodeDecodeError:
                    continue
                except Exception:
                    continue
            
            if df is None:
                raise Exception("Impossible de lire le fichier avec les encodages disponibles")
            
            print(f"  - Colonnes originales : {list(df.columns)}")
            print(f"  - Nombre de lignes : {len(df)}")
            
            # Normaliser les noms de colonnes
            df = normalize_column_names(df)
            
            # Nettoyer la colonne TVA
            df = clean_tva_column(df)
            
            print(f"  - Colonnes normalisées : {list(df.columns)}")
            
            all_dataframes.append(df)
            
        except Exception as e:
            print(f"  ⚠ Erreur lors du traitement de {file_path}: {str(e)}")
            continue
    
    if not all_dataframes:
        print("\nAucun fichier n'a pu être traité avec succès.")
        return
    
    # Fusionner tous les DataFrames
    print("\n" + "="*60)
    print("Fusion des fichiers...")
    merged_df = pd.concat(all_dataframes, ignore_index=True, sort=False)
    
    # Réorganiser les colonnes : colonnes communes en premier
    priority_columns = [
        'societe', 'adresse', 'identifiant_fiscal', 'num_facture', 
        'date', 'reference', 'description', 'quantite', 
        'prix_unitaire_ht', 'remise', 'total_ht', 'tva', 
        'timbre', 'montant_final'
    ]
    
    # Supprimer les colonnes indésirables du DataFrame fusionné
    columns_to_drop = ['total_remise', 'total remise', 'prix_total', 'prix total', 'fichier_source']
    for col in columns_to_drop:
        if col in merged_df.columns:
            merged_df = merged_df.drop(columns=[col])
    
    # Colonnes existantes dans l'ordre de priorité
    ordered_columns = [col for col in priority_columns if col in merged_df.columns]
    # Ajouter les colonnes restantes
    remaining_columns = [col for col in merged_df.columns if col not in ordered_columns]
    final_columns = ordered_columns + remaining_columns
    
    merged_df = merged_df[final_columns]
    
    # Sauvegarder le résultat
    output_path = os.path.join(input_folder, output_file)
    merged_df.to_csv(output_path, index=False, encoding='utf-8-sig')
    
    print("="*60)
    print(f"\n✓ Fusion terminée avec succès !")
    print(f"  - Nombre total de lignes : {len(merged_df)}")
    print(f"  - Nombre de colonnes : {len(merged_df.columns)}")
    print(f"  - Fichier créé : {output_path}")
    print(f"\nColonnes finales :\n  {', '.join(merged_df.columns)}")
    
    return merged_df

if __name__ == "__main__":
    # Définir le dossier contenant les fichiers CSV
    current_folder = os.path.dirname(os.path.abspath(__file__))
    
    print("="*60)
    print("Script de fusion de fichiers CSV")
    print("="*60)
    print(f"Dossier de travail : {current_folder}\n")
    
    # Fusionner les fichiers
    result = merge_csv_files(
        input_folder=current_folder,
        output_file='merged_data.csv'
    )
    
    if result is not None:
        print("\n" + "="*60)
        print("Aperçu des 5 premières lignes :")
        print("="*60)
        pd.set_option('display.max_columns', None)
        pd.set_option('display.width', None)
        print(result.head())
