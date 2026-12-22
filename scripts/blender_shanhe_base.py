"""
《山河守望》男性基础身体生成器
Blender 4.2+，在 Scripting 工作区运行。
不会删除当前场景；会新建独立场景并另存为独立 .blend。
"""
import bpy, os, shutil, zipfile, urllib.request, subprocess
from pathlib import Path

REPO_ZIP = "https://github.com/edwardlim66/3d-gen/archive/refs/heads/shanhe-ancient-china.zip"
WORK = Path.home() / "Documents" / "ShanheBaseMale"
PROJECT = WORK / "3d-gen-shanhe-ancient-china"
EXPORT = PROJECT / "out" / "shanhe_base"
PRESET = "山河守望·男性基础身体"
OUTPUT = WORK / "shanhe_male_base_v1.blend"

def log(s):
    print("[SHANHE] " + str(s))

def run(cmd, cwd, timeout=7200):
    cmd = [str(x) for x in cmd]
    if os.name == "nt" and cmd[0].lower().endswith((".cmd", ".bat")):
        cmd = ["cmd.exe", "/c"] + cmd
    log("执行：" + " ".join(cmd))
    r = subprocess.run(cmd, cwd=str(cwd), check=False, timeout=timeout)
    if r.returncode:
        raise RuntimeError("命令失败，退出码 {}：{}".format(r.returncode, " ".join(cmd)))

def tools():
    npm, node = shutil.which("npm") or shutil.which("npm.cmd"), shutil.which("node")
    if not npm or not node:
        raise RuntimeError("请先安装 Node.js 20+：https://nodejs.org/")
    v = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()
    try:
        major = int(v.lstrip("v").split(".")[0])
    except Exception:
        major = 0
    if major < 20:
        raise RuntimeError("需要 Node.js 20+，当前：" + v)
    if not shutil.which("git"):
        raise RuntimeError("请先安装 Git：https://git-scm.com/downloads")
    return npm

def get_project():
    WORK.mkdir(parents=True, exist_ok=True)
    if (PROJECT / "package.json").is_file():
        log("复用本地项目。")
        return
    z, tmp = WORK / "shanhe-source.zip", WORK / "_extract"
    if tmp.exists():
        shutil.rmtree(tmp)
    log("下载 GitHub 分支……")
    req = urllib.request.Request(REPO_ZIP, headers={"User-Agent":"Shanhe-Blender-Builder"})
    with urllib.request.urlopen(req, timeout=180) as response, open(z, "wb") as out:
        shutil.copyfileobj(response, out)
    if not zipfile.is_zipfile(z):
        raise RuntimeError("下载的 ZIP 文件无效。")
    tmp.mkdir(parents=True)
    with zipfile.ZipFile(z) as archive:
        root = tmp.resolve()
        for item in archive.infolist():
            dest = (tmp / item.filename).resolve()
            if dest != root and root not in dest.parents:
                raise RuntimeError("ZIP 含不安全路径，停止解压。")
        archive.extractall(tmp)
    found = next((p for p in tmp.iterdir() if p.is_dir() and (p/"package.json").is_file()), None)
    if found is None:
        raise RuntimeError("解压后找不到 package.json。")
    if PROJECT.exists():
        shutil.rmtree(PROJECT)
    found.rename(PROJECT)
    shutil.rmtree(tmp, ignore_errors=True)
    z.unlink(missing_ok=True)

def prepare(npm):
    if not (PROJECT/"node_modules").is_dir():
        log("安装 npm 依赖……")
        run([npm, "install", "--no-audit", "--no-fund"], PROJECT)
    required = [
        PROJECT/"vendor"/"mh"/"makehuman"/"data",
        PROJECT/"vendor"/"sys"/"skins",
        PROJECT/"public"/"assets",
    ]
    if not all(p.is_dir() for p in required):
        log("下载并准备 MakeHuman 人体与材质资源……")
        run([npm, "run", "setup-assets"], PROJECT)
    if not all(p.is_dir() for p in required):
        raise RuntimeError("MakeHuman 资源准备不完整。")

def export(npm):
    EXPORT.mkdir(parents=True, exist_ok=True)
    before = {str(p):p.stat().st_mtime_ns for p in EXPORT.glob("*.glb")}
    log("生成男性基础身体……")
    run([npm, "run", "export", "--", "--preset", PRESET,
         "--detail", "high", "--formats", "glb", "--out", str(EXPORT)], PROJECT)
    files = list(EXPORT.glob("*.glb"))
    changed = [p for p in files if str(p) not in before or p.stat().st_mtime_ns != before[str(p)]]
    if changed:
        files = changed
    if not files:
        raise RuntimeError("导出完成但没有找到 GLB：" + str(EXPORT))
    result = max(files, key=lambda p:p.stat().st_mtime_ns)
    if result.stat().st_size < 1024:
        raise RuntimeError("GLB 文件异常过小，停止导入。")
    log("GLB：" + str(result))
    return result

def import_model(path):
    if bpy.context.window is None:
        raise RuntimeError("请在 Blender 图形界面的 Scripting 工作区运行。")
    name = "SHANHE_MALE_BASE"
    if bpy.data.scenes.get(name):
        i = 2
        while bpy.data.scenes.get(name+"_"+str(i)):
            i += 1
        name += "_" + str(i)
    scene = bpy.data.scenes.new(name)
    bpy.context.window.scene = scene
    log("导入 GLB 到新场景……")
    bpy.ops.import_scene.gltf(filepath=str(path))
    objects = list(scene.objects)
    meshes = [o for o in objects if o.type == "MESH"]
    rigs = [o for o in objects if o.type == "ARMATURE"]
    if not meshes:
        raise RuntimeError("GLB 导入后没有人体网格。")
    collection = bpy.data.collections.new("SHANHE_MALE_BASE_ASSETS")
    scene.collection.children.link(collection)
    for obj in objects:
        for old in list(obj.users_collection):
            old.objects.unlink(obj)
        collection.objects.link(obj)
    for i, obj in enumerate(meshes, 1):
        obj.name = "SHANHE_BaseBody_{:02d}".format(i)
        for face in obj.data.polygons:
            face.use_smooth = True
    for i, obj in enumerate(rigs, 1):
        obj.name = "SHANHE_BaseRig_{:02d}".format(i)
    bpy.ops.object.select_all(action="DESELECT")
    meshes[0].select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    vertices = sum(len(o.data.vertices) for o in meshes)
    faces = sum(len(o.data.polygons) for o in meshes)
    log("网格 {} 个，骨架 {} 个，顶点 {}，面 {}".format(len(meshes),len(rigs),vertices,faces))
    if vertices < 1000:
        raise RuntimeError("网格顶点数异常，可能未生成真实人体。")
    if not rigs:
        log("警告：未检测到骨架。")

def main():
    log("开始。当前场景不会被清空。")
    if bpy.app.version < (4,2,0):
        raise RuntimeError("需要 Blender 4.2 或更新版本。")
    WORK.mkdir(parents=True, exist_ok=True)
    npm = tools()
    get_project()
    prepare(npm)
    model = export(npm)
    import_model(model)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT), check_existing=False)
    if not OUTPUT.is_file():
        raise RuntimeError("保存 .blend 失败。")
    log("完成：" + str(OUTPUT))

try:
    main()
except Exception as e:
    log("失败：" + str(e))
    raise
