using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Threading;

// Isolated experiment only. Never attach an existing process to this job.
public static class JobPilot
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct STARTUPINFO {
        public int cb; public string reserved, desktop, title;
        public int x, y, xSize, ySize, xChars, yChars, fill, flags;
        public short showWindow, reserved2; public IntPtr reservedPtr, stdIn, stdOut, stdErr;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct STARTUPINFOEX { public STARTUPINFO startup; public IntPtr attributes; }
    [StructLayout(LayoutKind.Sequential)]
    struct SECURITY_ATTRIBUTES { public int length; public IntPtr descriptor; [MarshalAs(UnmanagedType.Bool)] public bool inherit; }
    [StructLayout(LayoutKind.Sequential)]
    struct PROCESS_INFORMATION { public IntPtr process, thread; public uint pid, tid; }
    [StructLayout(LayoutKind.Sequential)]
    struct BASIC_LIMIT {
        public long perProcessTime, perJobTime; public uint flags;
        public UIntPtr minWorkingSet, maxWorkingSet; public uint activeProcessLimit;
        public UIntPtr affinity; public uint priority, scheduling;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct IO_COUNTERS { public ulong readOp, writeOp, otherOp, readBytes, writeBytes, otherBytes; }
    [StructLayout(LayoutKind.Sequential)]
    struct EXTENDED_LIMIT {
        public BASIC_LIMIT basic; public IO_COUNTERS io;
        public UIntPtr processMemory, jobMemory, peakProcessMemory, peakJobMemory;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct ACCOUNTING {
        public long user, kernel, periodUser, periodKernel;
        public uint pageFaults, totalProcesses, activeProcesses, terminatedProcesses;
    }
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern IntPtr CreateJobObject(IntPtr attributes, string name);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool SetInformationJobObject(IntPtr job, int type, ref EXTENDED_LIMIT info, uint length);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool QueryInformationJobObject(IntPtr job, int type, out ACCOUNTING info, uint length, IntPtr returned);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool CreateProcess(string app, System.Text.StringBuilder command, IntPtr pa, IntPtr ta,
        bool inheritHandles, uint flags, IntPtr environment, string cwd, ref STARTUPINFO si, out PROCESS_INFORMATION pi);
    [DllImport("kernel32.dll", EntryPoint = "CreateProcessW", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool CreateProcessExtended(string app, System.Text.StringBuilder command, IntPtr pa, IntPtr ta,
        bool inheritHandles, uint flags, IntPtr environment, string cwd, ref STARTUPINFOEX si, out PROCESS_INFORMATION pi);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern IntPtr CreateFile(string path, uint access, uint share, ref SECURITY_ATTRIBUTES sa,
        uint creation, uint flags, IntPtr template);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool InitializeProcThreadAttributeList(IntPtr list, int count, int flags, ref IntPtr size);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool UpdateProcThreadAttribute(IntPtr list, uint flags, IntPtr attribute, IntPtr value,
        IntPtr size, IntPtr previous, IntPtr returnSize);
    [DllImport("kernel32.dll")] static extern void DeleteProcThreadAttributeList(IntPtr list);
    [DllImport("kernel32.dll", SetLastError = true)] static extern uint ResumeThread(IntPtr thread);
    [DllImport("kernel32.dll", SetLastError = true)] static extern uint WaitForSingleObject(IntPtr handle, uint ms);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool TerminateJobObject(IntPtr job, uint exitCode);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool TerminateProcess(IntPtr process, uint exitCode);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool GetExitCodeProcess(IntPtr process, out uint code);
    [DllImport("kernel32.dll", SetLastError = true)] static extern bool CloseHandle(IntPtr handle);

    static void Check(bool ok, string action) { if (!ok) throw new Win32Exception(Marshal.GetLastWin32Error(), action); }

    public static string Run(string exe, string commandLine, string cwd, uint timeoutMs)
    { return RunCore(exe, commandLine, cwd, timeoutMs, null, null); }

    public static string RunToFiles(string exe, string commandLine, string cwd, uint timeoutMs, string stdoutPath, string stderrPath)
    {
        if (String.IsNullOrEmpty(stdoutPath) || String.IsNullOrEmpty(stderrPath) ||
            String.Equals(System.IO.Path.GetFullPath(stdoutPath), System.IO.Path.GetFullPath(stderrPath), StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Distinct stdout and stderr paths are required");
        return RunCore(exe, commandLine, cwd, timeoutMs, stdoutPath, stderrPath);
    }

    static string RunCore(string exe, string commandLine, string cwd, uint timeoutMs, string stdoutPath, string stderrPath)
    {
        IntPtr job = IntPtr.Zero;
        IntPtr stdout = IntPtr.Zero, stderr = IntPtr.Zero, stdin = IntPtr.Zero;
        IntPtr attributes = IntPtr.Zero, handleList = IntPtr.Zero;
        bool attributesInitialized = false;
        PROCESS_INFORMATION pi = new PROCESS_INFORMATION();
        bool assigned = false;
        try {
            job = CreateJobObject(IntPtr.Zero, null);
            Check(job != IntPtr.Zero, "CreateJobObject");
            EXTENDED_LIMIT limits = new EXTENDED_LIMIT();
            limits.basic.flags = 0x00002000; // KILL_ON_JOB_CLOSE; no breakaway flags.
            Check(SetInformationJobObject(job, 9, ref limits, (uint)Marshal.SizeOf(typeof(EXTENDED_LIMIT))), "SetInformationJobObject");
            if (stdoutPath == null) {
                STARTUPINFO si = new STARTUPINFO(); si.cb = Marshal.SizeOf(typeof(STARTUPINFO));
                Check(CreateProcess(exe, new System.Text.StringBuilder(commandLine), IntPtr.Zero, IntPtr.Zero,
                    false, 0x00000004 | 0x08000000, IntPtr.Zero, cwd, ref si, out pi), "CreateProcess suspended");
            } else {
                SECURITY_ATTRIBUTES sa = new SECURITY_ATTRIBUTES();
                sa.length = Marshal.SizeOf(typeof(SECURITY_ATTRIBUTES)); sa.inherit = true;
                stdout = CreateFile(stdoutPath, 0x40000000, 1, ref sa, 1, 0x80, IntPtr.Zero);
                Check(stdout != new IntPtr(-1), "Create stdout exclusively");
                stderr = CreateFile(stderrPath, 0x40000000, 1, ref sa, 1, 0x80, IntPtr.Zero);
                Check(stderr != new IntPtr(-1), "Create stderr exclusively");
                stdin = CreateFile("NUL", 0x80000000, 3, ref sa, 3, 0x80, IntPtr.Zero);
                Check(stdin != new IntPtr(-1), "Open NUL stdin");
                IntPtr size = IntPtr.Zero;
                InitializeProcThreadAttributeList(IntPtr.Zero, 1, 0, ref size);
                Check(size != IntPtr.Zero, "Determine attribute list size");
                attributes = Marshal.AllocHGlobal(size);
                Check(InitializeProcThreadAttributeList(attributes, 1, 0, ref size), "Initialize attribute list");
                attributesInitialized = true;
                handleList = Marshal.AllocHGlobal(3 * IntPtr.Size);
                Marshal.WriteIntPtr(handleList, 0, stdin);
                Marshal.WriteIntPtr(handleList, IntPtr.Size, stdout);
                Marshal.WriteIntPtr(handleList, 2 * IntPtr.Size, stderr);
                Check(UpdateProcThreadAttribute(attributes, 0, new IntPtr(0x00020002), handleList,
                    new IntPtr(3 * IntPtr.Size), IntPtr.Zero, IntPtr.Zero), "Restrict inherited handles");
                STARTUPINFOEX si = new STARTUPINFOEX();
                si.startup.cb = Marshal.SizeOf(typeof(STARTUPINFOEX));
                si.startup.flags = 0x100; si.startup.stdIn = stdin; si.startup.stdOut = stdout; si.startup.stdErr = stderr;
                si.attributes = attributes;
                Check(CreateProcessExtended(exe, new System.Text.StringBuilder(commandLine), IntPtr.Zero, IntPtr.Zero,
                    true, 0x00000004 | 0x08000000 | 0x00080000, IntPtr.Zero, cwd, ref si, out pi), "CreateProcess suspended with logs");
            }
            Check(AssignProcessToJobObject(job, pi.process), "AssignProcessToJobObject");
            assigned = true;
            Check(ResumeThread(pi.thread) != 0xFFFFFFFF, "ResumeThread");
            uint wait = WaitForSingleObject(pi.process, timeoutMs);
            bool timedOut = wait == 0x00000102;
            if (wait != 0 && !timedOut) throw new Win32Exception(Marshal.GetLastWin32Error(), "WaitForSingleObject");
            if (timedOut) Check(TerminateJobObject(job, 99), "TerminateJobObject");
            // Even on normal parent exit, stop remaining job processes before reporting.
            else Check(TerminateJobObject(job, 0), "TerminateJobObject cleanup");
            ACCOUNTING accounting = new ACCOUNTING();
            for (int i = 0; i < 50; i++) {
                Check(QueryInformationJobObject(job, 1, out accounting, (uint)Marshal.SizeOf(typeof(ACCOUNTING)), IntPtr.Zero), "QueryInformationJobObject");
                if (accounting.activeProcesses == 0) break;
                Thread.Sleep(100);
            }
            uint code; Check(GetExitCodeProcess(pi.process, out code), "GetExitCodeProcess");
            return String.Format("timedOut={0};active={1};total={2};exit={3}", timedOut, accounting.activeProcesses, accounting.totalProcesses, code);
        } finally {
            // If assignment failed, the created process is still suspended and must be terminated directly.
            if (pi.process != IntPtr.Zero && !assigned) TerminateProcess(pi.process, 99);
            if (pi.thread != IntPtr.Zero) CloseHandle(pi.thread);
            if (pi.process != IntPtr.Zero) CloseHandle(pi.process);
            if (job != IntPtr.Zero) CloseHandle(job);
            if (attributesInitialized) DeleteProcThreadAttributeList(attributes);
            if (attributes != IntPtr.Zero) Marshal.FreeHGlobal(attributes);
            if (handleList != IntPtr.Zero) Marshal.FreeHGlobal(handleList);
            if (stdin != IntPtr.Zero && stdin != new IntPtr(-1)) CloseHandle(stdin);
            if (stdout != IntPtr.Zero && stdout != new IntPtr(-1)) CloseHandle(stdout);
            if (stderr != IntPtr.Zero && stderr != new IntPtr(-1)) CloseHandle(stderr);
        }
    }
}
