"""Guardrails for simulator-only transport recovery."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from host.api.supervised import Supervised


def expired():
    return dict(connected=True,profile="SUPERVISED",
                controller=dict(origin="SIMULATION",logical_output=0,state="EXPIRED"),
                current=dict(generation=1,session=7,lost=1,b="LOCKED",permit=0,
                             response="CLOSED",vision="WAITING"))


class Recovery(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.guard=Supervised([],[],relink=["test-only"])

    def test_excludes_active_output_unfinished_checks_and_physical_devices(self):
        self.assertTrue(self.guard.recoverable(expired()))
        for field,value in (("profile","LIVE"),("controller",None),("connected",False)):
            self.assertFalse(self.guard.recoverable(dict(expired(),**{field:value})))
        for section,key,value in [
                ("controller","origin","SERIAL"),("controller","logical_output",1),
                ("current","permit",1),("current","lost",0),("current","b","READY"),
                ("current","response","CHECK"),("current","response","HELP"),
                ("current","response","NO_REPLY")]:
            frame=expired()
            frame[section][key]=value
            self.assertFalse(self.guard.recoverable(frame))
        self.guard.lab=SimpleNamespace(running=True)
        self.assertFalse(self.guard.recoverable(expired()))

    async def test_stale_generation_and_failed_recovery(self):
        monitor=SimpleNamespace(snapshot=expired)
        with patch("asyncio.create_subprocess_exec",side_effect=OSError) as spawn:
            with self.assertRaises(HTTPException):
                await self.guard.restore_link(monitor,0)
            spawn.assert_not_called()
            with self.assertRaises(HTTPException):
                await self.guard.restore_link(monitor,1)
            self.assertTrue(self.guard.relink_failed)
            self.assertFalse(self.guard.pending or self.guard.restoring)
            self.assertEqual(spawn.call_args.args,("test-only","8","1"))

    async def test_close_requires_second_check_before_starting_link(self):
        frame=expired()
        monitor=SimpleNamespace(snapshot=lambda:frame)
        async def close(code):
            self.assertEqual(code,1012)
            frame["current"]["response"]="HELP"
        socket=AsyncMock()
        socket.close.side_effect=close
        self.guard.sockets.add(socket)
        with patch("asyncio.create_subprocess_exec") as spawn:
            with self.assertRaises(HTTPException):
                await self.guard.restore_link(monitor,1)
            spawn.assert_not_called()
