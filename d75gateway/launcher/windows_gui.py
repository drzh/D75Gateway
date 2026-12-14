"""Small native Tk launcher. All detailed configuration stays in the Web UI."""
import logging
import os
import queue
import subprocess
import sys
import threading
import webbrowser
import time
import tkinter as tk
from tkinter import ttk, messagebox

from d75gateway import __version__
from d75gateway.managed_app import application, open_dashboard
from d75gateway.resource_setup import DEFAULT_DATA_DIR
from d75gateway.launcher.windows_preferences import autostart_enabled, set_autostart, check_version, RELEASE_PAGE


def demo_command():
    # An independent process with an ephemeral loopback port and no real config.
    entry = [sys.executable] if getattr(sys, 'frozen', False) else [sys.executable, '-m', 'd75gateway.launcher.windowed_entry']
    return entry + ['--demo', '--port', '0', '--demo-profile', 'qso']


class Launcher:
    def __init__(self, root, controller, url, token):
        self.root, self.controller, self.url, self.token = root, controller, url, token
        self.events = queue.Queue()
        self.tray = None
        self.exiting = False
        self.log_window = self.log_text = None
        self.last_log = ''
        self.local_notice = ''
        self.task_id = None
        self.update_busy = False
        self.demo_process = None
        root.title('D75Gateway ' + __version__)
        root.geometry('560x630')
        root.minsize(490, 565)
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
        ttk.Button(outer, text='Demo Mode / 离线演示', command=lambda: self.act('demo')).pack(fill='x', pady=(0, 7))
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
        preferences = ttk.Frame(outer); preferences.pack(fill='x', pady=(8,0))
        try:
            enabled = autostart_enabled()
        except (OSError, ValueError):
            enabled = False
        self.auto_start = tk.BooleanVar(value=enabled)
        ttk.Checkbutton(preferences, text='Start with Windows (minimized)', variable=self.auto_start,
                        command=self.toggle_autostart).pack(anchor='w')
        ttk.Button(preferences, text='Open Data Folder', command=lambda: self.act('data')).pack(side='left')
        self.update_btn = ttk.Button(preferences, text='Check for Updates', command=lambda: self.act('updates'))
        self.update_btn.pack(side='right')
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

    def toggle_autostart(self):
        try:
            set_autostart(self.auto_start.get())
            self.local_notice = 'Windows login startup preference saved.'
            self.task_id = None
        except (OSError, ValueError) as exc:
            self.auto_start.set(not self.auto_start.get())
            self.local_notice = str(exc)
            self.task_id = None

    def check_updates(self):
        try:
            tag, available = check_version(__version__)
            self.events.put(('update_result', tag, available))
        except Exception as exc:
            self.events.put(('update_error', str(exc)[:300]))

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
            elif name == 'demo':
                if self.demo_process and self.demo_process.poll() is None:
                    self.local_notice = 'Demo window is already open.'
                else:
                    self.demo_process = subprocess.Popen(demo_command())
                    self.local_notice = 'Independent offline demo launched.'
            elif name == 'start':
                if not self.controller.configuration()['configured']:
                    self.act('dashboard')
                else:
                    self.task_id = self.controller.start()['task_id']
            elif name == 'stop':
                self.task_id = self.controller.stop()['task_id']
            elif name == 'data':
                os.startfile(str(self.controller.data))
            elif name == 'updates':
                if not self.update_busy:
                    self.update_busy = True
                    self.update_btn.configure(state='disabled')
                    threading.Thread(target=self.check_updates, daemon=True, name='release-check').start()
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
            if isinstance(name, tuple):
                self.update_busy = False; self.update_btn.configure(state='normal')
                if name[0] == 'update_result':
                    if name[2]:
                        if messagebox.askyesno('Update available', name[1] + ' is available. Open the official releases page?', parent=self.root):
                            webbrowser.open(RELEASE_PAGE)
                    else:
                        messagebox.showinfo('D75Gateway', 'You are using the latest published stable release.', parent=self.root)
                else:
                    messagebox.showerror('Update check failed', name[1], parent=self.root)
            else:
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
        task = next((x for x in s.get('tasks', []) if x['id'] == self.task_id), None)
        feedback = (task['action'].title() + ': ' + task['state'] + (' - ' + task['detail'] if task['detail'] else '')) if task else ''
        self.error.set(m['error'] or m['config_error'] or self.local_notice or feedback)
        if self.tray and self.tray.ready.is_set():
            self.tray.set_status('D75Gateway - ' + (s.get('target') or phase) + ' - ' + s['activity'].upper())
        self.start_btn.configure(state='normal' if phase=='stopped' else 'disabled')
        self.stop_btn.configure(state='normal' if phase in ('starting','running') else 'disabled')
        self.hide_btn.configure(state='normal' if self.tray and self.tray.ready.is_set() else 'disabled')
        if self.log_window and self.log_window.winfo_exists():
            value = '\n'.join(time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(x['time'])) + ' [' + x.get('level','INFO') + '] ' + x['message'] for x in s['logs'])
            if value != self.last_log:
                self.log_text.configure(state='normal'); self.log_text.delete('1.0','end'); self.log_text.insert('end',value); self.log_text.see('end'); self.log_text.configure(state='disabled'); self.last_log = value
        self.root.after(500, self.refresh)


def run_gui(setup=False, data=DEFAULT_DATA_DIR, minimized=False):
    if os.name == 'nt':
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except (OSError, AttributeError):
            pass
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
            elif minimized:
                def hide_when_ready():
                    if app.tray and app.tray.ready.is_set(): root.withdraw()
                    else: root.iconify()
                root.after(1200, hide_when_ready)
            root.mainloop()
            if app.tray and app.tray.thread.is_alive():
                app.tray.close()
    except (OSError, ValueError, RuntimeError) as exc:
        messagebox.showerror('D75Gateway', 'Unable to start the local management application. Another instance may be running or port 8765 may be in use.\n\n' + str(exc), parent=root)
        try: root.destroy()
        except tk.TclError: pass
        return 1
    return 0
