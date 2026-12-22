"""Install a curated Codex skill set. Python 3.10+, standard library only."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent.parent
MAIN = "instrument-electronics"
NAMES = ("design-and-review-circuit", "embedded-systems", "lcsc", "easyeda-api", "lcsc-agent")
MAIN_FILES = (
    "SKILL.md", "README.md", "CHANGELOG.md", "install.cmd", ".gitignore", ".gitattributes",
    "references/selection-review.md", "references/performance-validation.md",
    "dependencies/skills.json", "dependencies/lcsc-files.json", "dependencies/install.py",
    "dependencies/install.ps1", "knowledge/恒流驱动设计.md", "knowledge/微弱光信号检测.md",
    "knowledge/精密模拟电路.md", "knowledge/光谱传感器设计.md", "knowledge/PCB设计与布线.md",
    "templates/元件选型对比模板.md", "templates/电路设计审查模板.md", "templates/仪器性能测试模板.md",
)
CACHE = "companions.zip"
LIMIT = 32 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


def manifest():
    data = json.loads((ROOT / "dependencies/skills.json").read_bytes())
    require(data["schema"] == 1 and tuple(x["name"] for x in data["skills"]) == NAMES,
            "版本清单不完整，请重新解压整个安装包。")
    return data


def safe(name):
    """Accept portable relative file names. Block Windows devices, ADS and aliases."""
    for part in name.split("/"):
        require(part not in ("", ".", "..") and not part.endswith((" ", "."))
                and not re.search(r'[\x00-\x1f<>:"\\|?*]', part)
                and not re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", part),
                f"非法相对路径 {name!r}")
    return name


def download(url, filename):
    """Use the Windows TLS/proxy stack first, then the standard Python client."""
    if os.name == "nt":
        exe = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        # The URL is data, never interpolated into the command. No remote code runs.
        script = """
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Net.Http
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$client = New-Object System.Net.Http.HttpClient
$client.Timeout = [TimeSpan]::FromSeconds(65)
$client.MaxResponseContentBufferSize = 33554432
$client.DefaultRequestHeaders.UserAgent.ParseAdd('instrument-electronics-setup')
try {
    $res = $client.GetAsync($env:IE_PUBLIC_URL).GetAwaiter().GetResult()
    [void]$res.EnsureSuccessStatusCode()
    if ($res.RequestMessage.RequestUri.Scheme -ne 'https') { exit 1 }
    $data = $res.Content.ReadAsByteArrayAsync().GetAwaiter().GetResult()
    [Console]::OpenStandardOutput().Write($data, 0, $data.Length)
} finally { $client.Dispose() }
"""
        try:
            return subprocess.check_output(
                [str(exe), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
                env={**os.environ, "IE_PUBLIC_URL": url}, stderr=subprocess.PIPE, timeout=75)
        except (OSError, subprocess.SubprocessError):
            print(f"  Windows 下载未成功，改用 Python 重试 {filename}", flush=True)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "instrument-electronics-setup"})
        deadline = time.monotonic() + 75
        with urllib.request.urlopen(req, timeout=25) as response:
            require(response.url.startswith("https://"), "下载重定向未使用 HTTPS。")
            data = bytearray()
            while len(data) <= LIMIT:
                if time.monotonic() > deadline:
                    raise TimeoutError("下载用时过长")
                block = response.read1(65536)
                if not block:
                    break
                data.extend(block)
            return bytes(data)
    except (OSError, urllib.error.URLError) as exc:
        raise ValueError(f"{filename} 下载失败，请检查网络或使用离线包。{exc}") from exc


def read_package(item, cache, offline):
    filename = safe(item["archive"])
    local = cache / filename
    url = item["url"]
    require(url.startswith(("https://codeload.github.com/", "https://registry.npmjs.org/ws/-/",
                            "https://agent.szlcsc.com/skills/")), "下载来源不在允许范围内。")
    if local.is_file():
        require(local.stat().st_size <= LIMIT, f"缓存过大 {filename}")
        content = local.read_bytes()
    else:
        require(not offline, f"离线缺少 {filename}，请使用完整换机包或指定 -CacheDir。")
        print(f"  下载 {filename}", flush=True)
        content = download(url, filename)
    require(len(content) <= LIMIT and hashlib.sha256(content).hexdigest() == item["sha256"],
            f"{filename} 与锁定的 SHA-256 不符。上游可能已换版，请使用已验证的离线包或先复核新版本。")
    return content


def selected(z, prefix):
    require(sum(i.file_size for i in z.infolist()) <= LIMIT, "压缩包展开过大。")
    files = {}
    for info in z.infolist():
        if info.is_dir() or not info.filename.startswith(prefix):
            continue
        rel = safe(info.filename[len(prefix):])
        require(not stat.S_ISLNK(info.external_attr >> 16) and rel not in files, f"异常条目 {rel}")
        files[rel] = z.read(info)
    return files


def lcsc_files(z, root, commit):
    raw = (ROOT / "dependencies/lcsc-files.json").read_bytes().replace(b"\r\n", b"\n")
    mapping = json.loads(raw)
    require(mapping["commit"] == commit, "lcsc 文件清单与上游版本不一致。")
    files = {"UPSTREAM.json": raw}
    for dest, entry in mapping["files"].items():
        files[safe(dest)] = z.read(root + safe(entry["upstream"]))
    key = "scripts/_core_path.py"
    old = b"_SKILLS = Path(__file__).resolve().parents[2]"
    new = b'_SKILLS = Path(__file__).resolve().parents[1] / "_vendor" / "skills"'
    require(files[key].count(old) == 1, "lcsc 依赖路径已变化，停止安装。")
    files[key] = files[key].replace(old, new)
    return files


def add_ws(files, item, cache, offline):
    pkg = json.loads(files["package-lock.json"])["packages"]["node_modules/ws"]
    blob = read_package(item, cache, offline)
    integrity = "sha512-" + base64.b64encode(hashlib.sha512(blob).digest()).decode("ascii")
    require((pkg["version"], pkg["resolved"], pkg["integrity"]) ==
            (item["version"], item["url"], integrity), "ws 与 EasyEDA 锁文件不符。")
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tf:
        for member in tf:
            if member.isdir():
                continue
            require(member.isfile() and member.name.startswith("package/") and member.size <= LIMIT,
                    "ws 包格式异常。")
            files["node_modules/ws/" + safe(member.name[8:])] = tf.extractfile(member).read()


def fetch(item, cache, offline):
    name = item["name"]
    root = ""
    if "repo" in item:
        root = item["repo"].split("/")[-1] + "-" + item["commit"] + "/"
    with zipfile.ZipFile(io.BytesIO(read_package(item, cache, offline))) as z:
        if name == "lcsc":
            return lcsc_files(z, root, item["commit"])
        files = selected(z, root + item["subdir"])
        if name == "embedded-systems":
            files["LICENSE"] = z.read(root + "LICENSE")
    if name == "easyeda-api":
        add_ws(files, item["ws"], cache, offline)
    return files


def tree_sha(files):
    return hashlib.sha256(b"".join(k.encode("utf-8") + b"\0" + hashlib.sha256(files[k]).digest()
                                   for k in sorted(files))).hexdigest()


def check_entry(raw, name):
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    parts = re.split(r"(?m)^---[ \t]*$", text, maxsplit=2)
    message = f"{name} 的 SKILL.md 缺少完整的头部、名称、描述或正文。"
    require(len(parts) == 3 and not parts[0].strip() and parts[2].strip(), message)
    require(re.search(r"(?m)^name:[ \t]*" + re.escape(name) + r"[ \t]*$", parts[1]), message)
    desc = re.search(r"(?m)^description:[ \t]*(.*)((?:\n[ \t]+.*)*)", parts[1])
    require(desc, message)
    value = desc[1].strip()
    if re.fullmatch(r"[>|][-+]?", value):
        value = desc[2].strip()
    require(value.strip("'\" ") and not value.startswith("#") and value not in ("~", "null"), message)


def collect(items, cache, offline):
    bundle = cache / CACHE
    result = {}
    for item in items:
        name = item["name"]
        print(f"核验 {name}  {item['version']}", flush=True)
        if bundle.is_file():
            require(bundle.stat().st_size <= LIMIT, "离线资源过大。")
            with zipfile.ZipFile(bundle) as z:
                files = selected(z, name + "/")
        else:
            files = fetch(item, cache, offline)
        require(len(files) == item["count"] and tree_sha(files) == item["tree_sha256"],
                f"{name} 文件集合或内容校验失败，保留所有已有目录。")
        check_entry(files["SKILL.md"], name)
        result[name] = files
    return result


def main_files():
    files = {name: (ROOT / name).read_bytes() for name in MAIN_FILES}
    check_entry(files["SKILL.md"], MAIN)
    return files


def zipped(files, compression=zipfile.ZIP_DEFLATED):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(safe(name), (2026, 1, 1, 0, 0, 0)), data, compress_type=compression)
    return buf.getvalue()


def build(dest, items, cache, offline):
    require(dest.suffix.lower() == ".zip" and not dest.exists(), "请指定新的 ZIP 文件名，已有文件不会被覆盖。")
    files = main_files()
    deps = collect(items, cache, offline)
    files["dependencies/cache/" + CACHE] = zipped(
        {n + "/" + p: raw for n, skill in deps.items() for p, raw in skill.items()})
    payload = zipped({MAIN + "/" + p: raw for p, raw in files.items()})
    with dest.open("xb") as fp:
        fp.write(payload)
    print(f"换机包已生成 {dest}\nSHA-256  {hashlib.sha256(payload).hexdigest()}")


def targets(custom):
    if custom is not None:
        return custom.expanduser().resolve(), []
    modern = Path.home() / ".agents" / "skills"
    codex = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().resolve() / "skills"
    if os.environ.get("CODEX_HOME") or any(os.path.lexists(codex / n) for n in (MAIN, *NAMES)):
        return codex, [modern] if modern != codex else []
    return modern, [codex] if modern != codex else []


def inspect(folder, item):
    name, expected = item["name"], item["version"]
    require(folder.is_dir() and (folder / "SKILL.md").is_file(),
            f"同名路径不完整，已保护 {folder}。请先备份或移走，再重新运行。")
    check_entry((folder / "SKILL.md").read_bytes(), name)
    if name == MAIN:
        critical = MAIN_FILES
    elif name == "lcsc":
        critical = json.loads((ROOT / "dependencies/lcsc-files.json").read_bytes())["files"]
    else:
        critical = item["required"]
    meta = {"easyeda-api": "package.json", "lcsc-agent": "_meta.json"}.get(name)
    note = ""
    if meta and (folder / meta).is_file():
        version = json.loads((folder / meta).read_bytes()).get("version")
        if version != expected:
            note = f"  已有 {version}，换机包 {expected}，不覆盖"
            if name == "lcsc-agent" and version == "1.0.8":
                critical = ("_meta.json", "examples.md")
    missing = [p for p in critical if not (folder / safe(p)).is_file()]
    if missing:
        raise ValueError(f"已保护 {folder}，缺少 {missing[0]} 等 {len(missing)} 个关键文件。请先备份或移走旧版。")
    if name == MAIN and (folder / "SKILL.md").read_bytes() != (ROOT / "SKILL.md").read_bytes():
        note = "  入口与安装源不同，不覆盖"
    print(f"保留 {folder}{note}")


def node_status():
    bundled = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe"
    node = str(bundled) if bundled.is_file() else shutil.which("node", path=os.environ.get("PATH", ""))
    if node and Path(node).absolute().parent != Path.cwd():
        try:
            version = subprocess.check_output([node, "--version"], text=True, timeout=8,
                                              stderr=subprocess.DEVNULL).strip()
            if re.match(r"^v\d+\.", version) and int(version[1:].split(".")[0]) >= 18:
                print(f"Node.js {version}  {node}")
                return True
        except (OSError, subprocess.SubprocessError):
            pass
    print("提示  未找到 Node.js 18+，运行 EDA Bridge 前请安装 Node.js LTS。")
    return False


def install(root, alternates, items, cache, offline, check):
    print(f"目标目录  {root}\nPython {sys.version.split()[0]}  {sys.executable}")
    ready = node_status()
    pending = []
    for item in [*items, {"name": MAIN, "version": ""}]:
        name = item["name"]
        found = [d / name for d in [root, *alternates] if os.path.lexists(d / name)]
        if not found:
            pending.append(name)
            if check:
                print(f"缺少 {name}")
            continue
        if len(found) > 1:
            print(f"提示  {name} 在两个全局目录均存在，请核对实际启用的版本。")
        for folder in found:
            inspect(folder, item)
    if check:
        if pending or not ready:
            return 2
        print("6 个入口及关键文件检查通过。账号、EDA 连接和硬件状态未测试。")
        return 0
    if pending:
        jobs = {MAIN: main_files()} if MAIN in pending else {}
        jobs.update(collect([i for i in items if i["name"] in pending], cache, offline))
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".ie-setup-", dir=root) as tmp:
            staging = Path(tmp)
            for name in pending:
                for rel, data in jobs[name].items():
                    dest = staging / name / safe(rel)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(data)
                reread = {rel: (staging / name / rel).read_bytes() for rel in jobs[name]}
                require(reread == jobs[name], f"{name} 写入回读失败。")
            # Publish only complete folders, with the coordinating skill last.
            for name in pending:
                dest = root / name
                require(not os.path.lexists(dest), f"已有同名路径 {dest}，请核对后重新运行。")
                (staging / name).rename(dest)
                print(f"安装 {name}")
    print(f"完成  新装 {len(pending)} 个，保留 {len(NAMES) + 1 - len(pending)} 个。请重新打开 Codex。")
    if not ready:
        print("Skill 文件已就绪。未检测到 Node.js 18+，暂时不能启动 EDA Bridge。")
    print("商城需在客户端授权，EDA 需单独安装桌面端和 Run API Gateway。详见 README.md。")
    return 0


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--build-offline", type=Path, metavar="PACKAGE.zip")
    parser.add_argument("--skills-dir", type=Path)
    parser.add_argument("--cache-dir", type=Path, default=ROOT / "dependencies/cache")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    data = manifest()
    print(f"{MAIN}  {data['release']}")
    cache = args.cache_dir.expanduser().resolve()
    if args.build_offline:
        build(args.build_offline.expanduser().resolve(), data["skills"], cache, args.offline)
        return 0
    return install(*targets(args.skills_dir), data["skills"], cache, args.offline, args.check)


if __name__ == "__main__":
    try:
        sys.exit(run())
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, tarfile.TarError) as exc:
        print(f"未完成  {exc}", file=sys.stderr)
        sys.exit(1)
