package org.d75gateway.preview

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebMessage
import android.webkit.WebMessagePort
import android.webkit.WebView
import android.widget.Toast
import org.json.JSONObject
import kotlin.concurrent.thread

// A bounded export-only message port is transferred to the exact current
// loopback origin, never a global JavaScript interface. All disk operations
// use the system document picker; there is no arbitrary path read/write API.
class DashboardFiles(private val activity: Activity, private val web: WebView, private val allowed: (Uri) -> Boolean) {
    companion object {
        private const val OPEN = 88
        private const val SAVE = 89
        private const val LIMIT = 4 * 1024 * 1024
        private val names = mapOf(
            "d75gateway-config.json" to "application/json",
            "d75gateway-favorites.json" to "application/json",
            "d75gateway-host-overrides.json" to "application/json",
            "d75gateway-diagnostics.json" to "application/json",
            "d75gateway-history.json" to "application/json",
            "d75gateway-history.csv" to "text/csv",
            "d75gateway-history.adi" to "text/plain"
        )
    }
    private val main = Handler(Looper.getMainLooper())
    private var port: WebMessagePort? = null
    private var importCallback: ValueCallback<Array<Uri>>? = null
    private var pending: ByteArray? = null
    private var pendingPort: WebMessagePort? = null
    private var saving = false
    private var destroyed = false
    private fun currentAllowed(): Boolean = !destroyed && web.url?.let { allowed(Uri.parse(it)) } == true
    fun attach(uri: Uri) {
        if (!currentAllowed() || !allowed(uri)) return
        closeChannel()
        val origin = Uri.parse("http://127.0.0.1:${uri.port}")
        val ports = web.createWebMessageChannel()
        port = ports[0]
        ports[0].setWebMessageCallback(object : WebMessagePort.WebMessageCallback() {
            override fun onMessage(source: WebMessagePort, message: WebMessage) {
                if (port === source && currentAllowed()) receive(source, message.data ?: "")
            }
        }, main)
        try { web.postWebMessage(WebMessage("d75-export-channel-v1", arrayOf(ports[1])), origin) }
        catch (_: Exception) { closeChannel(); try { ports[1].close() } catch (_: Exception) {} }
    }
    fun closeChannel() { port?.let { try { it.close() } catch (_: Exception) {} }; port = null }
    private fun reply(source: WebMessagePort?, result: String) {
        if (destroyed) return
        if (source != null && source === port) {
            try { source.postMessage(WebMessage(result)); return } catch (_: Exception) {}
        }
        val text = when (result) { "saved" -> "已保存 / Saved"; "cancelled" -> "已取消 / Cancelled"; else -> "保存失败 / Save failed" }
        Toast.makeText(activity, text, Toast.LENGTH_SHORT).show()
    }
    private fun receive(source: WebMessagePort, raw: String) {
        if (saving || pending != null || importCallback != null) { reply(source, "busy"); return }
        try {
            // JSON escaping can at most sextuple a bounded UTF-8 payload.
            if (raw.length > LIMIT * 6 + 512) { reply(source, "too_large"); return }
            val obj = JSONObject(raw)
            if (obj.length() != 2 || !obj.has("name") || !obj.has("text")) throw IllegalArgumentException()
            val name = obj.getString("name"); val mime = names[name] ?: throw IllegalArgumentException()
            val bytes = obj.getString("text").toByteArray(Charsets.UTF_8)
            if (bytes.size > LIMIT) { reply(source, "too_large"); return }
            pending = bytes; pendingPort = source
            activity.startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE); type = mime; putExtra(Intent.EXTRA_TITLE, name)
            }, SAVE)
        } catch (_: Exception) { pending = null; pendingPort = null; reply(source, "failed") }
    }
    fun choose(callback: ValueCallback<Array<Uri>>, params: WebChromeClient.FileChooserParams): Boolean {
        if (!currentAllowed() || pending != null || saving || importCallback != null || params.mode != WebChromeClient.FileChooserParams.MODE_OPEN) {
            callback.onReceiveValue(null); return true
        }
        importCallback = callback
        try {
            // Some providers label JSON as text/plain or octet-stream. The
            // existing bounded JSON validation is still applied by the page.
            activity.startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE); type = "*/*"; putExtra(Intent.EXTRA_ALLOW_MULTIPLE, false)
            }, OPEN)
        } catch (_: Exception) { importCallback = null; callback.onReceiveValue(null) }
        return true
    }
    fun result(requestCode: Int, resultCode: Int, intent: Intent?) {
        val uri = if (resultCode == Activity.RESULT_OK) intent?.data?.takeIf { it.scheme == "content" } else null
        when (requestCode) {
            OPEN -> {
                val callback = importCallback; importCallback = null
                callback?.onReceiveValue(if (currentAllowed() && uri != null) arrayOf(uri) else null)
            }
            SAVE -> {
                val bytes = pending ?: return; val source = pendingPort
                pending = null; pendingPort = null
                if (uri == null) { reply(source, "cancelled"); return }
                if (!currentAllowed() || source !== port) { reply(source, "failed"); return }
                saving = true
                thread(name = "d75-document-export") {
                    val result = try {
                        val stream = activity.contentResolver.openOutputStream(uri, "wt") ?: throw IllegalStateException("Document unavailable")
                        stream.use { it.write(bytes) }; "saved"
                    } catch (_: Exception) { "failed" }
                    main.post { saving = false; reply(source, result) }
                }
            }
        }
    }
    fun destroy() { destroyed = true; closeChannel(); importCallback?.onReceiveValue(null); importCallback = null; pending = null; pendingPort = null }
}
