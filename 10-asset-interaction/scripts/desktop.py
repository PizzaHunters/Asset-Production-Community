"""Choose a BP file or drop it onto the command launcher. No editor startup."""
from datetime import datetime
from pathlib import Path
import sys
import webbrowser

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from bp_source import from_package, from_project, read_json
from review_bp import build, output

PROJECT = Path("D:/TongSim/trunk/TongTestUE5.uproject")


def inspect(path, task, project=PROJECT):
    path = Path(path).resolve(strict=True)
    content = project.parent / "Content"
    if project.is_file() and path.is_relative_to(content.resolve()):
        bp = "/Game/" + path.relative_to(content.resolve()).with_suffix("").as_posix()
        item = from_project(project, bp, task.get("requirements", {}).get("parts", []))
    else:
        bp = "file:" + path.name
        item = from_package(path, bp, [])
    return build(task, item, bp)


def main():
    from tkinter import Tk, filedialog, messagebox
    root = Tk()
    root.withdraw()
    try:
        file = (sys.argv[1] if len(sys.argv) > 1 else "") or filedialog.askopenfilename(
            title="选择物体蓝图", filetypes=[("UE 蓝图", "*.uasset")])
        if not file:
            return
        task = {}
        if messagebox.askyesno("蓝图检查", "是否按任务单核对交互动作？\n选“否”可直接检查该蓝图。"):
            selected = filedialog.askopenfilename(title="选择 task.json", filetypes=[("任务单", "*.json")])
            if not selected:
                return
            task = read_json(Path(selected))
        data = inspect(file, task)
        dest = HERE.parent / "local" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        output(data, dest)
        page = dest / "index.html"
        print(page)
        if not webbrowser.open(page.as_uri()):
            messagebox.showinfo("检查单已生成", str(page))
    except (ValueError, OSError, TypeError, KeyError, AttributeError) as exc:
        messagebox.showerror("未生成检查单", str(exc))
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
