from pathlib import Path
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageOps

from app_paths import get_asset_path

try:
    import windnd
except Exception:
    windnd = None

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except Exception:
    DND_FILES = None
    TkinterDnD = None

WINDND_SAFE = windnd is not None and sys.version_info < (3, 14)
TKDND_SAFE = TkinterDnD is not None


if TKDND_SAFE:
    class DnDCompatibleCTk(TkinterDnD.DnDWrapper, ctk.CTk):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.TkdndVersion = TkinterDnD._require(self)
else:
    class DnDCompatibleCTk(ctk.CTk):
        pass


class ImageConverterApp(ctk.CTkFrame):
    SUPPORTED_INPUT_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tiff", ".ico"}
    DEFAULT_OUTPUT_DIR = str(Path.home() / "ImagensConvertidas")
    OUTPUT_FORMATS = {
        "PNG": ("png", "PNG"),
        "JPG": ("jpg", "JPEG"),
        "WEBP": ("webp", "WEBP"),
        "BMP": ("bmp", "BMP"),
        "TIFF": ("tiff", "TIFF"),
        "ICO": ("ico", "ICO"),
    }

    def __init__(self, master):
        super().__init__(master)
        self.loaded_files = []
        self._file_rows = []
        self.output_format_var = tk.StringVar(value="PNG")
        self.output_folder_var = tk.StringVar(value=self.DEFAULT_OUTPUT_DIR)

        self._build_interface()

    def _build_interface(self):
        self.pack(fill="both", expand=True, padx=16, pady=16)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ── DROP ZONE CARD ─────────────────────────────────────────────
        drop_card = ctk.CTkFrame(self, corner_radius=12)
        drop_card.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        drop_card.grid_columnconfigure(0, weight=1)

        self.drop_canvas = tk.Canvas(drop_card, height=190, highlightthickness=0)
        self.drop_canvas.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 10))
        self.drop_canvas.bind("<Configure>", self._draw_drop_zone)
        self.drop_canvas.bind("<Button-1>", lambda _: self._select_files())

        status_row = ctk.CTkFrame(drop_card, fg_color="transparent")
        status_row.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 12))

        self.files_count_label = ctk.CTkLabel(
            status_row, text="Arquivos carregados: 0", font=("Arial", 13, "bold")
        )
        self.files_count_label.pack(side="left")

        self.format_status_label = ctk.CTkLabel(
            status_row, text="Formato selecionado: PNG", font=("Arial", 12), text_color="gray"
        )
        self.format_status_label.pack(side="left", padx=(16, 0))

        # ── MIDDLE AREA ────────────────────────────────────────────────
        middle = ctk.CTkFrame(self, corner_radius=12)
        middle.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        middle.grid_columnconfigure(0, weight=2)
        middle.grid_columnconfigure(1, weight=3)
        middle.grid_rowconfigure(0, weight=1)

        self.files_frame = ctk.CTkScrollableFrame(middle, fg_color="transparent")
        self.files_frame.grid(row=0, column=0, sticky="nsew", padx=(12, 4), pady=12)
        self.files_frame.grid_columnconfigure(0, weight=1)

        controls = ctk.CTkFrame(middle, fg_color="transparent")
        controls.grid(row=0, column=1, sticky="nsew", padx=(4, 12), pady=12)
        controls.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(controls, text="Formato de saída:", font=("Arial", 13, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )
        self.format_menu = ctk.CTkOptionMenu(
            controls,
            variable=self.output_format_var,
            values=list(self.OUTPUT_FORMATS.keys()),
            command=self._on_format_changed,
            height=38,
        )
        self.format_menu.grid(row=1, column=0, sticky="ew", pady=(0, 12))

        ctk.CTkLabel(controls, text="Pasta de saída:", font=("Arial", 13, "bold")).grid(
            row=2, column=0, sticky="w", pady=(0, 6)
        )
        folder_row = ctk.CTkFrame(controls, fg_color="transparent")
        folder_row.grid(row=3, column=0, sticky="ew", pady=(0, 16))
        folder_row.grid_columnconfigure(0, weight=1)

        self.output_path_label = ctk.CTkLabel(
            folder_row,
            textvariable=self.output_folder_var,
            anchor="w",
            justify="left",
            wraplength=360,
        )
        self.output_path_label.grid(row=0, column=0, sticky="ew")

        ctk.CTkButton(
            folder_row, text="Selecionar pasta", width=140, command=self._select_output_folder
        ).grid(row=0, column=1, padx=(10, 0))

        action_row = ctk.CTkFrame(controls, fg_color="transparent")
        action_row.grid(row=4, column=0, sticky="ew")
        action_row.grid_columnconfigure(0, weight=1)

        self.convert_button = ctk.CTkButton(
            action_row,
            text="⚡ Converter Imagens",
            height=48,
            font=("Arial", 16, "bold"),
            command=self._convert_images,
        )
        self.convert_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.clear_button = ctk.CTkButton(
            action_row,
            text="Limpar",
            width=110,
            height=48,
            fg_color="#6B7280",
            hover_color="#4B5563",
            command=self._reset_screen,
        )
        self.clear_button.grid(row=0, column=1, sticky="e")

        # ── PROGRESS CARD ──────────────────────────────────────────────
        progress_card = ctk.CTkFrame(self, corner_radius=12)
        progress_card.grid(row=2, column=0, sticky="ew")
        progress_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            progress_card, text="Progresso da conversão", font=("Arial", 13, "bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(12, 6))

        self.progress_bar = ctk.CTkProgressBar(progress_card, height=18)
        self.progress_bar.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 4))
        self.progress_bar.set(0)

        self.progress_pct_label = ctk.CTkLabel(progress_card, text="0%", font=("Arial", 12, "bold"))
        self.progress_pct_label.grid(row=1, column=1, padx=(6, 16))

        self.converting_label = ctk.CTkLabel(
            progress_card, text="Convertendo: ---", font=("Arial", 12), text_color="gray"
        )
        self.converting_label.grid(row=2, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 12))

        self._setup_drag_and_drop()

    def _draw_drop_zone(self, _event=None):
        self.drop_canvas.update_idletasks()
        w = self.drop_canvas.winfo_width()
        h = self.drop_canvas.winfo_height()
        if w < 10 or h < 10:
            return

        mode = ctk.get_appearance_mode()
        bg = "#EFF6FF" if mode == "Light" else "#1E2B3C"
        border = "#93C5FD" if mode == "Light" else "#3B82F6"
        text_main = "#1E293B" if mode == "Light" else "#E2E8F0"
        text_sub = "#64748B" if mode == "Light" else "#94A3B8"
        mountain1 = "#94A3B8" if mode == "Light" else "#607DA0"
        mountain2 = "#7E99B5" if mode == "Light" else "#4D6A8F"
        icon_bg = "#CBD5E1" if mode == "Light" else "#3D5066"

        self.drop_canvas.configure(bg=bg)
        self.drop_canvas.delete("all")

        # Dashed border
        pad = 10
        self.drop_canvas.create_rectangle(
            pad, pad, w - pad, h - pad,
            outline=border, width=2, dash=(10, 5)
        )

        # Landscape icon
        cx = w // 2
        iw, ih = 72, 56
        ix, iy = cx - iw // 2, h // 2 - 62
        self.drop_canvas.create_rectangle(ix, iy, ix + iw, iy + ih, fill=icon_bg, outline="")
        m1 = [ix, iy + ih, ix + 20, iy + 26, ix + 36, iy + 40, ix + iw, iy + ih]
        self.drop_canvas.create_polygon(m1, fill=mountain1, outline="")
        m2 = [ix + 30, iy + ih, ix + 52, iy + 20, ix + iw, iy + 34, ix + iw, iy + ih]
        self.drop_canvas.create_polygon(m2, fill=mountain2, outline="")
        self.drop_canvas.create_oval(ix + iw - 22, iy + 7, ix + iw - 8, iy + 21, fill="#FCD34D", outline="")

        self.drop_canvas.create_text(
            cx, h // 2 + 14,
            text="Arraste imagens aqui",
            font=("Arial", 15, "bold"),
            fill=text_main,
        )
        self.drop_canvas.create_text(
            cx, h // 2 + 40,
            text="ou clique para selecionar",
            font=("Arial", 11),
            fill=text_sub,
        )

    def _on_format_changed(self, value):
        self.format_status_label.configure(text=f"Formato selecionado: {value}")

    def _add_file_row(self, path_str):
        path = Path(path_str)
        row = ctk.CTkFrame(self.files_frame, corner_radius=6, height=44)
        row.pack(fill="x", pady=2)
        row.pack_propagate(False)
        row.grid_columnconfigure(1, weight=1)

        try:
            img = Image.open(path_str)
            img.thumbnail((32, 32))
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA")
            ctk_img = ctk.CTkImage(img, size=(32, 32))
            icon = ctk.CTkLabel(row, image=ctk_img, text="")
            icon._ctk_image = ctk_img
        except Exception:
            ext_colors = {
                ".jpg": "#E8A87C", ".jpeg": "#E8A87C",
                ".png": "#7EC8E3", ".webp": "#A8E6CF",
                ".bmp": "#FFD3B6", ".gif": "#FF8B94",
            }
            color = ext_colors.get(path.suffix.lower(), "#CBD5E1")
            icon = ctk.CTkFrame(row, width=32, height=32, fg_color=color, corner_radius=4)
        icon.grid(row=0, column=0, padx=(8, 6), pady=6)

        ctk.CTkLabel(row, text=path.name, anchor="w", font=("Arial", 12)).grid(
            row=0, column=1, sticky="ew", padx=(0, 8)
        )

        ctk.CTkButton(
            row,
            text="🗑",
            width=34,
            height=30,
            fg_color="#EF4444",
            hover_color="#DC2626",
            font=("Arial", 14, "bold"),
            command=lambda p=path_str: self._remove_file(p),
        ).grid(row=0, column=2, padx=(0, 8), pady=6)

        self._file_rows.append(row)

    def _remove_file(self, path_str):
        try:
            self.loaded_files.remove(path_str)
        except ValueError:
            return
        self._refresh_file_list()

    def _setup_drag_and_drop(self):
        if TKDND_SAFE:
            try:
                self.drop_canvas.drop_target_register(DND_FILES)
                self.drop_canvas.dnd_bind("<<Drop>>", self._on_tkdnd_drop)
                return
            except Exception:
                pass

        if WINDND_SAFE:
            try:
                windnd.hook_dropfiles(self.drop_canvas, func=self._on_drop_files)
                return
            except Exception:
                pass

    def _on_tkdnd_drop(self, event):
        try:
            files = list(self.tk.splitlist(event.data))
        except Exception:
            files = [event.data]
        self._add_files(files)
        return "break"

    def _on_drop_files(self, files):
        decoded_paths = []
        for item in files:
            if isinstance(item, bytes):
                try:
                    decoded_paths.append(item.decode("utf-8"))
                except Exception:
                    decoded_paths.append(item.decode("mbcs", errors="ignore"))
            else:
                decoded_paths.append(str(item))
        self._add_files(decoded_paths)

    def _select_files(self):
        filetypes = [
            (
                "Imagens",
                "*.jpg *.jpeg *.png *.bmp *.gif *.webp *.tiff *.ico",
            ),
            ("Todos os arquivos", "*.*"),
        ]
        selected = filedialog.askopenfilenames(title="Selecionar imagens", filetypes=filetypes)
        if selected:
            self._add_files(selected)

    def _add_files(self, paths):
        added = 0
        for path_str in paths:
            path = Path(path_str)
            if not path.exists() or path.suffix.lower() not in self.SUPPORTED_INPUT_EXTENSIONS:
                continue
            normalized = str(path)
            if normalized in self.loaded_files:
                continue
            self.loaded_files.append(normalized)
            added += 1

        if added:
            self._refresh_file_list()

    def _refresh_file_list(self):
        for row in self._file_rows:
            row.destroy()
        self._file_rows.clear()
        for p in self.loaded_files:
            self._add_file_row(p)
        count = len(self.loaded_files)
        self.files_count_label.configure(text=f"Arquivos carregados: {count}")
        self.format_status_label.configure(
            text=f"Formato selecionado: {self.output_format_var.get()}"
        )

    def _select_output_folder(self):
        selected = filedialog.askdirectory(title="Selecionar pasta de saida")
        if selected:
            self.output_folder_var.set(selected)

    def _reset_screen(self):
        self.loaded_files.clear()
        self._refresh_file_list()
        self.output_format_var.set("PNG")
        self.format_menu.set("PNG")
        self.output_folder_var.set(self.DEFAULT_OUTPUT_DIR)
        self.progress_bar.set(0)
        self.progress_pct_label.configure(text="0%")
        self.converting_label.configure(text="Convertendo: ---")
        self.convert_button.configure(state="normal", text="⚡ Converter Imagens")

    def _convert_images(self):
        if not self.loaded_files:
            messagebox.showwarning("Conversor de Imagens", "Selecione ou arraste imagens para converter.")
            return

        output_dir = Path(self.output_folder_var.get().strip())
        if not output_dir:
            messagebox.showwarning("Conversor de Imagens", "Selecione uma pasta de saida.")
            return

        output_dir.mkdir(parents=True, exist_ok=True)

        selected_format = self.output_format_var.get().upper()
        total = len(self.loaded_files)
        failed = 0

        self.convert_button.configure(state="disabled", text="Convertendo...")
        self.progress_bar.set(0)
        self.progress_pct_label.configure(text="0%")
        self.update_idletasks()

        for index, source_path in enumerate(self.loaded_files, start=1):
            self.converting_label.configure(text=f"Convertendo: {Path(source_path).name}")
            self.update_idletasks()
            try:
                self._convert_single_image(source_path, output_dir, selected_format)
            except Exception:
                failed += 1

            progress = index / total
            self.progress_bar.set(progress)
            self.progress_pct_label.configure(text=f"{int(progress * 100)}%")
            self.update_idletasks()

        self.convert_button.configure(state="normal", text="⚡ Converter Imagens")
        self.converting_label.configure(text="Convertendo: ---")

        if failed == total:
            messagebox.showerror(
                "Conversor de Imagens",
                "Nenhuma imagem foi convertida. Verifique os arquivos selecionados.",
            )
            return

        if failed > 0:
            messagebox.showinfo(
                "Conversor de Imagens",
                "Conversao concluida com sucesso. Alguns arquivos falharam e foram ignorados.",
            )
            return

        messagebox.showinfo("Conversor de Imagens", "Conversao concluida com sucesso")

    def _convert_single_image(self, source_path, output_dir, output_format):
        extension, pil_format = self.OUTPUT_FORMATS[output_format]
        source = Path(source_path)
        destination = output_dir / f"{source.stem}.{extension}"

        # Evita sobrescrever o proprio arquivo aberto, que pode causar corrupcao.
        try:
            if source.resolve() == destination.resolve():
                destination = output_dir / f"{source.stem}_convertido.{extension}"
        except Exception:
            pass

        with Image.open(source) as image:
            image = ImageOps.exif_transpose(image)

            if pil_format == "JPEG":
                if image.mode in {"RGBA", "LA"}:
                    background = Image.new("RGB", image.size, (255, 255, 255))
                    alpha = image.getchannel("A") if "A" in image.getbands() else None
                    background.paste(image.convert("RGBA"), mask=alpha)
                    image = background
                elif image.mode != "RGB":
                    image = image.convert("RGB")
            elif pil_format == "BMP" and image.mode not in {"RGB", "L"}:
                image = image.convert("RGB")
            elif pil_format == "ICO" and image.mode not in {"RGBA", "RGB"}:
                image = image.convert("RGBA")

            with tempfile.NamedTemporaryFile(delete=False, dir=output_dir, suffix=f".{extension}") as tmp:
                temp_path = Path(tmp.name)

            try:
                image.save(temp_path, format=pil_format)
                temp_path.replace(destination)
            finally:
                if temp_path.exists():
                    try:
                        temp_path.unlink()
                    except Exception:
                        pass

class MainWindow(DnDCompatibleCTk):

    def __init__(self, license_active=False):
        super().__init__()
        self.license_active = license_active

        self.title("Conversor de Imagens")
        self.maximize_window()
        self.set_app_icon()

        self.top_bar = ctk.CTkFrame(self, fg_color="transparent")
        self.top_bar.pack(fill="x", padx=10, pady=(8, 0))

        self.activation_label = ctk.CTkLabel(
            self.top_bar,
            text="✓  Licença ativa",
            font=("Arial", 12, "bold"),
            text_color="#16A34A",
        )
        self.activation_label.pack(side="right")

        self.main_area = ctk.CTkFrame(self)
        self.main_area.pack(fill="both", expand=True)

        self.update_license_status(self.license_active)
        self.show_converter()

    def clear(self):
        for widget in self.main_area.winfo_children():
            widget.destroy()

    def show_converter(self):
        self.clear()
        ImageConverterApp(self.main_area)

    def update_license_status(self, is_active):
        self.license_active = bool(is_active)
        if self.license_active:
            self.activation_label.pack(side="right")
        else:
            self.activation_label.pack_forget()

    def set_app_icon(self):
        icon_path = get_asset_path("icone.ico")
        if icon_path.exists():
            try:
                self.iconbitmap(str(icon_path))
            except Exception:
                pass

    def apply_screen_ratio_layout(self, width_ratio=0.7, height_ratio=0.88):
        self.update_idletasks()

        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()

        width = max(960, int(screen_width * width_ratio))
        height = max(680, int(screen_height * height_ratio))

        x = max(0, (screen_width - width) // 2)
        y = max(0, (screen_height - height) // 2)

        self.geometry(f"{width}x{height}+{x}+{y}")

    def maximize_window(self):
        self.apply_screen_ratio_layout(0.62, 0.76)
