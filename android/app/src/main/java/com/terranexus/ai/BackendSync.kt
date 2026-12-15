package com.terranexus.ai

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection
import java.net.URL

object BackendSync {
    suspend fun checkHealth(baseUrl: String): String = withContext(Dispatchers.IO) {
        try {
            val clean = baseUrl.trimEnd('/')
            val conn = (URL("$clean/api/health").openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 3000
                readTimeout = 3000
            }
            val code = conn.responseCode
            val body = conn.inputStream.bufferedReader().readText()
            conn.disconnect()
            if (code == 200) "Connected (HTTP 200): $body" else "HTTP $code"
        } catch (e: Exception) {
            "Offline (BLE control remains fully active): ${e.message}"
        }
    }
}
