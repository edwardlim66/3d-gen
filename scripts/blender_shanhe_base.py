# -*- coding: utf-8 -*-
"""
《山河守望》男性基础身体生成器
Blender 4.2+ | Windows | 在 Blender 的 Scripting 工作区运行

功能：
1. 检查 Node.js 20+、npm、Git。
2. 下载指定 GitHub 分支（ZIP），不覆盖已有项目。
3. 使用锁定依赖安装 npm 套件，并准备 MakeHuman CC0 资源（跳过无关视频和动作捕捉下载）。
4. 使用指定预设生成 GLB。
5. 检查 GLB 文件头、版本、长度和 JSON 内容。
6. 导入全新的 Blender 场景，不清空或修改原场景。
7. 检查人体网格和骨架，另存为新的 .blend 文件。
8. 记录完整日志，出错时给出具体原因。

注意：本脚本不会安装 Node.js 或 Git。Git 用于下载 MakeHuman 的基础人体数据；
网站视频和 CMU 动作捕捉数据与基础身体导出无关，会自动跳过。
"""

import bpy
import os
import sys
import json
import struct
import shutil
import zipfile
import urllib.request
import subprocess
import traceback
from pathlib import Path
from datetime import datetime


# ============================================================
# 配置
# ============================================================

REPO_ZIP = (
    "https://github.com/edwardlim66/3d-gen/"
    "archive/refs/heads/shanhe-ancient-china.zip"
)
REPO_BRANCH = "shanhe-ancient-china"
PRESET_NAME = "山河守望·男性基础身体"

WORK_DIR = Path.home() / "Documents" / "ShanheBaseMale"
PROJECT_DIR = WORK_DIR / "3d-gen-shanhe-ancient-china"
EXPORT_ROOT = WORK_DIR / "generated"
LOG_FILE = WORK_DIR / "blender_generator.log"

MIN_VERTEX_COUNT = 1000
MIN_GLB_SIZE = 1024


# ============================================================
# 日志与错误
# ============================================================

def log(message):
    line = "[SHANHE] " + str(message)
    print(line)
    try:
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def fail(message):
    raise RuntimeError(str(message))


def run_command(command, cwd, timeout=7200, env=None):
    command = [str(x) for x in command]

    if os.name == "nt" and command[0].lower().endswith((".cmd", ".bat")):
        command = ["cmd.exe", "/d", "/c"] + command

    log("运行命令：" + subprocess.list2cmdline(command))

    try:
        result = subprocess.run(
            command,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            env=env
        )
    except subprocess.TimeoutExpired:
        fail("命令执行超时：" + subprocess.list2cmdline(command))
    except Exception as exc:
        fail("无法启动命令：" + str(exc))

    output = result.stdout or ""
    if output.strip():
        for line in output.splitlines():
            log(line)

    if result.returncode != 0:
        fail(
            "命令执行失败，退出代码：{}\n命令：{}\n输出：\n{}".format(
                result.returncode,
                subprocess.list2cmdline(command),
                output[-12000:]
            )
        )

    return output


# ============================================================
# 检查 Windows 环境
# ============================================================

def refresh_windows_path():
    """Blender 若在安装 Node/Git 前启动，补充常见安装目录。"""
    if os.name != "nt":
        return

    candidates = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "nodejs",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "cmd",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "nodejs",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Git" / "cmd",
    ]

    current = os.environ.get("PATH", "")
    additions = [str(p) for p in candidates if p.is_dir()]
    if additions:
        os.environ["PATH"] = os.pathsep.join(additions + [current])


def find_executable(names):
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def check_tools():
    refresh_windows_path()

    node = find_executable(["node", "node.exe"])
    npm = find_executable(["npm", "npm.cmd", "npm.exe"])
    git = find_executable(["git", "git.exe"])

    if not node or not npm:
        fail(
            "找不到 Node.js 或 npm。\n"
            "请安装 Node.js 20 或以上版本，然后完全关闭并重新打开 Blender。"
        )

    node_version = subprocess.run(
        [node, "--version"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace"
    ).stdout.strip()

    try:
        major = int(node_version.lstrip("v").split(".")[0])
    except Exception:
        major = 0

    if major < 20:
        fail("Node.js 版本太旧：{}。需要 20 或以上。".format(node_version))

    if not git:
        fail(
            "已经找到 Node.js {}，但没有找到 Git。\n"
            "本项目的 MakeHuman 资源准备脚本需要 Git 来下载基础人体数据。\n"
            "请安装 Git for Windows：https://git-scm.com/downloads\n"
            "安装后完全关闭并重新打开 Blender，再运行本脚本。".format(node_version)
        )

    log("Node.js：" + node_version)
    log("npm：" + npm)
    log("Git：" + git)

    return node, npm, git


# ============================================================
# 下载并检查项目
# ============================================================

def download_project():
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    if (
        (PROJECT_DIR / "package.json").is_file()
        and (PROJECT_DIR / "scripts" / "export-cli.ts").is_file()
    ):
        log("检测到完整项目，直接使用本地副本。")
        return

    zip_path = WORK_DIR / "shanhe_source_download.zip"
    extract_dir = WORK_DIR / "_temporary_extract"

    if extract_dir.exists():
        shutil.rmtree(extract_dir)

    log("正在下载 GitHub 分支：" + REPO_BRANCH)

    request = urllib.request.Request(
        REPO_ZIP,
        headers={"User-Agent": "Shanhe-Blender-Character-Generator"}
    )

    try:
        with urllib.request.urlopen(request, timeout=240) as response:
            with open(zip_path, "wb") as output:
                shutil.copyfileobj(response, output)
    except Exception as exc:
        fail("下载 GitHub 项目失败：" + str(exc))

    if not zipfile.is_zipfile(zip_path):
        fail("GitHub 下载结果不是有效 ZIP 文件。")

    extract_dir.mkdir(parents=True, exist_ok=True)

    try:
        with zipfile.ZipFile(zip_path, "r") as archive:
            root = extract_dir.resolve()

            for item in archive.infolist():
                destination = (extract_dir / item.filename).resolve()
                if destination != root and root not in destination.parents:
                    fail("ZIP 内发现不安全路径，已停止解压：" + item.filename)

            archive.extractall(extract_dir)

        project_root = None
        for candidate in extract_dir.iterdir():
            if (
                candidate.is_dir()
                and (candidate / "package.json").is_file()
                and (candidate / "scripts" / "export-cli.ts").is_file()
            ):
                project_root = candidate
                break

        if project_root is None:
            fail("下载包内找不到有效的 3d-gen 项目。")

        if PROJECT_DIR.exists():
            backup = WORK_DIR / (
                "project_incomplete_backup_" +
                datetime.now().strftime("%Y%m%d_%H%M%S")
            )
            PROJECT_DIR.rename(backup)
            log("旧的不完整项目已备份到：" + str(backup))

        project_root.rename(PROJECT_DIR)

    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)
        try:
            zip_path.unlink(missing_ok=True)
        except Exception:
            pass

    log("项目下载完成：" + str(PROJECT_DIR))


# ============================================================
# 安装依赖与准备资源
# ============================================================

def check_project_definition():
    package_file = PROJECT_DIR / "package.json"
    params_file = PROJECT_DIR / "src" / "core" / "params.ts"
    setup_file = PROJECT_DIR / "scripts" / "setup-assets.ts"

    for path in [package_file, params_file, setup_file]:
        if not path.is_file():
            fail("项目缺少必要文件：" + str(path))

    package_data = json.loads(package_file.read_text(encoding="utf-8"))

    if package_data.get("scripts", {}).get("export") is None:
        fail("package.json 中没有 export 命令。")

    if PRESET_NAME not in params_file.read_text(encoding="utf-8"):
        fail("项目中找不到指定人物预设：" + PRESET_NAME)

    if package_data.get("engines", {}).get("node", ">=20") != ">=20":
        log("提示：项目 Node.js 版本要求与脚本预期不同，请留意。")


def install_dependencies(npm):
    package_file = PROJECT_DIR / "package.json"
    node_modules = PROJECT_DIR / "node_modules"

    tsx_entry = node_modules / "tsx" / "dist" / "cli.mjs"
    if not node_modules.is_dir() or not tsx_entry.is_file():
        log("正在根据 package-lock.json 安装固定版本的 npm 依赖。")
        lock_file = PROJECT_DIR / "package-lock.json"
        if lock_file.is_file():
            run_command(
                [npm, "ci", "--no-audit", "--no-fund"],
                PROJECT_DIR,
                timeout=3600
            )
        else:
            run_command(
                [npm, "install", "--no-audit", "--no-fund"],
                PROJECT_DIR,
                timeout=3600
            )
    else:
        log("npm 依赖已安装，跳过重复安装。")

    if not node_modules.is_dir():
        fail("npm 安装结束后仍找不到 node_modules。")


def assets_are_ready():
    required_files = [
        PROJECT_DIR / "vendor" / "mh" / "makehuman" / "data" / "3dobjs" / "base.obj",
        PROJECT_DIR / "vendor" / "mh" / "makehuman" / "data" / "rigs" / "default.mhskel",
        PROJECT_DIR / "vendor" / "mh" / "makehuman" / "data" / "rigs" / "default_weights.mhw",
        PROJECT_DIR / "vendor" / "mh" / "makehuman" / "data" / "modifiers" / "modeling_sliders.json",
        PROJECT_DIR / "vendor" / "sys" / "skins",
        PROJECT_DIR / "vendor" / "sys" / "eyes" / "materials",
        PROJECT_DIR / "vendor" / "sys" / "eyebrows",
        PROJECT_DIR / "vendor" / "sys" / "eyelashes",
        PROJECT_DIR / "vendor" / "sys" / "hair",
        PROJECT_DIR / "vendor" / "sys" / "clothes",
        PROJECT_DIR / "vendor" / "sys" / "teeth",
        PROJECT_DIR / "vendor" / "sys" / "tongue",
        PROJECT_DIR / "vendor" / "sys" / "proxymeshes",
        PROJECT_DIR / "public" / "assets" / "base.pack",
        PROJECT_DIR / "public" / "assets" / "targets.pack",
        PROJECT_DIR / "public" / "assets" / "catalog.json",
    ]
    for path in required_files:
        if not path.exists():
            return False
        if path.is_dir():
            try:
                if not any(path.iterdir()):
                    return False
            except Exception:
                return False
        elif path.stat().st_size == 0:
            return False
    return True


def prepare_assets(npm):
    if assets_are_ready():
        log("MakeHuman 人体与素材目录已存在。")
        return

    log("正在下载 MakeHuman CC0 人体数据、材质和必要资源。")
    log("首次准备可能下载数百 MB，请保持网络连接。")

    setup_env = os.environ.copy()
    setup_env["ARA_SKIP_MEDIA"] = "1"
    setup_env["SHANHE_SKIP_MOCAP"] = "1"
    run_command(
        [npm, "run", "setup-assets"],
        PROJECT_DIR,
        timeout=14400,
        env=setup_env
    )

    if not assets_are_ready():
        fail(
            "资源准备命令结束，但必要目录仍不完整。\n"
            "请检查日志：" + str(LOG_FILE)
        )

    log("MakeHuman 资源检查通过。")


# ============================================================
# 生成 GLB
# ============================================================

def export_glb(npm):
    run_folder = EXPORT_ROOT / datetime.now().strftime("%Y%m%d_%H%M%S")
    run_folder.mkdir(parents=True, exist_ok=False)

    log("开始生成男性基础身体。")
    log("预设：" + PRESET_NAME)
    log("细节等级：high")

    run_command(
        [
            npm,
            "run",
            "export",
            "--",
            "--preset", PRESET_NAME,
            "--detail", "high",
            "--formats", "glb",
            "--out", str(run_folder)
        ],
        PROJECT_DIR,
        timeout=7200
    )

    glb_files = list(run_folder.glob("*.glb"))

    if len(glb_files) != 1:
        fail(
            "本次生成预期得到 1 个 GLB，实际得到 {} 个。\n目录：{}".format(
                len(glb_files), run_folder
            )
        )

    glb_path = glb_files[0]

    if glb_path.stat().st_size < MIN_GLB_SIZE:
        fail("GLB 文件体积异常，可能生成失败：" + str(glb_path))

    validate_glb(glb_path)

    log("GLB 文件检查通过：" + str(glb_path))
    log("GLB 大小：{:.2f} MB".format(glb_path.stat().st_size / 1024 / 1024))

    return glb_path


def validate_glb(path):
    """验证 GLB v2 文件头、总长度、JSON chunk 和模型结构。"""
    data_size = path.stat().st_size

    with open(path, "rb") as f:
        header = f.read(12)

        if len(header) != 12:
            fail("GLB 文件头不完整。")

        magic, version, total_length = struct.unpack("<4sII", header)

        if magic != b"glTF":
            fail("文件头不是 glTF/GLB 格式。")

        if version != 2:
            fail("GLB 版本不是 2，实际版本：" + str(version))

        if total_length != data_size:
            fail(
                "GLB 声明长度与实际文件大小不一致：{} / {}".format(
                    total_length, data_size
                )
            )

        chunk_header = f.read(8)
        if len(chunk_header) != 8:
            fail("GLB 缺少 JSON 数据块。")

        json_length, chunk_type = struct.unpack("<I4s", chunk_header)

        if chunk_type != b"JSON":
            fail("GLB 第一个数据块不是 JSON。")

        if json_length <= 0 or json_length > data_size - 20:
            fail("GLB JSON 数据块长度异常。")

        json_bytes = f.read(json_length)

    try:
        document = json.loads(json_bytes.decode("utf-8").rstrip(" \t\r\n\0"))
    except Exception as exc:
        fail("GLB 内部 JSON 无法解析：" + str(exc))

    asset_version = document.get("asset", {}).get("version")
    if asset_version != "2.0":
        fail("GLB 内部 asset.version 不是 2.0。")

    meshes = document.get("meshes", [])
    nodes = document.get("nodes", [])

    if not meshes:
        fail("GLB 内部没有 meshes，未生成可用人体网格。")

    if not nodes:
        fail("GLB 内部没有 nodes，模型结构不完整。")

    log(
        "GLB 结构：{} 个 mesh，{} 个 node。".format(
            len(meshes), len(nodes)
        )
    )


# ============================================================
# Blender 导入与检查
# ============================================================

def import_glb_to_new_scene(glb_path):
    if bpy.context.window is None:
        fail("请在 Blender 图形界面的 Scripting 工作区运行本脚本。")

    if not hasattr(bpy.ops.import_scene, "gltf"):
        fail(
            "Blender 找不到 glTF 导入器。\n"
            "当前 Blender 通常自带 glTF 2.0 导入器，请检查插件是否启用。"
        )

    original_scene = bpy.context.window.scene
    original_scene_name = original_scene.name if original_scene else "未知"

    scene_name = "SHANHE_MALE_BASE"
    if bpy.data.scenes.get(scene_name):
        index = 2
        while bpy.data.scenes.get(scene_name + "_" + str(index)):
            index += 1
        scene_name = scene_name + "_" + str(index)

    new_scene = bpy.data.scenes.new(scene_name)
    bpy.context.window.scene = new_scene

    before_objects = set(bpy.data.objects)

    log("正在将 GLB 导入新场景：" + scene_name)

    result = bpy.ops.import_scene.gltf(
        filepath=str(glb_path),
        import_pack_images=True
    )

    if "FINISHED" not in result:
        fail("Blender glTF 导入器没有返回 FINISHED。")

    imported_objects = [
        obj for obj in bpy.data.objects
        if obj not in before_objects
    ]

    if not imported_objects:
        imported_objects = list(new_scene.objects)

    meshes = [obj for obj in imported_objects if obj.type == "MESH"]
    armatures = [obj for obj in imported_objects if obj.type == "ARMATURE"]

    if not meshes:
        fail("GLB 已读取，但 Blender 中没有导入任何人体网格。")

    total_vertices = sum(len(obj.data.vertices) for obj in meshes)
    total_faces = sum(len(obj.data.polygons) for obj in meshes)

    if total_vertices < MIN_VERTEX_COUNT:
        fail(
            "人体网格顶点数过少：{}。为避免保存错误模型，已停止。".format(
                total_vertices
            )
        )

    if not armatures:
        fail(
            "模型没有导入骨架。当前预设应为可绑定骨架的人体，"
            "因此不会把它当作合格成品保存。"
        )

    collection = bpy.data.collections.new("SHANHE_MALE_BASE_ASSETS")
    new_scene.collection.children.link(collection)

    for obj in imported_objects:
        for old_collection in list(obj.users_collection):
            old_collection.objects.unlink(obj)
        collection.objects.link(obj)

    for index, obj in enumerate(meshes, 1):
        obj.name = "SHANHE_BaseBody_{:02d}".format(index)
        for polygon in obj.data.polygons:
            polygon.use_smooth = True

    for index, obj in enumerate(armatures, 1):
        obj.name = "SHANHE_BaseRig_{:02d}".format(index)

    bpy.ops.object.select_all(action="DESELECT")

    for obj in meshes:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = meshes[0]

    try:
        bpy.ops.file.pack_all()
    except Exception as exc:
        log("提示：贴图自动打包未执行：" + str(exc))

    log("Blender 导入检查通过。")
    log("原场景名称：{}".format(original_scene_name))
    log("新场景名称：{}".format(new_scene.name))
    log("人体网格数量：{}".format(len(meshes)))
    log("骨架数量：{}".format(len(armatures)))
    log("总顶点数：{}".format(total_vertices))
    log("总面数：{}".format(total_faces))

    return new_scene


# ============================================================
# 保存独立 Blend 文件
# ============================================================

def unique_output_path():
    base = WORK_DIR / "shanhe_male_base_v1.blend"

    if not base.exists():
        return base

    index = 2
    while True:
        candidate = WORK_DIR / "shanhe_male_base_v{}.blend".format(index)
        if not candidate.exists():
            return candidate
        index += 1


def save_blend():
    output_path = unique_output_path()

    log("正在保存 Blender 文件：" + str(output_path))

    bpy.ops.wm.save_as_mainfile(
        filepath=str(output_path),
        check_existing=False
    )

    if not output_path.is_file():
        fail("Blender 保存命令结束，但没有找到输出文件。")

    if output_path.stat().st_size < 1024:
        fail("保存的 .blend 文件异常过小。")

    log("保存成功：" + str(output_path))
    return output_path


# ============================================================
# 主流程
# ============================================================

def main():
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write("\n\n========== 新任务 {} ==========\n".format(
            datetime.now().isoformat(timespec="seconds")
        ))

    log("《山河守望》男性基础身体生成开始。")
    log("Blender 版本：" + bpy.app.version_string)
    log("当前场景不会被清空或删除。")

    if bpy.app.version < (4, 2, 0):
        fail("需要 Blender 4.2 或以上版本。")

    node, npm, git = check_tools()

    download_project()
    check_project_definition()
    install_dependencies(npm)
    prepare_assets(npm)

    glb_path = export_glb(npm)
    import_glb_to_new_scene(glb_path)
    blend_path = save_blend()

    log("========================================")
    log("全部完成。")
    log("GLB：" + str(glb_path))
    log("Blend：" + str(blend_path))
    log("日志：" + str(LOG_FILE))
    log("========================================")


try:
    main()
except Exception as error:
    log("任务失败：" + str(error))
    log(traceback.format_exc())
    raise
