package org.d75gateway.preview

import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.WindowManager
import android.view.WindowInsets
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.ByteArrayInputStream
import kotlin.concurrent.thread

// v0.8.7 deliberately stays in the foreground. No background-service claim.
class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var status: TextView
    private lateinit var startButton: Button
    private var bridge: RadioBridge? = null
    private var working = false
    private var visible = false
    private var destroyed = false
    @Volatile private var allowedPort = -1

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val layout = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        status = TextView(this).apply { text = "Android Preview · 保持前台 / Keep app visible" }
        startButton = Button(this).apply { text = "打开控制面板 / Open dashboard"; setOnClickListener { begin() } }
        val stop = Button(this).apply { text = "停止 / Stop"; setOnClickListener { stopPreview() } }
        web = WebView(this)
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
            setSupportMultipleWindows(false)
            javaScriptCanOpenWindowsAutomatically = false
        }
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean = !allowed(request.url)
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? =
                if (allowed(request.url)) null else WebResourceResponse("text/plain", "UTF-8", 403, "Blocked", emptyMap(), ByteArrayInputStream(ByteArray(0)))
        }
        layout.addView(status); layout.addView(startButton); layout.addView(stop)
        layout.addView(web, LinearLayout.LayoutParams(-1, 0, 1f))
        setContentView(layout)
        if (Build.VERSION.SDK_INT >= 30) layout.setOnApplyWindowInsetsListener { view, insets ->
            val bars = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom)
            insets
        }
        layout.requestApplyInsets()
    }
    private fun allowed(uri: Uri): Boolean = allowedPort > 0 && uri.scheme == "http" && uri.host == "127.0.0.1" && uri.port == allowedPort
    override fun onStart() { super.onStart(); visible = true }
    private fun begin() {
        if (!visible || working || destroyed) return
        if (Build.VERSION.SDK_INT >= 31 && checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.BLUETOOTH_CONNECT), 1); return
        }
        val current = RadioBridge(applicationContext)
        try { if (!current.isReady()) { status.text = "请开启蓝牙 / Enable Bluetooth and pair TH-D75 first"; return } }
        catch (_: SecurityException) { status.text = "需要蓝牙权限 / Bluetooth permission required"; return }
        bridge = current; working = true; startButton.isEnabled = false
        status.text = "启动中 / Starting…"
        thread(name = "d75-python-preview") {
            var message = "已停止 / Stopped"
            try {
                synchronized(Python::class.java) { if (!Python.isStarted()) Python.start(AndroidPlatform(applicationContext)) }
                Python.getInstance().getModule("d75gateway.android_preview").callAttr("run", filesDir.resolve("gateway").absolutePath, current, this)
            } catch (e: Exception) { message = "启动失败 / Preview failed: " + (e.message ?: e.javaClass.simpleName).take(500) }
            finally {
                current.stop()
                runOnUiThread {
                    if (!destroyed && bridge === current) {
                        allowedPort = -1; working = false; bridge = null; startButton.isEnabled = true
                        status.text = message; web.loadUrl("about:blank")
                    }
                }
            }
        }
    }
    // Called by Python with a one-use local dashboard ticket.
    fun ready(url: String) { runOnUiThread {
        if (!destroyed && visible && bridge?.isStopping() == false) {
            val uri = Uri.parse(url)
            if (uri.scheme == "http" && uri.host == "127.0.0.1" && uri.port > 0) {
                allowedPort = uri.port; status.text = "预览版 · 前台运行 / Preview · Foreground only"; web.loadUrl(url)
            }
        }
    } }
    private fun stopPreview() {
        // Native socket close cancels blocking I/O; Python owns final cleanup.
        allowedPort = -1; web.stopLoading(); web.loadUrl("about:blank")
        if (working) { status.text = "停止中 / Stopping…"; bridge?.stop() }
    }
    override fun onStop() { visible = false; stopPreview(); super.onStop() }
    override fun onDestroy() { destroyed = true; bridge?.stop(); web.destroy(); super.onDestroy() }
    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 1 && grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) begin()
        else status.text = "需要蓝牙权限 / Bluetooth permission required"
    }
}
