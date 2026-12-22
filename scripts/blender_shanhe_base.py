"""
《山河守望》男性基础身体生成器
在 Blender > Scripting > Open 中打开本文件，然后 Run Script。

工作方式：
1. 自动下载本分支的 3d-gen 开源项目（仅第一次）。
2. 使用项目原有 MakeHuman CC0 身体数据和生成器，生成男性基础身体 GLB。
3. 自动导入 Blender，保留原项目的真实人体拓扑、材质和骨架。
4. 保存 .blend 到用户 Documents/ShanheBaseMale。

要求：Windows / macOS / Linux，已安装 Node.js 20+，Blender 4.2+，可联网。
首次运行需要下载依赖和 MakeHuman CC0 数据（约数百 MB），之后会复用。
"""

import bpy
import os
import sys
import shutil
import zipfile
import urllib.request
import subprocess
from pathlib import Path

REPO_ZIP = "https://github.com/edwardlim66/3d-gen/archive/refs/heads/shanhe-ancient-china.zip"
WORK_DIR = Path.home() / "Documents" / "ShanheBaseMale"
PROJECT_DIR = WORK_DIR / "3d-gen-shanhe-ancient-china"
EXPORT_DIR = PROJECT_DIR / "out" / "shanhe_base"
GLB_FILE = EXPORT_DIR / "shanhe-male-base.glb"
PRESET_NAME = "山河守望·男性基础身体"


def log(message):
    print("[SHANHE BLENDER] " + str(message))


def run_command(command, cwd):
    command = list(command)
    # Windows npm is normally a .cmd shim; launch it through cmd.exe.
    if os.name == "nt" and str(command[0]).lower().endswith((".cmd", ".bat")):
        command = ["cmd.exe", "/c"] + command
    log("执行：" + " ".join(str(x) for x in command))
    result = subprocess.run(
        command,
        cwd=str(cwd),
        check=False,
        stdout=None,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "命令执行失败（退出码 " + str(result.returncode) + "）："
            + " ".join(str(x) for x in command)
        )


def find_npm():
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    node = shutil.which("node")
    if not npm or not node:
        raise RuntimeError(
            "没有找到 Node.js / npm。\n"
            "请先安装 Node.js 20 或更新版本：https://nodejs.org/\n"
            "安装后重新打开 Blender，再运行本脚本。"
        )
    version = subprocess.run([node, "--version"], capture_output=True, text=True, check=False)
    digits = version.stdout.strip().lstrip("v").split(".")
    if not digits or not digits[0].isdigit() or int(digits[0]) < 20:
        raise RuntimeError("本项目需要 Node.js 20 或更新版本。当前版本：" + version.stdout.strip())
    if not shutil.which("git"):
        raise RuntimeError(
            "没有找到 Git。MakeHuman 基础数据需要通过 Git 下载。"
            "请先安装：https://git-scm.com/downloads"
        )
    return npm


def get_project():
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    if (PROJECT_DIR / "package.json").exists():
        log("找到已有项目，复用本地文件。")
        return

    zip_path = WORK_DIR / "shanhe-source.zip"
    log("首次运行：正在下载 GitHub 分支代码……")
    urllib.request.urlretrieve(REPO_ZIP, str(zip_path))

    log("正在解压项目……")
    with zipfile.ZipFile(str(zip_path), "r") as archive:
        archive.extractall(str(WORK_DIR))

    extracted = WORK_DIR / "3d-gen-shanhe-ancient-china"
    if not (extracted / "package.json").exists():
        # GitHub archive directory names may change; locate package.json.
        candidates = list(WORK_DIR.glob("3d-gen-*"))
        extracted = next(
            (p for p in candidates if (p / "package.json").exists()),
            None
        )
    if extracted is None or not (extracted / "package.json").exists():
        raise RuntimeError("下载完成，但找不到项目 package.json。")
    if extracted != PROJECT_DIR:
        if PROJECT_DIR.exists():
            shutil.rmtree(str(PROJECT_DIR))
        extracted.rename(PROJECT_DIR)

    try:
        zip_path.unlink()
    except OSError:
        pass


def prepare_generator(npm):
    if not (PROJECT_DIR / "node_modules").exists():
        log("安装生成器依赖，首次运行需要一些时间……")
        run_command([npm, "install", "--no-audit", "--no-fund"], PROJECT_DIR)

    mh_data = PROJECT_DIR / "vendor" / "mh" / "makehuman" / "data"
    system_skins = PROJECT_DIR / "vendor" / "sys" / "skins"
    built_assets = PROJECT_DIR / "public" / "assets"

    if not mh_data.exists() or not system_skins.exists() or not built_assets.exists():
        log("下载 MakeHuman CC0 人体、形态目标和材质资源……")
        run_command([npm, "run", "setup-assets"], PROJECT_DIR)


def export_base(npm):
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    log("正在生成《山河守望》男性基础身体……")
    run_command([
        npm, "run", "export", "--",
        "--preset", PRESET_NAME,
        "--detail", "high",
        "--formats", "glb",
        "--out", str(EXPORT_DIR),
    ], PROJECT_DIR)

    if not GLB_FILE.exists():
        # The exporter names files from the preset's name. Find its GLB safely.
        matches = list(EXPORT_DIR.glob("*.glb"))
        if not matches:
            raise RuntimeError("生成器没有输出 GLB 文件。")
        return matches[0]
    return GLB_FILE


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def import_character(glb_path):
    log("正在把真实人体模型导入 Blender……")
    clear_scene()
    bpy.ops.import_scene.gltf(filepath=str(glb_path))

    imported = list(bpy.context.scene.objects)
    meshes = [o for o in imported if o.type == "MESH"]
    armatures = [o for o in imported if o.type == "ARMATURE"]

    if not meshes:
        raise RuntimeError("GLB 已导入，但没有找到人体网格。")

    # Keep the original mesh, materials, skin weights and armature intact.
    root = bpy.data.collections.get("SHANHE_MALE_BASE")
    if root is None:
        root = bpy.data.collections.new("SHANHE_MALE_BASE")
        bpy.context.scene.collection.children.link(root)

    for obj in imported:
        for collection in list(obj.users_collection):
            collection.objects.unlink(obj)
        root.objects.link(obj)

    for obj in meshes:
        obj.name = "SHANHE_BaseBody_" + obj.name
        for polygon in obj.data.polygons:
            polygon.use_smooth = True

    for obj in armatures:
        obj.name = "SHANHE_BaseRig"

    bpy.ops.object.select_all(action="DESELECT")
    active = meshes[0]
    active.select_set(True)
    bpy.context.view_layer.objects.active = active

    log("网格数量：" + str(len(meshes)))
    log("骨架数量：" + str(len(armatures)))
    log("总顶点数：" + str(sum(len(o.data.vertices) for o in meshes)))
    log("总面数：" + str(sum(len(o.data.polygons) for o in meshes)))


def save_blend():
    output = WORK_DIR / "shanhe_male_base_v1.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    log("完成！Blender 文件：" + str(output))
    log("以后所有男性角色都从这份基础身体继续制作。")


def main():
    log("开始构建。")
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    npm = find_npm()
    get_project()
    prepare_generator(npm)
    glb_path = export_base(npm)
    import_character(glb_path)
    save_blend()
    log("全部完成。")


try:
    main()
except Exception as exc:
    log("失败：" + str(exc))
    raise
