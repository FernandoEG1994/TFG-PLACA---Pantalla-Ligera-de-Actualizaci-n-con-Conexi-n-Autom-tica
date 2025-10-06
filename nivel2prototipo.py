from machine import Pin, ADC, freq
import time, network, urequests, os
from pico_epaper import EPD_2in13_V3_Landscape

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

def leer_bateria(max_reintentos=3):
    for _ in range(max_reintentos):
        gp25.value(1)
        time.sleep_ms(2)

        Pin(29, Pin.IN)
        adc29 = ADC(Pin(29))
        adc03 = ADC(3)

        s29 = s03 = 0
        for __ in range(20):
            s29 += adc29.read_u16()
            s03 += adc03.read_u16()
            time.sleep_ms(5)

        v29 = (s29/20.0)*CONV
        v03 = (s03/20.0)*CONV
        v   = v29 if v29 >= v03 else v03

        pct = 100.0 * (v - EMPTY_BAT) / (FULL_BAT - EMPTY_BAT)
        pct = min(max(pct, 0.0), 100.0)
        return round(v, 3), round(pct, 1)

    return 0.0, 0.0

# ========= WIFI =========
wlan = network.WLAN(network.STA_IF)

def wifi_on():
    wlan.active(True)
    wlan.connect(SSID, PASSWORD)
    t0 = time.ticks_ms()
    while not wlan.isconnected():
        if time.ticks_diff(time.ticks_ms(), t0) > WIFI_TIMEOUT_MS:
            return False
        time.sleep_ms(200)
    return True

def wifi_off():
    try:
        wlan.active(False)
    except:
        pass

# ========= SERVIDOR =========
def get_prof_y_materia():
    try:
        r = urequests.get(URL_JSON)
        j = r.json()
        r.close()
        profesor = (j.get("profesor") or "").strip()
        materia  = (j.get("materia") or "").strip()
        return profesor, materia, "OK"
    except Exception as e:
        print("❌ Error en fetch:", type(e).__name__, e)
        return "", "", "ERR"

# ========= PANTALLA =========
def pintar_pantalla(profesor, materia, vbat, pct, estado="OK"):
    epd = EPD_2in13_V3_Landscape()
    epd.fill(0xFF)

    epd.text("Profesor:", 10, 20, 0x00)
    epd.text(profesor if profesor else "(vacío)", 10, 35, 0x00)

    epd.text("Materia:", 10, 60, 0x00)
    epd.text(materia if materia else "(vacío)", 10, 75, 0x00)

    epd.text("Bat: {:.3f} V  {:.1f}%".format(vbat, pct), 10, 105, 0x00)

    if estado != "OK":
        epd.text(estado, 180, 10, 0x00)

    epd.display(epd.buffer)
    epd.sleep()   # dormir pantalla tras refresco
    time.sleep(1)

def refresco_parcial(vbat, pct):
    """
    Refresca SOLO la zona de la batería en la e-paper usando partial update.
    """
    epd = EPD_2in13_V3_Landscape()
    epd.fill_rect(10, 100, 230, 20, 0xFF)  # limpiar franja batería
    epd.text("Bat: {:.3f} V  {:.1f}%".format(vbat, pct), 10, 105, 0x00)
    epd.display_Partial(epd.buffer)
    epd.sleep()   # dormir pantalla tras refresco parcial

# ========= LOG BATERÍA =========
LOG_FILE = "bateria.csv"

def log_bateria(timestamp, vbat, pct):
    """
    Guarda en bateria.csv una línea con tiempo, voltaje y porcentaje.
    Si el archivo no existe, añade también la cabecera.
    """
    linea = f"{timestamp},{vbat:.3f},{pct:.1f}\n"
    nuevo = not LOG_FILE in os.listdir()

    with open(LOG_FILE, "a", encoding="utf-8") as f:
        if nuevo:
            f.write("timestamp,vbat,pct\n")
        f.write(linea)

# ========= ARRANQUE =========
epd = EPD_2in13_V3_Landscape()
epd.fill(0xFF)
epd.text("...", 120, 60, 0x00)
epd.display(epd.buffer)
time.sleep(1)
epd.Clear()
time.sleep(1)
epd.sleep()

# ========= LOOP PRINCIPAL =========
while True:
    for t in range(0, CICLO_SEG, REFRESCO_PARCIAL_CADA):
        if t == 0:
            # === ciclo "gordo": refresco completo + fetch servidor ===
            freq(125_000_000)   # subir frecuencia
            vbat, pct = leer_bateria()

            profesor, materia, estado = "", "", "SIN_WIFI"
            if wifi_on():
                profesor, materia, estado = get_prof_y_materia()
                wifi_off()

            pintar_pantalla(profesor, materia, vbat, pct, estado)
            log_bateria(time.time(), vbat, pct)
            freq(48_000_000)    # bajar frecuencia
        else:
            # === refresco parcial solo batería/voltaje ===
            freq(125_000_000)
            vbat, pct = leer_bateria()
            refresco_parcial(vbat, pct)
            log_bateria(time.time(), vbat, pct)
            freq(48_000_000)

        # esperar hasta siguiente hito
        time.sleep(REFRESCO_PARCIAL_CADA)
