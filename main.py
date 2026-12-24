from __future__ import annotations

import logging
import tkinter as tk
from logging.handlers import RotatingFileHandler
from tkinter import messagebox, ttk

from browser_session import WhatsAppBrowserSession
from config import DEFAULT_END_DATE, DEFAULT_START_DATE, LOG_DIR, ensure_directories
from storage import export_csv


class CollectorApp:
	def __init__(self, root: tk.Tk) -> None:
		self.root = root
		self.session = WhatsAppBrowserSession()
		self.logger = logging.getLogger(__name__)
		self.group_name = tk.StringVar()
		self.start_date = tk.StringVar(value=DEFAULT_START_DATE)
		self.end_date = tk.StringVar(value=DEFAULT_END_DATE)
		self.status = tk.StringVar(value="Not connected")
		self._login_alert_shown = False
		self._auth_poll_id: str | None = None

		root.title("WhatsApp PDF Report Collector")
		root.geometry("1040x680")
		root.minsize(820, 560)
		self._build_ui()
		root.protocol("WM_DELETE_WINDOW", self._close)

	def _build_ui(self) -> None:
		style = ttk.Style(self.root)
		if "vista" in style.theme_names():
			style.theme_use("vista")

		container = ttk.Frame(self.root, padding=20)
		container.pack(fill="both", expand=True)
		container.columnconfigure(0, weight=1)
		container.rowconfigure(3, weight=1)

		ttk.Label(
			container,
			text="WhatsApp PDF Report Collector",
			font=("Segoe UI", 18, "bold"),
		).grid(row=0, column=0, sticky="w", pady=(0, 16))

		filters = ttk.LabelFrame(container, text="Collection criteria", padding=12)
		filters.grid(row=1, column=0, sticky="ew", pady=(0, 12))
		filters.columnconfigure(1, weight=1)
		filters.columnconfigure(3, weight=1)
		ttk.Label(filters, text="Group").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
		ttk.Entry(filters, textvariable=self.group_name).grid(
			row=0, column=1, sticky="ew", padx=(0, 18), pady=4
		)
		ttk.Label(filters, text="From (YYYY-MM-DD)").grid(row=0, column=2, sticky="w", padx=(0, 8), pady=4)
		ttk.Entry(filters, textvariable=self.start_date, width=14).grid(
			row=0, column=3, sticky="ew", padx=(0, 18), pady=4
		)
		ttk.Label(filters, text="To (YYYY-MM-DD)").grid(row=0, column=4, sticky="w", padx=(0, 8), pady=4)
		ttk.Entry(filters, textvariable=self.end_date, width=14).grid(row=0, column=5, sticky="ew", pady=4)

		controls = ttk.Frame(container)
		controls.grid(row=2, column=0, sticky="ew", pady=(0, 12))
		self.connect_button = ttk.Button(controls, text="Connect to WhatsApp", command=self._connect)
		self.connect_button.pack(side="left")
		self.disconnect_button = ttk.Button(
			controls, text="Close Browser", command=self._disconnect, state="disabled"
		)
		self.disconnect_button.pack(side="left", padx=(8, 18))
		self.scan_button = ttk.Button(controls, text="Scan Documents", state="disabled")
		self.scan_button.pack(side="left")
		self.select_all_button = ttk.Button(
			controls, text="Select All", command=self._select_all, state="disabled"
		)
		self.select_all_button.pack(side="left", padx=8)
		self.download_button = ttk.Button(
			controls, text="Download Selected", state="disabled"
		)
		self.download_button.pack(side="left")
		self.export_button = ttk.Button(controls, text="Export CSV", command=self._export_csv)
		self.export_button.pack(side="right")

		list_frame = ttk.Frame(container)
		list_frame.grid(row=3, column=0, sticky="nsew")
		list_frame.columnconfigure(0, weight=1)
		list_frame.rowconfigure(0, weight=1)
		columns = ("filename", "shared_date", "sender", "file_type")
		self.documents = ttk.Treeview(
			list_frame, columns=columns, show="headings", selectmode="extended"
		)
		for column, title, width in (
			("filename", "Filename", 390),
			("shared_date", "Shared date", 150),
			("sender", "Sender", 220),
			("file_type", "File type", 160),
		):
			self.documents.heading(column, text=title)
			self.documents.column(column, width=width, minwidth=80, anchor="w")
		scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.documents.yview)
		self.documents.configure(yscrollcommand=scrollbar.set)
		self.documents.grid(row=0, column=0, sticky="nsew")
		scrollbar.grid(row=0, column=1, sticky="ns")

		footer = ttk.Frame(container)
		footer.grid(row=4, column=0, sticky="ew", pady=(12, 0))
		footer.columnconfigure(0, weight=1)
		self.progress = ttk.Progressbar(footer, mode="determinate", maximum=100)
		self.progress.grid(row=0, column=0, sticky="ew", padx=(0, 14))
		ttk.Label(footer, textvariable=self.status).grid(row=0, column=1, sticky="e")
		ttk.Label(
			container,
			text="Document scanning is paused until the live WhatsApp documents view can be verified.",
			foreground="#665500",
		).grid(row=5, column=0, sticky="w", pady=(10, 0))

	def _connect(self) -> None:
		self.connect_button.configure(state="disabled")
		self.status.set("Opening dedicated Chrome profile...")
		self.root.update_idletasks()
		try:
			self.session.connect()
		except Exception as exc:
			self.logger.exception("Could not connect to WhatsApp Web")
			self.status.set("Connection failed")
			self.connect_button.configure(state="normal")
			messagebox.showerror("Connection failed", str(exc), parent=self.root)
			return
		self.status.set("WhatsApp opened; waiting for QR login")
		self._login_alert_shown = False
		self.connect_button.configure(state="disabled")
		self.disconnect_button.configure(state="normal")
		self._schedule_authentication_check()

	def _schedule_authentication_check(self) -> None:
		if self._auth_poll_id is None:
			self._auth_poll_id = self.root.after(1500, self._check_authentication)

	def _check_authentication(self) -> None:
		self._auth_poll_id = None
		if not self.session.connected:
			self.status.set("Browser closed")
			self.connect_button.configure(state="normal")
			self.disconnect_button.configure(state="disabled")
			self._login_alert_shown = False
			return

		if self.session.is_authenticated():
			self.status.set("Connected to WhatsApp")
			if not self._login_alert_shown:
				self._login_alert_shown = True
				messagebox.showinfo(
					"WhatsApp connected",
					"WhatsApp Web login was detected in the dedicated browser profile.",
					parent=self.root,
				)
		else:
			self.status.set("Waiting for WhatsApp QR login")
			self._login_alert_shown = False
		self._schedule_authentication_check()

	def _disconnect(self) -> None:
		if self._auth_poll_id is not None:
			self.root.after_cancel(self._auth_poll_id)
			self._auth_poll_id = None
		try:
			self.session.close()
		except Exception as exc:
			self.logger.exception("Could not close the browser session")
			messagebox.showerror("Close failed", str(exc), parent=self.root)
		self.disconnect_button.configure(state="disabled")
		self.connect_button.configure(state="normal")
		self._login_alert_shown = False
		self.status.set("Browser closed; local session remains on this computer")

	def _select_all(self) -> None:
		self.documents.selection_set(self.documents.get_children())

	def _export_csv(self) -> None:
		try:
			export_csv()
		except (OSError, ValueError) as exc:
			self.logger.exception("CSV export failed")
			messagebox.showerror("Export failed", str(exc), parent=self.root)
			return
		self.status.set("CSV exported to the local logs folder")

	def _close(self) -> None:
		if self._auth_poll_id is not None:
			self.root.after_cancel(self._auth_poll_id)
			self._auth_poll_id = None
		try:
			self.session.close()
		except Exception:
			self.logger.exception("Browser cleanup failed during application shutdown")
		self.root.destroy()


def main() -> None:
	ensure_directories()
	logging.basicConfig(
		level=logging.INFO,
		format="%(asctime)s %(levelname)s %(name)s: %(message)s",
		handlers=[RotatingFileHandler(LOG_DIR / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")],
	)
	root = tk.Tk()
	CollectorApp(root)
	root.mainloop()


if __name__ == "__main__":
	main()
