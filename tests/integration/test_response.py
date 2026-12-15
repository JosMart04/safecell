"""Exercise the private phone boundary with synthetic data, no connected devices."""
from pathlib import Path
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

    def test_attended_windows_confirmation(self):
        for consent,seconds,phase,outcome in (
                (False,2,"HELP","CANCELLED"),(True,46,"HELP","CANCELLED"),
                (True,4,"CLOSED","DISARMED"),(True,4,"HELP","REQUEST_SENT")):
            initial=sample("IDLE")
            initial["current"]["id"]=10
            calls=[]
            with (self.subTest(consent=consent,seconds=seconds,phase=phase),
                  patch.object(dial.sys,"argv",["private_call.py","--prepare"]),
                  patch.object(dial.sys,"platform","win32"),
                  patch.object(dial,"contacts",return_value=["+519"+"0"*8]),
                  patch.object(dial.Path,"read_text",return_value=""),
                  patch.object(dial,"report",side_effect=lambda run,state,*args:calls.append(state)),
                  patch.object(dial,"status",side_effect=[initial,sample(),sample(phase)]),
                  patch.object(dial,"monotonic",side_effect=[0,1,2,2+seconds,3+seconds]),
                  patch.object(dial,"confirm_private_call",return_value=consent) as ask,
                  patch.object(dial,"claim",return_value=True),
                  patch.object(dial,"android",return_value="REQUEST_SENT") as android):
                dial.main()
                ask.assert_called_once_with(1,"00")
                self.assertEqual(calls,["CONFIRM",outcome])
                self.assertEqual(android.call_count,int(outcome=="REQUEST_SENT"))

    @patch("host.api.server.time",return_value=100)
    @patch("host.api.server.Path.read_text")
    def test_ready_is_short_lived_and_confirmation_is_incident_bound(self,read,clock):
        read.return_value='{"time":99,"state":"PREPARED","run":"test"}'
        self.assertEqual(call_state(sample("IDLE")),"PREPARED")
        clock.return_value=102
        self.assertEqual(call_state(sample("IDLE")),"DISARMED")
        read.return_value='{"time":101,"state":"CONFIRM","incident":12,"run":"test"}'
        self.assertEqual(call_state(sample()),"CONFIRM")
        self.assertEqual(call_state(sample("NO_REPLY")),"DISARMED")
        clock.return_value=146
        self.assertEqual(call_state(sample()),"DISARMED")
