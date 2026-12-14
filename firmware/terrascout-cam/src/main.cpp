#include <Arduino.h>
#include <WiFi.h>
#include <esp_camera.h>
#include <esp_http_server.h>
#include <esp_task_wdt.h>
#include <cstring>

#include "cam_config.h"

#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.h.example"
#endif

static httpd_handle_t g_ctrl_httpd   = nullptr;
static httpd_handle_t g_stream_httpd = nullptr;
static bool           g_camera_ready = false;
static const char*    g_framesize_label = "VGA";
static uint32_t       g_last_wifi_retry_ms = 0;

static constexpr const char* STREAM_CONTENT_TYPE = "multipart/x-mixed-replace;boundary=terrascoutframe";
static constexpr const char* STREAM_BOUNDARY     = "\r\n--terrascoutframe\r\n";
static constexpr const char* STREAM_PART         = "Content-Type: image/jpeg\r\nContent-Length: %u\r\n\r\n";

static bool checkLocalToken(httpd_req_t* req) {
    if (std::strlen(CAM_LOCAL_TOKEN) == 0) {
        return true; // Closed local lab LAN mode
    }
    char buf[96] = {0};
    if (httpd_req_get_hdr_value_str(req, "X-TerraScout-Token", buf, sizeof(buf)) == ESP_OK) {
        return std::strcmp(buf, CAM_LOCAL_TOKEN) == 0;
    }
    httpd_resp_send_err(req, HTTPD_401_UNAUTHORIZED, "Missing or invalid X-TerraScout-Token");
    return false;
}

static esp_err_t statusHandler(httpd_req_t* req) {
    if (!checkLocalToken(req)) return ESP_FAIL;
    char json[320];
    std::snprintf(
        json, sizeof(json),
        "{\"robot_id\":\"%s\",\"firmware_version\":\"%s\",\"camera_ready\":%s,"
        "\"wifi_connected\":%s,\"ip\":\"%s\",\"rssi\":%d,\"framesize\":\"%s\","
        "\"access_policy\":\"local_network_only\"}",
        CAM_ROBOT_ID,
        CAM_FIRMWARE_VERSION,
        g_camera_ready ? "true" : "false",
        (WiFi.status() == WL_CONNECTED) ? "true" : "false",
        WiFi.localIP().toString().c_str(),
        WiFi.RSSI(),
        g_framesize_label
    );
    httpd_resp_set_type(req, "application/json");
    return httpd_resp_send(req, json, HTTPD_RESP_USE_STRLEN);
}

static esp_err_t captureHandler(httpd_req_t* req) {
    if (!checkLocalToken(req)) return ESP_FAIL;
    if (!g_camera_ready) {
        return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera not initialized");
    }
    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb) {
        return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera capture failed");
    }
    httpd_resp_set_type(req, "image/jpeg");
    httpd_resp_set_hdr(req, "Content-Disposition", "inline; filename=terrascout-capture.jpg");
    esp_err_t res = httpd_resp_send(req, reinterpret_cast<const char*>(fb->buf), fb->len);
    esp_camera_fb_return(fb);
    return res;
}

static esp_err_t controlHandler(httpd_req_t* req) {
    if (!checkLocalToken(req)) return ESP_FAIL;
    char query[96] = {0};
    char val[24]   = {0};
    if (httpd_req_get_url_query_str(req, query, sizeof(query)) != ESP_OK ||
        httpd_query_key_value(query, "framesize", val, sizeof(val)) != ESP_OK) {
        return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Specify ?framesize=QVGA|VGA|SVGA|XGA");
    }
    framesize_t fs = FRAMESIZE_VGA;
    if (std::strcmp(val, "QVGA") == 0)      { fs = FRAMESIZE_QVGA; g_framesize_label = "QVGA"; }
    else if (std::strcmp(val, "VGA") == 0)  { fs = FRAMESIZE_VGA;  g_framesize_label = "VGA";  }
    else if (std::strcmp(val, "SVGA") == 0) { fs = FRAMESIZE_SVGA; g_framesize_label = "SVGA"; }
    else if (std::strcmp(val, "XGA") == 0)  { fs = FRAMESIZE_XGA;  g_framesize_label = "XGA";  }
    else {
        return httpd_resp_send_err(req, HTTPD_400_BAD_REQUEST, "Unsupported framesize");
    }

    sensor_t* s = esp_camera_sensor_get();
    if (!s || s->set_framesize(s, fs) != 0) {
        return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Failed to update framesize");
    }
    httpd_resp_set_type(req, "application/json");
    char resp[96];
    std::snprintf(resp, sizeof(resp), "{\"updated\":true,\"framesize\":\"%s\"}", g_framesize_label);
    return httpd_resp_send(req, resp, HTTPD_RESP_USE_STRLEN);
}

static esp_err_t streamHandler(httpd_req_t* req) {
    if (!checkLocalToken(req)) return ESP_FAIL;
    if (!g_camera_ready) {
        return httpd_resp_send_err(req, HTTPD_500_INTERNAL_SERVER_ERROR, "Camera not initialized");
    }
    esp_err_t res = httpd_resp_set_type(req, STREAM_CONTENT_TYPE);
    if (res != ESP_OK) return res;

    char part_buf[64];
    while (true) {
        camera_fb_t* fb = esp_camera_fb_get();
        if (!fb) {
            res = ESP_FAIL;
            break;
        }
        int hlen = std::snprintf(part_buf, sizeof(part_buf), STREAM_PART, static_cast<unsigned>(fb->len));
        res = httpd_resp_send_chunk(req, STREAM_BOUNDARY, std::strlen(STREAM_BOUNDARY));
        if (res == ESP_OK) res = httpd_resp_send_chunk(req, part_buf, hlen);
        if (res == ESP_OK) res = httpd_resp_send_chunk(req, reinterpret_cast<const char*>(fb->buf), fb->len);
        esp_camera_fb_return(fb);
        if (res != ESP_OK) break;
        delay(30); // ~30 fps cap; yield to Wi-Fi stack
    }
    return res;
}

static bool initCamera() {
    camera_config_t cfg = {};
    cfg.ledc_channel = LEDC_CHANNEL_0;
    cfg.ledc_timer   = LEDC_TIMER_0;
    cfg.pin_d0       = Y2_GPIO_NUM;
    cfg.pin_d1       = Y3_GPIO_NUM;
    cfg.pin_d2       = Y4_GPIO_NUM;
    cfg.pin_d3       = Y5_GPIO_NUM;
    cfg.pin_d4       = Y6_GPIO_NUM;
    cfg.pin_d5       = Y7_GPIO_NUM;
    cfg.pin_d6       = Y8_GPIO_NUM;
    cfg.pin_d7       = Y9_GPIO_NUM;
    cfg.pin_xclk     = XCLK_GPIO_NUM;
    cfg.pin_pclk     = PCLK_GPIO_NUM;
    cfg.pin_vsync    = VSYNC_GPIO_NUM;
    cfg.pin_href     = HREF_GPIO_NUM;
    cfg.pin_sccb_sda = SIOD_GPIO_NUM;
    cfg.pin_sccb_scl = SIOC_GPIO_NUM;
    cfg.pin_pwdn     = PWDN_GPIO_NUM;
    cfg.pin_reset    = RESET_GPIO_NUM;
    cfg.xclk_freq_hz = 20000000;
    cfg.pixel_format = PIXFORMAT_JPEG;
    cfg.frame_size   = psramFound() ? FRAMESIZE_VGA : FRAMESIZE_QVGA;
    cfg.jpeg_quality = psramFound() ? 12 : 16;
    cfg.fb_count     = psramFound() ? 2 : 1;

    if (esp_camera_init(&cfg) != ESP_OK) {
        return false;
    }
    g_framesize_label = psramFound() ? "VGA" : "QVGA";
    return true;
}

static void startServers() {
    httpd_config_t ctrl_cfg = HTTPD_DEFAULT_CONFIG();
    ctrl_cfg.server_port = CAM_HTTP_PORT;
    if (httpd_start(&g_ctrl_httpd, &ctrl_cfg) == ESP_OK) {
        httpd_uri_t u_status  = {"/status",  HTTP_GET, statusHandler,  nullptr};
        httpd_uri_t u_capture = {"/capture", HTTP_GET, captureHandler, nullptr};
        httpd_uri_t u_control = {"/control", HTTP_GET, controlHandler, nullptr};
        httpd_register_uri_handler(g_ctrl_httpd, &u_status);
        httpd_register_uri_handler(g_ctrl_httpd, &u_capture);
        httpd_register_uri_handler(g_ctrl_httpd, &u_control);
    }

    httpd_config_t stream_cfg = HTTPD_DEFAULT_CONFIG();
    stream_cfg.server_port = CAM_STREAM_PORT;
    stream_cfg.ctrl_port   = ctrl_cfg.ctrl_port + 1;
    if (httpd_start(&g_stream_httpd, &stream_cfg) == ESP_OK) {
        httpd_uri_t u_stream = {"/stream", HTTP_GET, streamHandler, nullptr};
        httpd_register_uri_handler(g_stream_httpd, &u_stream);
    }
}

void setup() {
    Serial.begin(115200);
    Serial.printf("\n[TerraScout CAM] Booting %s (local-only mode)\n", CAM_FIRMWARE_VERSION);

    esp_task_wdt_init(CAM_WDT_TIMEOUT_S, true);
    esp_task_wdt_add(nullptr);

    g_camera_ready = initCamera();
    Serial.printf("[TerraScout CAM] Camera init: %s\n", g_camera_ready ? "OK" : "FAILED");

    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin(CAM_WIFI_SSID, CAM_WIFI_PASSWORD);

    startServers();
}

void loop() {
    esp_task_wdt_reset();
    uint32_t now = millis();
    if (WiFi.status() != WL_CONNECTED && (now - g_last_wifi_retry_ms) >= 5000) {
        g_last_wifi_retry_ms = now;
        Serial.println("[TerraScout CAM] Wi-Fi disconnected, attempting reconnect...");
        WiFi.reconnect();
    }
    delay(20);
}
