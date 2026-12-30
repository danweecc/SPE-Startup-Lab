"""Loopback-only transport tests. No virtual or physical serial driver needed."""

import socket
import unittest
from types import SimpleNamespace
from bridge import SerialBridges, PORTS
from connectors import Connectors


class Ports(unittest.TestCase):
    def setUp(self):
        self.links = SerialBridges(dict.fromkeys(PORTS, 0))
        self.addCleanup(self.links.close)

        def cpu():
            return SimpleNamespace(
                rx=[bytearray(), bytearray()],
                tx=[bytearray(), bytearray()],
                overrides={},
            )

        rig = self.rig = SimpleNamespace(
            m=cpu(), p=cpu(), board=SimpleNamespace(live=True), note=lambda msg: None
        )
        rig.io = Connectors(rig)
        rig.send = (
            lambda packet, ch=1, peer=False: (rig.p if peer else rig.m)
            .rx[ch]
            .extend(packet)
        )
        self.usb, self.a, self.b = map(self.connect, PORTS)
        self.poll()

    def connect(self, name):
        link = socket.create_connection(
            ("127.0.0.1", self.links.addresses()[name]), timeout=2
        )
        self.addCleanup(link.close)
        return link

    def poll(self):
        for _ in range(30):
            self.links.poll(self.rig)

    def test_duplex_and_raw_cat(self):
        self.usb.sendall(b"SPELAB1\n\x02\x01\x01\x01\x01X")
        self.a.sendall(b"SPELAB2\n\x02\x01\x00")
        self.b.sendall(bytes.fromhex("FE FE 00 A4 00 00 00 10 07 00 FD"))
        self.poll()
        self.assertTrue(self.rig.io.effective(2))
        self.assertEqual(self.rig.m.rx[1], b"X")
        self.assertEqual(self.rig.p.rx[1], b"SPELAB2\n\x02\x01\x00")
        self.assertEqual(
            self.rig.p.rx[0], bytes.fromhex("FE FE 00 A4 00 00 00 10 07 00 FD")
        )
        self.rig.m.tx[1].extend(b"U")
        self.rig.p.tx[1].extend(b"A")
        self.rig.p.tx[0].extend(b"B")
        self.poll()
        self.assertEqual(self.usb.recv(4), b"LAB1")
        self.assertEqual(self.usb.recv(1), b"U")
        self.assertEqual(self.a.recv(1), b"A")
        self.assertEqual(self.b.recv(1), b"B")

    def test_reconnect(self):
        self.rig.p.tx[1].extend(b"old")
        self.poll()
        self.assertEqual(self.a.recv(3), b"old")
        self.a.close()
        self.poll()
        new = self.connect("CAT1")
        self.poll()
        self.rig.p.tx[1].extend(b"new")
        self.poll()
        self.assertEqual(new.recv(3), b"new")
        self.usb.sendall(b"U")
        self.poll()
        self.assertEqual(self.rig.m.rx[1], b"U")
        self.rig.io.level[0] = False
        self.b.sendall(b"B")
        self.poll()
        self.assertEqual(self.rig.p.rx[0], b"B")
        self.assertIsNone(self.links.links["USB"].client)

    def test_busy_port_rolls_back(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            free = s.getsockname()[1]
        with self.assertRaisesRegex(OSError, "CAT1"):
            SerialBridges(dict(USB=free, CAT1=self.links.addresses()["CAT1"]))
        with socket.socket() as s:
            s.bind(("127.0.0.1", free))

    def test_stalled_radio_drops_only_its_socket(self):
        self.rig.p.tx[1].extend(bytes(65537))
        self.b.sendall(b"b")
        self.poll()
        self.assertIsNone(self.links.links["CAT1"].client)
        self.assertEqual(self.rig.p.rx[0], b"b")
        self.assertIsNotNone(self.links.links["USB"].client)
