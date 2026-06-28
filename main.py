import time
import re
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import os

def configurar_navegador():
    opciones = webdriver.ChromeOptions()
    
    # 1. Ruta de tu ejecutable Brave
    opciones.binary_location = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
    
    # 2. --- CONECTAR A TU PERFIL REAL ---
    # Obtenemos la ruta de tu usuario de Windows automáticamente
    ruta_usuario = os.environ['USERPROFILE']
    ruta_perfil_brave = os.path.join(ruta_usuario, r"AppData\Local\BraveSoftware\Brave-Browser\User Data")
    
    # Le decimos a Selenium que use tu perfil de siempre
    opciones.add_argument(f"--user-data-dir={ruta_perfil_brave}")
    opciones.add_argument("--profile-directory=Default") # Usa tu perfil por defecto
    
    # Banderas extras para estabilidad
    opciones.add_argument("--start-maximized")
    opciones.add_argument("--disable-blink-features=AutomationControlled")
    
    servicio = Service(ChromeDriverManager(driver_version="149.0.7827.201").install())
    driver = webdriver.Chrome(service=servicio, options=opciones)
    
    return driver

def extraer_cantidad(texto_producto):
    texto_producto = texto_producto.lower()
    patron = r'\d+\s*(?:g|gr|kg|l|ml|cc)'
    resultado = re.search(patron, texto_producto)
    if resultado:
        return resultado.group().strip()
    return "Cantidad no especificada"

def buscar_en_walmart(driver, url_busqueda, producto):
    try:
        # Entramos directamente a la página de resultados del producto
        driver.get(f"{url_busqueda}{producto}")
        
        # Le damos un tiempo prudente para que cargue los productos 
        time.sleep(7) 
        
        # Intentamos buscar los precios directamente en el texto de la pantalla
        # Esto evita interactuar con elementos internos y levantar sospechas
        elementos = driver.find_elements(By.XPATH, "//*[contains(text(), '$')]")
        
        if elementos:
            for el in elementos:
                texto = el.text.strip()
                # Buscamos un bloque que tenga saltos de línea (nombre y precio juntos)
                if "\n" in texto and len(texto) > 15:
                    lineas = [l.strip() for l in texto.split('\n') if l.strip()]
                    
                    # Intentamos extraer el nombre y el precio del bloque
                    precio = "No disponible"
                    nombre = lineas[0]
                    
                    for linea in lineas:
                        if "$" in linea:
                            precio = linea
                            if linea == nombre and len(lineas) > 1:
                                nombre = lineas[1]
                            break
                    
                    # Limpieza rápida por si capturamos un texto inválido como "Precio Internet"
                    if len(nombre) > 3 and not nombre.startswith("$"):
                        cantidad = extraer_cantidad(nombre)
                        return {"nombre": nombre, "precio": precio, "cantidad": cantidad}

    except Exception as e:
        return {"nombre": "Bloqueado por Captcha/Seguridad", "precio": "N/A", "cantidad": "N/A"}
        
    return {"nombre": "Producto no encontrado", "precio": "N/A", "cantidad": "N/A"}


# def buscar_en_lider(driver, producto):
#     print("-> Buscando en Líder...")
#     # URL directa de búsqueda en Líder
#     url_lider = "https://www.lider.cl/supermercado/search?query="
#     resultado = buscar_en_walmart(driver, url_lider, producto)
#     resultado["supermercado"] = "Líder"
#     return resultado

def buscar_en_acuenta(driver, producto):
    print(f"\n-> Iniciando búsqueda inteligente de '{producto}' en Acuenta...")
    try:
        url = f"https://www.acuenta.cl/search?name={producto}"
        driver.get(url)
        
        print("Esperando que cargue la página de Acuenta...")
        time.sleep(8)
        
        cuerpo = driver.find_element(By.TAG_NAME, "body")
        texto_completo = cuerpo.text
        lineas = [l.strip() for l in texto_completo.split('\n') if l.strip()]
        
        productos_encontrados = []
        
        # Separamos las palabras clave para una búsqueda más flexible (ej: ['fideo', 'corbatas'])
        palabras_clave = producto.lower().split()
        
        for i, linea in enumerate(lineas):
            linea_minuscula = linea.lower()
            '''
            # FILTRO SEGURO: Verificamos que estemos leyendo un producto real
            # 1. Debe contener todas las palabras que el usuario escribió(EN PROCESO NO FUNCIONA DEL TODO)
            '''
            cumple_palabras = all(p in linea_minuscula for p in palabras_clave)
            # 2. NO debe ser el título superior de la página de resultados
            es_titulo_pagina = "resultados para" in linea_minuscula
            
            if cumple_palabras and not es_titulo_pagina and len(linea) > 12:
                nombre_producto = linea
                precio_oculto = "No disponible"
                
                # Buscamos el precio en la vecindad (líneas cercanas)
                rango_busqueda = lineas[max(0, i-4):min(len(lineas), i+5)]
                for elemento_cercano in rango_busqueda:
                    if "$" in elemento_cercano and "por" not in elemento_cercano.lower() and "x" not in elemento_cercano.lower():
                        precio_oculto = elemento_cercano
                        break
                
                if precio_oculto != "No disponible":
                    try:
                        precio_numero = int(precio_oculto.replace("$", "").replace(".", "").strip())
                        productos_encontrados.append({
                            "nombre": nombre_producto,
                            "precio_str": precio_oculto,
                            "precio_num": precio_numero
                        })
                    except:
                        continue

        if productos_encontrados:
            # Ordenamos para dejar el precio más bajo al principio
            productos_ordenados = sorted(productos_encontrados, key=lambda x: x["precio_num"])
            mas_barato = productos_ordenados[0]
            
            # Extraemos los gramos directamente del nombre real del producto
            cantidad = extraer_cantidad(mas_barato["nombre"])
            
            return {
                "supermercado": "Acuenta",
                "nombre": mas_barato["nombre"],
                "precio": mas_barato["precio_str"],
                "cantidad": cantidad
            }
            
    except Exception as e:
        return {"supermercado": "Acuenta", "nombre": f"Error: {str(e)[:30]}", "precio": "N/A", "cantidad": "N/A"}
        
    return {"supermercado": "Acuenta", "nombre": "Producto no encontrado", "precio": "N/A", "cantidad": "N/A"}

# def buscar_en_jumbo(driver, producto):
#     # Jumbo lo tenemos simulado temporalmente hasta que fijemos Líder y Acuenta
#     return {"supermercado": "Jumbo", "nombre": f"{producto} Carozzi", "precio": "$1.000", "cantidad": "400g"}

def main():
    print("\n=== BIENVENIDO AL COMPARADOR DE PRECIOS INTELLIGENT ===")
    
    # 1. Preguntamos los detalles específicos
    tipo_fideo = input("1. ¿Qué tipo de fideo buscas? (ej: spaghetti, tallarines, espirales, corbatas): ").strip()
    numero_fideo = input("2. ¿Qué número de fideo prefieres? (ej: 5, 77, 88 o dejar vacío si no aplica): ").strip()
    cantidad_fideo = input("3. ¿De cuántos gramos/kilos? (ej: 400g, 250g, 1kg): ").strip()
    
    if not tipo_fideo:
        print("El tipo de fideo es obligatorio.")
        return

    # 2. Armamos la frase de búsqueda combinando los datos
    # Si el usuario ingresó un número (ej: 5), le ponemos el "N°" para que calce con la página
    componentes_busqueda = ["fideo", tipo_fideo]
    
    if numero_fideo:
        # Esto cubrirá si escriben '5' o 'N°5'
        if "n" in numero_fideo.lower() or "°" in numero_fideo:
            componentes_busqueda.append(numero_fideo)
        else:
            componentes_busqueda.append(f"N°{numero_fideo}")
            
    if cantidad_fideo:
        componentes_busqueda.append(cantidad_fideo)
        
    # Juntamos todo en una sola frase limpia (ej: "fideo spaghetti N°5 400g")
    producto_final_busqueda = " ".join(componentes_busqueda)
    print(f"\nBuscando exactamente: '{producto_final_busqueda}'")

    # Cerramos Brave antes de ejecutar
    driver = configurar_navegador()
    
    try:
        # De momento seguimos probando en Acuenta que ya lo tenemos afinado
        resultado = buscar_en_acuenta(driver, producto_final_busqueda)
        
        print("\n=== RESULTADO DE LA PRUEBA ===")
        if resultado["nombre"] != "Producto no encontrado":
            print(f"{resultado['supermercado']}: {resultado['nombre']} ({resultado['cantidad']}) -> {resultado['precio']}")
        else:
            print(f"Acuenta: No se encontró un fideo que coincida exactamente con todos los filtros.")
            
    except Exception as e:
        print(f"Error general: {e}")
    finally:
        driver.quit()
        print("\nProceso terminado.")

if __name__ == "__main__":
    main()
