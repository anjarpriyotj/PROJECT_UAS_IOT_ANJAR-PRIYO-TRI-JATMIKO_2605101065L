# IoT Monitoring Ruangan (Tanpa Hardware)

## Identitas

| Keterangan | Isian |
| --- | --- |
| Nama | Anjar Priyo Tri Jatmiko |
| NIM | 2605101065L |
| Kelas | A |
| Mata Kuliah | Internet of Things |
| Nama Tugas | UAS - Monitoring Suhu dan Kelembapan Ruangan Berbasis IoT |

Sistem pemantauan suhu dan kelembapan ruangan dengan kendali kipas, memakai MQTT (Mosquitto), Node-RED, Docker, dan ESP32 virtual berbasis Python. Semuanya berjalan di satu laptop Windows.

> Data sensor pada proyek ini adalah **simulasi**, bukan hasil pengukuran perangkat fisik.

## Fitur

- Data suhu, kelembapan, status, dan kondisi kipas dikirim tiap 2 detik
- Dashboard berisi gauge, grafik suhu, dan switch kipas
- Broker MQTT dengan username/password
- Persistence dan logging Mosquitto

## Arsitektur

```
ESP32 virtual (Python) <--MQTT--> Mosquitto <--MQTT--> Node-RED --> Dashboard
```

| Topic | Arah | Payload |
| --- | --- | --- |
| `praktikum/iot` | perangkat → dashboard | JSON data sensor |
| `praktikum/iot/kipas` | dashboard → perangkat | `ON` / `OFF` |

Contoh payload:

```json
{"suhu": 29.4, "kelembapan": 70.1, "status": "NORMAL", "kipas": "OFF"}
```

`status` bernilai `PANAS` jika suhu di atas 31 °C.

## Struktur folder

```
iot-ruangan/
├── README.md
├── docker-compose.yml
├── esp32_virtual.py
├── config/
│   ├── mosquitto.conf
│   └── passwd          # dibuat otomatis, jangan dibagikan
├── data/
└── logs/
```

## Prasyarat

- Windows dengan WSL 2
- Docker Desktop (dalam keadaan berjalan)
- Python 3 (sudah masuk PATH)

## Konfigurasi

Jalankan perintah berikut di PowerShell:

```powershell
mkdir iot-ruangan
cd iot-ruangan
mkdir config, data, logs
```

### `docker-compose.yml`

```yaml
services:
  mosquitto:
    image: eclipse-mosquitto:2
    container_name: mosquitto
    restart: unless-stopped
    ports:
      - "1883:1883"
      - "9001:9001"
    volumes:
      - ./config:/mosquitto/config
      - ./data:/mosquitto/data
      - ./logs:/mosquitto/log

  nodered:
    image: nodered/node-red:latest
    container_name: nodered
    restart: unless-stopped
    ports:
      - "1880:1880"
    volumes:
      - nodered_data:/data
    depends_on:
      - mosquitto

volumes:
  nodered_data:
```

### `config/mosquitto.conf`

```
allow_anonymous false
password_file /mosquitto/config/passwd

listener 1883

listener 9001
protocol websockets

persistence true
persistence_location /mosquitto/data/
autosave_interval 300
persistent_client_expiration 1d

log_dest stdout
log_type error
log_type warning
log_type notice
log_type information
connection_messages true
log_timestamp true
```

## Cara menjalankan

### 1. Buat akun MQTT

```powershell
docker compose run --rm --no-deps --entrypoint mosquitto_passwd mosquitto -c /mosquitto/config/passwd username
docker compose run --rm --no-deps --entrypoint sh mosquitto -c "chmod 644 /mosquitto/config/passwd"
```

Opsi `-c` membuat file baru dan **menimpa** file lama. Jangan dipakai saat menambah user.

### 2. Jalankan server

```powershell
docker compose up -d
docker compose ps
```

### 3. Jalankan ESP32 virtual

Simpan kode berikut sebagai `esp32_virtual.py` di folder proyek, isi `PASSWORD`, lalu jalankan.

```python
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
```

```powershell
python -m pip install paho-mqtt
python esp32_virtual.py
```

### 4. Atur Node-RED

1. Buka <http://localhost:1880>.
2. Pasang `@flowfuse/node-red-dashboard` lewat **Manage palette → Install**.
3. Buat alur `mqtt in (praktikum/iot)` → `json` (**Always convert to JavaScript Object**) → node `function` → gauge/chart. Kolom Value pada widget diisi `msg.payload`.
   - Function suhu: `msg.payload = Number(msg.payload.suhu); return msg;`
   - Function kelembapan: `msg.payload = Number(msg.payload.kelembapan); return msg;`
4. Buat alur `switch dashboard` → `mqtt out (praktikum/iot/kipas)`.
5. Isi broker: server `mosquitto`, port `1883`, beserta username dan password.
6. Klik **Deploy**.

| Widget | Sumber data | Pengaturan |
| --- | --- | --- |
| Gauge Suhu | `payload.suhu` | 20–40 °C; hijau 20, kuning 29, merah 31 |
| Gauge Kelembapan | `payload.kelembapan` | 0–100 % |
| Grafik Suhu | `payload.suhu` | Line, rentang 5 menit |
| Switch Kipas | - | payload string `ON` / `OFF` |

### 5. Buka dashboard

<http://localhost:1880/dashboard>

## Pengujian

Pantau semua pesan (ganti `PASSWORD_ANDA`):

```powershell
docker exec -it mosquitto mosquitto_sub -h localhost -u username -P "PASSWORD_ANDA" -t "praktikum/iot/#" -v
```

Nyalakan kipas tanpa dashboard:

```powershell
docker exec -it mosquitto mosquitto_pub -h localhost -u username -P "PASSWORD_ANDA" -t "praktikum/iot/kipas" -m "ON"
```

## Hasil percobaan

Dicatat pada 29 Desember 2026. Ubah status dan tambahkan screenshot setelah pengujian selesai (samarkan password).

| No | Pengujian | Hasil yang diharapkan | Status |
| --- | --- | --- | --- |
| 1 | Menjalankan Mosquitto 2.1.4 | Port 1883 dan 9001 terbuka | Berhasil |
| 2 | Login klien MQTT | Klien `username` tersambung | Berhasil |
| 3 | Publish/subscribe | `Halo MQTT` diterima subscriber | Belum dicatat |
| 4 | Persistence | Pesan offline diterima kembali | Pesan sudah dikirim, penerimaan belum dicatat |
| 5 | ESP32 virtual | `Koneksi MQTT: Success` | Berhasil |
| 6 | Node-RED ke broker | `mqtt in` dan `mqtt out` connected | Berhasil |
| 7 | Dashboard | Gauge dan grafik terisi data | Berhasil |
| 8 | Kendali kipas | Terminal menampilkan `Kipas: ON`, suhu turun | Berhasil untuk ON (35,2 → 29,2 °C, status PANAS → NORMAL); OFF belum dicatat |

### Kendala dan solusi

| Kendala | Penyebab | Solusi |
| --- | --- | --- |
| Kontainer `mosquitto` terus restart | File `passwd` belum ada saat server dijalankan | Buat akun, atur izin, restart |
| `Not authorized` di Python | Password di script tidak cocok | Samakan `PASSWORD` |
| Peringatan `group is not mosquitto` | Kepemilikan file `passwd` | Broker tetap berjalan |
| Segitiga merah pada gauge kelembapan | Pengaturan node belum valid | Diperbaiki, tanda sudah hilang |
| Payload masih `string` | Node `json` belum mengubah teks menjadi object | Pilih Always convert to JavaScript Object |
| Gauge tetap 0 | Value berisi `msg.payload.suhu` padahal function sudah mengirim angka | Ubah Value menjadi `msg.payload` |

## Menghentikan

```powershell
# Ctrl+C di terminal Python, lalu:
docker compose stop
```

`docker compose down -v` akan menghapus volume Node-RED beserta flow yang sudah dibuat.

## Pemecahan masalah

| Gejala | Yang diperiksa |
| --- | --- |
| Kontainer `mosquitto` tidak Up | `docker compose logs mosquitto`; pastikan file `passwd` ada |
| `not authorised` | Username atau password tidak cocok |
| Node-RED tidak connected | Server harus `mosquitto`, bukan `localhost` |
| Python gagal terhubung | Docker berjalan dan port 1883 tidak dipakai program lain |
| Dashboard kosong | Script Python berjalan, group widget benar, sudah Deploy |

## Keamanan

Konfigurasi ini untuk praktikum, tanpa enkripsi TLS. Jangan membuka port 1883, 9001, atau 1880 ke internet, dan jangan membagikan file `passwd` atau password.
#   P R O J E C T _ U A S _ I O T _ A N J A R - P R I Y O - T R I - J A T M I K O _ 2 6 0 5 1 0 1 0 6 5 L  
 