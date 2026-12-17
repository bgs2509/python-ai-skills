#!/usr/bin/python3 -I
"""Install/run a dedicated Linux acceptance profile for assigned Spark workers."""

import argparse
from contextlib import ExitStack
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import select
import shlex
import signal
import socket
import stat
import subprocess
import sys
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

# Only trust the installed entry's sibling module, never the calling checkout.
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pi_isolated_launch as gate  # noqa: E402


def require(ok, message):
    if not ok:
        raise ValueError(message)


def private_dir(path):
    info = path.lstat()
    require(
        path.is_absolute()
        and path == path.resolve()
        and stat.S_ISDIR(info.st_mode)
        and info.st_uid == os.getuid()
        and not info.st_mode & 0o077,
        "unsafe profile directory",
    )


def install_file(path, data, mode):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    except FileExistsError:
        s = path.lstat()
        require(
            stat.S_ISREG(s.st_mode)
            and s.st_uid == os.getuid()
            and stat.S_IMODE(s.st_mode) == mode
            and path.read_bytes() == data,
            "existing installation differs; refusing overwrite",
        )
    else:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            os.fchmod(fd, mode)


def endpoint_host(url):
    u = urlsplit(url)
    require(
        u.scheme == "https"
        and not u.username
        and not u.password
        and u.port in (None, 443)
        and not u.query
        and not u.fragment
        and u.hostname
        and re.fullmatch(r"[a-z0-9.-]+", u.hostname),
        "invalid Spark HTTPS endpoint",
    )
    return u.hostname


def selector(spec):
    args = shlex.split(spec[1:]) if spec.startswith("!") else []
    require(
        len(args) == 7
        and args[0] == "grep"
        and re.fullmatch(r"\^?[A-Za-z_][A-Za-z0-9_]*=", args[1])
        and args[3:] == ["|", "cut", "-d=", "-f2-"],
        "unsupported Spark credential selector",
    )
    path = Path(args[2]).expanduser()
    require(path.is_absolute(), "credential source must be absolute")
    return path, args[1].lstrip("^").encode()


def credential(spec):
    path, prefix = selector(spec)
    require(path.resolve(strict=True) == path, "redirected credential source")
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as f:
        info = os.fstat(f.fileno())
        require(
            stat.S_ISREG(info.st_mode)
            and info.st_uid == os.getuid()
            and not info.st_mode & 0o077,
            "credential source must be a private regular file",
        )
        matches = [
            line[len(prefix) :].rstrip(b"\r\n") for line in f if line.startswith(prefix)
        ]
    require(len(matches) == 1 and matches[0], "missing or ambiguous Spark key")
    return matches[0]


def install(
    root, instructions, node, packages, provider, *, role_grants=False, transport=False
):
    # No grants, credentials, cloned repositories, or normal desktop settings are installed.
    require(
        not transport or role_grants, "host transport requires explicit role grants"
    )
    root.mkdir(mode=0o700, exist_ok=True)
    private_dir(root)
    for name in ("bin", "grants", "roles", "workspaces", "home", "desktop", "run"):
        d = root / name
        d.mkdir(mode=0o700, exist_ok=True)
        private_dir(d)
    v = json.loads(provider.read_text())["providers"]["spark"]
    endpoint_host(v["baseUrl"])
    keypath, prefix = selector(v["apiKey"])
    require(
        not keypath.is_relative_to(root) and v["api"] == "openai-completions",
        "invalid provider source",
    )
    models = [
        {
            k: m[k]
            for k in ("id", "name", "contextWindow", "maxTokens", "reasoning")
            if k in m
        }
        for m in v["models"]
    ]
    require(
        models and all(re.fullmatch(r"[\w.-]+", m["id"]) for m in models),
        "invalid Spark model catalog",
    )
    cfg = dict(
        node=str(node.resolve(strict=True)),
        packages=str(packages.resolve(strict=True)),
        url=v["baseUrl"],
        models=models,
        selector="!"
        + shlex.join(["grep", "^" + prefix.decode(), str(keypath)])
        + " | cut -d= -f2-",
    )
    if role_grants:
        cfg["roleGrants"] = True
    extra = []
    if transport:
        cfg["hostTransport"] = True
        for module, mode in [
            ("pi_orca_transport.py", 0o500),
            ("pi_revision_packet.py", 0o400),
            ("pi_handoff_protocol.py", 0o400),
        ]:
            extra.append(("bin/" + module, (HERE / module).read_bytes(), mode))
    files = [
        *extra,
        ("start", (HERE / "start_orca_spark_profile.py").read_bytes(), 0o500),
        ("bin/pi", Path(__file__).read_bytes(), 0o500),
        ("bin/pi_isolated_launch.py", Path(gate.__file__).read_bytes(), 0o400),
        ("instructions.md", instructions.read_bytes(), 0o400),
        ("policy.json", json.dumps(cfg, sort_keys=True).encode(), 0o400),
    ]
    pins = json.dumps(
        {p: hashlib.sha256(b).hexdigest() for p, b, _ in files}, sort_keys=True
    ).encode()
    if os.path.lexists(root / "pins.json"):
        # Check the whole intended manifest before adding any optional entry to an existing profile.
        install_file(root / "pins.json", pins, 0o400)
    if transport:
        control = root / "control"
        control.mkdir(mode=0o700, exist_ok=True)
        private_dir(control)
    for path, data, mode in files:
        install_file(root / path, data, mode)
    install_file(root / "pins.json", pins, 0o400)


def assigned(root, cwd, *, role_grants=False):
    grant, revision, role = gate.checkout_assignment(root, cwd)
    require(role == "worker" or role_grants is True, "non-worker role disabled")
    return grant, revision


def pipe(stack):
    pair = os.pipe()
    for fd in pair:
        stack.callback(os.close, fd)
    return pair


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def read_ready(fd):
    require(select.select([fd], [], [], 6)[0], "network setup timed out")
    return os.read(fd, 4096)


def read_bwrap_pid(fd, timeout=6):
    # --info-fd carries one JSON document; only EOF delimits it, not a short read.
    deadline = time.monotonic() + timeout
    data = bytearray()
    limit = 4096
    while True:
        remaining = deadline - time.monotonic()
        require(
            remaining > 0 and select.select([fd], [], [], remaining)[0],
            "bwrap-info: timed out",
        )
        part = os.read(fd, limit + 1 - len(data))
        if not part:
            break
        data.extend(part)
        require(len(data) <= limit, "bwrap-info: record too large")
    try:
        record = json.loads(data)
    except (ValueError, RecursionError):
        raise ValueError("bwrap-info: invalid or incomplete JSON") from None
    pid = record.get("child-pid") if isinstance(record, dict) else None
    require(type(pid) is int and pid > 0, "bwrap-info: invalid child-pid")
    return pid


def anonymous_data(stack, data):
    fd = os.memfd_create("worker-input", os.MFD_CLOEXEC)
    stack.callback(os.close, fd)
    with os.fdopen(os.dup(fd), "wb") as stream:
        stream.write(data)
    os.lseek(fd, 0, os.SEEK_SET)
    return fd


def network(stack, ip):
    # Install the deny-by-default chain before connecting a TAP. No host firewall changes.
    rules = (
        "table inet worker {\n chain output { type filter hook output priority 0; policy drop;\n"
        f" ct state established,related accept\n ip daddr {ip} tcp dport 443 accept\n counter reject\n }}\n}}\n"
    )
    info, info_w = os.pipe()
    stack.callback(os.close, info)
    # Drop the parent's writer as soon as Popen returns, also on a spawn error.
    with os.fdopen(info_w, "wb", buffering=0):
        keeper = subprocess.Popen(
            [
                gate.BWRAP,
                "--unshare-all",
                "--unshare-user",
                "--uid",
                "0",
                "--gid",
                "0",
                "--cap-add",
                "CAP_NET_ADMIN",
                "--info-fd",
                str(info_w),
                "--new-session",
                "--die-with-parent",
                "--clearenv",
                "--ro-bind",
                "/usr",
                "/usr",
                "--symlink",
                "usr/bin",
                "/bin",
                "--symlink",
                "usr/lib",
                "/lib",
                "--symlink",
                "usr/lib64",
                "/lib64",
                "--proc",
                "/proc",
                "--dev",
                "/dev",
                "--",
                "/bin/sh",
                "-ec",
                'printf "%s" "$1" | /usr/sbin/nft -f -; echo ready; exec /usr/bin/cat >/dev/null',
                "net",
                rules,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            pass_fds=(info_w,),
        )
    stack.callback(keeper.stdout.close)
    stack.callback(keeper.stdin.close)
    stack.callback(stop, keeper)
    pid = read_bwrap_pid(info)
    require(read_ready(keeper.stdout.fileno()) == b"ready\n", "packet filter not ready")
    ns = []
    for kind in ("user", "net"):
        fd = os.open(f"/proc/{pid}/ns/{kind}", os.O_RDONLY)
        stack.callback(os.close, fd)
        require(
            os.fstat(fd).st_ino != os.stat(f"/proc/self/ns/{kind}").st_ino,
            "host namespace refused",
        )
        ns.append(fd)
    ready, write = pipe(stack)
    death, _ = pipe(stack)  # driver exits on EOF even if the launcher is killed
    driver = subprocess.Popen(
        [
            "/usr/bin/slirp4netns",
            "--disable-host-loopback",
            "--disable-dns",
            "--configure",
            "--exit-fd",
            str(death),
            "--ready-fd",
            str(write),
            str(pid),
            "tap0",
        ],
        pass_fds=(write, death),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    stack.callback(stop, driver)
    require(read_ready(ready) and driver.poll() is None, "worker network unavailable")
    return ns, (keeper, driver)


def launch(root, argv):
    private_dir(root)
    for name in ("bin", "grants", "roles", "workspaces"):
        private_dir(root / name)
    try:
        policy = json.loads((root / "policy.json").read_text(encoding="utf-8"))
    except (ValueError, RecursionError):
        raise ValueError("policy: invalid JSON") from None
    grant, rev = assigned(root, Path.cwd(), role_grants=policy.get("roleGrants", False))
    require(
        not argv or len(argv) == 2 and argv[0] == "--session",
        "unsupported worker launch arguments",
    )
    args = SimpleNamespace(
        assignment=str(grant),
        node=policy["node"],
        pi_packages=policy["packages"],
        instructions=str(root / "instructions.md"),
        orca=True,
        resume=False,
        rpc=not (sys.stdin.isatty() and sys.stdout.isatty()),
        session=argv[1] if argv else None,
    )
    args.confirm_only = os.environ.get("PI_HANDOFF_CONFIRM_ONLY") == "1"
    require(
        not args.confirm_only or policy.get("hostTransport") is True,
        "not a handoff profile",
    )
    cmd = gate.launch_command(args)
    state = root / "roles" / Path.cwd().name
    require(not (state / "models.json").is_symlink(), "redirected worker models file")
    host = endpoint_host(policy["url"])
    ips = {
        ipaddress.IPv4Address(a[4][0])
        for a in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
    }
    require(
        ips and all(ip.is_global and not ip.is_multicast for ip in ips),
        "non-public Spark address refused",
    )
    ip = min(ips)
    with ExitStack() as stack:
        ns, helpers = network(stack, ip)
        catalog = {
            "providers": {
                "spark": {
                    "baseUrl": policy["url"],
                    "api": "openai-completions",
                    "apiKey": "!/usr/bin/cat /run/spark-key",
                    "models": policy["models"],
                }
            }
        }
        files = [
            (f"127.0.0.1 localhost\n{ip} {host}\n".encode(), "/etc/hosts"),
            (json.dumps(catalog).encode(), "/profile/models.json"),
            (credential(policy["selector"]), "/run/spark-key"),
        ]
        mounts = [
            "--cap-drop",
            "ALL",
            "--ro-bind",
            "/etc/ssl/certs/ca-certificates.crt",
            "/etc/ssl/certs/ca-certificates.crt",
        ]
        data_fds = []
        for data, dest in files:
            fd = anonymous_data(stack, data)
            data_fds.append(fd)
            mounts += ["--perms", "0400", "--ro-bind-data", str(fd), dest]
        cmd.insert(cmd.index("--unshare-all") + 1, "--share-net")
        pos = cmd.index("--")
        if policy.get("hostTransport") is True:
            mounts.extend(("--setenv", "PYTHONDONTWRITEBYTECODE", "1"))
        cmd[pos:pos] = mounts
        cmd.append("--no-approve")
        if (
            policy.get("hostTransport") is True
            and not args.rpc
            and gate.load_assignment(grant)[0] in ("worker", "reviewer", "tester")
        ):
            from pi_handoff_protocol import WORKER_RULE

            cmd.extend(("--append-system-prompt", WORKER_RULE))
        # Close namespace handles before bwrap; bwrap consumes the bind-data FDs itself.
        enter = [
            "/usr/bin/nsenter",
            f"--user=/proc/self/fd/{ns[0]}",
            f"--net=/proc/self/fd/{ns[1]}",
            "--preserve-credentials",
            "--no-fork",
            "--",
            "/usr/bin/python3",
            "-I",
            "-c",
            "import os,sys;os.close(int(sys.argv[1]));os.close(int(sys.argv[2]));os.execv(sys.argv[3],sys.argv[3:])",
            *map(str, ns),
        ]
        require(
            gate.assignment_revision(grant) == rev, "assignment changed before launch"
        )
        child = subprocess.Popen(enter + cmd, pass_fds=(*ns, *data_fds))
        stack.callback(stop, child)
        pane = None
        if (
            policy.get("hostTransport") is True
            and not args.rpc
            and not argv
            and os.getenv("ORCA_TERMINAL_HANDLE")
            and gate.load_assignment(grant)[0] != "coordinator"
        ):
            import pi_orca_transport

            private_dir(root / "control")
            pane = pi_orca_transport.Pane(root, rev, stack)
        while True:
            try:
                return child.wait(timeout=0.2)
            except subprocess.TimeoutExpired:
                require(
                    gate.assignment_revision(grant) == rev, "worker assignment changed"
                )
                require(
                    all(proc.poll() is None for proc in helpers),
                    "worker network helper stopped",
                )
                if pane is not None:
                    pane.poll()


def main():
    os.umask(0o077)
    if Path(__file__).name != "pi":
        parser = argparse.ArgumentParser(
            description="Install a grant-free private Spark worker profile"
        )
        for name in ("root", "instructions", "node", "packages", "provider"):
            parser.add_argument("--" + name, type=Path, required=True)
        parser.add_argument(
            "--role-grants",
            action="store_true",
            help="Also accept explicit coordinator/reviewer/tester grants",
        )
        parser.add_argument(
            "--host-transport",
            action="store_true",
            help="Install local pane-bound dispatch and receipt commands",
        )
        args = parser.parse_args()
        install(
            args.root,
            args.instructions,
            args.node,
            args.packages,
            args.provider,
            role_grants=args.role_grants,
            transport=args.host_transport,
        )
        return 0
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    return launch(HERE.parent, sys.argv[1:])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        OSError,
        ValueError,
        KeyError,
        IndexError,
        subprocess.SubprocessError,
    ) as exc:
        # Never print provider contents, endpoint path, key or a credential selector.
        reason = (
            str(exc)
            if isinstance(exc, ValueError)
            and str(exc)
            in {
                "missing worker assignment",
                "worker assignment changed",
                "crossed worker assignment",
                "unsupported worker launch arguments",
                "no assignment for checkout",
                "bwrap-info: timed out",
                "bwrap-info: invalid or incomplete JSON",
                "bwrap-info: record too large",
                "bwrap-info: invalid child-pid",
                "policy: invalid JSON",
                "assignment: invalid JSON",
            }
            else type(exc).__name__
        )
        print("Pi launch refused:", reason, file=sys.stderr)
        sys.exit(2)
