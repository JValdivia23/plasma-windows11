"""Exercise the audio installer without contacting systemd, PipeWire or a device."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import audio
import backups


MIC = "alsa_input.pci-0000_00_1f.3.HiFi__Mic1__source"
HEADSET = "bluez_input.01_02_03_04_05_06.0"


def obj(kind, number, **props):
    return {"type": "PipeWire:Interface:" + kind, "id": number, "info": {"props": props, "state": "suspended"}}


def node(number, name, device, **props):
    return obj("Node", number, **{"node.name": name, "media.class": "Audio/Source", "device.id": device, **props})


def devices(default=MIC):
    return [obj("Device", 1, **{"device.api": "alsa"}), obj("Device", 2, **{"device.api": "bluez5"}),
            node(3, MIC, 1), node(4, HEADSET, 2), node(5, "speakers", 1, **{"media.class": "Audio/Sink"}),
            node(6, "effects", 1, **{"node.virtual": True}), node(7, "speakers.monitor", 1),
            node(8, "other_filter", 1, **{"node.link-group": "filter"}), node(9, "unknown", 99),
            {"type": "PipeWire:Interface:Metadata", "props": {"metadata.name": "default"},
             "metadata": [{"key": "default.audio.source", "subject": 0, "value": {"name": default}}]}]


def filtered(source=MIC):
    return [obj("Client", 10, **{"pipewire.sec.pid": 42}),
            node(11, audio.VOICE, None, **{"client.id": 10, "node.virtual": True}),
            node(12, audio.CAPTURE, None, **{"client.id": 10, "node.passive": True,
                                           "media.class": "Stream/Input/Audio", "target.object": source}),
            {"type": "PipeWire:Interface:Link", "info": {"input-node-id": 12, "state": "paused",
                                                         "output-node-id": 3 if source == MIC else 4}}]


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(backups, "HOME", self.home))
        self.enterContext(patch.object(audio.os, "getuid", return_value=1000))
        self.enterContext(patch.object(audio, "PLUGINS", {}))
        self.enterContext(patch.object(audio, "graph", side_effect=self.graph))
        self.enterContext(patch.object(audio, "systemctl", side_effect=self.systemctl))
        self.enterContext(patch.object(audio.subprocess, "check_output", side_effect=AssertionError))
        self.active = False
        self.fail = False
        self.conflict = ""
        self.default = MIC
        self.extra = []
        self.actions = []

    def graph(self):
        result = devices(self.default) + self.extra
        if self.active:
            result.extend(filtered(audio.installed()[0].source))
        return result

    def systemctl(self, command, *args):
        if command == "show":
            if args[-1] == audio.SERVICE:
                unit = self.home / audio.UNIT
                path = self.conflict or (unit if unit.exists() else "")
                state = "active" if self.active else "inactive"
                return f"FragmentPath={path}\nActiveState={state}\nMainPID=42\nDropInPaths="
            if args[1] == "Wants":
                return audio.SERVICE if (self.home / audio.WANTS).exists() else ""
            return "active"
        self.actions.append(command)
        if command == "daemon-reload":
            return
        self.assertEqual(args, (audio.SERVICE,))
        self.assertIn(command, ("start", "stop"))
        if command == "start" and self.fail:
            self.fail = False
            raise subprocess.CalledProcessError(1, "start")
        self.active = command == "start"

    def cli(self, *args):
        with patch.object(sys, "argv", ["./audio.sh", *args]), redirect_stdout(StringIO()) as output:
            audio.main()
            return output.getvalue()

    def test_only_unique_physical_sources_and_no_config_injection(self):
        self.assertEqual(set(audio.microphones(devices())), {MIC, HEADSET})
        self.assertNotIn(MIC, audio.microphones(devices() + [node(51, MIC, None)]))
        self.assertIn("* " + MIC, self.cli("--list"))
        for invalid in (audio.VOICE, audio.CAPTURE, "speakers.monitor", "42", 'mic"\n}', "../fake", ""):
            with self.assertRaises(ValueError):
                audio.files(audio.Settings(invalid, 6, "en"))
        self.default = "effects"
        with self.assertRaises(RuntimeError):
            self.cli()
        self.extra = filtered()
        with self.assertRaises(RuntimeError):
            self.cli("--source", MIC)
        self.assertFalse(self.actions)

    def test_link_check_rejects_wrong_pid_loop_duplicates_and_wrong_routing(self):
        data = devices() + filtered()
        self.assertTrue(audio.linked(data, MIC, 42))
        self.assertFalse(audio.linked(data, MIC, 43))
        self.assertFalse(audio.linked(data + [node(13, audio.VOICE, None)], MIC, 42))
        for invalid in (4, 5, 11):
            data[-1]["info"]["output-node-id"] = invalid
            self.assertFalse(audio.linked(data, MIC, 42))

    def test_config_is_a_passive_client_with_limiter(self):
        payload = audio.files(audio.Settings(MIC, 9, "es"))
        graph = payload[audio.CONFIG].decode()
        self.assertNotIn("core.daemon", graph)
        self.assertNotIn("Audio/Sink", graph)
        self.assertNotIn("@", graph)
        for text in ('target.object = "' + MIC + '"', "node.passive = true", "node.dont-fallback = true",
                     "node.linger = true", "node.dont-move = true", "noise_suppressor_mono",
                     "fastLookaheadLimiter", '"Input gain (dB)" = 9', '"Limit (dB)" = -2'):
            self.assertIn(text, graph)
        self.assertIn(b"/usr/bin/pipewire -c %h/" + audio.CONFIG.encode(), payload[audio.UNIT])
        self.assertIn(b"Wants=" + audio.SERVICE.encode(), payload[audio.WANTS])

    def test_preview_install_check_update_repeat_and_remove(self):
        self.assertIn(audio.LABELS["es"], self.cli("--dry-run", "--lang", "es"))
        self.assertFalse(list(self.home.iterdir()))
        self.cli("--lang", "es")
        old, payload = audio.installed()
        self.assertEqual(old, (MIC, 6, "es"))
        self.assertEqual(payload, audio.files(old))
        self.assertEqual(self.actions, ["daemon-reload", "start"])
        self.actions.clear()
        self.default = HEADSET
        self.assertIn("OK", self.cli("--check"))
        self.assertIn(MIC, self.cli())
        self.assertFalse(self.actions)
        self.cli("--source", HEADSET, "--gain-db", "0", "--lang", "en")
        self.assertEqual(audio.installed()[0], (HEADSET, 0, "en"))
        self.assertEqual(self.actions, ["stop", "daemon-reload", "start"])
        with patch.object(audio, "graph", side_effect=AssertionError), patch.object(audio, "PLUGINS", {"x": "absent"}):
            self.cli("--stock", "--dry-run")
            self.assertTrue(self.active)
            self.cli("--stock")
            self.cli("--stock")
        self.assertFalse(self.active)
        self.assertFalse([p for p in self.home.rglob("*") if p.is_file()])

    def test_start_failure_removes_only_new_files_and_restores_running_filter(self):
        self.fail = True
        with self.assertRaises(subprocess.CalledProcessError):
            self.cli()
        self.assertEqual(audio.installed(), (None, {}))
        self.cli()
        initial = audio.installed()
        self.fail = True
        with self.assertRaises(subprocess.CalledProcessError):
            self.cli("--gain-db", "12")
        self.assertTrue(self.active)
        self.assertEqual(audio.installed(), initial)
        self.cli("--check")

    def test_failed_verification_rolls_back_and_check_never_restarts(self):
        with patch.object(audio, "verify", side_effect=RuntimeError("routing")):
            with self.assertRaisesRegex(RuntimeError, "routing"):
                self.cli()
            self.assertFalse(self.active)
            self.assertEqual(audio.installed(), (None, {}))
        self.cli()
        self.actions.clear()
        self.active = False
        with self.assertRaises(RuntimeError):
            self.cli("--check")
        self.assertFalse(self.actions)
        self.cli()
        self.assertTrue(self.active)

    def test_missing_plugins_shadowed_unit_local_edits_and_symlinks(self):
        with patch.object(audio, "PLUGINS", {"swh-plugins": "missing-test.so"}):
            with self.assertRaisesRegex(RuntimeError, "swh-plugins"):
                self.cli("--dry-run")
        self.conflict = "/etc/systemd/user/" + audio.SERVICE
        with self.assertRaises(RuntimeError):
            self.cli()
        self.assertFalse(self.actions)
        self.conflict = ""
        self.cli()
        self.actions.clear()
        path = self.home / audio.CONFIG
        changed = path.read_bytes() + b"# custom\n"
        path.write_bytes(changed)
        with self.assertRaises(RuntimeError):
            self.cli("--stock")
        self.assertEqual(path.read_bytes(), changed)
        path.unlink()
        path.symlink_to(self.home / "missing")
        with self.assertRaises(RuntimeError):
            self.cli()
        self.assertFalse(self.actions)
