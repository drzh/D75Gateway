package org.d75gateway.preview

import android.annotation.SuppressLint
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothSocket
import android.content.Context
import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.util.UUID
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.concurrent.thread

// No hidden fixed-channel API. SPP is a candidate; TH-D75 channel mapping
// must be confirmed on real hardware before claiming compatibility.
@SuppressLint("MissingPermission")
class RadioBridge(context: Context) {
    private val adapter = context.getSystemService(BluetoothManager::class.java)?.adapter
    private val stopping = AtomicBoolean(false)
    private var active: NativeConnection? = null
    fun isReady(): Boolean = !stopping.get() && adapter?.isEnabled == true
    fun isStopping(): Boolean = stopping.get()
    @Synchronized fun open(address: String): NativeConnection {
        if (!isReady()) throw IOException("Bluetooth disabled or preview stopping")
        active?.close()
        val device = adapter!!.getRemoteDevice(address)
        if (device.bondState != android.bluetooth.BluetoothDevice.BOND_BONDED)
            throw IOException("Pair TH-D75 in Android Bluetooth settings first")
        val socket = device.createRfcommSocketToServiceRecord(UUID.fromString("00001101-0000-1000-8000-00805F9B34FB"))
        return NativeConnection(socket).also { active = it; it.start() }
    }
    fun requestStop() { stopping.set(true) }
    @Synchronized fun stop() { requestStop(); active?.close() }
    fun devicesJson(): String {
        val out = JSONArray()
        if (isReady()) adapter!!.bondedDevices.take(100).forEach {
            out.put(JSONObject().put("name", it.name ?: "Bluetooth device").put("address", it.address))
        }
        return out.toString()
    }
}

class NativeConnection(private val socket: BluetoothSocket) {
    private val closed = AtomicBoolean(false)
    // Preserve byte order. Overflow aborts rather than silently dropping bytes.
    private val queue = ArrayBlockingQueue<ByteArray>(32)
    private val writer = Executors.newSingleThreadExecutor { r -> Thread(r, "d75-bt-write").apply { isDaemon = true } }
    @Volatile private var state = 0
    @Volatile private var error = "Connection closed"
    fun connectState(): Int = if (closed.get()) -1 else state
    fun failure(): String = error
    fun hasData(): Boolean = closed.get() || queue.isNotEmpty()
    fun start() {
        thread(isDaemon = true, name = "d75-bt-reader") {
            try {
                socket.connect()
                if (closed.get()) return@thread
                state = 1
                val input = socket.inputStream
                val buffer = ByteArray(4096)
                while (!closed.get()) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    if (count > 0 && !queue.offer(buffer.copyOf(count)))
                        throw IOException("Bluetooth input overflow")
                }
            } catch (e: Exception) { error = e.javaClass.simpleName + ": " + (e.message ?: "I/O failed") }
            finally { close() }
        }
    }
    fun readChunk(): String {
        // Discard stale queued data after a disconnect; no new network TX from it.
        if (closed.get()) return ""
        return queue.poll()?.let { Base64.encodeToString(it, Base64.NO_WRAP) } ?: ""
    }
    fun writeChunk(encoded: String) {
        if (closed.get() || state != 1) throw IOException("Bluetooth disconnected")
        val bytes = Base64.decode(encoded, Base64.NO_WRAP)
        if (bytes.size > 4096) throw IOException("Oversize write")
        try {
            // Runner is the single writer; a stalled native write aborts the stream.
            writer.submit { socket.outputStream.write(bytes) }.get(500, TimeUnit.MILLISECONDS)
        } catch (e: Exception) {
            close()
            throw IOException("Bluetooth write failed or timed out", e)
        }
    }
    fun close() {
        if (!closed.compareAndSet(false, true)) return
        state = -1
        try { socket.close() } catch (_: Exception) {}
        writer.shutdownNow()
        queue.clear()
    }
}
