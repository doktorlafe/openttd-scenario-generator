"""Drive a headless OpenTTD (dedicated server) to turn heightmap + towns into a finished scenario (.scn)."""
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import time
from importlib import resources
from pathlib import Path

from .towns import Town

STEAM = Path(r"C:\Program Files (x86)\Steam\steamapps\common\OpenTTD\openttd.exe")
CANDIDATES = [STEAM, Path(r"C:\Program Files\OpenTTD\openttd.exe"), Path(r"C:\Program Files (x86)\OpenTTD\openttd.exe")]

# admin protocol (src/network/core/tcp_admin.h)
ADMIN_JOIN, ADMIN_UPDATE_FREQUENCY, ADMIN_RCON = 0, 2, 5
SERVER_ERROR, SERVER_PROTOCOL, SERVER_WELCOME = 102, 103, 104
SERVER_RCON, SERVER_GAMESCRIPT, SERVER_RCON_END = 120, 124, 125
UPDATE_GAMESCRIPT, FREQ_AUTOMATIC = 9, 1 << 6


def find_openttd(explicit: str | None = None) -> Path:
    for p in ([Path(explicit)] if explicit else []) + CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("openttd.exe not found; pass --openttd PATH")


def personal_dir() -> Path:
    return Path(os.path.expanduser("~")) / "Documents" / "OpenTTD"


def _pkt(ptype: int, payload: bytes = b"") -> bytes:
    return struct.pack("<HB", len(payload) + 3, ptype) + payload


def _s(text: str) -> bytes:
    return text.encode("utf-8") + b"\0"


class Admin:
    def __init__(self, port: int, password: str, timeout: float = 60):
        deadline = time.time() + timeout
        while True:
            try:
                self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
                break
            except OSError:
                if time.time() > deadline:
                    raise TimeoutError("OpenTTD admin port did not open")
                time.sleep(0.5)
        self.sock.settimeout(None)
        self.buf = b""
        self.send(ADMIN_JOIN, _s(password) + _s("ottd-scengen") + _s("0.1"))
        while True:
            t, data = self.recv()
            if t == SERVER_ERROR:
                raise RuntimeError(f"admin join refused (error {data[0]})")
            if t == SERVER_WELCOME:
                break
        self.send(ADMIN_UPDATE_FREQUENCY, struct.pack("<HH", UPDATE_GAMESCRIPT, FREQ_AUTOMATIC))

    def send(self, ptype, payload=b""):
        self.sock.sendall(_pkt(ptype, payload))

    def recv(self):
        while len(self.buf) < 2 or len(self.buf) < struct.unpack("<H", self.buf[:2])[0]:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("OpenTTD closed the admin connection")
            self.buf += chunk
        size = struct.unpack("<H", self.buf[:2])[0]
        pkt, self.buf = self.buf[:size], self.buf[size:]
        return pkt[2], pkt[3:]

    def rcon(self, command: str) -> list[str]:
        self.send(ADMIN_RCON, _s(command))
        out = []
        while True:
            t, data = self.recv()
            if t == SERVER_RCON:
                out.append(data[2:].split(b"\0")[0].decode("utf-8", "replace"))
            elif t == SERVER_RCON_END:
                return out

    def wait_gamescript(self, timeout: float, log=print) -> dict:
        self.sock.settimeout(timeout)
        while True:
            t, data = self.recv()
            if t == SERVER_GAMESCRIPT:
                msg = json.loads(data.split(b"\0")[0].decode("utf-8"))
                if "progress" in msg:
                    log(f"  [{msg['progress']}/{msg['total']}] {msg['name']}")
                if msg.get("done"):
                    self.sock.settimeout(None)
                    return msg


def _towns_nut(towns: list[Town]) -> str:
    rows = ",\n".join(
        f'  [{json.dumps(t.name, ensure_ascii=False)}, {int(t.population)}, {"true" if t.city else "false"}, '
        f"{t.y:.6f}, {t.x:.6f}]" for t in towns)  # OpenTTD JSON order: x = row, y = column
    return f"TOWNS <- [\n{rows}\n];\n"


def install_gamescript(towns: list[Town], game_dir: Path) -> Path:
    dest = game_dir / "ottd_scengen_towns"
    dest.mkdir(parents=True, exist_ok=True)
    src = resources.files("ottd_scengen.gs")
    for name in ("info.nut", "main.nut"):
        (dest / name).write_text(src.joinpath(name).read_text(encoding="utf-8"), encoding="utf-8")
    (dest / "towns.nut").write_text(_towns_nut(towns), encoding="utf-8-sig")  # BOM => Squirrel reads UTF-8
    return dest


def build_scenario(heightmap: Path, towns: list[Town], out_scn: Path, *, size_xy: tuple[int, int],
                   peak: int, year: int, climate: int = 0, industries: int | None = None,
                   seed: int = 1, town_layout: int | None = None, openttd: str | None = None, timeout: float = 600, log=print) -> dict:
    exe = find_openttd(openttd)
    pdir = personal_dir()
    password = os.urandom(8).hex()
    port_admin, port_game = 39770 + os.getpid() % 200, 40770 + os.getpid() % 200
    work = Path(tempfile.mkdtemp(prefix="ottd_scengen_"))
    install_gamescript(towns, work / "game")   # with -c, OpenTTD uses the config's folder as personal dir
    w, h = size_xy
    ind = f"industry_density = {industries}\n" if industries is not None else ""
    lay = f"[economy]\ntown_layout = {town_layout}\n" if town_layout is not None else ""
    (work / "openttd.cfg").write_text(f"""[misc]
{lay}
[game_creation]
map_x = {w.bit_length() - 1}
map_y = {h.bit_length() - 1}
heightmap_rotation = 0
heightmap_height = {peak}
landscape = {climate}
starting_year = {year}
[difficulty]
number_towns = 4
custom_town_number = 1
{ind}[network]
server_port = {port_game}
server_admin_port = {port_admin}
allow_insecure_admin_login = true
admin_password = {password}
server_game_type = local
min_active_clients = 0
pause_on_join = false
[gui]
pause_on_newgame = false
autosave_interval = 0
[game_scripts]
ScenGenTowns =
""", encoding="utf-8")
    (work / "secrets.cfg").write_text(f"[network]\nadmin_password = {password}\n", encoding="utf-8")
    tmp_name = f"ottd_scengen_{os.getpid()}"
    cmd = [str(exe), "-D", f"127.0.0.1:{port_game}", "-c", str(work / "openttd.cfg"), "-x",
           "-G", str(seed), "-g", str(heightmap.resolve())]
    log("starting headless OpenTTD ...")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen(cmd, cwd=exe.parent, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=flags)
    try:
        admin = Admin(port_admin, password, timeout=120)
        log("world generated, founding towns ...")
        result = admin.wait_gamescript(timeout, log)
        log(f"towns founded: {result['founded']}, failed: {result['failed']}")
        admin.rcon(f"save {tmp_name}")
        saved = work / "save" / f"{tmp_name}.sav"
        for _ in range(100):
            if saved.exists() and saved.stat().st_size > 0:
                break
            time.sleep(0.2)
        if not saved.exists():
            raise RuntimeError(f"save not found at {saved}")
        try:
            admin.rcon("quit")
        except (ConnectionError, OSError):
            pass
        out_scn.parent.mkdir(parents=True, exist_ok=True)
        time.sleep(0.5)
        shutil.move(str(saved), str(out_scn))
        return result
    except BaseException:
        log(f"failed; OpenTTD working folder kept for debugging: {work}")
        work = None
        raise
    finally:
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
        if work:
            shutil.rmtree(work, ignore_errors=True)
