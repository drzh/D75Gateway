"""Small native Tk launcher. All detailed configuration stays in the Web UI."""
import logging
import os
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

from d75gateway import __version__
from d75gateway.managed_app import application, open_dashboard
from d75gateway.resource_setup import DEFAULT_DATA_DIR


def hide_private_console():
    """Hide a double-click-created console, never a shared PowerShell terminal."""
    if os.name != 'nt':
        return
    try:
        import ctypes as c
        from ctypes import wintypes as w
        api = c.WinDLL('kernel32')
        api.GetConsoleWindow.restype = w.HWND
        api.GetConsoleProcessList.argtypes = (c.POINTER(w.DWORD), w.DWORD)
        api.GetConsoleProcessList.restype = w.DWORD
        processes = (w.DWORD * 8)()
        count = api.GetConsoleProcessList(processes, 8)
        # PyInstaller onefile has a parent bootloader process. Both processes
        # have this executable path; a PowerShell or cmd parent is not ours.
        if 0 < count <= 2:
            import sys
            api.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
            api.OpenProcess.restype = w.HANDLE
            api.CloseHandle.argtypes = (w.HANDLE,)
            api.QueryFullProcessImageNameW.argtypes = (w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD))
            api.QueryFullProcessImageNameW.restype = w.BOOL
            same = True
            for pid in processes[:count]:
                if pid == os.getpid():
                    continue
                handle = api.OpenProcess(0x1000, False, pid)
                if not handle:
                    same = False; break
                try:
                    size = w.DWORD(32768); value = c.create_unicode_buffer(size.value)
                    same = bool(api.QueryFullProcessImageNameW(handle, 0, value, c.byref(size))) and os.path.normcase(value.value) == os.path.normcase(sys.executable)
                finally:
                    api.CloseHandle(handle)
                if not same:
                    break
            hwnd = api.GetConsoleWindow()
            if same and hwnd:
                show = c.WinDLL('user32').ShowWindow
                show.argtypes = (w.HWND, c.c_int)
                show(hwnd, 0)
    except (OSError, AttributeError):
        pass


class Launcher:
    def __init__(self, root, controller, url, token):
        self.root, self.controller, self.url, self.token = root, controller, url, token
        self.events = queue.Queue()
        self.tray = None
        self.exiting = False
        self.log_window = self.log_text = None
        self.last_log = ''
        self.local_notice = ''
        root.title('D75Gateway ' + __version__)
        root.geometry('530x500')
        root.minsize(460, 450)
        outer = ttk.Frame(root, padding=20)
        outer.pack(fill='both', expand=True)
        ttk.Label(outer, text='D75Gateway', font=('Segoe UI', 24, 'bold')).pack(anchor='w')
        ttk.Label(outer, text='Kenwood TH-D75  |  Digital voice gateway').pack(anchor='w', pady=(0, 12))
        self.head = tk.StringVar(value='Starting local management...')
        ttk.Label(outer, textvariable=self.head, font=('Segoe UI', 13, 'bold')).pack(anchor='w', pady=(0, 8))
        ttk.Separator(outer).pack(fill='x', pady=(0, 10))
        grid = ttk.Frame(outer)
        grid.pack(fill='x')
        grid.columnconfigure(1, weight=1)
        self.values = {}
        for i, (key, label) in enumerate((('callsign','Callsign'), ('bluetooth','Bluetooth'), ('reflector','Reflector'), ('activity','Activity'), ('heard','Last heard'), ('uptime','Gateway uptime'), ('cpu','Process CPU'), ('memory','Process memory'))):
            ttk.Label(grid, text=label).grid(row=i, column=0, sticky='w', pady=4)
            value = self.values[key] = tk.StringVar(value='-')
            ttk.Label(grid, textvariable=value, anchor='e').grid(row=i, column=1, sticky='ew', pady=4)
        self.error = tk.StringVar()
        ttk.Label(outer, textvariable=self.error, wraplength=470, foreground='#b54708').pack(fill='x', pady=6)
        ttk.Button(outer, text='Open Web Dashboard / Settings', command=lambda: self.act('dashboard')).pack(fill='x', pady=(4, 7))
        row = ttk.Frame(outer); row.pack(fill='x')
        self.start_btn = ttk.Button(row, text='Start Gateway', command=lambda: self.act('start'))
        self.start_btn.pack(side='left', expand=True, fill='x', padx=(0,3))
        self.stop_btn = ttk.Button(row, text='Stop Gateway', command=lambda: self.act('stop'))
        self.stop_btn.pack(side='left', expand=True, fill='x', padx=3)
        ttk.Button(row, text='View Logs', command=lambda: self.act('logs')).pack(side='left', expand=True, fill='x', padx=(3,0))
        bottom = ttk.Frame(outer); bottom.pack(fill='x', pady=(10,0))
        ttk.Button(bottom, text='Copy access token', command=lambda: self.act('copy')).pack(side='left')
        self.hide_btn = ttk.Button(bottom, text='Hide to tray', command=lambda: self.act('hide'))
        self.hide_btn.pack(side='left', padx=5)
        ttk.Button(bottom, text='Exit', command=lambda: self.act('exit')).pack(side='right')
        try:
            from d75gateway.launcher.windows_tray import Tray
            self.tray = Tray(self.events)
        except Exception as exc:
            controller.logger.warning('Tray unavailable; closing the launcher will prompt for exit: %s', exc)
        root.protocol('WM_DELETE_WINDOW', self.on_close)
        self.refresh()

    @staticmethod
    def elapsed(n):
        n = max(0, int(n or 0))
        return '{:02d}:{:02d}:{:02d}'.format(n//3600, (n%3600)//60, n%60)

    def on_close(self):
        if self.exiting:
            return
        if self.tray and self.tray.ready.is_set():
            self.root.withdraw()
        elif messagebox.askyesno('Exit D75Gateway', 'Stop the gateway and exit?', parent=self.root):
            self.act('exit')

    def act(self, name):
        if self.exiting:
            return
        try:
            if name == 'show':
                self.root.deiconify(); self.root.lift()
            elif name == 'dashboard':
                cfg = self.controller.configuration()
                if not open_dashboard(self.controller, self.url, not cfg['configured']):
                    messagebox.showinfo('Open Dashboard', self.url + '\nUse Copy access token to sign in.', parent=self.root)
            elif name == 'start':
                if not self.controller.configuration()['configured']:
                    self.act('dashboard')
                else:
                    self.controller.start()
            elif name == 'stop':
                self.controller.stop()
            elif name == 'copy':
                self.root.clipboard_clear(); self.root.clipboard_append(self.token)
                self.local_notice = 'Private token copied. Do not share it.'
            elif name == 'logs':
                if self.log_window and self.log_window.winfo_exists():
                    self.log_window.deiconify(); self.log_window.lift(); return
                self.log_window = tk.Toplevel(self.root); self.log_window.title('D75Gateway logs')
                self.log_window.geometry('820x420')
                self.log_text = tk.Text(self.log_window, wrap='word', state='disabled', font=('Consolas', 10))
                scroll = ttk.Scrollbar(self.log_window, command=self.log_text.yview)
                self.log_text.configure(yscrollcommand=scroll.set)
                scroll.pack(side='right', fill='y'); self.log_text.pack(fill='both', expand=True)
                self.last_log = ''
            elif name == 'hide':
                if self.tray and self.tray.ready.is_set(): self.root.withdraw()
            elif name == 'exit':
                self.exiting = True
                self.root.deiconify()
                self.head.set('Stopping gateway and exiting...')
                self.controller.stop()
                self.poll_exit()
        except (ValueError, RuntimeError, OSError) as exc:
            self.local_notice = str(exc)

    def poll_exit(self):
        if self.controller.configuration()['phase'] != 'stopped':
            self.root.after(200, self.poll_exit); return
        if self.tray:
            self.tray.close()
        self.root.destroy()

    def refresh(self):
        if self.exiting:
            return
        for _ in range(20):
            try: name = self.events.get_nowait()
            except queue.Empty: break
            self.act(name)
            if self.exiting: return
        s = self.controller.status(); m = s['managed']; cfg = m['config']; sys = s.get('system', {})
        phase = m['phase']
        self.head.set(('Setup required' if not m['configured'] else 'Gateway ' + phase) + (' - radio connected' if s['bluetooth'] else ''))
        self.values['callsign'].set(cfg['callsign'] or '-')
        self.values['bluetooth'].set('Connected' if s['bluetooth'] else 'Disconnected')
        self.values['reflector'].set(s.get('target') or '-')
        self.values['activity'].set(s['activity'].upper())
        self.values['heard'].set(s['heard'][0]['callsign'] if s['heard'] else '-')
        self.values['uptime'].set(self.elapsed(s['uptime']))
        cpu, mem = sys.get('process_cpu_pct'), sys.get('process_memory')
        self.values['cpu'].set('{:.1f}%'.format(cpu) if cpu is not None else 'N/A')
        self.values['memory'].set('{:.1f} MiB'.format(mem/1048576) if mem is not None else 'N/A')
        self.error.set(m['error'] or m['config_error'] or self.local_notice)
        self.start_btn.configure(state='normal' if phase=='stopped' else 'disabled')
        self.stop_btn.configure(state='normal' if phase in ('starting','running') else 'disabled')
        self.hide_btn.configure(state='normal' if self.tray and self.tray.ready.is_set() else 'disabled')
        if self.log_window and self.log_window.winfo_exists():
            value = '\n'.join(time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(x['time'])) + ' [' + x.get('level','INFO') + '] ' + x['message'] for x in s['logs'])
            if value != self.last_log:
                self.log_text.configure(state='normal'); self.log_text.delete('1.0','end'); self.log_text.insert('end',value); self.log_text.see('end'); self.log_text.configure(state='disabled'); self.last_log = value
        self.root.after(500, self.refresh)


def run_gui(setup=False, data=DEFAULT_DATA_DIR):
    hide_private_console()
    root = tk.Tk(); root.withdraw()
    try:
        with application(data) as (controller, url, token):
            app = Launcher(root, controller, url, token)
            cfg = controller.configuration()
            root.deiconify()
            if cfg['configured'] and cfg['config']['auto_connect'] and not setup:
                controller.start()
            if setup or not cfg['configured']:
                root.after(100, lambda: open_dashboard(controller, url, True))
            root.mainloop()
            if app.tray and app.tray.thread.is_alive():
                app.tray.close()
    except (OSError, ValueError, RuntimeError) as exc:
        messagebox.showerror('D75Gateway', 'Unable to start the local management application. Another instance may be running or port 8765 may be in use.\n\n' + str(exc), parent=root)
        try: root.destroy()
        except tk.TclError: pass
        return 1
    return 0
