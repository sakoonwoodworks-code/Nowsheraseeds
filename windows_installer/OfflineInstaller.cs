using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;

namespace NowsheraSeedsOfflineSetup
{
    internal static class Program
    {
        [STAThread]
        private static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            if (args != null && args.Length > 0 &&
                (args[0].Equals("/uninstall", StringComparison.OrdinalIgnoreCase) ||
                 args[0].Equals("--uninstall", StringComparison.OrdinalIgnoreCase)))
            {
                RunUninstall();
                return;
            }

            Application.Run(new SetupForm());
        }

        private static void RunUninstall()
        {
            DialogResult confirm = MessageBox.Show(
                "Are you sure you want to uninstall Nowshera Seeds & Mian Traders ERP (Offline)?\n\nNote: Your saved database in AppData\\Local\\NowsheraSeedsERP\\data will be preserved unless you delete it manually.",
                "Uninstall Nowshera Seeds ERP",
                MessageBoxButtons.YesNo,
                MessageBoxIcon.Question
            );

            if (confirm != DialogResult.Yes)
                return;

            try
            {
                foreach (Process proc in Process.GetProcessesByName("NowsheraSeedsERP"))
                {
                    try { proc.Kill(); proc.WaitForExit(3000); } catch { }
                }

                string desktopShortcut = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
                    "Nowshera Seeds & Mian Traders ERP.lnk"
                );
                if (File.Exists(desktopShortcut))
                    File.Delete(desktopShortcut);

                string startMenuFolder = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                    "Nowshera Seeds ERP"
                );
                if (Directory.Exists(startMenuFolder))
                    Directory.Delete(startMenuFolder, true);

                Registry.CurrentUser.DeleteSubKeyTree(
                    @"Software\Microsoft\Windows\CurrentVersion\Uninstall\NowsheraSeedsERP",
                    false
                );

                string installRoot = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "NowsheraSeedsERP"
                );
                string appDir = Path.Combine(installRoot, "app");

                if (Directory.Exists(appDir))
                    Directory.Delete(appDir, true);

                string uninstallExe = Path.Combine(installRoot, "Uninstall.exe");
                if (File.Exists(uninstallExe))
                {
                    Process.Start(new ProcessStartInfo
                    {
                        FileName = "cmd.exe",
                        Arguments = string.Format("/c ping 127.0.0.1 -n 3 > nul & del /f /q \"{0}\"", uninstallExe),
                        WindowStyle = ProcessWindowStyle.Hidden,
                        CreateNoWindow = true
                    });
                }

                MessageBox.Show(
                    "Nowshera Seeds & Mian Traders ERP has been uninstalled.\nYour database backup remains in:\n" + Path.Combine(installRoot, "data"),
                    "Uninstall Complete",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Information
                );
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "Uninstall error: " + ex.Message,
                    "Uninstall Error",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
            }
        }
    }

    internal sealed class SetupForm : Form
    {
        private readonly TextBox _pathBox;
        private readonly CheckBox _desktopCheck;
        private readonly CheckBox _startMenuCheck;
        private readonly CheckBox _launchCheck;
        private readonly Button _installButton;
        private readonly Button _cancelButton;
        private readonly ProgressBar _progressBar;
        private readonly Label _statusLabel;

        public SetupForm()
        {
            Text = "Nowshera Seeds & Mian Traders ERP — Offline Setup";
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = true;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(540, 430);
            BackColor = Color.FromArgb(253, 251, 246);
            Font = new Font("Segoe UI", 9.5f);

            using (Stream iconStream = Assembly.GetExecutingAssembly().GetManifestResourceStream("icon.ico"))
            {
                if (iconStream != null)
                    Icon = new Icon(iconStream);
            }

            Panel header = new Panel
            {
                Dock = DockStyle.Top,
                Height = 98,
                BackColor = Color.FromArgb(10, 42, 32)
            };

            PictureBox logo = new PictureBox
            {
                Location = new Point(24, 21),
                Size = new Size(56, 56),
                SizeMode = PictureBoxSizeMode.Zoom,
                BackColor = Color.White,
                Padding = new Padding(4)
            };
            using (Stream pngStream = Assembly.GetExecutingAssembly().GetManifestResourceStream("icon.png"))
            {
                if (pngStream != null)
                    logo.Image = Image.FromStream(pngStream);
            }
            header.Controls.Add(logo);

            Label title = new Label
            {
                Text = "Nowshera Seeds & Mian Traders ERP",
                ForeColor = Color.White,
                Font = new Font("Segoe UI", 14.5f, FontStyle.Bold),
                Location = new Point(94, 21),
                AutoSize = true
            };
            header.Controls.Add(title);

            Label subtitle = new Label
            {
                Text = "Full Standalone Offline Localhost Setup (No Internet / No Python Needed)",
                ForeColor = Color.FromArgb(233, 189, 102),
                Font = new Font("Segoe UI", 8.8f, FontStyle.Bold),
                Location = new Point(96, 53),
                AutoSize = true
            };
            header.Controls.Add(subtitle);

            Controls.Add(header);

            Label intro = new Label
            {
                Text = "This installer sets up the complete Seed ERP and Mian Traders ERP system locally on this PC with its own built-in server and local database.",
                Location = new Point(24, 114),
                Size = new Size(492, 42),
                ForeColor = Color.FromArgb(47, 66, 57)
            };
            Controls.Add(intro);

            Label pathLabel = new Label
            {
                Text = "Installation Folder:",
                Location = new Point(24, 168),
                AutoSize = true,
                Font = new Font("Segoe UI", 9f, FontStyle.Bold),
                ForeColor = Color.FromArgb(17, 32, 26)
            };
            Controls.Add(pathLabel);

            string defaultDir = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "NowsheraSeedsERP"
            );

            _pathBox = new TextBox
            {
                Text = defaultDir,
                Location = new Point(24, 190),
                Size = new Size(402, 26)
            };
            Controls.Add(_pathBox);

            Button browseButton = new Button
            {
                Text = "Browse...",
                Location = new Point(434, 189),
                Size = new Size(82, 27),
                FlatStyle = FlatStyle.System
            };
            browseButton.Click += (s, e) =>
            {
                using (FolderBrowserDialog fbd = new FolderBrowserDialog())
                {
                    fbd.SelectedPath = _pathBox.Text;
                    if (fbd.ShowDialog() == DialogResult.OK)
                        _pathBox.Text = Path.Combine(fbd.SelectedPath, "NowsheraSeedsERP");
                }
            };
            Controls.Add(browseButton);

            _desktopCheck = new CheckBox
            {
                Text = "Create Desktop icon (Nowshera Seeds & Mian Traders ERP)",
                Checked = true,
                Location = new Point(24, 236),
                AutoSize = true,
                ForeColor = Color.FromArgb(17, 32, 26)
            };
            Controls.Add(_desktopCheck);

            _startMenuCheck = new CheckBox
            {
                Text = "Create Start Menu shortcuts",
                Checked = true,
                Location = new Point(24, 262),
                AutoSize = true,
                ForeColor = Color.FromArgb(17, 32, 26)
            };
            Controls.Add(_startMenuCheck);

            _launchCheck = new CheckBox
            {
                Text = "Launch Nowshera Seeds & Mian Traders ERP after installation",
                Checked = true,
                Location = new Point(24, 288),
                AutoSize = true,
                ForeColor = Color.FromArgb(17, 32, 26)
            };
            Controls.Add(_launchCheck);

            _statusLabel = new Label
            {
                Text = "Ready to install.",
                Location = new Point(24, 324),
                Size = new Size(492, 22),
                ForeColor = Color.FromArgb(95, 112, 104)
            };
            Controls.Add(_statusLabel);

            _progressBar = new ProgressBar
            {
                Location = new Point(24, 348),
                Size = new Size(492, 14),
                Style = ProgressBarStyle.Continuous,
                Minimum = 0,
                Maximum = 100
            };
            Controls.Add(_progressBar);

            _installButton = new Button
            {
                Text = "Install",
                Location = new Point(336, 380),
                Size = new Size(88, 32),
                BackColor = Color.FromArgb(23, 122, 88),
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat,
                Font = new Font("Segoe UI", 9.5f, FontStyle.Bold)
            };
            _installButton.FlatAppearance.BorderSize = 0;
            _installButton.Click += OnInstallClick;
            Controls.Add(_installButton);

            _cancelButton = new Button
            {
                Text = "Cancel",
                Location = new Point(432, 380),
                Size = new Size(84, 32),
                FlatStyle = FlatStyle.System
            };
            _cancelButton.Click += (s, e) => Close();
            Controls.Add(_cancelButton);

            AcceptButton = _installButton;
            CancelButton = _cancelButton;
        }

        private void OnInstallClick(object sender, EventArgs e)
        {
            string installRoot = (_pathBox.Text ?? string.Empty).Trim();
            if (string.IsNullOrEmpty(installRoot))
            {
                MessageBox.Show("Please select an installation folder.", "Invalid Folder", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            _installButton.Enabled = false;
            _cancelButton.Enabled = false;

            try
            {
                foreach (Process proc in Process.GetProcessesByName("NowsheraSeedsERP"))
                {
                    try { proc.Kill(); proc.WaitForExit(3000); } catch { }
                }

                string appDir = Path.Combine(installRoot, "app");
                Directory.CreateDirectory(installRoot);
                if (Directory.Exists(appDir))
                    Directory.Delete(appDir, true);
                Directory.CreateDirectory(appDir);

                _statusLabel.Text = "Extracting Nowshera Seeds & Mian Traders ERP...";
                _progressBar.Value = 10;
                Application.DoEvents();

                using (Stream zipStream = Assembly.GetExecutingAssembly().GetManifestResourceStream("NowsheraSeedsERP.zip"))
                {
                    if (zipStream == null)
                        throw new InvalidOperationException("Missing embedded archive NowsheraSeedsERP.zip");

                    using (ZipArchive archive = new ZipArchive(zipStream, ZipArchiveMode.Read))
                    {
                        int total = archive.Entries.Count;
                        int count = 0;
                        foreach (ZipArchiveEntry entry in archive.Entries)
                        {
                            string destPath = Path.GetFullPath(Path.Combine(appDir, entry.FullName));
                            if (!destPath.StartsWith(Path.GetFullPath(appDir), StringComparison.OrdinalIgnoreCase))
                                continue;

                            if (string.IsNullOrEmpty(entry.Name))
                            {
                                Directory.CreateDirectory(destPath);
                            }
                            else
                            {
                                Directory.CreateDirectory(Path.GetDirectoryName(destPath));
                                entry.ExtractToFile(destPath, true);
                            }

                            count++;
                            if (count % 50 == 0 || count == total)
                            {
                                int pct = 10 + (int)((count * 75.0) / Math.Max(1, total));
                                _progressBar.Value = Math.Min(85, pct);
                                _statusLabel.Text = string.Format("Installing files ({0}/{1})...", count, total);
                                Application.DoEvents();
                            }
                        }
                    }
                }

                string exePath = Path.Combine(appDir, "NowsheraSeedsERP.exe");
                string icoPath = Path.Combine(installRoot, "icon.ico");
                string uninstallPath = Path.Combine(installRoot, "Uninstall.exe");

                using (Stream icoStream = Assembly.GetExecutingAssembly().GetManifestResourceStream("icon.ico"))
                {
                    if (icoStream != null)
                    {
                        using (FileStream fs = new FileStream(icoPath, FileMode.Create, FileAccess.Write))
                        {
                            icoStream.CopyTo(fs);
                        }
                    }
                }

                string selfPath = Assembly.GetExecutingAssembly().Location;
                if (!string.Equals(selfPath, uninstallPath, StringComparison.OrdinalIgnoreCase))
                {
                    File.Copy(selfPath, uninstallPath, true);
                }

                _statusLabel.Text = "Creating Desktop and Start Menu shortcuts...";
                _progressBar.Value = 92;
                Application.DoEvents();

                if (_desktopCheck.Checked)
                {
                    string desktopLink = Path.Combine(
                        Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
                        "Nowshera Seeds & Mian Traders ERP.lnk"
                    );
                    CreateShortcut(desktopLink, exePath, "", appDir, icoPath, "Nowshera Seeds & Mian Traders ERP (Localhost)");
                }

                if (_startMenuCheck.Checked)
                {
                    string startMenuDir = Path.Combine(
                        Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                        "Nowshera Seeds ERP"
                    );
                    Directory.CreateDirectory(startMenuDir);
                    CreateShortcut(
                        Path.Combine(startMenuDir, "Nowshera Seeds & Mian Traders ERP.lnk"),
                        exePath, "", appDir, icoPath, "Nowshera Seeds & Mian Traders ERP (Localhost)"
                    );
                    CreateShortcut(
                        Path.Combine(startMenuDir, "Uninstall Nowshera Seeds ERP.lnk"),
                        uninstallPath, "/uninstall", installRoot, icoPath, "Uninstall Nowshera Seeds ERP"
                    );
                }

                RegisterUninstaller(installRoot, icoPath, uninstallPath);

                _progressBar.Value = 100;
                _statusLabel.Text = "Installation completed successfully!";
                Application.DoEvents();

                if (_launchCheck.Checked)
                {
                    Process.Start(new ProcessStartInfo
                    {
                        FileName = exePath,
                        WorkingDirectory = appDir,
                        UseShellExecute = true
                    });
                }

                MessageBox.Show(
                    "Nowshera Seeds & Mian Traders ERP has been installed!\n\nDefault Admin Login:\nUsername: admin\nPassword: admin123\n\nDouble-click the Desktop icon anytime to start.",
                    "Setup Complete",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Information
                );
                Close();
            }
            catch (Exception ex)
            {
                _installButton.Enabled = true;
                _cancelButton.Enabled = true;
                _statusLabel.Text = "Installation failed.";
                MessageBox.Show("Installation failed: " + ex.Message, "Setup Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        private static void CreateShortcut(string shortcutPath, string targetPath, string arguments, string workingDir, string iconPath, string description)
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            object shell = Activator.CreateInstance(shellType);
            object shortcut = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { shortcutPath });
            Type scType = shortcut.GetType();
            scType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, shortcut, new object[] { targetPath });
            if (!string.IsNullOrEmpty(arguments))
                scType.InvokeMember("Arguments", BindingFlags.SetProperty, null, shortcut, new object[] { arguments });
            scType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, shortcut, new object[] { workingDir });
            scType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, shortcut, new object[] { iconPath + ",0" });
            scType.InvokeMember("Description", BindingFlags.SetProperty, null, shortcut, new object[] { description });
            scType.InvokeMember("Save", BindingFlags.InvokeMethod, null, shortcut, null);
        }

        private static void RegisterUninstaller(string installRoot, string icoPath, string uninstallPath)
        {
            using (RegistryKey key = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\NowsheraSeedsERP"))
            {
                if (key == null) return;
                key.SetValue("DisplayName", "Nowshera Seeds & Mian Traders ERP");
                key.SetValue("DisplayVersion", "1.0.0");
                key.SetValue("Publisher", "Nowshera Seeds Corporation");
                key.SetValue("DisplayIcon", icoPath);
                key.SetValue("InstallLocation", installRoot);
                key.SetValue("UninstallString", "\"" + uninstallPath + "\" /uninstall");
                key.SetValue("NoModify", 1, RegistryValueKind.DWord);
                key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            }
        }
    }
}
