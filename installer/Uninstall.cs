using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;

internal static class UninstallProgram
{
    private const string RegistryPath = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\LocalMusic";
    private const string Marker = "INSTALL_INFO.json";
    private const string Inventory = "INSTALL_FILES.txt";

    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Contains("--self-test"))
            return SelfTest();

        Application.EnableVisualStyles();
        string directory = Path.GetDirectoryName(Application.ExecutablePath);
        try
        {
            if (Process.GetProcessesByName("YandexMusicLocal").Any() || Process.GetProcessesByName("Local Music").Any())
                throw new IOException("Сначала полностью закрой Music Local.");
            string[] installedFiles = ReadInventory(directory);
            if (MessageBox.Show("Удалить установленные файлы Music Local?\n\n"
                + "Профиль, резервные копии, музыка и другие файлы в папке установки сохранятся.",
                "Удаление Music Local", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
                return 0;

            RemoveRegistration(directory);
            string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            string programs = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
            foreach (string name in new[] { "Music Local", "Local Music" })
            {
                RemoveShortcut(Path.Combine(desktop, name + ".lnk"), directory);
                RemoveShortcut(Path.Combine(programs, name, name + ".lnk"), directory);
            }
            StartCleanup(directory, installedFiles, Process.GetCurrentProcess().Id);
            return 0;
        }
        catch (Exception exception)
        {
            MessageBox.Show(exception.Message, "Удаление Music Local", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }

    private static string[] ReadInventory(string directory)
    {
        if (!File.Exists(Path.Combine(directory, Marker)) ||
            !File.Exists(Path.Combine(directory, Inventory)))
            throw new IOException("Не найден список установленных файлов Music Local.");
        if ((File.GetAttributes(directory) & FileAttributes.ReparsePoint) != 0)
            throw new IOException("Папка установки является ссылкой.");
        string prefix = Path.GetFullPath(directory).TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        var files = new List<string>();
        foreach (string entry in File.ReadAllLines(Path.Combine(directory, Inventory)))
        {
            if (string.IsNullOrWhiteSpace(entry) || Path.IsPathRooted(entry) || entry.IndexOf(':') >= 0)
                throw new IOException("Список файлов установки повреждён.");
            string path = Path.GetFullPath(Path.Combine(directory, entry));
            if (!path.StartsWith(prefix, StringComparison.OrdinalIgnoreCase) || path.Length <= prefix.Length)
                throw new IOException("Список содержит путь за пределами установки.");
            for (string parent = Path.GetDirectoryName(path); parent.Length >= prefix.Length; parent = Path.GetDirectoryName(parent))
            {
                if (Directory.Exists(parent) && (File.GetAttributes(parent) & FileAttributes.ReparsePoint) != 0)
                    throw new IOException("В папке программы обнаружена ссылка на другой каталог.");
            }
            files.Add(path);
        }
        return files.Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
    }

    private static void RemoveRegistration(string directory)
    {
        bool matches;
        using (RegistryKey key = Registry.CurrentUser.OpenSubKey(RegistryPath))
            matches = key != null && string.Equals(key.GetValue("InstallLocation") as string, directory,
                                                    StringComparison.OrdinalIgnoreCase);
        if (matches)
            Registry.CurrentUser.DeleteSubKeyTree(RegistryPath, false);
    }

    private static void RemoveShortcut(string path, string directory)
    {
        if (!File.Exists(path))
            return;
        object shell = null;
        object shortcut = null;
        try
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            if (shellType == null)
                return;
            shell = Activator.CreateInstance(shellType);
            shortcut = ((dynamic)shell).CreateShortcut(path);
            string target = ((dynamic)shortcut).TargetPath;
            if (string.Equals(target, Path.Combine(directory, "YandexMusicLocal.exe"), StringComparison.OrdinalIgnoreCase))
                File.Delete(path);
        }
        finally
        {
            if (shortcut != null && Marshal.IsComObject(shortcut))
                Marshal.FinalReleaseComObject(shortcut);
            if (shell != null && Marshal.IsComObject(shell))
                Marshal.FinalReleaseComObject(shell);
        }
    }

    private static Process StartCleanup(string directory, string[] files, int waitFor)
    {
        string scriptPath = Path.Combine(Path.GetTempPath(), "MusicLocal-Uninstall-" + Guid.NewGuid().ToString("N") + ".ps1");
        var script = new StringBuilder();
        if (waitFor != 0)
            script.AppendLine("Wait-Process -Id " + waitFor + " -ErrorAction SilentlyContinue");
        foreach (string file in files)
            script.AppendLine("try { [IO.File]::Delete(" + Quote(file) + ") } catch {}");
        var directories = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { directory };
        foreach (string file in files)
            for (string parent = Path.GetDirectoryName(file); parent.Length > directory.Length; parent = Path.GetDirectoryName(parent))
                directories.Add(parent);
        foreach (string child in directories.OrderByDescending(path => path.Length))
            script.AppendLine("try { [IO.Directory]::Delete(" + Quote(child) + ", $false) } catch {}");
        script.AppendLine("[IO.File]::Delete($PSCommandPath)");
        File.WriteAllText(scriptPath, script.ToString(), new UTF8Encoding(true));
        return Process.Start(new ProcessStartInfo
        {
            FileName = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe"),
            Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"" + scriptPath + "\"",
            UseShellExecute = false,
            CreateNoWindow = true,
            WindowStyle = ProcessWindowStyle.Hidden
        });
    }

    private static string Quote(string value)
    {
        return "'" + value.Replace("'", "''") + "'";
    }

    private static int SelfTest()
    {
        string root = Path.Combine(Path.GetTempPath(), "MusicLocal-Uninstall-Test-" + Guid.NewGuid().ToString("N"));
        try
        {
            Directory.CreateDirectory(root);
            File.WriteAllText(Path.Combine(root, Marker), "{}");
            File.WriteAllText(Path.Combine(root, "music.wav"), "user file");
            File.WriteAllText(Path.Combine(root, "program.dll"), "app file");
            File.WriteAllLines(Path.Combine(root, Inventory), new[] { "..\\elsewhere.txt" });
            try
            {
                ReadInventory(root);
                return 1;
            }
            catch (IOException) { }
            File.WriteAllLines(Path.Combine(root, Inventory), new[] { Marker, "program.dll", Inventory });
            using (Process cleanup = StartCleanup(root, ReadInventory(root), 0))
                if (!cleanup.WaitForExit(15000) || cleanup.ExitCode != 0)
                    return 1;
            return File.Exists(Path.Combine(root, "music.wav")) &&
                !File.Exists(Path.Combine(root, "program.dll")) &&
                !File.Exists(Path.Combine(root, Marker)) ? 0 : 1;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
        finally
        {
            if (Directory.Exists(root))
                Directory.Delete(root, true);
        }
    }
}
