# TerraScout X1 — Local Wi-Fi, MQTT Broker & ESP32-CAM Gateway Setup

## 1. Closed Local Laboratory Network Topology

For reliability and security at the university robotics lab and hackathon venue, run TerraNexus AI, Mosquitto MQTT, TerraScout X1 (ESP32), and ESP32-CAM on a **dedicated local Wi-Fi router or laptop hotspot** (no public internet exposure required):

```text
[ ESP32 DevKit (TerraScout X1) ] --MQTT(1883)--> [ Lab Laptop: Mosquitto + FastAPI (8000) + Next.js (3000) ]
[ ESP32-CAM (OV2640)           ] --HTTP(80/81)-> [ Lab Laptop Gateway -> POST /api/robot/physical/camera/ingest ]
[ Farmer Tablet / Phone PWA    ] --HTTP(3000)--> [ Lab Laptop: TerraNexus AI Web UI ]
```

## 2. Starting Local Mosquitto MQTT Broker

### Option A: Docker Compose (`full` profile)
```bash
# In TerraNexus-AI repo root:
docker compose --profile full up -d mosquitto
```

### Option B: Native Linux / macOS Mosquitto
```bash
sudo apt install mosquitto mosquitto-clients   # Ubuntu/Debian
mosquitto -p 1883 -v
```

### Verify MQTT Topics Live
```bash
mosquitto_sub -h localhost -p 1883 -t "terranexus/v1/robots/terrascout-x1/#" -v
```
Expected topics (matching `contracts/robot-protocol-v1.json`):
- `terranexus/v1/robots/terrascout-x1/telemetry` (QoS 0, `retain=false`)
- `terranexus/v1/robots/terrascout-x1/commands` (QoS 1, `retain=false` — **NEVER retain**)
- `terranexus/v1/robots/terrascout-x1/acks` (QoS 1, `retain=false`)
- `terranexus/v1/robots/terrascout-x1/events` (QoS 1, `retain=false`)
- `terranexus/v1/robots/terrascout-x1/status` (QoS 1, `retain=true`, LWT enabled)

## 3. ESP32-CAM Endpoints & Laptop Gateway Integration

Once `firmware/terrascout-cam` boots on the lab Wi-Fi (suppose IP is `192.168.4.55`):
- **Status JSON**: `GET http://192.168.4.55/status`
- **JPEG Snapshot**: `GET http://192.168.4.55/capture`
- **Adjust Resolution**: `GET http://192.168.4.55/control?framesize=VGA` (`QVGA`, `VGA`, `SVGA`, `XGA`)
- **Live MJPEG Stream**: `GET http://192.168.4.55:81/stream`

### Connecting ESP32-CAM to TerraNexus AI (Laptop Gateway Loop)
Run this lightweight local relay on the lab laptop so TerraNexus AI's **Robot Control** live preview and **Plant Health** camera capture receive real physical JPEG frames without exposing the ESP32-CAM directly to external networks:

```bash
# Relay a fresh snapshot every 2 seconds into TerraNexus AI (local LAN only):
CAM_IP="192.168.4.55"
while true; do
  curl -sS --max-time 3 "http://${CAM_IP}/capture" -o /tmp/terrascout_frame.jpg && \
  curl -sS --max-time 3 -F "file=@/tmp/terrascout_frame.jpg" \
    "http://127.0.0.1:8000/api/robot/physical/camera/ingest" > /dev/null
  sleep 2
done
```

### Camera Security Rules
- **NEVER** port-forward ports 80/81 or expose the ESP32-CAM stream to the public internet.
- If using shared university Wi-Fi instead of a private hotspot, set `CAM_LOCAL_TOKEN` in `firmware/terrascout-cam/include/secrets.h` and pass `-H "X-TerraScout-Token: <token>"` from the laptop gateway.
