package io.github.mrp1xel.cubissimo

import android.Manifest.permission.ACCESS_FINE_LOCATION
import android.Manifest.permission.BLUETOOTH_CONNECT
import android.Manifest.permission.BLUETOOTH_SCAN
import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.BluetoothStatusCodes
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.content.pm.PackageManager.PERMISSION_GRANTED
import android.location.LocationManager
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.SystemClock
import androidx.core.location.LocationManagerCompat
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.android.asCoroutineDispatcher
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.job
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import java.util.UUID
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

private const val POLL = 2_000L         // relecture de l'état complet : rattrape les mouvements perdus et garde le lien actif
private const val CONNECT = 12_000L     // au-delà, on abandonne la tentative et on recommence
private const val SILENCE = 7.0         // sans aucune réponse pendant ce délai (en s), le lien est considéré comme mort
private const val SCAN = 300_000L       // Android bride les recherches trop longues : on les relance
private const val SCAN_GAP = 6.5        // Android ignore en silence plus de 5 recherches en 30 s
private val CCCD = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")

fun now() = SystemClock.elapsedRealtimeNanos() / 1e9

/** Autorisations à demander pour trouver le cube et s'y connecter. */
val PERMISSIONS =
    if (Build.VERSION.SDK_INT >= 31) arrayOf(BLUETOOTH_SCAN, BLUETOOTH_CONNECT) else arrayOf(ACCESS_FINE_LOCATION)

fun Context.hasPermissions() = PERMISSIONS.all { checkSelfPermission(it) == PERMISSION_GRANTED }

private class LinkException(message: String) : Exception(message)

/**
 * Liaison Bluetooth : travaille dans son propre fil et se reconnecte toute seule jusqu'à close().
 * emit est appelé depuis ce fil.
 */
@SuppressLint("MissingPermission")       // vérifiées par obstacle() avant chaque tentative
class CubeLink(private val context: Context, private val log: (String) -> Unit, private val emit: (CubeEvent) -> Unit) {
    internal val thread = HandlerThread("cube").apply { start() }
    private val handler = Handler(thread.looper)
    private val scope = CoroutineScope(handler.asCoroutineDispatcher())
    private val manager = context.getSystemService(BluetoothManager::class.java)
    private var status: LinkStatus? = null
    private var known: BluetoothDevice? = null      // dernier cube trouvé
    private var failures = 0                        // tentatives ratées depuis la dernière connexion
    private var lastScan = Double.NEGATIVE_INFINITY
    private var connection: Connection? = null

    init {
        scope.launch { forever() }
    }

    /** Dit au cube que sa position actuelle est l'état résolu, puis relit l'état. */
    fun resetSolved() {
        scope.launch {
            log("réinitialisation : cube déclaré résolu")
            connection?.send(Cube.CMD_RESET)
            delay(300)
            connection?.send(Cube.CMD_STATE)
        }
    }

    /** Libère le cube : il n'accepte qu'une connexion à la fois. */
    fun close() {
        scope.coroutineContext.job.invokeOnCompletion { thread.quitSafely() }
        scope.coroutineContext.job.cancel()
    }

    private fun report(value: LinkStatus) {
        if (value == status) return
        status = value
        log("état : $value")
        emit(CubeEvent.Status(value))
    }

    private fun obstacle(): LinkStatus? = when {
        !context.hasPermissions() -> LinkStatus.PERMISSION
        manager?.adapter?.isEnabled != true -> LinkStatus.BLUETOOTH_OFF
        Build.VERSION.SDK_INT <= 30 && !LocationManagerCompat.isLocationEnabled(
            context.getSystemService(LocationManager::class.java)) -> LinkStatus.LOCATION_OFF
        else -> null
    }

    private suspend fun forever() {
        while (true) {
            val problem = obstacle()
            if (problem != null) {
                report(problem)
                delay(1_000)
                continue
            }
            try {
                // Après une coupure, viser directement le cube connu est plus rapide qu'une recherche.
                val device = known?.takeIf { failures < 2 } ?: scan()
                if (device != null) {
                    known = device
                    failures++
                    talk(device)
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {            // LinkException, ou refus du système (autorisation retirée, Bluetooth coupé)
                log("liaison interrompue : ${e.message ?: e.javaClass.simpleName}")
            }
            delay(300)
        }
    }

    private suspend fun scan(): BluetoothDevice? = coroutineScope {
        report(LinkStatus.SCAN)
        val wait = lastScan + SCAN_GAP - now()
        if (wait > 0) delay((wait * 1000).toLong())
        lastScan = now()
        val guard = launch {
            while (true) {
                delay(1_000)
                obstacle()?.let { throw LinkException(it.label) }
            }
        }
        withTimeoutOrNull(SCAN) { findCube() }.also { guard.cancel() }
    }

    private suspend fun findCube(): BluetoothDevice = suspendCancellableCoroutine { found ->
        val scanner = manager.adapter.bluetoothLeScanner ?: throw LinkException("Bluetooth indisponible")
        val callback = object : ScanCallback() {
            override fun onScanResult(type: Int, result: ScanResult) {
                val name = result.scanRecord?.deviceName ?: result.device.name ?: return
                if (!name.startsWith("rubik", true) && !name.startsWith("gocube", true)) return
                handler.post {
                    if (!found.isActive) return@post
                    log("trouvé : $name")
                    runCatching { scanner.stopScan(this) }
                    found.resume(result.device)
                }
            }

            override fun onScanFailed(error: Int) {
                handler.post { if (found.isActive) found.resumeWithException(LinkException("recherche refusée ($error)")) }
            }
        }
        found.invokeOnCancellation {
            runCatching { scanner.stopScan(callback) }      // échoue si le Bluetooth vient d'être coupé
        }
        scanner.startScan(null, ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build(), callback)
    }

    private suspend fun talk(device: BluetoothDevice) {
        report(LinkStatus.CONNECT)
        val link = Connection()
        val gatt = device.connectGatt(
            context, false, link, BluetoothDevice.TRANSPORT_LE, BluetoothDevice.PHY_LE_1M_MASK, handler,
        ) ?: throw LinkException("connexion refusée")
        try {
            link.gatt = gatt
            withTimeoutOrNull(CONNECT) { link.ready.await() } ?: throw LinkException("connexion trop longue")
            failures = 0
            connection = link
            link.lastHeard = now()
            link.send(Cube.CMD_BATTERY)
            report(LinkStatus.READY)
            var polls = 0
            while (true) {
                if (now() - link.lastHeard > SILENCE) throw LinkException("le cube ne répond plus")
                link.send(Cube.CMD_STATE)
                if (++polls % 60 == 0) link.send(Cube.CMD_BATTERY)
                withTimeoutOrNull(POLL) { link.lost.await() }?.let { throw LinkException(it) }
            }
        } finally {
            connection = null
            link.closed = true
            gatt.disconnect()
            gatt.close()                        // sans quoi Android finit par refuser toute nouvelle connexion
        }
    }

    private inner class Connection : BluetoothGattCallback() {
        val ready = CompletableDeferred<Unit>()
        val lost = CompletableDeferred<String>()
        var lastHeard = 0.0
        var closed = false
        lateinit var gatt: BluetoothGatt
        private val queue = ArrayDeque<Int>()
        private var writingSince: Double? = null    // Android n'accepte qu'une écriture à la fois
        private var logged: String? = null          // le premier état après chaque connexion est toujours journalisé

        private fun fail(reason: String) {
            ready.completeExceptionally(LinkException(reason))
            lost.complete(reason)
        }

        override fun onConnectionStateChange(gatt: BluetoothGatt, code: Int, state: Int) {
            if (state == BluetoothProfile.STATE_CONNECTED && code == BluetoothGatt.GATT_SUCCESS) {
                gatt.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_HIGH)
                if (!gatt.discoverServices()) fail("lecture des services refusée")
            } else {
                fail("cube déconnecté (code $code)")
            }
        }

        override fun onServicesDiscovered(gatt: BluetoothGatt, code: Int) {
            val notify = characteristic(gatt, Cube.NOTIFY)
            val descriptor = notify?.getDescriptor(CCCD)
            if (descriptor == null || characteristic(gatt, Cube.WRITE) == null) return fail("ce cube n'est pas compatible")
            gatt.setCharacteristicNotification(notify, true)
            val enable = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
            val accepted = if (Build.VERSION.SDK_INT >= 33) {
                gatt.writeDescriptor(descriptor, enable) == BluetoothStatusCodes.SUCCESS
            } else @Suppress("DEPRECATION") {
                descriptor.value = enable
                gatt.writeDescriptor(descriptor)
            }
            if (!accepted) fail("abonnement refusé")
        }

        override fun onDescriptorWrite(gatt: BluetoothGatt, descriptor: BluetoothGattDescriptor, code: Int) {
            if (code == BluetoothGatt.GATT_SUCCESS) ready.complete(Unit) else fail("abonnement refusé ($code)")
        }

        private fun characteristic(gatt: BluetoothGatt, id: String) =
            gatt.getService(UUID.fromString(Cube.SERVICE))?.getCharacteristic(UUID.fromString(id))

        fun send(command: Int) {
            if (command !in queue) queue += command
            pump()
        }

        private fun pump() {
            val since = writingSince
            if (closed || since != null && now() - since < 1) return
            val command = queue.removeFirstOrNull() ?: return
            val target = characteristic(gatt, Cube.WRITE) ?: return
            val type = if (target.properties and BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE != 0) {
                BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
            } else {
                BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
            }
            val value = byteArrayOf(command.toByte())
            val accepted = if (Build.VERSION.SDK_INT >= 33) {
                gatt.writeCharacteristic(target, value, type) == BluetoothStatusCodes.SUCCESS
            } else @Suppress("DEPRECATION") {
                target.writeType = type
                target.value = value
                gatt.writeCharacteristic(target)
            }
            if (accepted) {
                writingSince = now()
            } else {
                queue.addFirst(command)         // Android est occupé : nouvel essai un peu plus tard
                handler.postDelayed(::pump, 100)
            }
        }

        override fun onCharacteristicWrite(gatt: BluetoothGatt, target: BluetoothGattCharacteristic, code: Int) {
            writingSince = null
            pump()
        }

        @Deprecated("Appelée par Android 12 et antérieurs")
        override fun onCharacteristicChanged(gatt: BluetoothGatt, source: BluetoothGattCharacteristic) {
            @Suppress("DEPRECATION")
            received(source.value ?: return)
        }

        override fun onCharacteristicChanged(gatt: BluetoothGatt, source: BluetoothGattCharacteristic, value: ByteArray) =
            received(value)

        private fun received(data: ByteArray) {
            if (closed) return
            val at = now()
            lastHeard = at
            val message = Cube.parse(data)
            if (message == null) {
                log("trame ignorée : " + data.joinToString("") { "%02x".format(it) })
                return
            }
            if (message !is Cube.State || message.state != logged) log("reçu $message")
            when (message) {
                is Cube.Moves -> message.moves.forEach { emit(CubeEvent.Move(it, at)) }
                is Cube.State -> {
                    logged = message.state
                    emit(CubeEvent.State(message.state, at))
                }
                is Cube.Battery -> emit(CubeEvent.Battery(message.percent))
                is Cube.Other -> Unit
            }
        }
    }
}
