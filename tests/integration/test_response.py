"""Exercise the private phone boundary with synthetic data, no connected devices."""
import asyncio
from pathlib import Path
from types import SimpleNamespace
from fastapi import HTTPException, Request
from host.api import server
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from tools.windows import private_call as dial
from host.api.server import call_state


def sample(phase="HELP"):
    return dict(current=dict(permit=0,b="LOCKED",response=phase,response_id=12),
                age_ms=100,connected=True,profile="SUPERVISED",controller=dict(origin="SIMULATION"),
                run_id="test")


class Release(unittest.TestCase):
    def test_only_explicit_new_simulated_requests(self):
        self.assertTrue(dial.eligible(sample(),"test",10))
        for name in ("CHECK","NO_REPLY","IDLE","CLOSED"):
            self.assertFalse(dial.eligible(sample(name),"test",10))
        for override in (dict(connected=False),dict(profile="LIVE"),dict(age_ms=600),
                         dict(controller=dict(origin="SERIAL")),dict(lab_running=True)):
            self.assertFalse(dial.eligible({**sample(),**override},"test",10))
        self.assertFalse(dial.eligible(sample(),"other",10))
        self.assertFalse(dial.eligible(sample(),"test",12))

    def test_contact_policy_and_duplicates(self):
        enabled="SC_PRIVATE_CALL=1\nSC_PRIVATE_CONTACTS="
        mobile="+519"+"0"*8
        self.assertEqual(dial.contacts(enabled+mobile),[mobile])
        for n in ("","106","+51106",mobile+","+mobile,mobile+"#","tel:"+mobile,mobile+";"):
            with self.assertRaises(ValueError):
                dial.contacts(enabled+n)
        with TemporaryDirectory() as root:
            self.assertTrue(dial.claim(Path(root),"run",3))
            self.assertFalse(dial.claim(Path(root),"run",3))
            self.assertTrue(dial.claim(Path(root),"next",3))

    @patch("tools.windows.private_call.sp.run")
    def test_unavailable_or_unconfirmed(self,run):
        with self.assertRaises(ValueError):
            dial.android("106")
        run.assert_not_called()
        run.return_value.returncode=1
        self.assertEqual(dial.android("+519"+"0"*8),"UNAVAILABLE")
        run.return_value.returncode=0
        run.return_value.stdout=b"Status: ok"
        run.return_value.stderr=b""
        self.assertEqual(dial.android("+519"+"0"*8),"REQUEST_SENT")

    @patch("host.api.server.time",return_value=100)
    @patch("host.api.server.Path.read_text")
    def test_expired_or_unrelated_adapter(self,read,clock):
        read.return_value='{"time":99,"state":"ARMED","run":"test"}'
        self.assertEqual(call_state(sample()),"ARMED")
        clock.return_value=102
        self.assertEqual(call_state(sample()),"DISARMED")
        read.return_value='{"time":101,"state":"REQUEST_SENT","run":"test","incident":13}'
        self.assertEqual(call_state(sample()),"DISARMED")
        read.return_value='{"time":101,"state":"REQUEST_SENT","run":"test","incident":12}'
        self.assertEqual(call_state(sample()),"REQUEST_SENT")
        self.assertEqual(call_state(sample("CLOSED")),"DISARMED")

    def test_approval_requires_an_active_incident_after_confirming(self):
        for phase,expected in (("CLOSED","DISARMED"),("HELP","REQUEST_SENT")):
            initial=sample("IDLE")
            initial["current"]["id"]=10
            calls=[]
            with (self.subTest(phase=phase),
                  patch.object(dial.sys,"argv",["private_call.py","--prepare"]),
                  patch.object(dial.sys,"platform","win32"),
                  patch.object(dial,"contacts",return_value=["+519"+"0"*8]),
                  patch.object(dial.Path,"read_text",return_value=""),
                  patch.object(dial,"report",side_effect=lambda run,state,*args:calls.append(state)),
                  patch.object(dial,"status",side_effect=[initial,sample(),sample(phase)]),
                  patch.object(dial,"confirm_private_call",return_value="APPROVED") as ask,
                  patch.object(dial,"claim",return_value=True),
                  patch.object(dial,"android",return_value="REQUEST_SENT") as android):
                dial.main()
                ask.assert_called_once()
                self.assertEqual(calls[-1],expected)
                self.assertEqual(android.call_count,int(expected=="REQUEST_SENT"))

    def test_expired_or_closed_prompt_cannot_dispatch(self):
        with (patch.object(dial,"status",return_value=sample("CLOSED")),
              patch.object(dial,"android") as android):
            self.assertEqual(dial.confirm_private_call("test",12,10,0),"EXPIRED")
            self.assertEqual(dial.confirm_private_call("test",12,10,dial.monotonic()+60),"CANCELLED")
            android.assert_not_called()

    def test_screen_decision_is_bound_to_one_prompt_and_local_laptop(self):
        for choice,result in (("cancel","CANCELLED"),("approve","APPROVED")):
            with (self.subTest(choice=choice),TemporaryDirectory() as folder,
                  patch.object(dial,"STATE",Path(folder)),patch.object(server,"CALL_FOLDER",Path(folder)),
                  patch.object(dial,"status",return_value=sample()),
                  patch.object(dial,"android") as android):
                app=server.application(SimpleNamespace(snapshot=sample),static=False,guard=SimpleNamespace(primary=None))
                endpoint=next(r.endpoint for r in app.routes if "private-test" in r.path)
                def decide(nonce,host="127.0.0.1:8098",origin="http://127.0.0.1:8098",incident=12):
                    headers=[(b"host",host.encode()),(b"origin",origin.encode()),(b"x-safecell-test",nonce.encode())]
                    return asyncio.run(endpoint(incident,choice,Request({"type":"http","headers":headers})))
                def respond(_):
                    state,nonce,seconds=server.contact_state(sample())
                    self.assertEqual(state,"CONFIRM")
                    self.assertTrue(0<seconds<=45)
                    self.assertEqual(call_state(sample("NO_REPLY")),"DISARMED")
                    for req in (dict(origin="http://other"),dict(incident=99),
                                dict(host="127.0.0.1:8139",origin="http://127.0.0.1:8139")):
                        with self.assertRaises(HTTPException):
                            decide(nonce,**req)
                    with self.assertRaises(HTTPException):
                        decide("incorrect")
                    self.assertTrue(decide(nonce)["accepted"])
                    with self.assertRaises(HTTPException):
                        decide(nonce)
                with patch.object(dial,"sleep",side_effect=respond):
                    self.assertEqual(dial.confirm_private_call("test",12,10,dial.monotonic()+60),result)
                android.assert_not_called()

    @patch("host.api.server.time",return_value=100)
    @patch("host.api.server.Path.read_text")
    def test_ready_is_short_lived_and_confirmation_is_incident_bound(self,read,clock):
        read.return_value='{"time":99,"state":"PREPARED","run":"test"}'
        self.assertEqual(call_state(sample("IDLE")),"PREPARED")
        clock.return_value=102
        self.assertEqual(call_state(sample("IDLE")),"DISARMED")
        read.return_value='{"time":101,"expires":146,"state":"CONFIRM","incident":12,"run":"test","challenge":"'+"a"*32+'"}'
        self.assertEqual(call_state(sample()),"CONFIRM")
        self.assertEqual(call_state(sample("NO_REPLY")),"DISARMED")
        clock.return_value=146
        self.assertEqual(call_state(sample()),"EXPIRED")
