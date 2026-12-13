package org.d75gateway.preview

import android.Manifest
import android.app.Activity
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.view.WindowInsets
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import java.io.ByteArrayInputStream

// The Activity is a client of the local service. Home, screen lock, file
// choosers and view recreation do not stop the gateway or start another one.
class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var status: TextView
    private lateinit var startButton: Button
    private lateinit var stopButton: Button
    private lateinit var transfers: DashboardFiles
    private var service: GatewayService? = null
    private var bound = false
    private var visible = false
    private var destroyed = false
    private var requesting = false
    private var startRequested = false
    private var requestSerial = 0L
    private var loadedGeneration = -1L
    @Volatile private var allowedPort = -1
    private val handler = Handler(Looper.getMainLooper())
    private val connection = object : ServiceConnection {
        override fun onServiceConnected(name: ComponentName?, binder: IBinder?) {
            val next = (binder as? GatewayService.LocalBinder)?.service()
            if (service !== next) clearDashboard()
            service = next; refreshView()
        }
        override fun onServiceDisconnected(name: ComponentName?) { service = null; clearDashboard(); refreshView() }
    }
    private val tick = object : Runnable {
        override fun run() { if (visible && !destroyed) { refreshView(); handler.postDelayed(this, 500) } }
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val layout = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        status = TextView(this).apply { text = "Android Beta · 后台服务 / Background service" }
        val buttons = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        startButton = Button(this).apply { text = "打开控制面板 / Open dashboard"; isEnabled = false; setOnClickListener { begin() } }
        stopButton = Button(this).apply { text = "退出服务 / Stop service"; isEnabled = false; setOnClickListener { stopGatewayService() } }
        buttons.addView(startButton, LinearLayout.LayoutParams(0, -2, 1f)); buttons.addView(stopButton, LinearLayout.LayoutParams(0, -2, 1f))
        val battery = Button(this).apply {
            text = "电池 / Battery"
            setOnClickListener {
                runCatching { startActivity(android.content.Intent(android.provider.Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)) }
                    .onFailure { android.widget.Toast.makeText(this@MainActivity, "Settings unavailable", android.widget.Toast.LENGTH_SHORT).show() }
            }
        }
        buttons.addView(battery, LinearLayout.LayoutParams(0, -2, 0.8f))
        web = WebView(this)
        transfers = DashboardFiles(this, web) { uri -> allowed(uri) && allowedPort > 0 }
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            // SAF grants one user-selected content URI through the chooser.
            // Content URLs are never allowed as page navigations or subresources.
            allowContentAccess = true
            setSupportMultipleWindows(false)
            javaScriptCanOpenWindowsAutomatically = false
            userAgentString += " D75GatewayAndroid/0.8.9"
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(view: WebView, callback: android.webkit.ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean =
                transfers.choose(callback, params)
        }
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean = !allowed(request.url)
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? =
                if (allowed(request.url)) null else WebResourceResponse("text/plain", "UTF-8", 403, "Blocked", emptyMap(), ByteArrayInputStream(ByteArray(0)))
            override fun onPageStarted(view: WebView, url: String?, favicon: android.graphics.Bitmap?) { transfers.closeChannel() }
            override fun onPageFinished(view: WebView, url: String?) {
                if (!destroyed && url != null && allowed(Uri.parse(url))) transfers.attach(Uri.parse(url))
            }
        }
        layout.addView(status); layout.addView(buttons)
        layout.addView(web, LinearLayout.LayoutParams(-1, 0, 1f))
        setContentView(layout)
        if (Build.VERSION.SDK_INT >= 30) layout.setOnApplyWindowInsetsListener { view, insets ->
            val bars = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
            view.setPadding(bars.left, bars.top, bars.right, bars.bottom); insets
        }
        layout.requestApplyInsets()
    }
    private fun allowed(uri: Uri): Boolean = allowedPort > 0 && uri.scheme == "http" && uri.host == "127.0.0.1" && uri.port == allowedPort && uri.userInfo == null
    override fun onStart() {
        super.onStart(); visible = true
        if (!bound) bound = bindService(Intent(this, GatewayService::class.java), connection, Context.BIND_AUTO_CREATE)
        handler.removeCallbacks(tick); handler.post(tick)
    }
    private fun refreshView() {
        if (destroyed || !visible) return
        val current = service
        if (current == null) { startButton.isEnabled = false; stopButton.isEnabled = false; return }
        val phase = current.phase
        if (phase != "stopped") startRequested = false
        if (phase == "stopped" && startRequested) return
        status.text = current.message
        startButton.isEnabled = (phase == "stopped" || phase == "ready") && !requesting
        stopButton.isEnabled = phase == "starting" || phase == "ready"
        if (phase == "ready") {
            if (loadedGeneration != current.generation && !requesting) openDashboard(current)
        } else if (loadedGeneration != -1L || requesting) clearDashboard()
    }
    private fun begin() {
        if (!visible || destroyed || requesting || startRequested) return
        val current = service ?: return
        if (current.phase == "ready") { openDashboard(current); return }
        if (current.phase != "stopped") return
        if (Build.VERSION.SDK_INT >= 31 && checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.BLUETOOTH_CONNECT), 1); return
        }
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED && !notificationAsked) {
            notificationAsked = true
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 2); return
        }
        try {
            startRequested = true; startButton.isEnabled = false
            status.text = "启动中 / Starting…"
            startForegroundService(Intent(this, GatewayService::class.java).setAction(GatewayService.START))
            // A failed launch may return directly to stopped before the poll.
            handler.postDelayed({ startRequested = false; refreshView() }, 1500)
        } catch (e: Exception) { startRequested = false; status.text = "启动失败 / Start failed: " + (e.message ?: ""); startButton.isEnabled = true }
    }
    private var notificationAsked = false
    private fun openDashboard(current: GatewayService) {
        if (requesting || !visible || current.phase != "ready") return
        requesting = true; startButton.isEnabled = false
        val id = ++requestSerial
        current.requestDashboard { url ->
            if (id != requestSerial || destroyed) return@requestDashboard
            requesting = false
            if (visible && service === current && current.phase == "ready" && url != null) {
                val uri = Uri.parse(url)
                if (uri.scheme == "http" && uri.host == "127.0.0.1" && uri.port > 0 && uri.userInfo == null) {
                    transfers.closeChannel(); allowedPort = uri.port; loadedGeneration = current.generation; web.loadUrl(url)
                }
            }
            // Failed ticket issuance is retryable by the explicit Open button.
            if (url == null) { loadedGeneration = current.generation; status.text = "无法打开面板 / Open dashboard again" }
            startButton.isEnabled = current.phase == "ready" || current.phase == "stopped"
        }
    }
    private fun clearDashboard() {
        requestSerial++; requesting = false; loadedGeneration = -1L; allowedPort = -1
        if (::web.isInitialized && !destroyed) { transfers.closeChannel(); web.stopLoading(); web.loadUrl("about:blank") }
    }
    private fun stopGatewayService() {
        if (service?.phase !in listOf("starting", "ready")) return
        try { startService(Intent(this, GatewayService::class.java).setAction(GatewayService.STOP)); stopButton.isEnabled = false; clearDashboard() }
        catch (e: Exception) { status.text = "停止失败 / Stop failed: " + (e.message ?: "") }
    }
    // Retain the bound reference until Activity destruction. A started service
    // survives when there are no clients, and no extra binding starts a radio.
    override fun onStop() { visible = false; handler.removeCallbacks(tick); super.onStop() }
    override fun onDestroy() {
        destroyed = true; visible = false; handler.removeCallbacksAndMessages(null); requestSerial++
        if (bound) { unbindService(connection); bound = false }
        transfers.destroy(); web.destroy(); super.onDestroy()
    }
    @Deprecated("Activity callback retained for API 29 without additional dependencies")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data); transfers.result(requestCode, resultCode, data)
    }
    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 2 || requestCode == 1 && grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) begin()
        else if (requestCode == 1) status.text = "需要蓝牙权限 / Bluetooth permission required"
    }
}
