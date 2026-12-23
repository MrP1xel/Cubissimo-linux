"""Liaison Bluetooth : tourne dans son propre fil et se reconnecte toute seule."""
import asyncio
import logging
import threading
import time

from bleak import BleakClient, BleakScanner

import cube

log = logging.getLogger("cube.ble")
POLL = 2.0        # relecture de l'état complet : rattrape les mouvements perdus et garde le lien actif
CONNECT = 12.0    # au-delà, on abandonne la tentative et on recommence
SILENCE = 7.0     # sans aucune réponse pendant ce délai, le lien est considéré comme mort


class CubeLink(threading.Thread):
    """emit(nom, valeur, instant) est appelé depuis ce fil :
    status ('scan' | 'connect' | 'ready' | 'error'), move, state, battery."""

    def __init__(self, emit):
        super().__init__(daemon=True)
        self.emit = emit
        self.loop = asyncio.new_event_loop()
        self.client = None
        self.logged = self.token = None

    def _status(self, value):
        log.info("état : %s", value)
        self.emit("status", value, time.monotonic())

    def run(self):
        self.loop.run_until_complete(self._forever())

    def reset_solved(self):
        """Dit au cube que sa position actuelle est l'état résolu, puis relit l'état."""
        asyncio.run_coroutine_threadsafe(self._reset(), self.loop)

    def close(self):
        """Libère le cube, sinon BlueZ le garde connecté et il devient introuvable."""
        async def disconnect():
            if self.client:
                await self.client.disconnect()
        try:
            asyncio.run_coroutine_threadsafe(disconnect(), self.loop).result(4)
        except Exception as e:
            log.warning("déconnexion : %s", e or type(e).__name__)

    async def _reset(self):
        try:
            log.info("réinitialisation : cube déclaré résolu")
            await self._send(cube.CMD_RESET)
            await asyncio.sleep(0.3)
            await self._send(cube.CMD_STATE)
        except Exception as e:
            log.warning("réinitialisation impossible : %s", e)

    async def _send(self, command):
        client = self.client
        if client is None:
            raise ConnectionError("cube non connecté")
        await client.write_gatt_char(cube.WRITE, bytes([command]), response=False)

    async def _forever(self):
        while True:
            try:
                await self._session()
            except Exception as e:
                log.warning("liaison interrompue : %s", e or type(e).__name__)
                if "org.bluez" in str(e) or "adapter" in str(e).lower():
                    self._status("error")
                    await asyncio.sleep(2)
            self.client = None
            await asyncio.sleep(0.3)

    async def _session(self):
        self._status("scan")
        device = await BleakScanner.find_device_by_filter(
            lambda d, a: (a.local_name or d.name or "").lower().startswith(("rubik", "gocube")),
            timeout=30)
        if device is None:
            return
        self._status("connect")
        self.logged = None        # le premier état après chaque connexion est toujours journalisé
        lost = asyncio.Event()
        last = time.monotonic()
        token = self.token = object()

        def received(_, data):
            nonlocal last
            if self.token is not token:
                return            # abonnement resté d'une ancienne connexion : il doublerait les mouvements
            last = now = time.monotonic()
            message = cube.parse(data)
            if message is None:
                log.warning("trame ignorée : %s", bytes(data).hex())
                return
            kind, value = message
            if kind != cube.MSG_STATE or value != self.logged:
                log.info("reçu %s : %s", kind, value if not isinstance(value, bytes) else value.hex())
            if kind == cube.MSG_STATE:
                self.logged = value
            if kind == cube.MSG_MOVE:
                for move in value:
                    self.emit("move", move, now)
            elif kind == cube.MSG_STATE:
                self.emit("state", value, now)
            elif kind == cube.MSG_BATTERY:
                self.emit("battery", value, now)

        client = BleakClient(device, timeout=CONNECT, disconnected_callback=lambda _: lost.set())
        try:
            # Délai imposé ici aussi : bleak peut attendre sans fin si BlueZ garde un lien fantôme.
            async with asyncio.timeout(CONNECT):
                await client.connect()
                await client.start_notify(cube.NOTIFY, received)
            self.client = client
            await self._send(cube.CMD_BATTERY)
            last = time.monotonic()
            self._status("ready")
            polls = 0
            while not lost.is_set():
                if time.monotonic() - last > SILENCE:
                    raise ConnectionError("le cube ne répond plus")
                await self._send(cube.CMD_STATE)
                polls += 1
                if polls % 60 == 0:
                    await self._send(cube.CMD_BATTERY)
                try:
                    await asyncio.wait_for(lost.wait(), POLL)
                except asyncio.TimeoutError:
                    pass
        finally:
            self.client = self.token = None
            await self._release(client, device.address, lost.is_set())

    async def _release(self, client, address, already_lost):
        """Coupe le lien, au besoin directement dans BlueZ, pour que le cube redevienne visible."""
        try:
            async with asyncio.timeout(3):
                await client.disconnect()
        except Exception as e:
            log.warning("déconnexion : %s", e or type(e).__name__)
        if already_lost:
            return
        try:
            async with asyncio.timeout(4):
                process = await asyncio.create_subprocess_exec(
                    "bluetoothctl", "disconnect", address,
                    stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL)
                await process.wait()
        except (OSError, TimeoutError) as e:
            log.warning("bluetoothctl : %s", e or type(e).__name__)
