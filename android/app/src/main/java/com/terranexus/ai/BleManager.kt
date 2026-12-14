package com.terranexus.ai

import android.annotation.SuppressLint
import android.bluetooth.*
import android.bluetooth.le.*
import android.content.Context
import android.os.Build
import android.os.Handler
import android.os.Looper
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.*
import java.util.concurrent.atomic.AtomicInteger

data class DiscoveredDevice(
    val name: String,
    val address: String,
    val rssi: Int,
    val device: BluetoothDevice
)

data class RoverTelemetry(
    val protocolVersion: String = "1.0",
    val robotId: String = "terrascout-x1",
    val uptimeMs: Long = 0L,
    val owner: String = "none",
    val authenticated: Boolean = false,
    val estop: Boolean = false,
    val physicalEstop: Boolean = false,
    val pumpActive: Boolean = false,
    val samplingState: String = "IDLE",
    val speed: Double = 0.5,
    val moisturePct: Double? = null,
    val moistureRaw: Int? = null,
    val tempC: Double? = null,
    val humidityPct: Double? = null,
    val obstacleCm: Double? = null,
    val batteryV: Double? = null,
    val armDeg: Int = 15,
    val scoopDeg: Int = 15,
    val dryRaw: Int = 3100,
    val wetRaw: Int = 1250
)

data class SoilSampleRecord(
    val id: String,
    val timestamp: String,
    val zone: String,
    val moisturePct: Double?,
    val tempC: Double?,
    val humidityPct: Double?,
    val note: String
)

enum class BleConnectionState { DISCONNECTED, SCANNING, CONNECTING, CONNECTED }

@SuppressLint("MissingPermission")
class BleManager(private val context: Context) {
    companion object {
        val SERVICE_UUID: UUID = UUID.fromString("7e4a0001-5c3b-4d6e-9f2a-8b1c0d3e4f5a")
        val CHAR_CMD_UUID: UUID = UUID.fromString("7e4a0002-5c3b-4d6e-9f2a-8b1c0d3e4f5a")
        val CHAR_TEL_UUID: UUID = UUID.fromString("7e4a0003-5c3b-4d6e-9f2a-8b1c0d3e4f5a")
        val CHAR_ACK_UUID: UUID = UUID.fromString("7e4a0004-5c3b-4d6e-9f2a-8b1c0d3e4f5a")
        val CCCD_UUID: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
        private const val PREFS_NAME = "terranexus_local_store"
        private const val KEY_SAMPLES = "soil_samples_v1"
    }

    private val bluetoothManager = context.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager
    private val adapter: BluetoothAdapter? get() = bluetoothManager.adapter
    private val handler = Handler(Looper.getMainLooper())
    private val seqCounter = AtomicInteger(0)

    private var gatt: BluetoothGatt? = null
    private var cmdChar: BluetoothGattCharacteristic? = null
    private var telChar: BluetoothGattCharacteristic? = null
    private var ackChar: BluetoothGattCharacteristic? = null
    private var lastDevice: BluetoothDevice? = null
    private var autoReconnect = true
    private var currentPin = "2026"
    private var cccdQueue: ArrayDeque<BluetoothGattCharacteristic> = ArrayDeque()
    private var telBuffer = StringBuilder()
    private var ackBuffer = StringBuilder()

    private val _connectionState = MutableStateFlow(BleConnectionState.DISCONNECTED)
    val connectionState: StateFlow<BleConnectionState> = _connectionState

    private val _devices = MutableStateFlow<List<DiscoveredDevice>>(emptyList())
    val devices: StateFlow<List<DiscoveredDevice>> = _devices

    private val _telemetry = MutableStateFlow(RoverTelemetry())
    val telemetry: StateFlow<RoverTelemetry> = _telemetry

    private val _logs = MutableStateFlow<List<String>>(listOf("TerraNexus AI BLE ready."))
    val logs: StateFlow<List<String>> = _logs

    private val _samples = MutableStateFlow<List<SoilSampleRecord>>(loadLocalSamples())
    val samples: StateFlow<List<SoilSampleRecord>> = _samples

    private fun addLog(msg: String) {
        val ts = SimpleDateFormat("HH:mm:ss", Locale.US).format(Date())
        _logs.value = (listOf("[$ts] $msg") + _logs.value).take(60)
    }

    private val scanCallback = object : ScanCallback() {
        override fun onScanResult(callbackType: Int, result: ScanResult) {
            val dev = result.device ?: return
            val name = result.scanRecord?.deviceName ?: dev.name ?: "Unnamed BLE"
            val hasService = result.scanRecord?.serviceUuids?.any { it.uuid == SERVICE_UUID } == true
            if (!hasService && !name.contains("TerraScout", ignoreCase = true) && !name.contains("ESP32", ignoreCase = true)) {
                return
            }
            val current = _devices.value.toMutableList()
            val idx = current.indexOfFirst { it.address == dev.address }
            val entry = DiscoveredDevice(name, dev.address, result.rssi, dev)
            if (idx >= 0) current[idx] = entry else current.add(entry)
            _devices.value = current.sortedByDescending { it.rssi }
        }

        override fun onScanFailed(errorCode: Int) {
            addLog("BLE scan failed (code=$errorCode)")
            _connectionState.value = BleConnectionState.DISCONNECTED
        }
    }

    fun startScan() {
        val bt = adapter
        if (bt == null || !bt.isEnabled) {
            addLog("Bluetooth is OFF — enable Bluetooth on phone.")
            return
        }
        _devices.value = emptyList()
        _connectionState.value = BleConnectionState.SCANNING
        addLog("Scanning for TerraScout-X1...")
        val settings = ScanSettings.Builder()
            .setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY)
            .build()
        bt.bluetoothLeScanner?.startScan(null, settings, scanCallback)
        handler.postDelayed({
            if (_connectionState.value == BleConnectionState.SCANNING) {
                stopScan()
            }
        }, 10000L)
    }

    fun stopScan() {
        try {
            adapter?.bluetoothLeScanner?.stopScan(scanCallback)
        } catch (_: Exception) {}
        if (_connectionState.value == BleConnectionState.SCANNING) {
            _connectionState.value = BleConnectionState.DISCONNECTED
        }
    }

    fun connect(device: BluetoothDevice, pin: String) {
        stopScan()
        currentPin = pin.ifBlank { "2026" }
        lastDevice = device
        autoReconnect = true
        seqCounter.set(0)
        _connectionState.value = BleConnectionState.CONNECTING
        addLog("Connecting to ${device.name ?: device.address}...")
        gatt?.close()
        gatt = device.connectGatt(context, false, gattCallback, BluetoothDevice.TRANSPORT_LE)
    }

    fun disconnect() {
        autoReconnect = false
        sendCommand("STOP")
        gatt?.disconnect()
        gatt?.close()
        gatt = null
        cmdChar = null
        _connectionState.value = BleConnectionState.DISCONNECTED
        _telemetry.value = RoverTelemetry()
        addLog("Disconnected from TerraScout-X1.")
    }

    private val gattCallback = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) {
            if (newState == BluetoothProfile.STATE_CONNECTED) {
                _connectionState.value = BleConnectionState.CONNECTED
                addLog("GATT connected — requesting MTU 517...")
                g.requestMtu(517)
            } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                _connectionState.value = BleConnectionState.DISCONNECTED
                cmdChar = null
                _telemetry.value = _telemetry.value.copy(authenticated = false, owner = "none")
                addLog("GATT disconnected (status=$status). Motors stopped on rover.")
                g.close()
                if (autoReconnect && lastDevice != null) {
                    handler.postDelayed({
                        if (autoReconnect && _connectionState.value == BleConnectionState.DISCONNECTED) {
                            lastDevice?.let { connect(it, currentPin) }
                        }
                    }, 3000L)
                }
            }
        }

        override fun onMtuChanged(g: BluetoothGatt, mtu: Int, status: Int) {
            addLog("MTU=$mtu — discovering TerraNexus BLE service...")
            g.discoverServices()
        }

        override fun onServicesDiscovered(g: BluetoothGatt, status: Int) {
            val svc = g.getService(SERVICE_UUID)
            if (svc == null) {
                addLog("TerraNexus BLE service not found on device!")
                return
            }
            cmdChar = svc.getCharacteristic(CHAR_CMD_UUID)
            telChar = svc.getCharacteristic(CHAR_TEL_UUID)
            ackChar = svc.getCharacteristic(CHAR_ACK_UUID)
            cccdQueue.clear()
            telChar?.let { cccdQueue.addLast(it) }
            ackChar?.let { cccdQueue.addLast(it) }
            enableNextNotification(g)
        }

        override fun onDescriptorWrite(g: BluetoothGatt, descriptor: BluetoothGattDescriptor, status: Int) {
            if (cccdQueue.isNotEmpty()) {
                enableNextNotification(g)
            } else {
                addLog("Notifications active — authenticating session...")
                sendCommand("AUTH", JSONObject().put("pin", currentPin))
            }
        }

        @Deprecated("Deprecated in API 33")
        override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic) {
            handleIncomingBytes(c.uuid, c.value ?: return)
        }

        override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic, value: ByteArray) {
            handleIncomingBytes(c.uuid, value)
        }
    }

    private fun enableNextNotification(g: BluetoothGatt) {
        val ch = cccdQueue.pollFirst() ?: return
        g.setCharacteristicNotification(ch, true)
        val desc = ch.getDescriptor(CCCD_UUID) ?: return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            g.writeDescriptor(desc, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE)
        } else {
            @Suppress("DEPRECATION")
            desc.setValue(BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE)
            @Suppress("DEPRECATION")
            g.writeDescriptor(desc)
        }
    }

    private fun handleIncomingBytes(uuid: UUID, bytes: ByteArray) {
        val text = String(bytes, Charsets.UTF_8)
        if (uuid == CHAR_TEL_UUID) {
            telBuffer.append(text)
            val nl = telBuffer.indexOf("\n")
            if (nl >= 0) {
                val line = telBuffer.substring(0, nl).trim()
                telBuffer.delete(0, nl + 1)
                parseTelemetry(line)
            } else if (telBuffer.startsWith("{") && telBuffer.endsWith("}")) {
                parseTelemetry(telBuffer.toString())
                telBuffer.clear()
            }
        } else if (uuid == CHAR_ACK_UUID) {
            ackBuffer.append(text)
            val nl = ackBuffer.indexOf("\n")
            if (nl >= 0) {
                val line = ackBuffer.substring(0, nl).trim()
                ackBuffer.delete(0, nl + 1)
                parseAck(line)
            } else if (ackBuffer.startsWith("{") && ackBuffer.endsWith("}")) {
                parseAck(ackBuffer.toString())
                ackBuffer.clear()
            }
        }
    }

    private fun JSONObject.optNullableDouble(key: String): Double? =
        if (isNull(key) || !has(key)) null else optDouble(key).takeIf { !it.isNaN() }

    private fun JSONObject.optNullableInt(key: String): Int? =
        if (isNull(key) || !has(key)) null else optInt(key)

    private fun parseTelemetry(json: String) {
        try {
            val o = JSONObject(json)
            _telemetry.value = RoverTelemetry(
                protocolVersion = o.optString("v", "1.0"),
                robotId = o.optString("rid", "terrascout-x1"),
                uptimeMs = o.optLong("up_ms", 0L),
                owner = o.optString("owner", "ble"),
                authenticated = o.optBoolean("auth", false),
                estop = o.optBoolean("estop", false),
                physicalEstop = o.optBoolean("phys_estop", false),
                pumpActive = o.optBoolean("pump", false),
                samplingState = o.optString("sm_state", "IDLE"),
                speed = o.optDouble("spd", 0.5),
                moisturePct = o.optNullableDouble("moist"),
                moistureRaw = o.optNullableInt("moist_raw"),
                tempC = o.optNullableDouble("temp"),
                humidityPct = o.optNullableDouble("hum"),
                obstacleCm = o.optNullableDouble("obs_cm"),
                batteryV = o.optNullableDouble("bat_v"),
                armDeg = o.optInt("arm", 15),
                scoopDeg = o.optInt("scoop", 15),
                dryRaw = o.optInt("dry_raw", 3100),
                wetRaw = o.optInt("wet_raw", 1250)
            )
        } catch (_: Exception) {}
    }

    private fun parseAck(json: String) {
        try {
            val o = JSONObject(json)
            val st = o.optString("st", "OK")
            val msg = o.optString("msg", "")
            val err = if (o.isNull("err")) "" else " [${o.optString("err")}]"
            addLog("ACK $st: $msg$err")
        } catch (_: Exception) {
            addLog("ACK: $json")
        }
    }

    fun sendCommand(action: String, params: JSONObject = JSONObject()) {
        val g = gatt
        val c = cmdChar
        if (g == null || c == null) {
            if (action != "STOP") addLog("Not connected — cannot send $action")
            return
        }
        val seq = seqCounter.incrementAndGet()
        val frame = JSONObject()
            .put("id", "apk-$seq")
            .put("seq", seq)
            .put("ttl_ms", 15000)
            .put("act", action)
            .put("p", params)
            .toString() + "\n"
        val bytes = frame.toByteArray(Charsets.UTF_8)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            g.writeCharacteristic(c, bytes, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT)
        } else {
            @Suppress("DEPRECATION")
            c.value = bytes
            @Suppress("DEPRECATION")
            g.writeCharacteristic(c)
        }
    }

    fun saveCurrentSample(zone: String, note: String) {
        val t = _telemetry.value
        val rec = SoilSampleRecord(
            id = "SMP-${System.currentTimeMillis() % 100000}",
            timestamp = SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(Date()),
            zone = zone,
            moisturePct = t.moisturePct,
            tempC = t.tempC,
            humidityPct = t.humidityPct,
            note = note
        )
        val updated = listOf(rec) + _samples.value
        _samples.value = updated
        persistLocalSamples(updated)
        addLog("Saved local sample ${rec.id} ($zone)")
    }

    private fun persistLocalSamples(list: List<SoilSampleRecord>) {
        val arr = JSONArray()
        list.take(100).forEach { s ->
            arr.put(
                JSONObject()
                    .put("id", s.id)
                    .put("ts", s.timestamp)
                    .put("zone", s.zone)
                    .put("moist", s.moisturePct ?: JSONObject.NULL)
                    .put("temp", s.tempC ?: JSONObject.NULL)
                    .put("hum", s.humidityPct ?: JSONObject.NULL)
                    .put("note", s.note)
            )
        }
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit().putString(KEY_SAMPLES, arr.toString()).apply()
    }

    private fun loadLocalSamples(): List<SoilSampleRecord> {
        val raw = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .getString(KEY_SAMPLES, null) ?: return emptyList()
        return try {
            val arr = JSONArray(raw)
            (0 until arr.length()).map { i ->
                val o = arr.getJSONObject(i)
                SoilSampleRecord(
                    id = o.optString("id"),
                    timestamp = o.optString("ts"),
                    zone = o.optString("zone", "Zone A"),
                    moisturePct = o.optNullableDouble("moist"),
                    tempC = o.optNullableDouble("temp"),
                    humidityPct = o.optNullableDouble("hum"),
                    note = o.optString("note", "")
                )
            }
        } catch (_: Exception) {
            emptyList()
        }
    }
}
