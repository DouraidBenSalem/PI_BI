from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import csv
import json
import time

class KalysStoreScraperSelenium:
    def __init__(self, headless=True):
        self.base_url = "https://www.kalys-designstore.com"
        self.products = []
        
        # Configuration Chrome
        chrome_options = Options()
        if headless:
            chrome_options.add_argument("--headless")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        
        self.driver = webdriver.Chrome(options=chrome_options)
        self.wait = WebDriverWait(self.driver, 10)
        
    def __del__(self):
        """Ferme le navigateur à la fin"""
        if hasattr(self, 'driver'):
            self.driver.quit()
    
    def scroll_to_bottom(self):
        """Scroll pour charger le contenu dynamique"""
        last_height = self.driver.execute_script("return document.body.scrollHeight")
        
        while True:
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
            new_height = self.driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height
    
    def get_categories(self):
        """Récupère toutes les catégories"""
        categories = [
            {'name': 'La touche déco', 'url': '/product-category/la-touche-deco/'},
            {'name': 'Coffrets cadeaux', 'url': '/product-category/coffrets-cadeaux/'},
            {'name': 'Art de la table', 'url': '/product-category/art-de-la-table/'},
            {'name': 'Rangements', 'url': '/product-category/rangements/'},
            {'name': 'Luminaires', 'url': '/product-category/luminaires/'},
            {'name': 'Linge de maison', 'url': '/product-category/dans-de-beaux-draps/'},
            {'name': 'Les bonnes affaires', 'url': '/product-category/les-bonnes-affaires/'},
            {'name': 'Nouveautés', 'url': '/product-category/nouveautes/'}
        ]
        return categories
    
    def scrape_products_from_category(self, category_url):
        """Scrape les produits d'une catégorie"""
        full_url = self.base_url + category_url
        page_num = 1
        products = []
        
        while True:
            if page_num > 1:
                page_url = f"{full_url}page/{page_num}/"
            else:
                page_url = full_url
                
            print(f"Scraping: {page_url}")
            
            try:
                self.driver.get(page_url)
                
                # Attendre que les produits se chargent
                time.sleep(5)  # Temps pour que le JavaScript se charge
                
                # Scroll pour charger tout le contenu
                self.scroll_to_bottom()
                
                # Trouver tous les produits avec le bon sélecteur
                product_elements = self.driver.find_elements(By.CSS_SELECTOR, "article.product")
                
                if not product_elements:
                    break
                
                print(f"  -> {len(product_elements)} produits trouvés sur la page")
                
                for element in product_elements:
                    product = self.extract_product_info(element)
                    if product:
                        products.append(product)
                
                # Vérifier s'il y a une page suivante
                try:
                    next_button = self.driver.find_element(By.CSS_SELECTOR, "a.next")
                    page_num += 1
                except NoSuchElementException:
                    break
                    
            except TimeoutException:
                print(f"  -> Timeout sur {page_url}")
                break
            except Exception as e:
                print(f"  -> Erreur: {e}")
                break
                
        return products
    
    def extract_product_info(self, element):
        """Extrait les informations d'un produit"""
        try:
            product = {}
            
            # Nom du produit
            try:
                title = element.find_element(By.CSS_SELECTOR, ".product-title")
                product['name'] = title.text.strip()
            except:
                try:
                    title = element.find_element(By.CSS_SELECTOR, "a[title]")
                    product['name'] = title.get_attribute('title')
                except:
                    product['name'] = 'N/A'
            
            # Lien
            try:
                link = element.find_element(By.CSS_SELECTOR, ".product-title a")
                product['url'] = link.get_attribute('href')
            except:
                try:
                    link = element.find_element(By.CSS_SELECTOR, "a")
                    product['url'] = link.get_attribute('href')
                except:
                    product['url'] = 'N/A'
            
            # Prix
            try:
                price = element.find_element(By.CSS_SELECTOR, "span.price")
                product['price'] = price.text.strip()
            except:
                product['price'] = 'N/A'
            
            # Image
            try:
                imgs = element.find_elements(By.CSS_SELECTOR, "img")
                product['image_url'] = 'N/A'
                for img in imgs:
                    src = img.get_attribute('src')
                    data_src = img.get_attribute('data-src')
                    # Privilégier les vraies images (pas les SVG placeholder)
                    if src and 'wp-content/uploads' in src:
                        product['image_url'] = src
                        break
                    elif data_src and 'wp-content/uploads' in data_src:
                        product['image_url'] = data_src
                        break
                # Si aucune image trouvée, prendre la première disponible
                if product['image_url'] == 'N/A' and imgs:
                    src = imgs[0].get_attribute('src')
                    if src and not src.startswith('data:image'):
                        product['image_url'] = src
            except:
                product['image_url'] = 'N/A'
            
            # Disponibilité
            try:
                element.find_element(By.XPATH, ".//*[contains(text(), 'Rupture de stock')]")
                product['availability'] = 'Rupture de stock'
            except NoSuchElementException:
                product['availability'] = 'En stock'
            
            return product
            
        except Exception as e:
            return None
    
    def scrape_all(self):
        """Scrape tous les produits"""
        print("Début du scraping avec Selenium...\n")
        categories = self.get_categories()
        
        all_products = []
        
        for i, category in enumerate(categories, 1):
            print(f"[{i}/{len(categories)}] Scraping catégorie: {category['name']}")
            products = self.scrape_products_from_category(category['url'])
            
            for product in products:
                product['category'] = category['name']
            
            all_products.extend(products)
            print(f"  ✓ {len(products)} produits trouvés\n")
        
        self.products = all_products
        print(f"\n{'='*50}")
        print(f"TOTAL: {len(all_products)} produits scrapés")
        print(f"{'='*50}\n")
        return all_products
    
    def save_to_csv(self, filename='kalys_products.csv'):
        """Sauvegarde en CSV"""
        if not self.products:
            print("Aucun produit à sauvegarder")
            return
            
        keys = self.products[0].keys()
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(self.products)
        print(f"✓ Données sauvegardées dans {filename}")
    
    def save_to_json(self, filename='kalys_products.json'):
        """Sauvegarde en JSON"""
        if not self.products:
            print("Aucun produit à sauvegarder")
            return
            
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(self.products, f, ensure_ascii=False, indent=2)
        print(f"✓ Données sauvegardées dans {filename}")


# Utilisation
if __name__ == "__main__":
    print("="*50)
    print("KALYS STORE SCRAPER - Selenium")
    print("="*50 + "\n")
    
    # headless=True pour exécution rapide sans interface
    scraper = KalysStoreScraperSelenium(headless=True)
    
    try:
        # Scraper tous les produits
        products = scraper.scrape_all()
        
        # Sauvegarder
        scraper.save_to_csv()
        scraper.save_to_json()
        
        # Afficher quelques exemples
        if products:
            print("\n" + "="*50)
            print(f"APERÇU DES PRODUITS ({min(3, len(products))} premiers)")
            print("="*50)
            for i, product in enumerate(products[:3], 1):
                print(f"\nProduit {i}:")
                print(json.dumps(product, indent=2, ensure_ascii=False))
    
    finally:
        # S'assurer que le navigateur se ferme
        del scraper
        print("\n✓ Scraping terminé!")
