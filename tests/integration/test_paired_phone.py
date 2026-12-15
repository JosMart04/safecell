"""Service lifecycle. Never start ADB or contact the phone in this suite."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from host.api.server import contact_state, launch_phone
from tests.integration.test_response import crossing
from tools.windows import private_call as dial


def closed():
    frame = crossing("CLOSED")
    frame["current"].update(id=10,response_id=5)
    return frame


class Paired(TestCase):
    def run_service(self, frames, serials, times):
        now = [0]
        def fetch():
            when, frame = next(steps)
            now[0] = when
            return frame
        steps = iter(zip(times,frames))
        with (TemporaryDirectory() as tmp,patch.object(dial,"STATE",Path(tmp)),
              patch.object(dial,"PAIR",Path(tmp)/"pair"),patch.object(dial,"sleep"),
              patch.object(dial,"monotonic",side_effect=lambda:now[0]),
              patch.object(dial,"camera_tunnel"),
              patch.object(dial,"paired_serial",side_effect=serials),
              patch.object(dial,"status",side_effect=fetch),
              patch.object(dial,"android",return_value="REQUEST_SENT") as android,
              patch.object(dial,"report") as report):
            dial.PAIR.touch()
            dial.automatic(closed(),"test-only",seconds=None)
            return android,[call.args[1] for call in report.call_args_list]

    def test_over_one_hour_waits_for_qnx_then_attempts_once(self):
        sent=crossing()
        android,states=self.run_service([closed(),crossing("CHECK"),sent,sent,sent,dict(sent,run_id="end")],
                                      ["paired"]*5,[0,4800,4810,4810,4811,4812])
        android.assert_called_once_with("test-only","paired")
        self.assertIn("AUTO_READY",states)
        self.assertIn("REQUEST_SENT",states)
        self.assertEqual(states[-1],"DISARMED")

    def test_reconnect_never_replays_a_missed_request(self):
        sent=crossing()
        android,states=self.run_service([closed(),sent,sent,closed(),dict(sent,run_id="end")],
                                      ["","","paired","paired"],[0,4,8,12,13])
        android.assert_not_called()
        self.assertEqual(states,["USB_WAIT","USB_WAIT","WAIT_CLOSED","AUTO_READY","DISARMED"])

    def test_disconnect_before_call_and_outage_during_check(self):
        sent=crossing()
        for frames, serials in [
            ([closed(),sent,sent,dict(sent,run_id="end")],["paired","paired",""]),
            ([closed(),dict(sent,connected=False),sent,dict(sent,run_id="end")],["paired","paired"])]:
            android,_=self.run_service(frames,serials,[0,5,6,7])
            android.assert_not_called()

    def test_persistent_heartbeat_must_still_be_fresh(self):
        with (TemporaryDirectory() as tmp,patch.object(dial,"STATE",Path(tmp)),
              patch("host.api.server.CALL_FOLDER",Path(tmp))):
            dial.report("test","USB_WAIT",automatic="d"*32,persistent=True)
            self.assertEqual(contact_state(closed()),("USB_WAIT","d"*32,0))
            with patch("host.api.server.time",return_value=dial.time()+5):
                self.assertEqual(contact_state(closed()),("DISARMED",None,0))

    def test_private_enrollment_opt_out_and_other_phone(self):
        with patch.dict("os.environ",SC_PHONE="off"),patch("host.api.server.subprocess.Popen") as run:
            launch_phone("test")
            run.assert_not_called()
        with (TemporaryDirectory() as tmp,patch.object(dial,"PAIR",Path(tmp)/"pair"),
              patch.object(dial,"usb_serial",return_value="different")):
            dial.PAIR.write_text("a"*64)
            self.assertEqual(dial.paired_serial(),"")
