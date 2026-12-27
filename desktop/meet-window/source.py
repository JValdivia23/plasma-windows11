"""Return the app id of a single running KWin cast to the window manager."""
import json
import re
import subprocess
from gi.repository import Gio, GLib

NAME = "org.local.MeetWindow"
INFO = f"""<node><interface name="{NAME}">
 <method name="Source"><arg type="s" direction="out"/></method>
</interface></node>"""

def source():
    outputs = []
    for obj in json.loads(subprocess.check_output(["/usr/bin/pw-dump"],timeout=2)):
        if obj.get("type") != "PipeWire:Interface:Node":
            continue
        data = obj.get("info", {})
        name = data.get("props", {}).get("media.name", "")
        if isinstance(name,str) and name.startswith("kwin-screencast-") and data.get("state") == "running":
            outputs.append(name.removeprefix("kwin-screencast-"))
    if len(outputs) == 1 and re.fullmatch("[A-Za-z0-9_.-]{1,150}", outputs[0]):
        return outputs[0]
    return ""

def main():
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    def dbus(method,sig,*a):
        return bus.call_sync("org.freedesktop.DBus","/org/freedesktop/DBus",
            "org.freedesktop.DBus",method,GLib.Variant(sig,a),None,
            Gio.DBusCallFlags.NONE,1000,None).unpack()[0]
    kwin = dbus("GetNameOwner","(s)","org.kde.KWin")
    def handle(bus,sender,path,interface,method,args,reply):
        result = ""
        if sender == kwin and method == "Source":
            try:
                result = source()
            except (OSError,ValueError,subprocess.SubprocessError):
                pass
        reply.return_value(GLib.Variant("(s)",(result,)))
    schema = Gio.DBusNodeInfo.new_for_xml(INFO)
    bus.register_object("/Meet",schema.interfaces[0],handle)
    if dbus("RequestName","(su)",NAME,4) == 1:
        loop = GLib.MainLoop()
        GLib.timeout_add_seconds(12,loop.quit)
        loop.run()

if __name__=="__main__":
    main()
