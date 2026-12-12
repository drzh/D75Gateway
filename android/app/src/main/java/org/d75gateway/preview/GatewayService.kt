package org.d75gateway.preview

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.os.Binder
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import kotlin.concurrent.thread

// The started service, not a WebView or Activity, owns the Python runtime
// lifetime. All state transitions happen on the main thread. A new worker may
// not start until the previous Python context has fully released ownership.
class GatewayService : Service() {
    companion object {
        const val START = "org.d75gateway.preview.START"
        const val STOP = "org.d75gateway.preview.STOP"
        private const val CHANNEL = "gateway_service"
        private const val NOTIFICATION_ID = 75
    }
    inner class LocalBinder : Binder() { fun service() = this@GatewayService }
    private val binder = LocalBinder()
    private val main = Handler(Looper.getMainLooper())
    private var bridge: RadioBridge? = null
    private var session: PyObject? = null
    private var wakeLock: PowerManager.WakeLock? = null
    private var destroyed = false
    var phase = "stopped"
        private set
    var message = "已停止 / Stopped"
        private set
    var generation = 0L
        private set
    override fun onBind(intent: Intent?): IBinder = binder

    private fun notification(text: String): Notification {
        val manager = checkNotNull(getSystemService(NotificationManager::class.java))
        manager.createNotificationChannel(NotificationChannel(CHANNEL, "D75Gateway", NotificationManager.IMPORTANCE_LOW))
        val flags = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        val open = PendingIntent.getActivity(this, 1, Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP), flags)
        val stop = PendingIntent.getService(this, 2, Intent(this, GatewayService::class.java).setAction(STOP), flags)
        return Notification.Builder(this, CHANNEL)
            .setSmallIcon(android.R.drawable.stat_notify_sync)
            .setContentTitle("D75Gateway Beta")
            .setContentText(text).setContentIntent(open)
            .setOngoing(true).setOnlyAlertOnce(true).setShowWhen(false)
            .addAction(Notification.Action.Builder(android.R.drawable.ic_menu_close_clear_cancel, "停止 / Stop", stop).build())
            .build()
    }
    private fun updateNotification(text: String) {
        // No callsign, token or reflector details on the lock screen.
        message = text
        try { getSystemService(NotificationManager::class.java)?.notify(NOTIFICATION_ID, notification(text)) }
        catch (_: Exception) {} // Notification permission may be declined on API 33+.
    }
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            START -> begin()
            STOP -> requestStop()
            else -> if (phase == "stopped") stopSelf()
        }
        // Never re-enable a radio after OS process death or reboot without user action.
        return START_NOT_STICKY
    }
    private fun begin() {
        if (destroyed || phase != "stopped") return
        // This command is sent only by a visible Activity after permissions.
        if (Build.VERSION.SDK_INT >= 31 && checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED) {
            message = "需要蓝牙权限 / Bluetooth permission required"; stopSelf(); return
        }
        var current: RadioBridge? = null
        try {
            // Promote before Python extraction/bootstrap, which can take seconds.
            startForeground(NOTIFICATION_ID, notification("启动中 / Starting…"), ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE)
            current = RadioBridge(applicationContext)
            if (!current.isReady()) throw IllegalStateException("Enable Bluetooth and pair TH-D75 first")
            // Explicitly requested background operation needs CPU while the
            // screen is off. This does not override Doze network restrictions.
            val power = checkNotNull(getSystemService(PowerManager::class.java))
            wakeLock = power.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "D75Gateway:service").apply {
                setReferenceCounted(false); acquire()
            }
        } catch (e: Exception) {
            current?.stop(); releaseWakeLock()
            message = "启动失败 / Start failed: " + (e.message ?: e.javaClass.simpleName).take(500)
            stopForeground(STOP_FOREGROUND_REMOVE); stopSelf(); return
        }
        val active = checkNotNull(current)
        generation++; val id = generation
        bridge = active; phase = "starting"; session = null
        updateNotification("启动中 / Starting…")
        thread(name = "d75-python-service") {
            var result = "已停止 / Stopped"
            try {
                synchronized(Python::class.java) { if (!Python.isStarted()) Python.start(AndroidPlatform(applicationContext)) }
                Python.getInstance().getModule("d75gateway.android_preview").callAttr("run_service", filesDir.resolve("gateway").absolutePath, active, SessionCallbacks(id, active))
            } catch (e: Exception) {
                result = "网关失败 / Gateway failed: " + (e.message ?: e.javaClass.simpleName).take(500)
            } finally {
                active.stop()
                main.post { finish(id, active, result) }
            }
        }
    }
    // A callback object is generation-specific; no stale worker may attach a
    // dashboard or update the notification after Stop or a later Start.
    inner class SessionCallbacks(private val id: Long, private val active: RadioBridge) {
        fun sessionReady(value: PyObject) {
            main.post {
                if (!destroyed && generation == id && bridge === active && phase == "starting" && !active.isStopping()) {
                    session = value; phase = "ready"
                    updateNotification("后台服务运行中 / Background service active")
                }
            }
        }
    }
    fun requestDashboard(callback: (String?) -> Unit) {
        val handle = session; val id = generation
        if (phase != "ready" || handle == null) { callback(null); return }
        thread(name = "d75-dashboard-ticket") {
            val url = try { handle.callAttr("dashboard_url").toString() } catch (_: Exception) { null }
            main.post { callback(if (!destroyed && phase == "ready" && generation == id && session === handle) url else null) }
        }
    }
    private fun requestStop() {
        val active = bridge
        if (active == null) { releaseWakeLock(); stopForeground(STOP_FOREGROUND_REMOVE); stopSelf(); return }
        if (phase == "stopping") return
        phase = "stopping"; session = null; updateNotification("停止中 / Stopping…")
        // Signal first, then close the native socket off the UI thread.
        active.requestStop()
        thread(name = "d75-service-stop") { active.stop() }
    }
    private fun releaseWakeLock() {
        wakeLock?.let { if (it.isHeld) it.release() }; wakeLock = null
    }
    private fun finish(id: Long, active: RadioBridge, result: String) {
        if (generation != id || bridge !== active) return
        bridge = null; session = null; phase = "stopped"; message = result
        releaseWakeLock()
        if (!destroyed) { stopForeground(STOP_FOREGROUND_REMOVE); stopSelf() }
    }
    override fun onDestroy() {
        destroyed = true; session = null
        bridge?.let { it.requestStop(); thread(name = "d75-service-destroy") { it.stop() } }
        releaseWakeLock()
        super.onDestroy()
    }
}
