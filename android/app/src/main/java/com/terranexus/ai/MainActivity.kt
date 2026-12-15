package com.terranexus.ai

import android.Manifest
import android.os.Build
import android.os.Bundle
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import kotlinx.coroutines.launch
import org.json.JSONObject
import kotlin.math.roundToInt

private val ForestGreen = Color(0xFF14532D)
private val ForestAccent = Color(0xFF16A34A)
private val DesertAmber = Color(0xFFD97706)
private val CrimsonStop = Color(0xFFDC2626)
private val SandBg = Color(0xFFF5F0E6)
private val DarkCard = Color(0xFF1E293B)

class MainActivity : ComponentActivity() {
    private lateinit var ble: BleManager

    private val permLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { /* Permissions handled; user can tap Scan */ }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        ble = BleManager(applicationContext)
        requestBlePermissions()

        setContent {
            TerraNexusApp(ble = ble, onRequestPermissions = { requestBlePermissions() })
        }
    }

    override fun onDestroy() {
        ble.disconnect()
        super.onDestroy()
    }

    private fun requestBlePermissions() {
        val perms = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            arrayOf(
                Manifest.permission.BLUETOOTH_SCAN,
                Manifest.permission.BLUETOOTH_CONNECT
            )
        } else {
            arrayOf(
                Manifest.permission.ACCESS_FINE_LOCATION,
                Manifest.permission.BLUETOOTH,
                Manifest.permission.BLUETOOTH_ADMIN
            )
        }
        permLauncher.launch(perms)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TerraNexusApp(ble: BleManager, onRequestPermissions: () -> Unit) {
    var isArabic by remember { mutableStateOf(false) }
    var activeTab by remember { mutableIntStateOf(0) }
    var pinInput by remember { mutableStateOf("2026") }
    var camUrl by remember { mutableStateOf("http://192.168.4.1/stream") }
    var backendUrl by remember { mutableStateOf("http://192.168.1.100:8000") }
    var backendStatus by remember { mutableStateOf("Not checked (offline BLE ready)") }
    var speed by remember { mutableFloatStateOf(0.50f) }
    var armSlider by remember { mutableFloatStateOf(15f) }
    var scoopSlider by remember { mutableFloatStateOf(15f) }
    var dryInput by remember { mutableStateOf("3100") }
    var wetInput by remember { mutableStateOf("1250") }
    var pumpSec by remember { mutableFloatStateOf(3f) }
    var zoneName by remember { mutableStateOf("Zone A") }

    val connState by ble.connectionState.collectAsState()
    val devices by ble.devices.collectAsState()
    val tel by ble.telemetry.collectAsState()
    val logs by ble.logs.collectAsState()
    val samples by ble.samples.collectAsState()
    val scope = rememberCoroutineScope()

    val s = if (isArabic) AR_STRINGS else EN_STRINGS
    val layoutDir = if (isArabic) LayoutDirection.Rtl else LayoutDirection.Ltr

    val colorScheme = darkColorScheme(
        primary = ForestAccent,
        secondary = DesertAmber,
        error = CrimsonStop,
        background = Color(0xFF0F172A),
        surface = DarkCard
    )

    CompositionLocalProvider(LocalLayoutDirection provides layoutDir) {
        MaterialTheme(colorScheme = colorScheme) {
            Scaffold(
                topBar = {
                    TopAppBar(
                        colors = TopAppBarDefaults.topAppBarColors(containerColor = ForestGreen),
                        title = {
                            Column {
                                Text(s.appTitle, fontWeight = FontWeight.ExtraBold, fontSize = 17.sp, color = Color.White)
                                val pill = when (connState) {
                                    BleConnectionState.CONNECTED -> if (tel.authenticated) "${s.connected} (BLE Auth)" else "${s.connected} (Auth...)"
                                    BleConnectionState.CONNECTING -> s.connecting
                                    BleConnectionState.SCANNING -> s.scanning
                                    BleConnectionState.DISCONNECTED -> s.disconnected
                                }
                                Text(pill, fontSize = 11.sp, color = Color(0xFFBBF7D0))
                            }
                        },
                        actions = {
                            TextButton(onClick = { isArabic = !isArabic }) {
                                Text(if (isArabic) "EN" else "عربي", color = Color.White, fontWeight = FontWeight.Bold)
                            }
                            Button(
                                onClick = { ble.sendCommand("EMERGENCY_STOP") },
                                colors = ButtonDefaults.buttonColors(containerColor = CrimsonStop),
                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                modifier = Modifier.padding(end = 8.dp)
                            ) {
                                Text(s.estop, fontWeight = FontWeight.Black, fontSize = 12.sp, color = Color.White)
                            }
                        }
                    )
                },
                bottomBar = {
                    NavigationBar(containerColor = Color(0xFF0B1120)) {
                        val tabs = listOf(
                            Triple(s.tabConnect, Icons.Default.Bluetooth, 0),
                            Triple(s.tabDrive, Icons.Default.Gamepad, 1),
                            Triple(s.tabSoil, Icons.Default.Eco, 2),
                            Triple(s.tabCam, Icons.Default.Videocam, 3),
                            Triple(s.tabHistory, Icons.Default.History, 4)
                        )
                        tabs.forEach { (label, icon, idx) ->
                            NavigationBarItem(
                                selected = activeTab == idx,
                                onClick = { activeTab = idx },
                                icon = { Icon(icon, contentDescription = label) },
                                label = { Text(label, fontSize = 11.sp) }
                            )
                        }
                    }
                }
            ) { pad ->
                Column(modifier = Modifier.padding(pad).fillMaxSize().padding(12.dp)) {
                    if (tel.estop || tel.physicalEstop) {
                        Card(
                            colors = CardDefaults.cardColors(containerColor = Color(0xFF7F1D1D)),
                            modifier = Modifier.fillMaxWidth().padding(bottom = 10.dp)
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth().padding(10.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    if (tel.physicalEstop) "PHYSICAL E-STOP LATCHED" else "E-STOP LATCHED",
                                    color = Color.White, fontWeight = FontWeight.Bold, fontSize = 13.sp
                                )
                                Button(
                                    onClick = { ble.sendCommand("RESET_ESTOP") },
                                    enabled = !tel.physicalEstop,
                                    colors = ButtonDefaults.buttonColors(containerColor = DesertAmber)
                                ) { Text(s.resetEstop, fontSize = 12.sp) }
                            }
                        }
                    }

                    when (activeTab) {
                        0 -> ConnectTab(
                            s = s,
                            connState = connState,
                            devices = devices,
                            pinInput = pinInput,
                            onPinChange = { pinInput = it },
                            tel = tel,
                            logs = logs,
                            onScan = { onRequestPermissions(); ble.startScan() },
                            onConnect = { ble.connect(it.device, pinInput) },
                            onDisconnect = { ble.disconnect() }
                        )
                        1 -> DriveTab(
                            s = s,
                            connected = connState == BleConnectionState.CONNECTED && tel.authenticated,
                            speed = speed,
                            tel = tel,
                            onSpeedChange = {
                                speed = it
                                ble.sendCommand("SET_SPEED", JSONObject().put("spd", it.toDouble()))
                            },
                            onMove = { dir ->
                                ble.sendCommand("MOVE", JSONObject().put("dir", dir).put("spd", speed.toDouble()))
                            },
                            onStop = { ble.sendCommand("STOP") }
                        )
                        2 -> SoilPumpTab(
                            s = s,
                            connected = connState == BleConnectionState.CONNECTED && tel.authenticated,
                            tel = tel,
                            armSlider = armSlider,
                            scoopSlider = scoopSlider,
                            dryInput = dryInput,
                            wetInput = wetInput,
                            pumpSec = pumpSec,
                            zoneName = zoneName,
                            onArmChange = { armSlider = it },
                            onArmSend = { ble.sendCommand("SET_SERVO", JSONObject().put("ch", "arm").put("deg", armSlider.roundToInt())) },
                            onScoopChange = { scoopSlider = it },
                            onScoopSend = { ble.sendCommand("SET_SERVO", JSONObject().put("ch", "scoop").put("deg", scoopSlider.roundToInt())) },
                            onSample = { ble.sendCommand("SAMPLE_SOIL") },
                            onRefreshSensors = { ble.sendCommand("READ_SENSORS") },
                            onDryChange = { dryInput = it },
                            onWetChange = { wetInput = it },
                            onCalibrate = {
                                val d = dryInput.toIntOrNull() ?: 3100
                                val w = wetInput.toIntOrNull() ?: 1250
                                ble.sendCommand("CALIBRATE_MOISTURE", JSONObject().put("dry_raw", d).put("wet_raw", w))
                            },
                            onPumpSecChange = { pumpSec = it },
                            onPumpStart = { ble.sendCommand("PUMP_ON", JSONObject().put("dur_s", pumpSec.roundToInt())) },
                            onPumpStop = { ble.sendCommand("PUMP_OFF") },
                            onZoneChange = { zoneName = it },
                            onSaveLocal = { ble.saveCurrentSample(zoneName, "BLE field sample") }
                        )
                        3 -> CameraTab(s = s, camUrl = camUrl, onUrlChange = { camUrl = it })
                        4 -> HistoryTab(
                            s = s,
                            samples = samples,
                            backendUrl = backendUrl,
                            backendStatus = backendStatus,
                            onBackendUrlChange = { backendUrl = it },
                            onCheckBackend = {
                                scope.launch { backendStatus = BackendSync.checkHealth(backendUrl) }
                            }
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ConnectTab(
    s: UiStrings,
    connState: BleConnectionState,
    devices: List<DiscoveredDevice>,
    pinInput: String,
    onPinChange: (String) -> Unit,
    tel: RoverTelemetry,
    logs: List<String>,
    onScan: () -> Unit,
    onConnect: (DiscoveredDevice) -> Unit,
    onDisconnect: () -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.fillMaxSize()) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            OutlinedTextField(
                value = pinInput,
                onValueChange = onPinChange,
                label = { Text(s.pinLabel) },
                singleLine = true,
                modifier = Modifier.weight(1f)
            )
            if (connState == BleConnectionState.CONNECTED) {
                Button(onClick = onDisconnect, colors = ButtonDefaults.buttonColors(containerColor = CrimsonStop)) {
                    Text(s.disconnect)
                }
            } else {
                Button(onClick = onScan, colors = ButtonDefaults.buttonColors(containerColor = ForestAccent)) {
                    Text(s.scan)
                }
            }
        }

        if (devices.isNotEmpty()) {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Discovered TerraScout Devices", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                    devices.forEach { d ->
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column {
                                Text(d.name, fontWeight = FontWeight.SemiBold)
                                Text("${d.address} | RSSI ${d.rssi} dBm", fontSize = 11.sp, color = Color.Gray)
                            }
                            Button(onClick = { onConnect(d) }) { Text("Connect") }
                        }
                    }
                }
            }
        }

        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(10.dp)) {
                Text("Hardware Diagnostics", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                Text(
                    "Protocol v${tel.protocolVersion} | Owner: ${tel.owner} | Auth: ${tel.authenticated} | Uptime: ${tel.uptimeMs / 1000}s | FSM: ${tel.samplingState}",
                    fontSize = 11.sp, color = Color(0xFF94A3B8)
                )
            }
        }

        Card(modifier = Modifier.fillMaxWidth().weight(1f)) {
            LazyColumn(modifier = Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                items(logs) { line ->
                    Text(line, fontSize = 11.sp, color = Color(0xFFCBD5E1))
                }
            }
        }
    }
}

@Composable
private fun HoldButton(
    label: String,
    enabled: Boolean,
    color: Color,
    modifier: Modifier = Modifier,
    onPress: () -> Unit,
    onRelease: () -> Unit
) {
    val bg = if (enabled) color else Color(0xFF334155)
    Box(
        contentAlignment = Alignment.Center,
        modifier = modifier
            .height(68.dp)
            .clip(RoundedCornerShape(14.dp))
            .background(bg)
            .pointerInput(enabled) {
                if (!enabled) return@pointerInput
                detectTapGestures(
                    onPress = {
                        onPress()
                        try {
                            tryAwaitRelease()
                        } finally {
                            onRelease()
                        }
                    }
                )
            }
    ) {
        Text(label, fontWeight = FontWeight.ExtraBold, fontSize = 15.sp, color = Color.White)
    }
}

@Composable
private fun DriveTab(
    s: UiStrings,
    connected: Boolean,
    speed: Float,
    tel: RoverTelemetry,
    onSpeedChange: (Float) -> Unit,
    onMove: (String) -> Unit,
    onStop: () -> Unit
) {
    Column(
        modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text(s.holdToDrive, fontSize = 12.sp, color = Color(0xFFCBD5E1))
        val obsText = tel.obstacleCm?.let { "${"%.1f".format(it)} cm" } ?: s.unavailable
        val obsWarn = (tel.obstacleCm ?: 999.0) < 35.0
        Card(
            colors = CardDefaults.cardColors(containerColor = if (obsWarn) Color(0xFF7F1D1D) else DarkCard),
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(
                "${s.obstacle}: $obsText ${if (obsWarn) "— FORWARD BLOCKED (<35 cm)" else ""}",
                modifier = Modifier.padding(10.dp),
                fontWeight = FontWeight.Bold,
                fontSize = 13.sp
            )
        }

        // D-Pad
        HoldButton(s.forward, connected, ForestAccent, Modifier.fillMaxWidth(0.5f), { onMove("forward") }, onStop)
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            HoldButton(s.left, connected, Color(0xFF2563EB), Modifier.weight(1f), { onMove("left") }, onStop)
            Button(
                onClick = onStop,
                colors = ButtonDefaults.buttonColors(containerColor = DesertAmber),
                modifier = Modifier.weight(1f).height(68.dp),
                shape = RoundedCornerShape(14.dp)
            ) { Text(s.stop, fontWeight = FontWeight.Black, fontSize = 15.sp) }
            HoldButton(s.right, connected, Color(0xFF2563EB), Modifier.weight(1f), { onMove("right") }, onStop)
        }
        HoldButton(s.reverse, connected, ForestAccent, Modifier.fillMaxWidth(0.5f), { onMove("reverse") }, onStop)

        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp)) {
                Text("${s.speed}: ${(speed * 100).roundToInt()}% (max 85%)", fontWeight = FontWeight.Bold)
                Slider(
                    value = speed,
                    onValueChange = onSpeedChange,
                    valueRange = 0.15f..0.85f
                )
            }
        }
    }
}

@Composable
private fun SoilPumpTab(
    s: UiStrings,
    connected: Boolean,
    tel: RoverTelemetry,
    armSlider: Float,
    scoopSlider: Float,
    dryInput: String,
    wetInput: String,
    pumpSec: Float,
    zoneName: String,
    onArmChange: (Float) -> Unit,
    onArmSend: () -> Unit,
    onScoopChange: (Float) -> Unit,
    onScoopSend: () -> Unit,
    onSample: () -> Unit,
    onRefreshSensors: () -> Unit,
    onDryChange: (String) -> Unit,
    onWetChange: (String) -> Unit,
    onCalibrate: () -> Unit,
    onPumpSecChange: (Float) -> Unit,
    onPumpStart: () -> Unit,
    onPumpStop: () -> Unit,
    onZoneChange: (String) -> Unit,
    onSaveLocal: () -> Unit
) {
    Column(
        modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        // Live Nullable Sensor Cards (NEVER fabricated zeros)
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("Live Physical Telemetry (null-safe)", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                    TextButton(onClick = onRefreshSensors, enabled = connected) { Text("Refresh") }
                }
                Text("${s.moisture}: ${tel.moisturePct?.let { "${"%.1f".format(it)}% (raw ${tel.moistureRaw ?: "--"})" } ?: s.unavailable}")
                Text("${s.airTemp}: ${tel.tempC?.let { "${"%.1f".format(it)} °C" } ?: s.unavailable}")
                Text("${s.humidity}: ${tel.humidityPct?.let { "${"%.1f".format(it)} %" } ?: s.unavailable}")
                Text("${s.battery}: ${tel.batteryV?.let { "${"%.2f".format(it)} V" } ?: s.unavailable}")
            }
        }

        // Servos & Automated Soil Sampling
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Sampling Arm & Scoop (15°–165°) | FSM: ${tel.samplingState}", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                Text("Arm: ${armSlider.roundToInt()}° (rover: ${tel.armDeg}°)")
                Slider(value = armSlider, onValueChange = onArmChange, onValueChangeFinished = onArmSend, valueRange = 15f..165f, enabled = connected)
                Text("Scoop: ${scoopSlider.roundToInt()}° (rover: ${tel.scoopDeg}°)")
                Slider(value = scoopSlider, onValueChange = onScoopChange, onValueChangeFinished = onScoopSend, valueRange = 15f..165f, enabled = connected)
                Button(onClick = onSample, enabled = connected, modifier = Modifier.fillMaxWidth()) {
                    Text(s.runSampling)
                }
            }
        }

        // Bounded Plain-Water Pump Control
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Bounded Plain-Water Irrigation (${pumpSec.roundToInt()} s)", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                Slider(value = pumpSec, onValueChange = onPumpSecChange, valueRange = 1f..30f, enabled = connected)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        onClick = onPumpStart,
                        enabled = connected && !tel.pumpActive,
                        colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF0891B2)),
                        modifier = Modifier.weight(1f)
                    ) { Text(s.approvePump, fontSize = 12.sp) }
                    Button(
                        onClick = onPumpStop,
                        enabled = connected,
                        colors = ButtonDefaults.buttonColors(containerColor = CrimsonStop)
                    ) { Text(s.stopPump, fontSize = 12.sp) }
                }
            }
        }

        // Two-Point Moisture Calibration
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Soil Moisture 2-Point Calibration (NVS)", fontWeight = FontWeight.Bold, fontSize = 13.sp)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(value = dryInput, onValueChange = onDryChange, label = { Text("Dry Raw") }, modifier = Modifier.weight(1f))
                    OutlinedTextField(value = wetInput, onValueChange = onWetChange, label = { Text("Wet Raw") }, modifier = Modifier.weight(1f))
                }
                Button(onClick = onCalibrate, enabled = connected, modifier = Modifier.fillMaxWidth()) { Text(s.calibrate) }
            }
        }

        // Save Local Sample
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            OutlinedTextField(value = zoneName, onValueChange = onZoneChange, label = { Text("Zone") }, modifier = Modifier.weight(1f))
            Button(onClick = onSaveLocal) { Text(s.saveSample, fontSize = 12.sp) }
        }
    }
}

@Composable
private fun CameraTab(s: UiStrings, camUrl: String, onUrlChange: (String) -> Unit) {
    var reloadNonce by remember { mutableIntStateOf(0) }
    Column(modifier = Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(s.camStreamTitle, fontWeight = FontWeight.Bold, fontSize = 14.sp)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            OutlinedTextField(value = camUrl, onValueChange = onUrlChange, label = { Text("MJPEG Stream URL") }, modifier = Modifier.weight(1f), singleLine = true)
            Button(onClick = { reloadNonce++ }) { Text("Load") }
        }
        Card(modifier = Modifier.fillMaxWidth().weight(1f)) {
            key(reloadNonce) {
                AndroidView(
                    factory = { ctx ->
                        WebView(ctx).apply {
                            webViewClient = WebViewClient()
                            settings.loadWithOverviewMode = true
                            settings.useWideViewPort = true
                            loadUrl(camUrl)
                        }
                    },
                    modifier = Modifier.fillMaxSize()
                )
            }
        }
    }
}

@Composable
private fun HistoryTab(
    s: UiStrings,
    samples: List<SoilSampleRecord>,
    backendUrl: String,
    backendStatus: String,
    onBackendUrlChange: (String) -> Unit,
    onCheckBackend: () -> Unit
) {
    Column(modifier = Modifier.fillMaxSize(), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(s.backendOptional, fontWeight = FontWeight.Bold, fontSize = 13.sp)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    OutlinedTextField(value = backendUrl, onValueChange = onBackendUrlChange, label = { Text("Backend URL") }, modifier = Modifier.weight(1f), singleLine = true)
                    Button(onClick = onCheckBackend) { Text("Test") }
                }
                Text(backendStatus, fontSize = 11.sp, color = Color(0xFF94A3B8))
            }
        }

        Text("Local Offline Soil Samples (${samples.size})", fontWeight = FontWeight.Bold, fontSize = 14.sp)
        LazyColumn(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            items(samples) { rec ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(10.dp)) {
                        Text("${rec.id} — ${rec.zone} (${rec.timestamp})", fontWeight = FontWeight.Bold, fontSize = 12.sp)
                        Text(
                            "Moisture: ${rec.moisturePct?.let { "${"%.1f".format(it)}%" } ?: "--"} | Temp: ${rec.tempC?.let { "${"%.1f".format(it)}°C" } ?: "--"} | Hum: ${rec.humidityPct?.let { "${"%.1f".format(it)}%" } ?: "--"}",
                            fontSize = 11.sp, color = Color(0xFFCBD5E1)
                        )
                    }
                }
            }
        }
    }
}
