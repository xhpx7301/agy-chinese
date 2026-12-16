#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
One-click installer & status manager for lbjlaq/Antigravity-Manager (CC BY-NC-SA 4.0).
从官方仓库 https://github.com/lbjlaq/Antigravity-Manager 拉取并安装账号管理与热切换工具：
- manager (默认): Antigravity Manager 纯净零反代版（四宿主热切、双池配额监控、am CLI）
- tools:          Antigravity Tools 完整正式版（含本地 AI 协议反代网关）
与 agy-chinese 的 app.asar 汉化补丁及防失效快捷方式天然互补、互不冲突。
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

REPO_OWNER_NAME = "lbjlaq/Antigravity-Manager"
REPO_URL = f"https://github.com/{REPO_OWNER_NAME}"

EDITIONS = {
    "manager": {
        "display_name": "Antigravity Manager",
        "subtitle": "纯净零反代版（四宿主无感切号 / 双池配额监控 / am CLI）",
        "api_url": f"https://api.github.com/repos/{REPO_OWNER_NAME}/releases/tags/antigravity-manager",
        "updater_url": f"https://github.com/{REPO_OWNER_NAME}/releases/download/antigravity-manager/updater.json",
        "release_page": f"{REPO_URL}/releases/tag/antigravity-manager",
        "asset_prefix": "Antigravity.Manager",
        "brew_cask": "antigravity-manager",
        "win_match_names": ["Antigravity Manager", "Antigravity.Manager"],
    },
    "tools": {
        "display_name": "Antigravity Tools",
        "subtitle": "完整正式版（账号切换 + OpenAI/Anthropic/Gemini 本地反代网关）",
        "api_url": f"https://api.github.com/repos/{REPO_OWNER_NAME}/releases/latest",
        "updater_url": f"https://github.com/{REPO_OWNER_NAME}/releases/latest/download/updater.json",
        "release_page": f"{REPO_URL}/releases/latest",
        "asset_prefix": "Antigravity.Tools",
        "brew_cask": "antigravity-tools",
        "win_match_names": ["Antigravity Tools", "Antigravity.Tools"],
    },
}


def http_get_json(url, timeout=15):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "agy-chinese/1.0",
            "Accept": "application/vnd.github.v3+json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_version_tuple(ver):
    nums = re.findall(r"\d+", str(ver or ""))
    return tuple(int(n) for n in nums)


def get_release_info(edition_key, requested_version=""):
    cfg = EDITIONS[edition_key]
    prefix = cfg["asset_prefix"]

    if requested_version:
        ver = requested_version.lstrip("v")
        tag = f"am-v{ver}" if edition_key == "manager" else f"v{ver}"
        exe_name = f"{prefix}_{ver}_x64-setup.exe"
        msi_name = f"{prefix}_{ver}_x64_en-US.msi"
        return {
            "version": ver,
            "tag": tag,
            "exe_url": f"{REPO_URL}/releases/download/{tag}/{exe_name}",
            "exe_name": exe_name,
            "msi_url": f"{REPO_URL}/releases/download/{tag}/{msi_name}",
            "msi_name": msi_name,
            "assets": {},
        }

    # Primary: GitHub Releases API
    try:
        rel = http_get_json(cfg["api_url"], timeout=15)
        assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
        ver = ""
        exe_name = ""
        exe_url = ""
        msi_name = ""
        msi_url = ""

        for name, url in assets.items():
            if name.startswith(prefix) and name.endswith("_x64-setup.exe"):
                exe_name = name
                exe_url = url
                m = re.search(r"_(\d+\.\d+\.\d+(?:[-+.\w]*)?)_x64-setup\.exe$", name)
                if m:
                    ver = m.group(1)
            elif name.startswith(prefix) and name.endswith("_x64_en-US.msi"):
                msi_name = name
                msi_url = url
                if not ver:
                    m = re.search(r"_(\d+\.\d+\.\d+(?:[-+.\w]*)?)_x64_en-US\.msi$", name)
                    if m:
                        ver = m.group(1)

        if not ver:
            tag_name = str(rel.get("tag_name", "")).lstrip("v")
            m = re.search(r"(\d+\.\d+\.\d+(?:[-+.\w]*)?)", tag_name)
            if m:
                ver = m.group(1)

        if exe_url or msi_url or ver:
            return {
                "version": ver,
                "tag": rel.get("tag_name", ""),
                "exe_url": exe_url,
                "exe_name": exe_name,
                "msi_url": msi_url,
                "msi_name": msi_name,
                "assets": assets,
            }
    except Exception as exc:
        print(f"[!] GitHub API 查询失败（可能受速率限制），尝试读取 updater.json 回退源: {exc}")

    # Fallback: updater.json (not subject to GitHub REST API rate limits)
    upd = http_get_json(cfg["updater_url"], timeout=15)
    ver = str(upd.get("version", "")).lstrip("v")
    win_info = (upd.get("platforms") or {}).get("windows-x86_64") or {}
    exe_url = win_info.get("url", "")
    exe_name = os.path.basename(exe_url) if exe_url else (f"{prefix}_{ver}_x64-setup.exe" if ver else "")
    return {
        "version": ver,
        "tag": f"v{ver}" if ver else "",
        "exe_url": exe_url,
        "exe_name": exe_name,
        "msi_url": "",
        "msi_name": "",
        "assets": {},
    }


def detect_windows_install(edition_key):
    """Inspect Windows Uninstall registry & common install directories for the edition."""
    if sys.platform != "win32":
        return None
    import winreg

    cfg = EDITIONS[edition_key]
    match_names = [n.lower() for n in cfg["win_match_names"]]
    reg_roots = [
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]

    for hive, subkey_path in reg_roots:
        try:
            with winreg.OpenKey(hive, subkey_path) as root_key:
                count = winreg.QueryInfoKey(root_key)[0]
                for idx in range(count):
                    try:
                        sub_name = winreg.EnumKey(root_key, idx)
                        with winreg.OpenKey(root_key, sub_name) as item:
                            display_name = ""
                            try:
                                display_name = str(winreg.QueryValueEx(item, "DisplayName")[0])
                            except OSError:
                                continue
                            dn_lower = display_name.lower()
                            if not any(m in dn_lower for m in match_names):
                                continue

                            version = ""
                            install_dir = ""
                            display_icon = ""
                            for field, attr in [("DisplayVersion", "ver"), ("InstallLocation", "dir"), ("DisplayIcon", "icon")]:
                                try:
                                    val = str(winreg.QueryValueEx(item, field)[0])
                                    if attr == "ver":
                                        version = val
                                    elif attr == "dir":
                                        install_dir = val
                                    elif attr == "icon":
                                        display_icon = val.split(",")[0].strip().strip('"')
                                except OSError:
                                    pass

                            exe_path = ""
                            if display_icon and display_icon.lower().endswith(".exe") and os.path.exists(display_icon):
                                exe_path = display_icon
                            elif install_dir and os.path.isdir(install_dir):
                                for candidate in os.listdir(install_dir):
                                    if candidate.lower().endswith(".exe") and "uninstall" not in candidate.lower():
                                        exe_path = os.path.join(install_dir, candidate)
                                        break

                            return {
                                "display_name": display_name,
                                "version": version,
                                "install_dir": install_dir or (os.path.dirname(exe_path) if exe_path else ""),
                                "exe_path": exe_path,
                            }
                    except OSError:
                        continue
        except OSError:
            continue

    # Fallback: check common LOCALAPPDATA paths
    local_app = os.environ.get("LOCALAPPDATA", "")
    prog_files = os.environ.get("ProgramFiles", "")
    dir_names = ["Antigravity Manager"] if edition_key == "manager" else ["Antigravity Tools"]
    for base in [local_app, prog_files]:
        if not base:
            continue
        for dname in dir_names:
            dpath = os.path.join(base, dname)
            if os.path.isdir(dpath):
                for candidate in os.listdir(dpath):
                    if candidate.lower().endswith(".exe") and "uninstall" not in candidate.lower():
                        return {
                            "display_name": dname,
                            "version": "",
                            "install_dir": dpath,
                            "exe_path": os.path.join(dpath, candidate),
                        }
    return None


def find_am_cli():
    am_path = shutil.which("am")
    if am_path:
        return am_path
    if sys.platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA", "")
        for rel in [
            os.path.join("Antigravity Manager", "am.exe"),
            os.path.join("Antigravity Manager", "resources", "am.exe"),
            os.path.join("Programs", "Antigravity Manager", "am.exe"),
        ]:
            cand = os.path.join(local_app, rel)
            if os.path.exists(cand):
                return cand
    return None


def get_shared_data_dir():
    return os.path.join(os.path.expanduser("~"), ".antigravity_tools")


def print_status(edition_key=None):
    targets = [edition_key] if edition_key else ["manager", "tools"]
    print("[*] 本地安装状态检测：")
    for key in targets:
        cfg = EDITIONS[key]
        info = detect_windows_install(key) if sys.platform == "win32" else None
        if info:
            ver_txt = f"v{info['version']}" if info["version"] else "版本未知"
            loc_txt = info["exe_path"] or info["install_dir"] or "已注册"
            print(f"  - {cfg['display_name']}: 已安装 ({ver_txt}) -> {loc_txt}")
        else:
            print(f"  - {cfg['display_name']}: 未检测到安装")

    am_cli = find_am_cli()
    print(f"  - am CLI 命令行工具: {'可用 -> ' + am_cli if am_cli else '未在 PATH 中检测到'}")
    data_dir = get_shared_data_dir()
    print(f"  - 共享账号数据目录: {data_dir} ({'已存在' if os.path.exists(data_dir) else '尚未创建'})")

    print("\n[*] 远端最新版本检查：")
    for key in targets:
        cfg = EDITIONS[key]
        try:
            rel = get_release_info(key)
            print(f"  - {cfg['display_name']}: 最新 v{rel['version'] or '未知'} ({cfg['release_page']})")
        except Exception as exc:
            print(f"  - {cfg['display_name']}: 获取失败 ({exc})")


def launch_installed(edition_key):
    cfg = EDITIONS[edition_key]
    if sys.platform != "win32":
        print(f"[!] 请从系统应用启动器启动 {cfg['display_name']}。")
        return 1
    info = detect_windows_install(edition_key)
    if not info or not info.get("exe_path") or not os.path.exists(info["exe_path"]):
        print(f"[!] 未检测到已安装的 {cfg['display_name']} 可执行文件。")
        print(f"    可先执行: python scripts/install_antigravity_manager.py --edition {edition_key}")
        return 1
    print(f"[*] 正在启动 {cfg['display_name']} ({info['exe_path']}) ...")
    subprocess.Popen([info["exe_path"]], close_fds=True)
    return 0


def download_with_progress(url, dest_path):
    req = urllib.request.Request(url, headers={"User-Agent": "agy-chinese/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(dest_path, "wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        downloaded = 0
        chunk_size = 65536
        last_pct = -1
        while True:
            chunk = resp.read(chunk_size)
            if not chunk:
                break
            out.write(chunk)
            downloaded += len(chunk)
            if total > 0:
                pct = int(downloaded * 100 / total)
                if pct >= last_pct + 10 or pct == 100:
                    mb_done = downloaded / (1024 * 1024)
                    mb_tot = total / (1024 * 1024)
                    print(f"    下载进度: {pct:3d}% ({mb_done:.1f} / {mb_tot:.1f} MB)")
                    last_pct = pct


def print_non_windows_guide(edition_key, rel):
    cfg = EDITIONS[edition_key]
    print(f"[*] 当前平台为 {sys.platform}，{cfg['display_name']} 最新版本: v{rel['version'] or '未知'}")
    if sys.platform == "darwin":
        print("\n推荐通过 Homebrew Cask 一键安装：")
        print(f"  brew tap lbjlaq/antigravity-manager {REPO_URL}")
        print(f"  brew install --cask {cfg['brew_cask']}")
        for name, url in rel.get("assets", {}).items():
            if name.endswith(".dmg"):
                print(f"  或手动下载 DMG ({name}): {url}")
    else:
        print("\n请在官方 Release 页面选择对应架构的 .deb / .rpm / .AppImage 安装：")
        print(f"  {cfg['release_page']}")
        for name, url in rel.get("assets", {}).items():
            if name.endswith((".deb", ".rpm", ".AppImage")):
                print(f"  - {name}: {url}")


def main():
    parser = argparse.ArgumentParser(
        description="Antigravity Manager / Tools 官方一键安装与状态管理工具 (for agy-chinese)"
    )
    parser.add_argument(
        "--edition",
        choices=["manager", "tools"],
        default="manager",
        help="选择安装版本：manager=纯净零反代切号版(默认)，tools=完整API反代版",
    )
    parser.add_argument("--version", default="", help="指定安装版本号（例如 0.0.3 或 5.0.4）")
    parser.add_argument("--msi", action="store_true", help="Windows 下优先使用 .msi 安装包而非 _x64-setup.exe")
    parser.add_argument("--force", action="store_true", help="即使本地已是最新或同版本也强制重新下载安装")
    parser.add_argument("--status", action="store_true", help="查看本地安装状态、am CLI 与远端最新版本")
    parser.add_argument("--launch", action="store_true", help="直接启动已安装的 Antigravity Manager / Tools")
    parser.add_argument("--dry-run", action="store_true", help="仅解析下载链接与版本，不实际下载或安装")
    args = parser.parse_args()

    cfg = EDITIONS[args.edition]
    print("=" * 66)
    print(f"  {cfg['display_name']} 一键安装与共存管理工具")
    print(f"  版本定位: {cfg['subtitle']}")
    print(f"  官方仓库: {REPO_URL} (CC BY-NC-SA 4.0)")
    print("=" * 66)

    if args.status:
        print_status()
        return

    if args.launch:
        sys.exit(launch_installed(args.edition))

    print(f"[*] 正在查询 {cfg['display_name']} 最新版本信息...")
    rel = get_release_info(args.edition, args.version)
    ver = rel.get("version", "")

    if sys.platform != "win32":
        print_non_windows_guide(args.edition, rel)
        return

    installed = detect_windows_install(args.edition)
    if installed and installed.get("version") and ver and not args.force and not args.dry_run:
        local_t = parse_version_tuple(installed["version"])
        remote_t = parse_version_tuple(ver)
        if local_t >= remote_t:
            print(f"[✓] 本地已安装 {installed['display_name']} v{installed['version']}（已是最新，远端 v{ver}）。")
            print("    如需强制重装可加 --force，或执行 --launch 直接启动。")
            return

    if args.msi and rel.get("msi_url"):
        dl_url = rel["msi_url"]
        dl_name = rel["msi_name"]
    else:
        dl_url = rel.get("exe_url") or rel.get("msi_url")
        dl_name = rel.get("exe_name") or rel.get("msi_name")

    if not dl_url:
        raise RuntimeError(f"未能解析出 {cfg['display_name']} 的 Windows 安装包下载地址，请访问 {cfg['release_page']} 手动下载。")

    print(f"[*] 目标版本: v{ver or '未知'}")
    print(f"[*] 安装包名: {dl_name}")
    print(f"[*] 下载地址: {dl_url}")

    if args.dry_run:
        print("[DRY-RUN] 仅预览解析结果，未下载或执行安装程序。")
        return

    work_dir = tempfile.mkdtemp(prefix="agy_manager_inst_")
    try:
        installer_path = os.path.join(work_dir, dl_name)
        print("[*] 正在从 GitHub Release 下载官方安装程序...")
        download_with_progress(dl_url, installer_path)
        print(f"[✓] 下载完成: {installer_path}")

        print("[*] 正在启动官方安装向导，请按向导提示完成安装...")
        if installer_path.lower().endswith(".msi"):
            subprocess.run(["msiexec", "/i", installer_path], check=True)
        else:
            subprocess.run([installer_path], check=True)

        print("\n" + "=" * 66)
        print(f"  {cfg['display_name']} 安装流程已结束！")
        print("  与 agy-chinese 共存说明：")
        print("  1. 本工具数据存储于 ~/.antigravity_tools/，切号仅写入宿主凭据与状态库，")
        print("     不会覆盖 agy-chinese 对 app.asar 的汉化补丁与防失效快捷方式；")
        print("  2. 账号管理/切号完成后，如桌面端未自动刷新，可重启 Antigravity 生效；")
        print("  3. 纯净版内置 am CLI（如 am current / am list / am switch），重开终端可用；")
        print("  4. 版权声明：本工具上游基于 CC BY-NC-SA 4.0 开源，仅限个人非商业使用。")
        print("=" * 66)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
