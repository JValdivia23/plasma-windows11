"""Opt-in DSP test. Private PipeWire, policy-only WirePlumber, synthetic speech."""
from array import array
from contextlib import ExitStack
from io import BytesIO
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import audio


RATE = 48000
FORMAT = ["--raw", "--rate", str(RATE), "--channels", "1", "--format", "f32", "--latency", "512"]
SERVER = """
context.properties = {
    core.daemon = true core.name = voice-test support.dbus = false
    default.clock.rate = 48000 default.clock.quantum = 512
}
context.spa-libs = { audio.convert.* = audioconvert/libspa-audioconvert support.* = support/libspa-support }
context.modules = [
    { name = libpipewire-module-protocol-native }
    { name = libpipewire-module-metadata }
    { name = libpipewire-module-spa-node-factory }
    { name = libpipewire-module-client-node }
    { name = libpipewire-module-client-device }
    { name = libpipewire-module-access }
    { name = libpipewire-module-adapter }
    { name = libpipewire-module-link-factory }
    { name = libpipewire-module-session-manager }
]
context.objects = [
    { factory = spa-node-factory args = {
        factory.name = support.node.driver node.name = Dummy-Driver priority.driver = 200000
    } }
    { factory = adapter args = {
        factory.name = support.null-audio-sink node.name = speakers media.class = Audio/Sink
        audio.position = [ FL FR ]
    } }
]
"""


def signal(env):
    wav = subprocess.check_output(["espeak-ng", "--stdout", "-v", "es", "-s", "155",
                                   "Mi voz se escucha con claridad en la videollamada."], env=env, timeout=5)
    with wave.open(BytesIO(wav)) as f:
        assert f.getnchannels() == 1 and f.getsampwidth() == 2
        speech = array("h", f.readframes(f.getnframes()))
        rate = f.getframerate()
    # Resample the same three seconds for each level.
    phrase = []
    for i in range(3 * RATE):
        j, fraction = divmod(i * rate, RATE)
        phrase.append(speech[j] + (speech[j + 1] - speech[j]) * fraction / RATE)
    peak = max(map(abs, phrase))
    rng = random.Random(11)
    samples = array("f", [0]) * (14 * RATE)
    for i in range(5 * RATE):
        samples[i] = rng.uniform(-0.014, 0.014) + 0.006 * math.sin(2 * math.pi * 120 * i / RATE)
    for start, level in ((2, 0.21), (6, 0.21), (10, 0.96)):
        for i, value in enumerate(phrase):
            samples[start * RATE + i] += level * value / peak
    return samples


def db(value):
    return 20 * math.log10(max(value, 1e-9))


def compare(before, after):
    def rms(samples, start, end):
        window = samples[round(start * RATE):round(end * RATE)]
        return db(math.sqrt(sum(x * x for x in window) / len(window)))

    # Padding accommodates processing latency without cropping the phrase.
    delta = []
    for label, start, end in (("noise", 0.7, 1.9), ("speech + noise", 1.9, 5.3), ("speech", 5.9, 9.3)):
        a, b = (rms(samples, start, end) for samples in (before, after))
        delta.append(b - a)
        print(f"{label} RMS: {a:.2f} → {b:.2f} dBFS ({b-a:+.2f} dB)")
    a, b = (db(max(map(abs, samples))) for samples in (before, after))
    print(f"sample peak (including loud speech): {a:.2f} → {b:.2f} dBFS")
    assert all(map(math.isfinite, after))
    assert delta[0] < -6 and delta[1] > 1 and delta[2] > 1 and -3 < b < -1.9


def cpu_seconds(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().split()
    return sum(map(int, fields[13:15])) / os.sysconf("SC_CLK_TCK")


def wait_for(predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while not predicate():
        if time.monotonic() > deadline:
            raise TimeoutError(predicate)
        time.sleep(0.05)


def test(root, stack):
    # Never inherit a remote, a bus, a session manager profile or any hardware monitors.
    env = {key: os.environ[key] for key in ("PATH", "LADSPA_PATH", "ESPEAK_DATA_PATH", "LD_LIBRARY_PATH")
           if key in os.environ}
    env.update(HOME=str(root), XDG_RUNTIME_DIR=str(root), PIPEWIRE_RUNTIME_DIR=str(root), PIPEWIRE_CONFIG_DIR=str(root),
               PIPEWIRE_REMOTE="voice-test", WIREPLUMBER_CONFIG_DIR=str(root),
               DBUS_SESSION_BUS_ADDRESS="unix:path=" + str(root / "no-bus"),
               DBUS_SYSTEM_BUS_ADDRESS="unix:path=" + str(root / "no-bus"),
               WIREPLUMBER_DEBUG="0", PIPEWIRE_DEBUG="0")
    (root / "server.conf").write_text(SERVER)
    (root / "client.conf").write_bytes(Path("/usr/share/pipewire/client.conf").read_bytes())
    (root / "wireplumber.conf").write_bytes(Path("/usr/share/wireplumber/wireplumber.conf").read_bytes())
    config = audio.files(audio.Settings("synthetic", 6, "es"))[audio.CONFIG]
    (root / "voice.conf").write_bytes(config)
    samples = signal(env)
    (root / "samples").write_bytes(samples.tobytes())

    def start(*cmd, **kwargs):
        proc = stack.enter_context(subprocess.Popen(cmd, cwd=root, env=env, **kwargs))
        stack.callback(proc.terminate)
        return proc

    def graph():
        objects = json.loads(subprocess.check_output(["pw-dump"], env=env, timeout=3))
        assert not any(o["type"] == "PipeWire:Interface:Device" for o in objects)
        return objects

    def source(name, priority):
        props = f"{{ media.class = Audio/Source node.name = {name} priority.session = {priority} }}"
        return start("pw-play", *FORMAT, "--target", "0", "-P", props, "-",
                     stdin=stack.enter_context((root / "samples").open("rb")))

    start("pipewire", "-c", root / "server.conf")
    wait_for((root / "voice-test").is_socket)
    start("wireplumber", "-p", "policy")
    source("headset", 1800)
    wait_for(lambda: audio.default_source(graph()) == "headset")
    player = source("synthetic", 1500)
    client = start("pipewire", "-c", root / "voice.conf")
    wait_for(lambda: audio.linked(graph(), "synthetic", client.pid))
    initial = graph()
    assert audio.default_source(initial) == "headset"
    assert [p["node.name"] for p in audio.nodes(initial).values() if p.get("media.class") == "Audio/Sink"] == ["speakers"]
    assert all(o["info"]["state"] == "paused" for o in initial if o["type"] == "PipeWire:Interface:Link")
    cpu = cpu_seconds(client.pid)
    time.sleep(1)
    print(f"filter idle CPU time in 1 s: {cpu_seconds(client.pid) - cpu:.3f} s")

    with (root / "output").open("wb") as output:
        cpu, started = cpu_seconds(client.pid), time.monotonic()
        recorder = start("pw-record", *FORMAT, "--target", audio.VOICE, "-", stdout=output)
        wait_for(lambda: output.tell() >= int(13.5 * RATE) * samples.itemsize, 18)
        recorder.terminate()
        recorder.wait(timeout=3)
        elapsed = time.monotonic() - started
        print(f"filter CPU: {100 * (cpu_seconds(client.pid) - cpu) / elapsed:.2f}% of one core over {elapsed:.2f} s")
    compare(samples, array("f", (root / "output").read_bytes()))
    wait_for(lambda: all(o["info"]["state"] == "paused" for o in graph()
                         if o["type"] == "PipeWire:Interface:Link"))
    assert audio.linked(graph(), "synthetic", client.pid)

    # Losing the selected device must never redirect the capture to the headset or itself.
    player.terminate()
    player.wait(timeout=3)
    wait_for(lambda: not any(p.get("node.name") == "synthetic" for p in audio.nodes(graph()).values()))
    time.sleep(0.2)
    assert not any(o["type"] == "PipeWire:Interface:Link" for o in graph())
    source("synthetic", 1500)
    wait_for(lambda: audio.linked(graph(), "synthetic", client.pid))
    client.terminate()
    client.wait(timeout=3)
    wait_for(lambda: not any(p.get("node.name") in (audio.CAPTURE, audio.VOICE) for p in audio.nodes(graph()).values()))
    assert audio.default_source(graph()) == "headset"
    print("OK: passive capture, default headset, original sink, disconnect/reconnect, cleanup")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O to enable assertions.")
    with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
        test(Path(folder), stack)
