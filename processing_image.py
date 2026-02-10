"""
═══════════════════════════════════════════════════════════════════════════════
MODULE : TRAITEMENT D'IMAGE
Prétraitement des pages PDF pour optimiser la reconnaissance OCR.
  - Conversion PDF → images haute résolution (PyMuPDF)
  - Débruitage (filtre bilatéral)
  - Amélioration du contraste (CLAHE)
  - Binarisation adaptative
═══════════════════════════════════════════════════════════════════════════════
"""

import io
import cv2
import numpy as np
from PIL import Image
import fitz  # PyMuPDF


# ─────────────────────────────────────────────────────────────────────────────
# CONVERSION PDF → IMAGES
# ─────────────────────────────────────────────────────────────────────────────

def pdf_vers_images(chemin_pdf, dpi=300):
    """
    Convertit chaque page d'un PDF en image PIL haute résolution.

    Args:
        chemin_pdf : chemin absolu du fichier PDF.
        dpi        : résolution cible (défaut 300 DPI).

    Returns:
        Liste d'objets ``PIL.Image`` (une par page).
    """
    doc = fitz.open(chemin_pdf)
    images = []

    zoom = dpi / 72  # PyMuPDF utilise 72 DPI en interne
    mat = fitz.Matrix(zoom, zoom)

    for page in doc:
        pix = page.get_pixmap(matrix=mat)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        images.append(img)

    doc.close()
    return images


# ─────────────────────────────────────────────────────────────────────────────
# PRÉTRAITEMENT IMAGE  (OpenCV)
# ─────────────────────────────────────────────────────────────────────────────

def pretraiter_image(pil_image):
    """
    Pipeline complet de prétraitement d'une image pour l'OCR.

    Étapes :
      1. Conversion en niveaux de gris
      2. Réduction du bruit (filtre bilatéral – préserve les bords)
      3. Amélioration du contraste (CLAHE)
      4. Binarisation adaptative (Gauss)

    Args:
        pil_image : objet ``PIL.Image``.

    Returns:
        ``numpy.ndarray`` – image binaire prête pour l'OCR.
    """
    img_array = np.array(pil_image)

    # 1. Niveaux de gris
    if len(img_array.shape) == 3:
        gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
    else:
        gray = img_array

    # 2. Débruitage bilatéral (conserve les contours du texte)
    denoised = cv2.bilateralFilter(gray, 9, 75, 75)

    # 3. Contraste adaptatif CLAHE
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    contrasted = clahe.apply(denoised)

    # 4. Binarisation adaptative de Gauss
    binary = cv2.adaptiveThreshold(
        contrasted, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=11,
        C=2,
    )

    return binary
