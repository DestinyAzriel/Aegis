# Launch AegisRecover Flutter Desktop UI directly on the user's interactive desktop (WinSta0\Default)
$code = @'
using System;
using System.Runtime.InteropServices;

public class AppHost {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public struct STARTUPINFO {
        public Int32 cb;
        public string lpReserved;
        public string lpDesktop;
        public string lpTitle;
        public Int32 dwX;
        public Int32 dwY;
        public Int32 dwXSize;
        public Int32 dwYSize;
        public Int32 dwXCountChars;
        public Int32 dwYCountChars;
        public Int32 dwFillAttribute;
        public Int32 dwFlags;
        public Int16 wShowWindow;
        public Int16 cbReserved2;
        public IntPtr lpReserved2;
        public IntPtr hStdInput;
        public IntPtr hStdOutput;
        public IntPtr hStdError;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct PROCESS_INFORMATION {
        public IntPtr hProcess;
        public IntPtr hThread;
        public Int32 dwProcessId;
        public Int32 dwThreadId;
    }

    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    public static extern bool CreateProcess(
        string lpApplicationName,
        string lpCommandLine,
        IntPtr lpProcessAttributes,
        IntPtr lpThreadAttributes,
        bool bInheritHandles,
        uint dwCreationFlags,
        IntPtr lpEnvironment,
        string lpCurrentDirectory,
        ref STARTUPINFO lpStartupInfo,
        out PROCESS_INFORMATION lpProcessInformation);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern uint WaitForSingleObject(IntPtr hHandle, uint dwMilliseconds);

    public static void Run(string exe, string dir) {
        STARTUPINFO si = new STARTUPINFO();
        si.cb = Marshal.SizeOf(si);
        si.lpDesktop = @"WinSta0\Default";
        si.dwFlags = 1;
        si.wShowWindow = 5;
        PROCESS_INFORMATION pi = new PROCESS_INFORMATION();

        bool ok = CreateProcess(null, "\"" + exe + "\"", IntPtr.Zero, IntPtr.Zero, false, 0, IntPtr.Zero, dir, ref si, out pi);
        if (!ok) {
            Console.WriteLine("CreateProcess failed: " + Marshal.GetLastWin32Error());
            return;
        }
        Console.WriteLine("Aegis Recover GUI active on WinSta0\\Default (PID: " + pi.dwProcessId + ")");
        WaitForSingleObject(pi.hProcess, 0xFFFFFFFF);
        Console.WriteLine("Aegis Recover GUI closed.");
    }
}
'@
Add-Type -TypeDefinition $code
$releaseExe = "D:\Aegis Al first data recovery system\aegis_forensic_desktop\build\windows\x64\runner\Release\aegis_forensic_desktop.exe"
$debugExe = "D:\Aegis Al first data recovery system\aegis_forensic_desktop\build\windows\x64\runner\Debug\aegis_forensic_desktop.exe"
$exe = if (Test-Path $releaseExe) { $releaseExe } else { $debugExe }
$dir = "D:\Aegis Al first data recovery system\aegis_forensic_desktop"
[AppHost]::Run($exe, $dir)
