using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("TongSIM 资产工作台")]
[assembly: AssemblyProduct("TongSIM")]
[assembly: AssemblyDescription("启动本地资产工作台")]
[assembly: AssemblyVersion("1.0.0.0")]

internal static class Launcher
{
    private static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    private static readonly string Entry = Path.Combine(Root, "15-asset-tools", "workbench", "workbench.py");

    // Use the installed Python launcher or a PATH interpreter, never one in the checkout.
    private static IEnumerable<string> Interpreters()
    {
        var paths = new List<string> {
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                         "Programs", "Python", "Launcher"),
            Environment.GetFolderPath(Environment.SpecialFolder.Windows)
        };
        paths.AddRange((Environment.GetEnvironmentVariable("PATH") ?? "").Split(';'));
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var name in new[] { "py.exe", "python.exe" })
        foreach (var item in paths)
        {
            var dir = Environment.ExpandEnvironmentVariables(item.Trim().Trim('"'));
            if (dir.Length < 3 || dir[1] != ':' || (dir[2] != '\\' && dir[2] != '/')) continue;
            string file;
            try { file = Path.GetFullPath(Path.Combine(dir, name)); }
            catch (ArgumentException) { continue; }
            catch (NotSupportedException) { continue; }
            catch (PathTooLongException) { continue; }
            if (file.StartsWith(Root, StringComparison.OrdinalIgnoreCase) || !seen.Add(file)) continue;
            if (File.Exists(file)) yield return file;
        }
    }

    private static bool Start(string python, bool checkOnly)
    {
        var prefix = Path.GetFileName(python).Equals("py.exe", StringComparison.OrdinalIgnoreCase) ? "-3 " : "";
        var info = new ProcessStartInfo(python, prefix + "-I -B -X utf8 \"" + Entry + "\" --check") {
            WorkingDirectory = Root, UseShellExecute = false, CreateNoWindow = true
        };
        using (var test = Process.Start(info))
        {
            if (!test.WaitForExit(15000) || test.ExitCode != 0) return false;
        }
        if (checkOnly) return true;
        info.Arguments = prefix + "-I -B -X utf8 \"" + Entry + "\"";
        using (var app = Process.Start(info)) return app != null;
    }

    [STAThread]
    private static int Main(string[] args)
    {
        bool checkOnly = args.Length == 1 && args[0] == "--check";
        string error = "请保留完整仓库，将启动程序放在与 15-asset-tools 同级的目录。";
        if (File.Exists(Entry))
        {
            error = "工作台自检未通过。请确认已拉取完整仓库，并安装含 Tcl/Tk 的 Python 3.10 或更高版本。可用根目录的 资产工作台.cmd 查看详情。";
            foreach (var python in Interpreters())
            {
                try { if (Start(python, checkOnly)) return 0; }
                catch (System.ComponentModel.Win32Exception) { }
                catch (IOException) { }
            }
        }
        if (!checkOnly) MessageBox.Show(error, "TongSIM 资产工作台", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        return 1;
    }
}
