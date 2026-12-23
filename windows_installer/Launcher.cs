using System;
using System.Diagnostics;
using System.IO;
using Microsoft.Win32;

namespace NowsheraSeedsPortal
{
    internal static class Program
    {
        private const string PortalUrl = "https://nowsheraseeds.com/login/";

        [STAThread]
        private static void Main(string[] args)
        {
            string targetUrl = PortalUrl;
            if (args != null && args.Length > 0 && !string.IsNullOrWhiteSpace(args[0]))
            {
                if (args[0].StartsWith("http://", StringComparison.OrdinalIgnoreCase) ||
                    args[0].StartsWith("https://", StringComparison.OrdinalIgnoreCase))
                {
                    targetUrl = args[0];
                }
            }

            string localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string profileDir = Path.Combine(localAppData, "NowsheraSeedsPortal", "Profile");
            try
            {
                Directory.CreateDirectory(profileDir);
            }
            catch
            {
                // Ignore directory creation errors and fallback if needed
            }

            string browserPath = FindEdgePath() ?? FindChromePath();
            if (!string.IsNullOrEmpty(browserPath))
            {
                string arguments = string.Format(
                    "--app=\"{0}\" --user-data-dir=\"{1}\" --class=\"NowsheraSeedsPortal\" --window-size=1366,820 --no-first-run --no-default-browser-check",
                    targetUrl,
                    profileDir
                );

                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = browserPath,
                    Arguments = arguments,
                    UseShellExecute = false
                };
                Process.Start(psi);
                return;
            }

            // Fallback to default system browser
            Process.Start(new ProcessStartInfo
            {
                FileName = targetUrl,
                UseShellExecute = true
            });
        }

        private static string FindEdgePath()
        {
            string[] candidates = new string[]
            {
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), "Microsoft", "Edge", "Application", "msedge.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "Microsoft", "Edge", "Application", "msedge.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Microsoft", "Edge", "Application", "msedge.exe")
            };

            foreach (string path in candidates)
            {
                if (!string.IsNullOrEmpty(path) && File.Exists(path))
                    return path;
            }

            try
            {
                using (RegistryKey key = Registry.LocalMachine.OpenSubKey(@"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"))
                {
                    if (key != null)
                    {
                        string val = key.GetValue(null) as string;
                        if (!string.IsNullOrEmpty(val) && File.Exists(val))
                            return val;
                    }
                }
            }
            catch { }

            return null;
        }

        private static string FindChromePath()
        {
            string[] candidates = new string[]
            {
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "Google", "Chrome", "Application", "chrome.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), "Google", "Chrome", "Application", "chrome.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Google", "Chrome", "Application", "chrome.exe")
            };

            foreach (string path in candidates)
            {
                if (!string.IsNullOrEmpty(path) && File.Exists(path))
                    return path;
            }

            return null;
        }
    }
}
