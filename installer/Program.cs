using System.Diagnostics;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using Microsoft.Win32;

namespace LocalMusicSetup;

internal static class Program
{
    internal const string InstallMarkerName = "INSTALL_INFO.json";
    internal const string InventoryName = "INSTALL_FILES.txt";
    internal const string UninstallRegistryPath = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\LocalMusic";

#if LOCAL_MUSIC_PREVIEW
    internal const bool IsPreviewBuild = true;
    internal const string BuildChannel = "preview";
#else
    internal const bool IsPreviewBuild = false;
    internal const string BuildChannel = "stable";
#endif

    internal static string Version =>
        Assembly.GetExecutingAssembly().GetName().Version?.ToString(3) ?? "1.0.0";

    internal static string DefaultInstallDirectory =>
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "Programs", "Music Local");

    internal static string UserDataDirectory =>
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "LocalMusic");

    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Contains("--self-test", StringComparer.OrdinalIgnoreCase))
            return SelfTest();

        ApplicationConfiguration.Initialize();

        Application.Run(new SetupForm());
        return 0;
    }

    private static int SelfTest()
    {
        try
        {
            using Stream stream = OpenEmbeddedPackage();
            using var archive = new ZipArchive(stream, ZipArchiveMode.Read);
            RequireEntry(archive, "YandexMusicLocal.exe");
            RequireEntry(archive, "Uninstall.exe");
            RequireEntry(archive, "vlc/libvlc.dll");
            RequireEntry(archive, "_internal/local_music_moon.ico");
            RequireEntry(archive, "THIRD-PARTY-NOTICES.txt");
            if (!archive.Entries.Any(x => x.FullName.StartsWith("_internal/", StringComparison.OrdinalIgnoreCase)))
                throw new InvalidDataException("PyInstaller runtime files are missing from the payload.");

            SelfTestInstallationDetection();
            SelfTestDeployment();
            Console.WriteLine("Setup self-test passed. Embedded package and install detection are valid.");
            return 0;
        }
        catch (Exception exception)
        {
            Console.Error.WriteLine(exception);
            return 1;
        }
    }

    private static void SelfTestDeployment()
    {
        string root = Path.Combine(Path.GetTempPath(), "MusicLocal-Deploy-" + Guid.NewGuid().ToString("N"));
        try
        {
            string zip = PreparePackageAsync(root).GetAwaiter().GetResult();
            string target = NormalizeInstallDirectory(Path.Combine(root, "installed") + Path.DirectorySeparatorChar);
            string staging = Path.Combine(root, "staging");
            PrepareDeployment(zip, staging, target);
            if (Deploy(staging, target) is not null || !File.Exists(Path.Combine(target, InventoryName)))
                throw new IOException("Clean deployment failed.");
            File.WriteAllText(Path.Combine(target, "previous-version.txt"), "preserve");
            PrepareDeployment(zip, staging, target);
            string backup = Deploy(staging, target) ?? throw new IOException("Upgrade did not produce a backup.");
            if (!File.Exists(Path.Combine(backup, "previous-version.txt")) ||
                !File.Exists(Path.Combine(target, "local_music_moon.ico")))
                throw new IOException("Upgrade did not preserve the previous version or copy the moon icon.");
            try
            {
                Deploy(staging, target);
                throw new InvalidOperationException("Deployment with a missing staging directory unexpectedly succeeded.");
            }
            catch (DirectoryNotFoundException)
            {
                if (!File.Exists(Path.Combine(target, InstallMarkerName)))
                    throw new IOException("Failed deployment did not roll back.");
            }
        }
        finally
        {
            if (Directory.Exists(root))
                Directory.Delete(root, true);
        }
    }

    private static void SelfTestInstallationDetection()
    {
        string root = Path.Combine(Path.GetTempPath(), "LocalMusic-Setup-SelfTest-" + Guid.NewGuid().ToString("N"));
        try
        {
            string markedInstall = Path.Combine(root, "marked");
            Directory.CreateDirectory(markedInstall);
            File.WriteAllText(Path.Combine(markedInstall, "YandexMusicLocal.exe"), "");
            File.WriteAllText(
                Path.Combine(markedInstall, InstallMarkerName),
                JsonSerializer.Serialize(new { Version = "1.2.3" }));
            if (!IsRecognizedInstallation(markedInstall) || GetInstalledVersion(markedInstall) != "1.2.3")
                throw new InvalidOperationException("A valid installer-marked Music Local folder was not recognized.");

            string legacyRelease = Path.Combine(root, "legacy-release");
            Directory.CreateDirectory(legacyRelease);
            File.WriteAllText(Path.Combine(legacyRelease, "YandexMusicLocal.exe"), "");
            File.WriteAllText(Path.Combine(legacyRelease, "BUILD_INFO.txt"),
                "YandexMusicLocal\nBuild kind: release\nEntry point: main.py\n");
            if (!IsRecognizedInstallation(legacyRelease))
                throw new InvalidOperationException("A stable build.bat installation was not recognized.");

            string previewBuild = Path.Combine(root, "preview");
            Directory.CreateDirectory(previewBuild);
            File.WriteAllText(Path.Combine(previewBuild, "YandexMusicLocal.exe"), "");
            File.WriteAllText(Path.Combine(previewBuild, "BUILD_INFO.txt"),
                "YandexMusicLocal\nBuild kind: preview\nEntry point: main.py\n");
            if (IsRecognizedInstallation(previewBuild))
                throw new InvalidOperationException("A Preview build was incorrectly recognized as the stable installation.");
        }
        finally
        {
            try { if (Directory.Exists(root)) Directory.Delete(root, recursive: true); } catch { }
        }
    }

    internal static Stream OpenEmbeddedPackage()
    {
        return Assembly.GetExecutingAssembly().GetManifestResourceStream("LocalMusic.Package.zip")
            ?? throw new FileNotFoundException("The application package was not embedded into Setup.exe.");
    }

    internal static void ValidatePackage(string zipPath)
    {
        using var archive = ZipFile.OpenRead(zipPath);
        RequireEntry(archive, "YandexMusicLocal.exe");
        RequireEntry(archive, "Uninstall.exe");
        RequireEntry(archive, "vlc/libvlc.dll");
        RequireEntry(archive, "_internal/local_music_moon.ico");
        if (!archive.Entries.Any(x => x.FullName.StartsWith("_internal/", StringComparison.OrdinalIgnoreCase)))
            throw new InvalidDataException("The application runtime folder _internal is missing.");
    }

    private static void RequireEntry(ZipArchive archive, string path)
    {
        if (archive.GetEntry(path) is null)
            throw new InvalidDataException("The application package is incomplete: " + path);
    }

    internal static async Task<string> PreparePackageAsync(string directory)
    {
        Directory.CreateDirectory(directory);
        string path = Path.Combine(directory, "MusicLocal-" + Guid.NewGuid().ToString("N") + ".zip");
        try
        {
            using Stream embedded = OpenEmbeddedPackage();
            using (var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                await embedded.CopyToAsync(output);
            ValidatePackage(path);
            return path;
        }
        catch
        {
            File.Delete(path);
            throw;
        }
    }

    internal static void PrepareDeployment(string zipPath, string staging, string destination)
    {
        ZipFile.ExtractToDirectory(zipPath, staging);
        string shortcutIcon = Path.Combine(staging, "local_music_moon.ico");
        File.Copy(Path.Combine(staging, "_internal", "local_music_moon.ico"), shortcutIcon);
        File.WriteAllText(Path.Combine(staging, InstallMarkerName), JsonSerializer.Serialize(new
        {
            Name = "Music Local",
            Version,
            Channel = BuildChannel,
            InstalledAtUtc = DateTime.UtcNow,
            InstallDirectory = destination
        }, new JsonSerializerOptions { WriteIndented = true }));
        File.WriteAllLines(Path.Combine(staging, InventoryName),
            Directory.EnumerateFiles(staging, "*", SearchOption.AllDirectories)
                .Select(file => Path.GetRelativePath(staging, file)).Append(InventoryName).ToArray(),
            new UTF8Encoding(true));
    }

    internal static string? Deploy(string staging, string destination)
    {
        string? backup = null;
        if (Directory.Exists(destination))
        {
            if (!IsRecognizedInstallation(destination) && Directory.EnumerateFileSystemEntries(destination).Any())
                throw new IOException("Выбранная папка принадлежит другой программе. Выбери пустую папку.");
            backup = destination + ".backup-" + DateTime.Now.ToString("yyyyMMdd-HHmmss-fff") +
                "-" + Guid.NewGuid().ToString("N")[..8];
            Directory.Move(destination, backup);
        }
        try
        {
            Directory.Move(staging, destination);
            return backup;
        }
        catch
        {
            if (backup is not null)
                Directory.Move(backup, destination);
            throw;
        }
    }

    internal static void CheckInstallLocation(string directory)
    {
        if (IsSameOrChildPath(directory, UserDataDirectory) || IsSameOrChildPath(UserDataDirectory, directory))
            throw new IOException("Выбери папку отдельно от пользовательского профиля.");
        string settings = Path.Combine(UserDataDirectory, "settings.json");
        if (!File.Exists(settings))
            return;
        using JsonDocument document = JsonDocument.Parse(File.ReadAllText(settings));
        if (document.RootElement.TryGetProperty("music_folder", out JsonElement value) &&
            value.ValueKind == JsonValueKind.String && value.GetString() is string music &&
            !string.IsNullOrWhiteSpace(music) &&
            (IsSameOrChildPath(music, directory) || IsSameOrChildPath(directory, music)))
            throw new IOException("Выбери папку отдельно от музыкальной библиотеки.");
    }

    internal static bool IsSameOrChildPath(string candidate, string parent)
    {
        string fullCandidate = Path.TrimEndingDirectorySeparator(Path.GetFullPath(candidate));
        string fullParent = Path.TrimEndingDirectorySeparator(Path.GetFullPath(parent));
        if (string.Equals(fullCandidate, fullParent, StringComparison.OrdinalIgnoreCase))
            return true;
        string prefix = Path.EndsInDirectorySeparator(fullParent) ? fullParent : fullParent + Path.DirectorySeparatorChar;
        return fullCandidate.StartsWith(prefix,
            StringComparison.OrdinalIgnoreCase);
    }

    internal static string NormalizeInstallDirectory(string path) =>
        Path.TrimEndingDirectorySeparator(Path.GetFullPath(path.Trim()));

    internal static bool IsApplicationRunning()
    {
        return Process.GetProcessesByName("YandexMusicLocal").Any() || Process.GetProcessesByName("Local Music").Any();
    }

    internal static bool IsRecognizedInstallation(string? directory)
    {
        if (string.IsNullOrWhiteSpace(directory))
            return false;
        try
        {
            string fullPath = Path.GetFullPath(directory);
            string executable = Path.Combine(fullPath, "YandexMusicLocal.exe");
            if (!File.Exists(executable))
                return false;

            if (File.Exists(Path.Combine(fullPath, InstallMarkerName)))
                return true;

            // Local developer builds from build_local_music.bat do not have an
            // installer marker. Accept only the explicit stable build marker;
            // "preview" output must never be treated as the installed release.
            string buildInfo = Path.Combine(fullPath, "BUILD_INFO.txt");
            if (!File.Exists(buildInfo))
                return false;
            string metadata = File.ReadAllText(buildInfo);
            return metadata.Contains("Build kind: release", StringComparison.OrdinalIgnoreCase) &&
                   !metadata.Contains("Build kind: preview", StringComparison.OrdinalIgnoreCase);
        }
        catch
        {
            return false;
        }
    }

    private static string? GetShortcutTarget(string shortcutPath)
    {
        if (!File.Exists(shortcutPath))
            return null;

        Type? shellType = Type.GetTypeFromProgID("WScript.Shell");
        if (shellType is null)
            return null;

        object? shell = null;
        object? shortcut = null;
        try
        {
            shell = Activator.CreateInstance(shellType);
            if (shell is null)
                return null;
            dynamic automation = shell;
            shortcut = automation.CreateShortcut(shortcutPath);
            dynamic link = shortcut;
            return (string?)link.TargetPath;
        }
        catch
        {
            return null;
        }
        finally
        {
            if (shortcut is not null && Marshal.IsComObject(shortcut))
                Marshal.FinalReleaseComObject(shortcut);
            if (shell is not null && Marshal.IsComObject(shell))
                Marshal.FinalReleaseComObject(shell);
        }
    }

    internal static string? FindExistingInstallation()
    {
        var candidates = new List<string>();
        try
        {
            using RegistryKey? key = Registry.CurrentUser.OpenSubKey(UninstallRegistryPath);
            string? registered = key?.GetValue("InstallLocation") as string;
            if (!string.IsNullOrWhiteSpace(registered))
                candidates.Add(registered);
        }
        catch { }

        candidates.Add(DefaultInstallDirectory);
        candidates.Add(Path.Combine(Path.GetDirectoryName(DefaultInstallDirectory)!, "Local Music"));
        string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
        string programs = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
        foreach (string shortcut in new[] { DesktopShortcutPath, StartMenuShortcutPath,
            Path.Combine(desktop, "Local Music.lnk"), Path.Combine(programs, "Local Music", "Local Music.lnk") })
        {
            string? target = GetShortcutTarget(shortcut);
            if (!string.IsNullOrWhiteSpace(target))
                candidates.Add(Path.GetDirectoryName(target)!);
        }

        return candidates
            .Where(x => !string.IsNullOrWhiteSpace(x))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .FirstOrDefault(directory => IsRecognizedInstallation(directory) && !IsPreviewInstallation(directory));
    }

    private static bool IsPreviewInstallation(string directory)
    {
        string marker = Path.Combine(directory, InstallMarkerName);
        if (!File.Exists(marker))
            return false;
        using JsonDocument document = JsonDocument.Parse(File.ReadAllText(marker));
        return document.RootElement.TryGetProperty("Channel", out JsonElement channel) &&
            channel.ValueKind == JsonValueKind.String && channel.GetString() == "preview";
    }

    internal static string GetInstalledVersion(string directory)
    {
        try
        {
            string marker = Path.Combine(directory, InstallMarkerName);
            if (File.Exists(marker))
            {
                using JsonDocument document = JsonDocument.Parse(File.ReadAllText(marker));
                if (document.RootElement.TryGetProperty("Version", out JsonElement value))
                    return value.GetString() ?? "неизвестна";
            }
            if (File.Exists(Path.Combine(directory, "BUILD_INFO.txt")))
                return "локальная стабильная сборка";
        }
        catch { }
        return "неизвестна";
    }

    internal static string? BackupUserData()
    {
        string dataDirectory = UserDataDirectory;
        if (!Directory.Exists(dataDirectory))
            return null;

        string[] importantFiles =
        [
            "settings.json",
            "playback-queue.json",
            "music_collection.db",
            "music_collection.db-wal",
            "music_collection.db-shm"
        ];
        if (!importantFiles.Any(name => File.Exists(Path.Combine(dataDirectory, name))))
            return null;

        string backupRoot = Path.Combine(dataDirectory, "Backups");
        string backupDirectory = Path.Combine(
            backupRoot, "before-update-" + DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fff"));
        Directory.CreateDirectory(backupDirectory);

        try
        {
            int copied = 0;
            foreach (string name in importantFiles)
            {
                string source = Path.Combine(dataDirectory, name);
                if (!File.Exists(source))
                    continue;
                File.Copy(source, Path.Combine(backupDirectory, name), overwrite: false);
                copied++;
            }
            if (copied == 0)
            {
                Directory.Delete(backupDirectory, recursive: true);
                return null;
            }
            return backupDirectory;
        }
        catch
        {
            try { if (Directory.Exists(backupDirectory)) Directory.Delete(backupDirectory, recursive: true); } catch { }
            throw;
        }
    }

    internal static void CreateShortcut(string shortcutPath, string targetPath, string description)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(shortcutPath)!);
        Type shellType = Type.GetTypeFromProgID("WScript.Shell")
            ?? throw new InvalidOperationException("Windows Script Host is unavailable.");
        object shell = Activator.CreateInstance(shellType)
            ?? throw new InvalidOperationException("Could not create Windows shortcut service.");
        object? shortcut = null;
        try
        {
            dynamic automation = shell;
            shortcut = automation.CreateShortcut(shortcutPath);
            dynamic link = shortcut;
            link.TargetPath = targetPath;
            link.Arguments = "";
            link.WorkingDirectory = Path.GetDirectoryName(targetPath);
            link.IconLocation = Path.Combine(Path.GetDirectoryName(targetPath)!, "local_music_moon.ico") + ",0";
            link.Description = description;
            link.Save();
        }
        finally
        {
            if (shortcut is not null && Marshal.IsComObject(shortcut))
                Marshal.FinalReleaseComObject(shortcut);
            if (Marshal.IsComObject(shell))
                Marshal.FinalReleaseComObject(shell);
        }
    }

    internal static string DesktopShortcutPath =>
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "Music Local.lnk");

    internal static string StartMenuShortcutPath =>
        Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.StartMenu), "Programs", "Music Local", "Music Local.lnk");

    internal static void RegisterInstallation(string installDirectory)
    {
        using RegistryKey key = Registry.CurrentUser.CreateSubKey(UninstallRegistryPath, writable: true)
            ?? throw new InvalidOperationException("Could not create the uninstall registry entry.");
        key.SetValue("DisplayName", "Music Local");
        key.SetValue("DisplayVersion", Version);
        key.SetValue("Publisher", "Andreyfdfd");
        key.SetValue("InstallLocation", installDirectory);
        key.SetValue("DisplayIcon", Path.Combine(installDirectory, "YandexMusicLocal.exe"));
        key.SetValue("UninstallString", "\"" + Path.Combine(installDirectory, "Uninstall.exe") + "\"");
        key.SetValue("NoModify", 1, RegistryValueKind.DWord);
        key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
    }
}

internal sealed class SetupForm : Form
{
    private readonly TextBox _installPath;
    private readonly TextBox _downloadPath;
    private readonly CheckBox _desktopShortcut;
    private readonly CheckBox _startMenuShortcut;
    private readonly CheckBox _launchAfterInstall;
    private readonly Button _installButton;
    private readonly Label _status;
    private readonly ProgressBar _progress;

    public SetupForm()
    {
        string? existingInstall = Program.FindExistingInstallation();
        Text = existingInstall is null
            ? (Program.IsPreviewBuild ? "Установка тестовой версии Music Local" : "Установка Music Local")
            : (Program.IsPreviewBuild ? "Тестовое обновление Music Local" : "Обновление Music Local");
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(720, 470);
        Size = new Size(760, 520);
        Font = new Font("Segoe UI", 9F);
        BackColor = Color.FromArgb(24, 24, 28);
        ForeColor = Color.White;

        var root = new TableLayoutPanel
        {
            Dock = DockStyle.Fill,
            Padding = new Padding(22),
            ColumnCount = 1,
            RowCount = 7,
            BackColor = BackColor
        };
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 64));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 74));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 74));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 92));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 24));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 24));
        root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        Controls.Add(root);

        var heading = new Label
        {
            Text = "Music Local",
            Font = new Font("Segoe UI Semibold", 22F, FontStyle.Bold),
            ForeColor = Color.FromArgb(255, 223, 0),
            Dock = DockStyle.Fill,
            TextAlign = ContentAlignment.MiddleLeft
        };
        root.Controls.Add(heading, 0, 0);

        _installPath = AddFolderRow(root, 1, "Папка установки программы",
            existingInstall ?? Program.DefaultInstallDirectory);
        _downloadPath = AddFolderRow(root, 2, "Временная папка загрузки и распаковки",
            Path.Combine(Path.GetTempPath(), "LocalMusic-Setup"));

        var options = new FlowLayoutPanel
        {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.TopDown,
            WrapContents = false,
            Padding = new Padding(0, 8, 0, 0),
            BackColor = BackColor
        };
        _desktopShortcut = NewCheckBox("Создать ярлык на рабочем столе", true);
        _startMenuShortcut = NewCheckBox("Добавить Music Local в меню «Пуск»", true);
        _launchAfterInstall = NewCheckBox("Запустить Music Local после установки", true);
        options.Controls.AddRange([_desktopShortcut, _startMenuShortcut, _launchAfterInstall]);
        root.Controls.Add(options, 0, 3);

        _status = new Label
        {
            Text = existingInstall is null
                ? "Установщик готов. Можно установить Music Local."
                : $"Найдена версия {Program.GetInstalledVersion(existingInstall)}. Настройки и история прослушивания будут сохранены.",
            Dock = DockStyle.Fill,
            ForeColor = Color.Gainsboro,
            TextAlign = ContentAlignment.MiddleLeft
        };
        root.Controls.Add(_status, 0, 4);

        _progress = new ProgressBar { Dock = DockStyle.Fill, Style = ProgressBarStyle.Blocks, Value = 0 };
        root.Controls.Add(_progress, 0, 5);

        var footer = new FlowLayoutPanel
        {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.RightToLeft,
            Padding = new Padding(0, 10, 0, 0),
            BackColor = BackColor
        };
        _installButton = new Button
        {
            Text = existingInstall is null ? "Установить" : "Обновить",
            Width = 150,
            Height = 38,
            BackColor = Color.FromArgb(255, 223, 0),
            ForeColor = Color.FromArgb(22, 22, 24),
            FlatStyle = FlatStyle.Flat,
            Font = new Font("Segoe UI Semibold", 10F, FontStyle.Bold)
        };
        _installButton.FlatAppearance.BorderSize = 0;
        _installButton.Click += async (_, _) => await InstallAsync();
        footer.Controls.Add(_installButton);
        var cancel = new Button { Text = "Отмена", Width = 110, Height = 38, DialogResult = DialogResult.Cancel };
        footer.Controls.Add(cancel);
        root.Controls.Add(footer, 0, 6);
        CancelButton = cancel;
        _installPath.TextChanged += (_, _) => UpdateInstallMode();
        UpdateInstallMode();
        LunarAtmosphere.Attach(this, footer);
    }

    private void UpdateInstallMode()
    {
        bool isUpdate = Program.IsRecognizedInstallation(_installPath.Text.Trim());
        _installButton.Text = isUpdate ? "Обновить" : "Установить";
        if (isUpdate)
        {
            _status.Text = $"Найдена версия {Program.GetInstalledVersion(_installPath.Text.Trim())}. История и настройки будут сохранены.";
        }
        else
        {
            _status.Text = "Будет установлена новая копия Music Local. Существующие пользовательские данные не удаляются.";
        }
    }

    private static CheckBox NewCheckBox(string text, bool isChecked) =>
        new() { Text = text, Checked = isChecked, AutoSize = true, ForeColor = Color.Gainsboro, BackColor = Color.Transparent };

    private static TextBox AddFolderRow(TableLayoutPanel root, int row, string caption, string initialValue)
    {
        var panel = new TableLayoutPanel
        {
            Dock = DockStyle.Fill,
            ColumnCount = 2,
            RowCount = 2,
            BackColor = root.BackColor,
            Margin = new Padding(0, 4, 0, 4)
        };
        panel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        panel.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 112));
        panel.RowStyles.Add(new RowStyle(SizeType.Absolute, 22));
        panel.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        var label = new Label { Text = caption, Dock = DockStyle.Fill, ForeColor = Color.Gainsboro, TextAlign = ContentAlignment.MiddleLeft };
        panel.Controls.Add(label, 0, 0);
        panel.SetColumnSpan(label, 2);
        var box = new TextBox { Text = initialValue, Dock = DockStyle.Fill, ReadOnly = false };
        panel.Controls.Add(box, 0, 1);
        var browse = new Button { Text = "Обзор…", Dock = DockStyle.Fill, Height = 30 };
        browse.Click += (_, _) =>
        {
            using var dialog = new FolderBrowserDialog { Description = caption, UseDescriptionForTitle = true, SelectedPath = box.Text };
            if (dialog.ShowDialog(root.FindForm()) == DialogResult.OK)
                box.Text = dialog.SelectedPath;
        };
        panel.Controls.Add(browse, 1, 1);
        root.Controls.Add(panel, 0, row);
        return box;
    }

    private void ReportStatus(string message)
    {
        if (InvokeRequired)
        {
            BeginInvoke(new Action(() => _status.Text = message));
            return;
        }
        _status.Text = message;
        Application.DoEvents();
    }

    private async Task InstallAsync()
    {
        string selectedInstallDirectory;
        try
        {
            selectedInstallDirectory = Program.NormalizeInstallDirectory(_installPath.Text);
        }
        catch (Exception exception)
        {
            MessageBox.Show("Неверная папка установки: " + exception.Message,
                "Music Local", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }

        if (Program.IsRecognizedInstallation(selectedInstallDirectory))
        {
            string oldVersion = Program.GetInstalledVersion(selectedInstallDirectory);
            DialogResult answer = MessageBox.Show(
                $"Найдена установленная версия Music Local {oldVersion}.\n\n" +
                "Обновить её этой сборкой? Настройки, история прослушивания, сессии и избранное останутся на месте.\n" +
                "Перед обновлением будет создана резервная копия базы и настроек.",
                "Обновление Music Local",
                MessageBoxButtons.YesNo,
                MessageBoxIcon.Question);
            if (answer != DialogResult.Yes)
                return;
        }

        _installButton.Enabled = false;
        _progress.Style = ProgressBarStyle.Marquee;
        _progress.MarqueeAnimationSpeed = 24;
        string? zipPath = null;
        string? deploymentDirectory = null;
        string? backupDirectory = null;
        string? userDataBackupDirectory = null;

        try
        {
            if (Program.IsApplicationRunning())
                throw new InvalidOperationException("Сначала полностью закрой Music Local, затем повтори установку.");

            string installDirectory = selectedInstallDirectory;
            string downloadDirectory = Path.GetFullPath(_downloadPath.Text.Trim());
            if (string.IsNullOrWhiteSpace(installDirectory) || string.IsNullOrWhiteSpace(downloadDirectory))
                throw new InvalidOperationException("Укажи обе папки.");
            if (string.Equals(installDirectory, Path.GetPathRoot(installDirectory), StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Нельзя устанавливать программу в корень диска.");
            if (Program.IsSameOrChildPath(installDirectory, downloadDirectory) ||
                Program.IsSameOrChildPath(downloadDirectory, installDirectory))
                throw new InvalidOperationException("Папки загрузки и установки должны быть раздельными.");
            Program.CheckInstallLocation(installDirectory);
            if (Directory.Exists(installDirectory) && !Program.IsRecognizedInstallation(installDirectory) &&
                Directory.EnumerateFileSystemEntries(installDirectory).Any())
                throw new IOException("Выбранная папка принадлежит другой программе. Выбери пустую папку.");
            Directory.CreateDirectory(Path.GetDirectoryName(installDirectory)!);

            ReportStatus("Проверяю встроенный пакет…");
            zipPath = await Program.PreparePackageAsync(downloadDirectory);
            deploymentDirectory = installDirectory + ".install-staging-" + Guid.NewGuid().ToString("N");
            ReportStatus("Распаковываю программу и аудиодвижок VLC…");
            string stage = deploymentDirectory;
            string package = zipPath;
            await Task.Run(() => Program.PrepareDeployment(package, stage, installDirectory));

            if (Program.IsApplicationRunning())
                throw new InvalidOperationException("Сначала полностью закрой Music Local, затем повтори установку.");
            ReportStatus("Сохраняю резервную копию пользовательского профиля…");
            userDataBackupDirectory = Program.BackupUserData();
            backupDirectory = Program.Deploy(deploymentDirectory, installDirectory);
            deploymentDirectory = null;

            ReportStatus("Создаю ярлыки и запись удаления…");
            string installedExe = Path.Combine(installDirectory, "YandexMusicLocal.exe");
            var shortcutWarnings = new List<string>();
            if (_desktopShortcut.Checked)
            {
                try { Program.CreateShortcut(Program.DesktopShortcutPath, installedExe, "Локальный музыкальный плеер Music Local"); }
                catch (Exception exception) { shortcutWarnings.Add("Рабочий стол: " + exception.Message); }
            }
            if (_startMenuShortcut.Checked)
            {
                try { Program.CreateShortcut(Program.StartMenuShortcutPath, installedExe, "Локальный музыкальный плеер Music Local"); }
                catch (Exception exception) { shortcutWarnings.Add("Меню «Пуск»: " + exception.Message); }
            }

            try { Program.RegisterInstallation(installDirectory); }
            catch (Exception exception) { shortcutWarnings.Add("Запись удаления Windows: " + exception.Message); }

            _progress.Style = ProgressBarStyle.Blocks;
            _progress.Value = 100;
            LunarAtmosphere.Stop(this);
            ReportStatus("Установка Music Local завершена.");
            string detail = (Program.IsPreviewBuild ? "Тестовая сборка Music Local установлена." : "Music Local установлена.") +
                "\n\nПапка: " + installDirectory +
                "\nДеинсталлятор: " + Path.Combine(installDirectory, "Uninstall.exe") +
                (userDataBackupDirectory is null
                    ? "\n\nПользовательские настройки и история сохранены."
                    : "\n\nРезервная копия настроек и истории: " + userDataBackupDirectory) +
                (backupDirectory is null ? "" : "\n\nПредыдущие файлы программы: " + backupDirectory) +
                "\n\nМузыкальная папка не перемещалась и не изменялась.";
            if (shortcutWarnings.Count > 0)
                detail += "\n\nПредупреждения:\n" + string.Join("\n", shortcutWarnings);
            bool launch = _launchAfterInstall.Checked &&
                MessageBox.Show(detail + "\n\nЗапустить Music Local сейчас?", "Установка завершена",
                    MessageBoxButtons.YesNo, MessageBoxIcon.Information) == DialogResult.Yes;

            Close();
            if (launch)
            {
                Process.Start(new ProcessStartInfo(installedExe)
                {
                    UseShellExecute = true,
                    WorkingDirectory = installDirectory
                });
            }
            else if (!_launchAfterInstall.Checked)
            {
                MessageBox.Show(detail, "Установка завершена", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
        }
        catch (Exception exception)
        {
            string recoveryNote = userDataBackupDirectory is null ? "" :
                "\n\nРезервная копия профиля: " + userDataBackupDirectory;
            _progress.Style = ProgressBarStyle.Blocks;
            _progress.MarqueeAnimationSpeed = 0;
            _progress.Value = 0;
            ReportStatus("Установка не завершена.");
            MessageBox.Show(exception.Message + recoveryNote, "Ошибка установки Music Local",
                MessageBoxButtons.OK, MessageBoxIcon.Error);
            _installButton.Enabled = true;
        }
        finally
        {
            try { if (deploymentDirectory is not null && Directory.Exists(deploymentDirectory)) Directory.Delete(deploymentDirectory, true); } catch { }
            try { if (zipPath is not null) File.Delete(zipPath); } catch { }
        }
    }
}
