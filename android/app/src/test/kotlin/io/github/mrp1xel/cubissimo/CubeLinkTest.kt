package io.github.mrp1xel.cubissimo

import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothGattService
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import java.io.File
import java.time.Duration
import java.util.UUID
import java.util.concurrent.CopyOnWriteArrayList

/** Déroule la liaison contre le Bluetooth simulé de Robolectric, avec les trames du vrai cube. */
@RunWith(RobolectricTestRunner::class)
class CubeLinkTest {
    private val context = RuntimeEnvironment.getApplication()
    private val adapter = context.getSystemService(BluetoothManager::class.java).adapter
    private val events = CopyOnWriteArrayList<CubeEvent>()
    private val device = adapter.getRemoteDevice("00:11:22:33:44:55")
    private lateinit var link: CubeLink

    private val status get() = events.filterIsInstance<CubeEvent.Status>().last().status
    private val gatts get() = shadowOf(device).bluetoothGatts
    private val callback get() = shadowOf(gatts.last()).gattCallback
    private fun pass(ms: Long = 0) = shadowOf(link.thread.looper).idleFor(Duration.ofMillis(ms))

    @Before fun open() {
        shadowOf(adapter).setEnabled(true)
        shadowOf(device).setName("Rubiks Connected X")
        link = CubeLink(context, {}, events::add)
    }

    @After fun close() = link.close()

    private fun found() {
        val scans = shadowOf(adapter.bluetoothLeScanner).scanCallbacks
        assertEquals(1, scans.size)
        @Suppress("DEPRECATION")
        scans.single().onScanResult(ScanCallback.SCAN_FAILED_ALREADY_STARTED, ScanResult(device, null, -50, 0))
        pass()
    }

    private fun connect() {
        val service = BluetoothGattService(UUID.fromString(Cube.SERVICE), BluetoothGattService.SERVICE_TYPE_PRIMARY)
        service.addCharacteristic(BluetoothGattCharacteristic(UUID.fromString(Cube.WRITE),
            BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE, BluetoothGattCharacteristic.PERMISSION_WRITE))
        val notify = BluetoothGattCharacteristic(UUID.fromString(Cube.NOTIFY), BluetoothGattCharacteristic.PROPERTY_NOTIFY, 0)
        notify.addDescriptor(BluetoothGattDescriptor(UUID.fromString("00002902-0000-1000-8000-00805f9b34fb"), 16))
        service.addCharacteristic(notify)
        shadowOf(gatts.last()).addDiscoverableService(service)
        shadowOf(gatts.last()).allowCharacteristicNotification(notify)
        callback.onConnectionStateChange(gatts.last(), 0, BluetoothProfile.STATE_CONNECTED)
        pass()
    }

    private fun receive(hex: String) {
        val notify = gatts.last().getService(UUID.fromString(Cube.SERVICE)).getCharacteristic(UUID.fromString(Cube.NOTIFY))
        callback.onCharacteristicChanged(gatts.last(), notify, hex.hex())
        pass()
    }

    /** Android confirme la dernière écriture : la suivante peut partir. */
    private fun written() {
        callback.onCharacteristicWrite(gatts.last(), gatts.last().getService(UUID.fromString(Cube.SERVICE)).characteristics[0], 0)
        pass()
    }

    private fun allow() {
        shadowOf(context).grantPermissions(*PERMISSIONS)
        pass(1_100)
    }

    @Test fun `demande d'abord l'autorisation et le Bluetooth`() {
        pass()
        assertEquals(LinkStatus.PERMISSION, status)
        shadowOf(adapter).setEnabled(false)
        allow()
        assertEquals(LinkStatus.BLUETOOTH_OFF, status)
        shadowOf(adapter).setEnabled(true)
        pass(1_100)
        assertEquals(LinkStatus.SCAN, status)
    }

    @Test fun `trouve le cube, lit ses trames et se reconnecte apres une coupure`() {
        allow()
        found()
        assertEquals(LinkStatus.CONNECT, status)
        connect()
        assertEquals(LinkStatus.READY, status)
        assertEquals(0, shadowOf(adapter.bluetoothLeScanner).scanCallbacks.size)

        for (line in File("../../tests/trace_reelle.txt").readLines()) receive(line.split(" ")[1])
        assertEquals(5, events.count { it is CubeEvent.Move })
        assertEquals(7, events.count { it is CubeEvent.State })
        pass(6_000)
        assertEquals(LinkStatus.READY, status)
        assertEquals(Cube.CMD_STATE, shadowOf(gatts.last()).latestWrittenBytes[0].toInt())

        written()
        link.resetSolved()
        pass()
        assertEquals(Cube.CMD_RESET, shadowOf(gatts.last()).latestWrittenBytes[0].toInt())
        written()
        pass(300)
        assertEquals(Cube.CMD_STATE, shadowOf(gatts.last()).latestWrittenBytes[0].toInt())

        callback.onConnectionStateChange(gatts.last(), 8, BluetoothProfile.STATE_DISCONNECTED)
        pass(500)
        assertEquals(LinkStatus.CONNECT, status)        // vise directement le cube connu
        assertEquals(2, gatts.size)
        assertTrue(shadowOf(gatts[0]).isClosed)
        connect()
        assertEquals(LinkStatus.READY, status)

        repeat(6) { pass(2_000) }                       // le cube ne dit plus rien
        assertEquals(LinkStatus.CONNECT, status)
        repeat(3) { pass(13_000) }                      // injoignable : retour à la recherche
        assertEquals(LinkStatus.SCAN, status)
        found()
        assertEquals(LinkStatus.CONNECT, status)
    }
}
