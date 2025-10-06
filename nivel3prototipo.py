from machine import Pin, ADC, freq
import time, network, urequests, os
from pico_epaper import EPD_2in13_V3_Landscape
import sleep   # este es tu módulo en C para deep sleep

# ========= CONFIG RED / SERVIDOR ========= 
SSID = "DIGIFIBRA-5h2T" 
PASSWORD = "SN5KbURAsh" 
BASE = "http://192.168.1.133:8000"
URL_JSON = BASE + "/datos.json"
WIFI_TIMEOUT_MS = 10_000   # 10 s

# ========= TIMING =========
CICLO_SEG = 3600                 # ciclo gordo = 1 hora
REFRESCO_PARCIAL_CADA = 1200     # cada 20 min

# ========= BATERÍA =========
FULL_BAT  = 4.2
EMPTY_BAT = 2.8
CONV      = (3.3/65535.0)*3
gp25 = Pin(25, Pin.OUT)

# ... (tus funciones leer_bateria, wifi_on/off, get_prof_y_materia,
#     pintar_pantalla, refresco_parcial, log_bateria, etc. igual que antes) ...

# ========= ARRANQUE =========
epd = EPD_2in13_V3_Landscape()
epd.fill(0xFF)
epd.text("...", 120, 60, 0x00)
epd.display(epd.buffer)
time.sleep(1)
epd.Clear()
time.sleep(1)
epd.sleep()

# ========= CICLO ÚNICO =========
# 1. Subir frecuencia para el trabajo
freq(125_000_000)

# 2. Leer batería
vbat, pct = leer_bateria()

# 3. Ciclo gordo cada hora (al arranque siempre lo hace completo)
profesor, materia, estado = "", "", "SIN_WIFI"
if wifi_on():
    profesor, materia, estado = get_prof_y_materia()
    wifi_off()

pintar_pantalla(profesor, materia, vbat, pct, estado)
log_bateria(time.time(), vbat, pct)

# 4. Bajar frecuencia antes de dormir
freq(48_000_000)

# 5. Dormir hasta el próximo ciclo
sleep.deepsleep(CICLO_SEG * 1000)
