"""No changes to networking, the real SSH configuration or systemd."""
import base64
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import backups
import remote


def sample():
    key = "ssh-ed25519 " + base64.b64encode(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20" + bytes(range(32))).decode()
    return dict(user="sample", peer="100.90.0.2", server="100.90.0.1", key=key)


class RemoteTests(unittest.TestCase):
    def setUp(self):
        self.settings = sample()
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(backups, "HOME", self.home))
        self.enterContext(redirect_stdout(StringIO()))

    def test_require_single_connected_peer_in_same_account(self):
        user, key = self.settings["user"], self.settings["key"]
        peer = dict(Online=True, UserID=23, HostName="client", TailscaleIPs=["100.90.0.2", "fd00::1"])
        state = dict(BackendState="Running", Self=dict(Online=True, UserID=23, TailscaleIPs=["100.90.0.1"]),
                     Peer={"k": peer})
        self.assertEqual(remote.pair(state, "client", user, key + " comment"), self.settings)
        for change in (dict(BackendState="Stopped"), dict(Peer={}), dict(Peer={"k": peer, "q": peer}),
                       dict(Peer={"k": dict(peer, Online=False)}), dict(Peer={"k": dict(peer, UserID=24)}),
                       dict(Peer={"k": dict(peer, TailscaleIPs=["192.168.1.1"])})):
            with self.assertRaises(RuntimeError):
                remote.pair(state | change, "client", user, key)

    def test_reject_extra_keys_and_configuration_injection(self):
        key = self.settings["key"]
        for changes in [dict(key=key + "\n" + key), dict(key="ssh-ed25519 YQ=="), dict(key="no-pty " + key),
                        dict(user="root"), dict(user="x\nPermitRootLogin yes"), dict(user="*"),
                        dict(server="0.0.0.0"), dict(peer="127.0.0.1"), dict(peer=self.settings["server"])]:
            with self.assertRaises((ValueError, RuntimeError)):
                remote.files(self.settings | changes)

    def test_endpoints_and_single_authorization(self):
        files = remote.files(self.settings)
        unit = files[remote.SYSTEM / remote.SOCKET]
        self.assertIn(b"BindToDevice=tailscale0\n", unit)
        self.assertIn(b"ListenStream=100.90.0.1:2222\n", unit)
        self.assertIn(b"WantedBy=sys-subsystem-net-devices-tailscale0.device", unit)
        self.assertIn(b'from="100.90.0.2",restrict,pty,port-forwarding ', files[remote.KEY])
        krdp = (remote.SOURCE / "loopback.conf").read_text()
        self.assertIn("--address 127.0.0.1 --port 3389 --mode SharedAccess", krdp)
        self.assertNotIn("password", krdp.lower())

    @unittest.skipUnless(shutil.which("sshd") and shutil.which("ssh-keygen"), "openssh")
    def test_effective_ssh_permissions(self):
        key = self.home / "test"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True)
        config = self.home / "config"
        config.write_text(remote.files(self.settings)[remote.CONFIG].decode().replace(str(remote.HOST)[:-4], str(key)))
        lines = remote.output(shutil.which("sshd"), "-T", "-f", str(config)).lower().splitlines()
        for expected in ("permitrootlogin no", "authenticationmethods publickey", "passwordauthentication no",
                         "kbdinteractiveauthentication no", "allowtcpforwarding local", "permitlisten none",
                         "allowagentforwarding no", "allowstreamlocalforwarding no", "permitopen 127.0.0.1:3389",
                         "allowusers sample@100.90.0.2", "authorizedkeysfile /etc/plasma-w11-support.pub"):
            self.assertIn(expected, lines)

    def test_local_edits_prevent_removal(self):
        drop = backups.safe_path(remote.DROP)
        backups.write(drop, b"custom")
        for existing in (True, False):
            with self.assertRaises(RuntimeError):
                remote.check_files({}, existing)

    def test_packaged_app_defaults_preserve_loopback_and_reject_extra_commands(self):
        defaults = self.home / "defaults.conf"
        self.enterContext(patch.object(remote, "APP_DEFAULTS", defaults))
        check = self.enterContext(patch.object(remote.xremap, "check_path"))
        defaults.write_text("# systemd\n[Unit]\nPartOf=graphical-session.target\n\n[Service]\nTimeoutStopSec=10s\n")
        base = f"FragmentPath=/usr/lib/systemd/user/{remote.KDE}\nDropInPaths="
        own = str(backups.safe_path(remote.DROP))
        remote.check_krdp_unit(base + str(defaults), False)
        check.assert_called_once_with(defaults)
        for paths in (own, f"{own} {defaults}", f"{defaults} {own}"):
            remote.check_krdp_unit(base + paths, True)
        for paths in ("", str(defaults), f"{own} /etc/other.conf"):
            with self.assertRaises(RuntimeError):
                remote.check_krdp_unit(base + paths, True)
        with defaults.open("a") as file:
            file.write("ExecStart=/bin/false\n")
        with self.assertRaises(RuntimeError):
            remote.check_krdp_unit(base + str(defaults), False)

    def test_failure_unwinds_only_new_files(self):
        config = self.home / "support.conf"
        data = {config: b"config"}
        run = self.enterContext(patch.object(remote, "run"))
        self.enterContext(patch.object(remote, "HOST", Path(__file__)))
        self.enterContext(patch.object(remote.xremap, "install_file", side_effect=lambda p, b: p.write_bytes(b)))
        self.enterContext(patch.object(remote, "verify", side_effect=RuntimeError))
        with self.assertRaises(RuntimeError):
            remote.install(self.settings, data)
        run.assert_any_call("sudo", "rm", "--", str(config))
        self.assertFalse(backups.safe_path(remote.DROP).exists())
        self.assertFalse(backups.safe_path(remote.STATE).exists())

    def test_reject_public_or_wrong_interface_socket(self):
        self.enterContext(patch.object(remote, "preflight"))
        self.enterContext(patch.object(remote, "service", return_value=True))
        for address in ["0.0.0.0:2222", "100.90.0.1:2222", "100.90.0.1%wlan0:2222"]:
            with patch.object(remote, "listening", return_value=[address]), self.assertRaises(RuntimeError):
                remote.verify(self.settings, desktop=False)

    def test_viewer_checks_fingerprint_and_closes_tunnel(self):
        self.enterContext(patch.object(shutil, "which", return_value="/usr/bin/xfreerdp3"))
        popen = self.enterContext(patch.object(remote.subprocess, "Popen"))
        run = self.enterContext(patch.object(remote, "run"))
        tunnel = MagicMock()
        popen.return_value.__enter__.return_value = tunnel
        tunnel.poll.return_value = None
        tunnel.stdout.readline.return_value = "sha256 Fingerprint=" + ":".join(["AC"] * 32)
        remote.desktop("test-alias", "support")
        cmd = popen.call_args.args[0]
        self.assertIn("-oStrictHostKeyChecking=yes", cmd)
        self.assertRegex(cmd[cmd.index("-L") + 1], r"^127\.0\.0\.1:\d+:127\.0\.0\.1:3389$")
        self.assertIn("/cert:deny,fingerprint:sha256:" + "ac" * 32, run.call_args.args)
        self.assertIn("-clipboard", run.call_args.args)
        self.assertIn("/from-stdin:force", run.call_args.args)
        tunnel.stdin.close.assert_called_once()
        tunnel.stdout.readline.return_value = "unavailable"
        with self.assertRaises(RuntimeError):
            remote.desktop("test-alias", "support")
        run.assert_called_once()
