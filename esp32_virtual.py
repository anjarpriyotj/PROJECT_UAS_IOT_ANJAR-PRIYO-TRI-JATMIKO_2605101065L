import json
import random
import time
import paho.mqtt.client as mqtt

BROKER = "localhost"
PORT = 1883
USER = "username"
PASSWORD = "PASSWORD_ANDA"
TOPIC_DATA = "praktikum/iot"
TOPIC_KIPAS = "praktikum/iot/kipas"

kipas = "OFF"
suhu = 29.0
kelembapan = 70.0

def on_connect(client, userdata, flags, reason_code, properties):
    print("Koneksi MQTT:", reason_code)
    client.subscribe(TOPIC_KIPAS, qos=1)

def on_message(client, userdata, msg):
    global kipas
    perintah = msg.payload.decode().strip().upper()
    if perintah in ("ON", "OFF"):
        kipas = perintah
        print("Kipas:", kipas)

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="esp32-virtual")
client.username_pw_set(USER, PASSWORD)
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT)
client.loop_start()

try:
    while True:
        # kipas menyala membuat suhu cenderung turun
        arah = -0.3 if kipas == "ON" else 0.2
        suhu = min(36, max(24, suhu + arah + random.uniform(-0.1, 0.1)))
        kelembapan = min(90, max(40, kelembapan + random.uniform(-1, 1)))
        data = {
            "suhu": round(suhu, 1),
            "kelembapan": round(kelembapan, 1),
            "status": "PANAS" if suhu > 31 else "NORMAL",
            "kipas": kipas,
        }
        client.publish(TOPIC_DATA, json.dumps(data))
        print(data)
        time.sleep(2)
except KeyboardInterrupt:
    client.loop_stop()
    client.disconnect()