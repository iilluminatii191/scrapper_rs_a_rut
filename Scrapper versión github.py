#!/usr/bin/env python3
"""
Script de Scraping para BoletaOFactura.com
Búsqueda de empresas y extracción de RUTs
"""

import asyncio
from pyppeteer import launch
import pandas as pd
import os
import csv
import random
from datetime import datetime
from typing import List, Dict
import sys

# CONFIGURACIÓN - Editar aquí
CSV_INPUT = r"C:\Users\hpusch\OneDrive - KPMG\Desktop\Cruce Clientes x Rut\Script\Listado Github.csv"
OUTPUT_DIR = r"C:/Users/hpusch/OneDrive - KPMG/Desktop/Cruce Clientes x Rut/Script/Test Github"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
HEADLESS = False  # True para ocultar ventana del navegador


class BoletaScraper:
    def __init__(self, output_dir: str, chrome_path: str, headless: bool = False):
        self.output_dir = output_dir
        self.chrome_path = chrome_path
        self.headless = headless
        self.browser = None
        self.page = None
        
        # Crear directorio de salida si no existe
        os.makedirs(output_dir, exist_ok=True)
        
        # Crear archivo de log
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = os.path.join(output_dir, f"scraping_log_{timestamp}.txt")
        
    def log(self, message: str):
        """Registra mensaje en consola y archivo"""
        timestamp = datetime.now().strftime('%H:%M:%S')
        log_entry = f"[{timestamp}] {message}"
        print(log_entry)
        
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(log_entry + '\n')
    
    async def setup_browser(self):
        """Inicializa el navegador"""
        self.log("Iniciando navegador...")
        
        self.browser = await launch(
            headless=self.headless,
            executablePath=self.chrome_path,
            args=[
                '--no-sandbox',
                '--disable-setuid-sandbox',
                '--disable-dev-shm-usage',
                '--disable-blink-features=AutomationControlled'
            ]
        )
        
        self.page = await self.browser.newPage()
        await self.page.setViewport({'width': 1920, 'height': 1080})
        
        self.log("Navegador iniciado correctamente")
    
    async def search_company(self, company_name: str) -> bool:
        """Busca una empresa en el sitio"""
        try:
            await self.page.goto("https://www.boletaofactura.com/", {'waitUntil': 'networkidle2'})
            
            await self.page.waitForSelector('input[name="term"]', {'timeout': 10000})
            
            await self.page.click('input[name="term"]', {'clickCount': 3})
            await self.page.type('input[name="term"]', company_name)
            
            await self.page.click('button[type="submit"]')
            
            await asyncio.sleep(2)
            
            return True
            
        except Exception as e:
            self.log(f"Error en búsqueda: {e}")
            return False
    
    async def scroll_to_results(self):
        """Scroll hasta resultados"""
        try:
            await self.page.waitForXPath("//h2[contains(text(), 'Resultados')]", {'timeout': 10000})
            
            await self.page.evaluate('''() => {
                const element = document.evaluate("//h2[contains(text(), 'Resultados')]", document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                if (element) {
                    element.scrollIntoView({behavior: 'smooth', block: 'start'});
                }
            }''')
            
            await asyncio.sleep(1)
            
        except Exception as e:
            self.log(f"No se pudo hacer scroll: {e}")
    
    async def take_screenshot(self, company_name: str) -> str:
        """Toma captura de pantalla"""
        try:
            screenshots_dir = os.path.join(self.output_dir, "capturas")
            os.makedirs(screenshots_dir, exist_ok=True)
            
            safe_name = "".join(c for c in company_name if c.isalnum() or c in (' ', '-', '_')).strip()
            safe_name = safe_name.replace(' ', '_')
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{safe_name}_{timestamp}.png"
            filepath = os.path.join(screenshots_dir, filename)
            
            await self.page.screenshot({'path': filepath, 'fullPage': False})
            
            return filepath
            
        except Exception as e:
            self.log(f"Error tomando captura: {e}")
            return ""
    
    async def extract_results(self) -> List[Dict[str, str]]:
        """Extrae resultados de la tabla"""
        try:
            await self.page.waitForSelector('table.table-hover', {'timeout': 10000})
            
            data = await self.page.evaluate('''() => {
                const rows = document.querySelectorAll('table.table-hover tbody tr');
                const results = [];
                
                rows.forEach(row => {
                    const cells = row.querySelectorAll('td');
                    if (cells.length >= 4) {
                        const razonSocial = cells[0].textContent.trim();
                        const rut = cells[3].textContent.trim();
                        
                        if (razonSocial && rut) {
                            results.push({
                                razon_social: razonSocial,
                                rut: rut
                            });
                        }
                    }
                });
                
                return results;
            }''')
            
            return data
            
        except Exception as e:
            self.log(f"Error extrayendo resultados: {e}")
            return []
    
    async def click_buscar_otro(self):
        """Click en 'Buscar otro'"""
        try:
            links = await self.page.xpath("//a[contains(text(), 'Buscar otro')]")
            
            if links:
                await links[0].click()
                await asyncio.sleep(1)
            else:
                await self.page.goto("https://www.boletaofactura.com/")
                await asyncio.sleep(1)
                
        except:
            await self.page.goto("https://www.boletaofactura.com/")
            await asyncio.sleep(1)
    
    async def process_company(self, company: str, index: int, total: int):
        """Procesa una empresa"""
        self.log(f"Procesando ({index + 1}/{total}): {company}")
        
        result = {
            'empresa': company,
            'rut': None,
            'todos_resultados': []
        }
        
        try:
            # Buscar
            if not await self.search_company(company):
                self.log(f"No se pudo buscar: {company}")
                result['rut'] = "ERROR"
                return result
            
            # Scroll
            await self.scroll_to_results()
            
            # Screenshot
            screenshot = await self.take_screenshot(company)
            if screenshot:
                self.log(f"Captura guardada: {os.path.basename(screenshot)}")
            
            # Extraer resultados
            results = await self.extract_results()
            
            if results:
                result['rut'] = results[0]['rut']
                result['todos_resultados'] = results
                self.log(f"RUT encontrado: {result['rut']} ({len(results)} resultados)")
            else:
                self.log(f"No se encontraron resultados para: {company}")
                result['rut'] = "SIN RESULTADOS"
            
            # Click buscar otro
            await self.click_buscar_otro()
            
            # Delay aleatorio
            delay = random.uniform(0.5, 1.5)
            await asyncio.sleep(delay)
            
        except Exception as e:
            self.log(f"Error procesando {company}: {e}")
            result['rut'] = "ERROR"
        
        return result
    
    def save_simple_csv(self, results: List[Dict]):
        """Guarda CSV simple"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"resultados_simple_{timestamp}.csv"
        filepath = os.path.join(self.output_dir, filename)
        
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f, delimiter=';')
            writer.writerow(['Nombre_Empresa', 'RUT'])
            
            for result in results:
                writer.writerow([result['empresa'], result['rut']])
        
        self.log(f"CSV simple guardado: {filename}")
        return filepath
    
    def save_detailed_csv(self, results: List[Dict]):
        """Guarda CSV detallado"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"resultados_detallados_{timestamp}.csv"
        filepath = os.path.join(self.output_dir, filename)
        
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f, delimiter=';')
            
            for result in results:
                row = [result['empresa']]
                
                for res in result['todos_resultados']:
                    row.append(res['razon_social'])
                    row.append(res['rut'])
                
                writer.writerow(row)
        
        self.log(f"CSV detallado guardado: {filename}")
        return filepath
    
    async def run(self, companies: List[str]):
        """Ejecuta el scraping"""
        await self.setup_browser()
        
        results = []
        
        try:
            for i, company in enumerate(companies):
                result = await self.process_company(company, i, len(companies))
                results.append(result)
            
            # Guardar resultados
            self.log("Guardando resultados...")
            self.save_simple_csv(results)
            self.save_detailed_csv(results)
            
            self.log("Procesamiento completado exitosamente")
            
        except Exception as e:
            self.log(f"Error crítico: {e}")
        
        finally:
            if self.browser:
                await self.browser.close()
                self.log("Navegador cerrado")


def read_companies_csv(filepath: str) -> List[str]:
    """Lee el CSV con nombres de empresas"""
    try:
        df = pd.read_csv(filepath, header=None, sep=';')
        companies = df[0].dropna().tolist()
        companies = [str(c).strip() for c in companies if str(c).strip()]
        return companies
    except Exception as e:
        print(f"Error leyendo CSV: {e}")
        return []


def main():
    print("=" * 60)
    print("Scraper BoletaOFactura.com")
    print("=" * 60)
    print()
    
    # Leer empresas
    print(f"Leyendo CSV: {CSV_INPUT}")
    companies = read_companies_csv(CSV_INPUT)
    
    if not companies:
        print("Error: No se pudieron leer empresas del CSV")
        sys.exit(1)
    
    print(f"Empresas encontradas: {len(companies)}")
    print()
    
    # Crear scraper
    scraper = BoletaScraper(OUTPUT_DIR, CHROME_PATH, HEADLESS)
    
    # Ejecutar
    asyncio.get_event_loop().run_until_complete(scraper.run(companies))
    
    print()
    print("=" * 60)
    print("Proceso finalizado")
    print("=" * 60)


if __name__ == "__main__":
    main()
