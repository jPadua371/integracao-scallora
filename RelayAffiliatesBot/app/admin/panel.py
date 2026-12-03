from __future__ import annotations

import asyncio
import logging
import queue
import threading
import time
import tkinter as tk
from concurrent.futures import Future
from tkinter import messagebox, ttk
from typing import Any

from app.admin.auth import is_password_configured, save_admin_password, verify_admin_password
from app.admin.conversion_log import conversion_status_display
from app.admin.credentials import TelegramCredentialsStore, apply_telegram_credentials
from app.affiliates.marketplace_config import (
    MARKETPLACES,
    MarketplaceConfigStore,
    default_marketplace_config,
)
from app.config import Settings
from app.categories import NATIVE_CATEGORIES
from app.messaging.templates import OfferTemplate, TemplateStore
from app.core.pacing import PostingPaceConfig, PostingPaceStore
from app.links.catalog import identify_direct_product_marketplace, identify_marketplace, is_http_url
from app.links.product_keys import reference_key
from app.routing import RoutingConfig, RoutingConfigStore, format_route_lines, parse_route_lines
from app.storage.database import Database
from app.telegram.runtime import ReplaySummary, TelegramRuntime

logger = logging.getLogger(__name__)


class AdminPanel:
    """Painel desktop local; não inicia captura antes da configuração inicial."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.root = tk.Tk()
        self.root.title("RelayAffiliatesBot — Administração")
        self.root.geometry("940x690")
        self.root.minsize(780, 560)

        self.log_queue: queue.Queue[str] = queue.Queue()
        self.database = Database(settings.database_path)
        try:
            self.template_store = TemplateStore(settings.templates_path)
        except Exception as exc:
            logger.exception("Arquivo de templates inválido; será usado um catálogo padrão nesta sessão.")
            fallback_path = settings.templates_path.with_name("templates_recovered.json")
            self.template_store = TemplateStore(fallback_path)
            messagebox.showwarning(
                "Templates recuperados",
                f"Não foi possível ler os templates ({exc}). A configuração anterior foi preservada. "
                f"O programa iniciou com os templates nativos; revise {settings.templates_path}.",
                parent=self.root,
            )
        self.conversion_tree: ttk.Treeview | None = None
        self.sources_tab: ttk.Frame | None = None
        self.templates_tab: ttk.Frame | None = None
        self.dashboard_notebook: ttk.Notebook | None = None
        self._last_conversion_refresh = 0.0
        # O runtime não inicia antes da confirmação do modal de configuração Telegram.
        self.runtime: TelegramRuntime | None = None
        self.runtime_thread: threading.Thread | None = None
        self.replay_future: Future[ReplaySummary] | None = None
        self.auth_failures = 0
        self.status_var = tk.StringVar(value="AGUARDANDO CONFIGURAÇÃO — informe os dados antes de iniciar")
        self.replay_status_var = tk.StringVar(value="Nenhuma repescagem executada nesta sessão.")
        self.log_widget: tk.Text | None = None
        self.replay_button: ttk.Button | None = None
        self.stop_button: ttk.Button | None = None
        self.details_var = tk.StringVar(value="Carregando regras de roteamento...")
        self._restart_attempts = 0
        self.auth_dialog: tk.Toplevel | None = None
        self.auth_dialog_kind: str | None = None
        self.auth_feedback_var: tk.StringVar | None = None
        self._auth_feedback_text = ""

        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._show_authentication()
        self.root.after(200, self._poll_runtime)

    def run(self) -> None:
        self.root.mainloop()

    def _runtime_worker(self) -> None:
        if self.runtime is None:
            return
        try:
            asyncio.run(self.runtime.run())
        except Exception as exc:
            logger.exception("O runtime Telegram foi encerrado com erro.")
            self.log_queue.put(f"ERRO FATAL NO TELEGRAM: {type(exc).__name__}: {exc}")

    def _clear_root(self) -> None:
        for child in self.root.winfo_children():
            child.destroy()

    def _show_authentication(self) -> None:
        self._clear_root()
        outer = ttk.Frame(self.root, padding=36)
        outer.pack(expand=True, fill="both")
        card = ttk.Frame(outer, padding=28, relief="groove")
        card.place(relx=0.5, rely=0.5, anchor="center", width=470)

        ttk.Label(card, text="RelayAffiliatesBot", font=("Segoe UI", 21, "bold")).pack(anchor="w")
        ttk.Label(card, text="Área administrativa protegida", font=("Segoe UI", 10)).pack(
            anchor="w", pady=(3, 22)
        )

        if is_password_configured(self.settings.admin_password_path):
            ttk.Label(card, text="Senha do administrador").pack(anchor="w")
            password_var = tk.StringVar()
            entry = ttk.Entry(card, textvariable=password_var, show="•", width=42)
            entry.pack(fill="x", pady=(6, 12))
            entry.focus_set()

            def authenticate(_event: Any = None) -> None:
                if verify_admin_password(password_var.get(), self.settings.admin_password_path):
                    self.auth_failures = 0
                    self._open_connection_setup()
                    return
                self.auth_failures += 1
                password_var.set("")
                if self.auth_failures >= 5:
                    messagebox.showerror(
                        "Acesso bloqueado",
                        "Foram realizadas cinco tentativas inválidas. Feche e abra o painel novamente.",
                    )
                    self.root.destroy()
                    return
                messagebox.showerror("Acesso negado", "Senha administrativa incorreta.")
                entry.focus_set()

            ttk.Button(card, text="Entrar", command=authenticate).pack(fill="x")
            entry.bind("<Return>", authenticate)
        else:
            ttk.Label(
                card,
                text="Primeiro acesso: crie uma senha administrativa com pelo menos 12 caracteres.",
                wraplength=400,
            ).pack(anchor="w", pady=(0, 14))
            password_var = tk.StringVar()
            confirm_var = tk.StringVar()
            ttk.Label(card, text="Nova senha").pack(anchor="w")
            password_entry = ttk.Entry(card, textvariable=password_var, show="•")
            password_entry.pack(fill="x", pady=(5, 10))
            ttk.Label(card, text="Confirme a senha").pack(anchor="w")
            confirm_entry = ttk.Entry(card, textvariable=confirm_var, show="•")
            confirm_entry.pack(fill="x", pady=(5, 12))
            password_entry.focus_set()

            def create_password() -> None:
                password = password_var.get()
                if len(password) < 12:
                    messagebox.showwarning("Senha fraca", "Use pelo menos 12 caracteres.")
                    return
                if password != confirm_var.get():
                    messagebox.showwarning("Confirmação", "As senhas não conferem.")
                    return
                try:
                    save_admin_password(password, self.settings.admin_password_path)
                except OSError as exc:
                    messagebox.showerror("Falha", f"Não foi possível salvar a senha: {exc}")
                    return
                messagebox.showinfo("Administrador criado", "Senha administrativa salva localmente.")
                self._open_connection_setup()

            ttk.Button(card, text="Criar acesso administrativo", command=create_password).pack(fill="x")
            confirm_entry.bind("<Return>", lambda _event: create_password())

        ttk.Label(
            card,
            text="O monitoramento do Telegram inicia automaticamente enquanto esta tela está aberta.",
            wraplength=400,
            foreground="#555555",
        ).pack(anchor="w", pady=(18, 0))

    def _open_connection_setup(self) -> None:
        """Solicita os parâmetros essenciais antes de iniciar qualquer leitura."""
        credential_store = TelegramCredentialsStore(self.settings.telegram_credentials_path)
        routing_store = RoutingConfigStore(self.settings.routing_config_path)
        marketplace_store = MarketplaceConfigStore(self.settings.affiliate_config_path, self.settings)
        try:
            credential_values = credential_store.load(self.settings)
            route_values = routing_store.load(self.settings)
        except Exception as exc:
            messagebox.showerror(
                "Configuração local inválida",
                f"Não foi possível carregar a configuração existente: {exc}. Corrija ou faça backup do arquivo indicado e tente novamente.",
                parent=self.root,
            )
            return

        try:
            marketplace_values = marketplace_store.load()
        except Exception as exc:
            config_path = self.settings.affiliate_config_path
            backup_path = config_path.with_name(
                f"{config_path.stem}.corrompido-{time.time_ns()}{config_path.suffix}.bak"
            )
            try:
                if config_path.exists():
                    config_path.replace(backup_path)
                marketplace_values = default_marketplace_config(self.settings)
                messagebox.showwarning(
                    "Configuração de marketplaces recuperada",
                    f"O arquivo de marketplaces estava inválido ({exc}). Uma cópia foi preservada em {backup_path.name}. "
                    "As estratégias podem ser revisadas na aba Marketplaces e afiliados.",
                    parent=self.root,
                )
            except OSError as backup_error:
                messagebox.showerror(
                    "Configuração de marketplaces",
                    f"Não foi possível preservar o arquivo inválido: {exc}\n{backup_error}",
                    parent=self.root,
                )
                return

        dialog = tk.Toplevel(self.root)
        dialog.title("Configuração inicial — Telegram e captura")
        dialog.geometry("940x770")
        dialog.minsize(820, 680)
        dialog.resizable(True, True)
        dialog.transient(self.root)
        dialog.grab_set()

        outer = ttk.Frame(dialog, padding=18)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Configuração antes da captação", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(
            outer,
            text=(
                "Preencha ou confirme os dados abaixo. O Telegram só será conectado e as mensagens só serão lidas "
                "depois de clicar em ‘Salvar e iniciar captação’. As configurações ficam em arquivos locais dentro de data/."
            ),
            wraplength=880,
        ).pack(anchor="w", pady=(5, 12))

        tabs = ttk.Notebook(outer)
        tabs.pack(fill="both", expand=True)
        account_tab = ttk.Frame(tabs, padding=16)
        routes_tab = ttk.Frame(tabs, padding=16)
        publisher_tab = ttk.Frame(tabs, padding=16)
        affiliates_tab = ttk.Frame(tabs, padding=16)
        tabs.add(account_tab, text="Conta leitora e conversão")
        tabs.add(routes_tab, text="Origens e destinos")
        tabs.add(publisher_tab, text="Publicação")
        tabs.add(affiliates_tab, text="APIs de afiliados")

        # Aba 1 — conta leitora e opções gerais.
        account_tab.columnconfigure(0, weight=1)
        account_values = {
            "api_id": tk.StringVar(value=credential_values.get("api_id", "")),
            "api_hash": tk.StringVar(value=credential_values.get("api_hash", "")),
            "phone": tk.StringVar(value=credential_values.get("phone", "")),
            "sub_id": tk.StringVar(value=credential_values.get("affiliate_sub_id", "telegram_relay")),
        }
        conversion_var = tk.BooleanVar(
            value=credential_values.get("conversion_enabled", "true").lower() in {"true", "1", "yes", "sim", "on"}
        )

        def add_account_field(label: str, variable: tk.StringVar, row: int, *, secret: bool = False) -> None:
            ttk.Label(account_tab, text=label).grid(row=row * 2, column=0, sticky="w", pady=(7, 2))
            ttk.Entry(account_tab, textvariable=variable, show="•" if secret else "").grid(
                row=row * 2 + 1, column=0, sticky="ew", pady=(0, 4)
            )

        add_account_field("Telegram API ID (my.telegram.org)", account_values["api_id"], 0)
        add_account_field("Telegram API Hash", account_values["api_hash"], 1, secret=True)
        add_account_field("Telefone da conta leitora (formato internacional, ex.: +5511999999999)", account_values["phone"], 2)
        add_account_field("Sub ID geral de rastreamento (opcional)", account_values["sub_id"], 3)
        ttk.Checkbutton(
            account_tab,
            text="Ativar tentativa de conversão de links afiliados (captura/publicação elegível continua mesmo se desativada)",
            variable=conversion_var,
        ).grid(row=8, column=0, sticky="w", pady=(14, 4))
        ttk.Label(
            account_tab,
            text="A autenticação poderá pedir o código enviado pelo Telegram e, se habilitada, a senha de verificação em duas etapas.",
            wraplength=840,
            foreground="#555555",
        ).grid(row=9, column=0, sticky="w", pady=(8, 0))

        # Aba 2 — relação many-to-many de origens e destinos.
        routes_tab.columnconfigure(0, weight=1)
        routes_tab.columnconfigure(1, weight=1)
        ttk.Label(routes_tab, text="Canais/grupos de origem (um por linha)", font=("Segoe UI", 10, "bold")).grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )
        ttk.Label(routes_tab, text="Canais/grupos de destino (um por linha)", font=("Segoe UI", 10, "bold")).grid(
            row=0, column=1, sticky="w", padx=(8, 0)
        )
        sources_box = tk.Text(routes_tab, height=12, wrap="none", font=("Consolas", 9))
        destinations_box = tk.Text(routes_tab, height=12, wrap="none", font=("Consolas", 9))
        sources_box.grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=(5, 12))
        destinations_box.grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=(5, 12))
        sources_box.insert("1.0", "\n".join(route_values.sources))
        destinations_box.insert("1.0", "\n".join(route_values.destinations))
        ttk.Label(
            routes_tab,
            text="Relações de roteamento — uma regra por linha. Exemplo: @origem -> @destino1, @destino2",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=2, column=0, columnspan=2, sticky="w")
        routes_box = tk.Text(routes_tab, height=9, wrap="none", font=("Consolas", 9))
        routes_box.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(5, 8))
        routes_box.insert("1.0", format_route_lines(route_values.routes))
        ttk.Label(
            routes_tab,
            text="Apenas mensagens com URLs HTTPS diretas de produto, em domínios e caminhos reconhecidos, serão elegíveis para republicação.",
            wraplength=850,
            foreground="#8a4b08",
        ).grid(row=4, column=0, columnspan=2, sticky="w")
        routes_tab.rowconfigure(1, weight=1)
        routes_tab.rowconfigure(3, weight=1)

        # Aba 3 — identidade publicadora.
        mode_var = tk.StringVar(value=route_values.publisher_mode)
        ttk.Label(publisher_tab, text="Quem publicará nos destinos?", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        ttk.Radiobutton(
            publisher_tab, text="Minha conta pessoal (sessão Telethon)", variable=mode_var, value="user"
        ).pack(anchor="w", pady=(8, 2))
        ttk.Radiobutton(
            publisher_tab, text="Meu bot (Telegram Bot API)", variable=mode_var, value="bot"
        ).pack(anchor="w", pady=2)
        ttk.Label(publisher_tab, text="Token completo do BotFather (não é apenas o ID numérico):").pack(
            anchor="w", pady=(18, 4)
        )
        token_var = tk.StringVar(value=route_values.bot_token)
        ttk.Entry(publisher_tab, textvariable=token_var, show="•").pack(fill="x")
        ttk.Label(
            publisher_tab,
            text=(
                "O telefone/API ID/API Hash da primeira aba identificam a conta leitora que acompanha as origens. "
                "No modo Bot API, o token identifica o publicador. Adicione o bot como administrador dos canais de destino "
                "e conceda permissão para publicar mensagens."
            ),
            wraplength=850,
            foreground="#555555",
        ).pack(anchor="w", pady=(12, 0))

        # Aba 4 — os segredos opcionais de marketplace que antes podiam vir do .env.
        ttk.Label(
            affiliates_tab,
            text=(
                "Credenciais de afiliados são opcionais para iniciar a captura. Informe aqui as integrações que já possui; "
                "também poderão ser revisadas depois na aba Marketplaces e afiliados."
            ),
            wraplength=850,
        ).pack(anchor="w", pady=(0, 12))
        shopee_values = marketplace_values.get("shopee", {})
        amazon_values = marketplace_values.get("amazon", {})
        shopee_mode_var = tk.StringVar(value=str(shopee_values.get("mode", "manual")))
        amazon_mode_var = tk.StringVar(value=str(amazon_values.get("mode", "manual")))
        shopee_app_id_var = tk.StringVar(value=str(shopee_values.get("app_id", "")))
        shopee_secret_var = tk.StringVar(value=str(shopee_values.get("secret", "")))
        stored_sub_ids = shopee_values.get("sub_ids", [])
        if isinstance(stored_sub_ids, str):
            sub_ids_display = stored_sub_ids
        elif isinstance(stored_sub_ids, (list, tuple)):
            sub_ids_display = ", ".join(str(item) for item in stored_sub_ids)
        else:
            sub_ids_display = ""
        shopee_sub_ids_var = tk.StringVar(value=sub_ids_display)
        amazon_tag_var = tk.StringVar(value=str(amazon_values.get("tracking_tag", "")))

        shopee_box = ttk.LabelFrame(affiliates_tab, text="Shopee", padding=12)
        shopee_box.pack(fill="x", pady=(0, 12))
        ttk.Label(shopee_box, text="Estratégia").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Combobox(
            shopee_box, textvariable=shopee_mode_var, state="readonly", width=32,
            values=("manual", "api_then_manual", "disabled"),
        ).grid(row=0, column=1, sticky="w", pady=4)
        ttk.Label(shopee_box, text="App ID").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(shopee_box, textvariable=shopee_app_id_var).grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(shopee_box, text="App Secret").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(shopee_box, textvariable=shopee_secret_var, show="•").grid(row=2, column=1, sticky="ew", pady=4)
        ttk.Label(shopee_box, text="Sub IDs (separados por vírgula)").grid(row=3, column=0, sticky="w", pady=4)
        ttk.Entry(shopee_box, textvariable=shopee_sub_ids_var).grid(row=3, column=1, sticky="ew", pady=4)
        ttk.Label(
            shopee_box,
            text="Escolha api_then_manual somente se a Shopee tiver liberado Open API para sua conta.",
            foreground="#8a4b08",
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(5, 0))
        shopee_box.columnconfigure(1, weight=1)

        amazon_box = ttk.LabelFrame(affiliates_tab, text="Amazon Associados", padding=12)
        amazon_box.pack(fill="x")
        ttk.Label(amazon_box, text="Estratégia").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Combobox(
            amazon_box, textvariable=amazon_mode_var, state="readonly", width=32,
            values=("manual", "tag_then_manual", "disabled"),
        ).grid(row=0, column=1, sticky="w", pady=4)
        ttk.Label(amazon_box, text="Tracking ID / tag de Associado").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(amazon_box, textvariable=amazon_tag_var).grid(row=1, column=1, sticky="ew", pady=4)
        ttk.Label(
            amazon_box,
            text="A tag deve ser copiada da conta Amazon Associados. Aplicá-la à URL não confirma comissão.",
            foreground="#555555",
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(5, 0))
        amazon_box.columnconfigure(1, weight=1)

        def read_lines(widget: tk.Text) -> tuple[str, ...]:
            return tuple(line.strip() for line in widget.get("1.0", "end").splitlines() if line.strip())

        def save_and_start() -> None:
            supplied = {
                "api_id": account_values["api_id"].get(),
                "api_hash": account_values["api_hash"].get(),
                "phone": account_values["phone"].get(),
                "conversion_enabled": "true" if conversion_var.get() else "false",
                "affiliate_sub_id": account_values["sub_id"].get(),
            }
            try:
                if route_values.category_mode:
                    # Preserva as categorias e associações criadas na nova aba; o modal inicial
                    # atualiza apenas a identidade publicadora, sem reverter o esquema para v1.
                    routing = RoutingConfig(
                        sources=(), destinations=route_values.destinations, routes={},
                        publisher_mode=mode_var.get(), bot_token=token_var.get().strip(),
                        category_mode=True,
                        source_categories=route_values.source_categories,
                        enabled_categories=route_values.enabled_categories,
                        destination_names=route_values.destination_names,
                        destination_categories=route_values.destination_categories,
                    )
                else:
                    routes = parse_route_lines(routes_box.get("1.0", "end"))
                    routing = RoutingConfig(
                        sources=read_lines(sources_box),
                        destinations=read_lines(destinations_box),
                        routes=routes,
                        publisher_mode=mode_var.get(),
                        bot_token=token_var.get().strip(),
                    )
                route_errors = routing.validate()
                if route_errors:
                    raise ValueError("Revise as origens, destinos e o publicador:\n" + "\n".join(route_errors))

                credential_store.save(supplied)
                routing_store.save(routing)
                marketplace_store.save_marketplace(
                    "shopee",
                    {
                        "mode": shopee_mode_var.get(),
                        "app_id": shopee_app_id_var.get(),
                        "secret": shopee_secret_var.get(),
                        "sub_ids": shopee_sub_ids_var.get(),
                    },
                )
                marketplace_store.save_marketplace(
                    "amazon",
                    {"mode": amazon_mode_var.get(), "tracking_tag": amazon_tag_var.get()},
                )
                self.settings = apply_telegram_credentials(self.settings, supplied)
            except Exception as exc:
                messagebox.showerror("Revise a configuração", str(exc), parent=dialog)
                return
            dialog.grab_release()
            dialog.destroy()
            self._start_runtime()
            self._show_dashboard()

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(12, 0))
        ttk.Button(footer, text="Cancelar e fechar", command=self.close).pack(side="right")
        ttk.Button(footer, text="Salvar e iniciar captação", command=save_and_start).pack(side="right", padx=(0, 8))
        dialog.protocol("WM_DELETE_WINDOW", self.close)

    def _start_runtime(self) -> None:
        self.runtime = TelegramRuntime(
            self.settings, status_callback=self.log_queue.put, interactive_auth=True
        )
        self.runtime_thread = threading.Thread(
            target=self._runtime_worker, daemon=True, name="telegram-runtime"
        )
        self.runtime_thread.start()
        self.status_var.set("CONECTANDO — credenciais salvas; iniciando Telegram")

    def _restart_for_credentials(self) -> None:
        if self.runtime is None or self.runtime_thread is None or not self.runtime_thread.is_alive():
            self._open_connection_setup()
            return
        if not messagebox.askyesno(
            "Reconfigurar Telegram",
            "A conexão será encerrada para alterar as credenciais. Deseja continuar?",
            parent=self.root,
        ):
            return
        self.runtime.request_stop()
        self._restart_attempts = 0
        self.root.after(250, self._finish_credentials_restart)

    def _finish_credentials_restart(self) -> None:
        if self.runtime_thread is not None and self.runtime_thread.is_alive():
            self._restart_attempts += 1
            if self._restart_attempts < 80:
                self.root.after(250, self._finish_credentials_restart)
                return
            messagebox.showerror("Reconfiguração pendente", "A conexão anterior não encerrou. Feche o programa e tente novamente.")
            return
        self._open_connection_setup()

    def _show_dashboard(self) -> None:
        self._clear_root()
        shell = ttk.Frame(self.root, padding=20)
        shell.pack(fill="both", expand=True)

        header = ttk.Frame(shell)
        header.pack(fill="x")
        ttk.Label(header, text="Painel administrativo", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        ttk.Label(
            header,
            text="A captura de novas mensagens é automática. A repescagem é uma ação manual do administrador.",
            wraplength=950,
        ).pack(anchor="w", pady=(4, 12))

        notebook = ttk.Notebook(shell)
        notebook.pack(fill="both", expand=True)
        self.dashboard_notebook = notebook
        monitor_tab = ttk.Frame(notebook, padding=(0, 10, 0, 0))
        conversions_tab = ttk.Frame(notebook, padding=(0, 10, 0, 0))
        sources_tab = ttk.Frame(notebook, padding=(0, 10, 0, 0))
        templates_tab = ttk.Frame(notebook, padding=(0, 10, 0, 0))
        affiliates_tab = ttk.Frame(notebook, padding=(0, 10, 0, 0))
        self.sources_tab = sources_tab
        self.templates_tab = templates_tab
        notebook.add(monitor_tab, text="Monitoramento Telegram")
        notebook.add(conversions_tab, text="Avisos de conversão")
        notebook.add(sources_tab, text="Origens e destinos")
        notebook.add(templates_tab, text="Templates")
        notebook.add(affiliates_tab, text="Marketplaces e afiliados")

        status_card = ttk.LabelFrame(monitor_tab, text="Estado do Telegram", padding=12)
        status_card.pack(fill="x", pady=(0, 12))
        ttk.Label(status_card, textvariable=self.status_var, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ttk.Label(status_card, textvariable=self.details_var, wraplength=950).pack(anchor="w", pady=(7, 0))
        self._refresh_routing_details()

        action_card = ttk.LabelFrame(monitor_tab, text="Ações do administrador", padding=12)
        action_card.pack(fill="x", pady=(0, 12))
        actions = ttk.Frame(action_card)
        actions.pack(fill="x")
        self.replay_button = ttk.Button(
            actions,
            text="↻  Repescar últimos 100 links",
            command=self._start_replay,
            state="disabled",
        )
        self.replay_button.pack(side="left")
        ttk.Button(actions, text="Configurar origens e destinos", command=lambda: notebook.select(sources_tab)).pack(
            side="left", padx=(10, 0)
        )
        self.stop_button = ttk.Button(actions, text="Encerrar conexão Telegram", command=self._stop_runtime)
        self.stop_button.pack(side="left", padx=(10, 0))
        ttk.Button(actions, text="Configurar credenciais", command=self._restart_for_credentials).pack(side="left", padx=(10, 0))
        ttk.Label(action_card, textvariable=self.replay_status_var, wraplength=950).pack(anchor="w", pady=(10, 0))

        self._build_pacing_controls(monitor_tab)

        log_card = ttk.LabelFrame(monitor_tab, text="Registro de atividade", padding=10)
        log_card.pack(fill="both", expand=True)
        log_frame = ttk.Frame(log_card)
        log_frame.pack(fill="both", expand=True)
        scrollbar = ttk.Scrollbar(log_frame)
        scrollbar.pack(side="right", fill="y")
        self.log_widget = tk.Text(
            log_frame,
            height=16,
            wrap="word",
            state="disabled",
            yscrollcommand=scrollbar.set,
            font=("Consolas", 9),
        )
        self.log_widget.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.log_widget.yview)

        footer = ttk.Frame(monitor_tab)
        footer.pack(fill="x", pady=(10, 0))
        ttk.Label(footer, text="Painel local — acesso mediante senha administrativa").pack(side="left")
        ttk.Button(footer, text="Sair", command=self.close).pack(side="right")

        self._build_conversion_log_tab(conversions_tab)
        self._build_sources_destinations_tab(sources_tab)
        self._build_templates_tab(templates_tab)
        self._build_marketplaces_tab(affiliates_tab)
        self._refresh_conversion_log()

    def _build_conversion_log_tab(self, parent: ttk.Frame) -> None:
        toolbar = ttk.Frame(parent)
        toolbar.pack(fill="x", pady=(0, 8))
        ttk.Label(
            toolbar,
            text="Histórico exclusivo de conversões. Resultados e motivos não são mais enviados aos canais de destino.",
            wraplength=760,
        ).pack(side="left", fill="x", expand=True)
        ttk.Button(toolbar, text="Atualizar", command=self._refresh_conversion_log).pack(side="right")

        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)
        columns = ("date", "status", "market", "source", "original", "affiliate", "reason")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=18)
        self.conversion_tree = tree
        headings = {
            "date": "Data/hora", "status": "Resultado", "market": "Marketplace",
            "source": "Origem", "original": "Link original", "affiliate": "Link afiliado", "reason": "Detalhe",
        }
        widths = {"date": 145, "status": 150, "market": 115, "source": 135, "original": 260, "affiliate": 260, "reason": 310}
        for column in columns:
            tree.heading(column, text=headings[column])
            tree.column(column, width=widths[column], minwidth=90, stretch=column in {"original", "affiliate", "reason"})
        tree.tag_configure("success", foreground="#16733b")
        tree.tag_configure("failed", foreground="#a33a2b")
        tree.tag_configure("pending", foreground="#9a6700")
        yscroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        xscroll = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        tree.pack(side="left", fill="both", expand=True)
        yscroll.pack(side="right", fill="y")
        xscroll.pack(fill="x")
        footer = ttk.Frame(parent)
        footer.pack(fill="x", pady=(6, 0))
        ttk.Label(footer, text="Mostrando até 500 tentativas mais recentes; links e motivos ficam armazenados no SQLite.").pack(anchor="w")

    def _refresh_conversion_log(self) -> None:
        tree = self.conversion_tree
        if tree is None or not tree.winfo_exists():
            return
        try:
            records = self.database.list_conversion_attempts(500)
        except Exception as exc:
            logger.exception("Falha ao consultar o histórico de conversões.")
            return
        for item in tree.get_children():
            tree.delete(item)
        for record in records:
            raw_status = str(record.get("status", "")).upper()
            display_status, display_tag = conversion_status_display(raw_status)
            tree.insert(
                "", "end",
                values=(
                    str(record.get("created_at", ""))[:19].replace("T", " "),
                    display_status,
                    record.get("marketplace", ""), record.get("source_chat", ""),
                    record.get("original_url", ""), record.get("affiliate_url") or "—",
                    record.get("reason") or record.get("status", ""),
                ),
                tags=(display_tag,),
            )
        self._last_conversion_refresh = time.monotonic()

    def _build_sources_destinations_tab(self, parent: ttk.Frame) -> None:
        ttk.Label(
            parent,
            text="Ative as categorias de origem e cadastre os canais que publicam cada tipo de oferta. Cada destino recebe somente as categorias marcadas nele.",
            wraplength=940,
        ).pack(anchor="w", pady=(0, 8))
        current = RoutingConfigStore(self.settings.routing_config_path).load(self.settings)
        categories = self.template_store.categories()
        if current.category_mode:
            source_values = {key: list(current.source_categories.get(key, ())) for key in categories}
            enabled_values = set(current.enabled_categories)
            destination_values = [
                {"name": current.destination_names.get(dest, dest), "chat": dest,
                 "categories": list(current.destination_categories.get(dest, ()))}
                for dest in current.destinations
            ]
        else:
            # Migração assistida do modelo antigo: preserva todas as origens/destinos sob Acessórios.
            source_values = {key: [] for key in categories}
            source_values.setdefault("acessorios", []).extend(current.sources)
            enabled_values = {"acessorios"} if current.sources else set()
            destination_values = [
                {"name": dest, "chat": dest, "categories": ["acessorios"]}
                for dest in current.destinations
            ]

        content = ttk.Frame(parent)
        content.pack(fill="both", expand=True)
        left = ttk.LabelFrame(content, text="Origens por categoria", padding=10)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        right = ttk.LabelFrame(content, text="Canais de destino", padding=10)
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))

        enabled_vars: dict[str, tk.BooleanVar] = {}
        count_vars: dict[str, tk.StringVar] = {}
        for row, (key, label) in enumerate(categories.items()):
            enabled = tk.BooleanVar(value=key in enabled_values)
            count = tk.StringVar(value=f"{len(source_values.get(key, []))} origem(ns)")
            enabled_vars[key] = enabled
            count_vars[key] = count
            ttk.Checkbutton(left, text=label, variable=enabled).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Label(left, textvariable=count, foreground="#666666").grid(row=row, column=1, sticky="w", padx=8)
            ttk.Button(
                left, text="Configurar", command=lambda category=key: self._configure_category_sources(
                    parent, category, categories[category], source_values, count_vars[category]
                )
            ).grid(row=row, column=2, sticky="e", padx=(4, 0))
        left.columnconfigure(1, weight=1)
        ttk.Label(
            left,
            text="Desmarcar uma categoria pausa todas as suas origens, sem apagar os endereços cadastrados.",
            wraplength=410,
            foreground="#666666",
        ).grid(row=len(categories), column=0, columnspan=3, sticky="w", pady=(12, 0))

        columns = ("name", "chat", "categories")
        tree = ttk.Treeview(right, columns=columns, show="headings", height=14)
        tree.heading("name", text="Nome do canal")
        tree.heading("chat", text="ID / endereço")
        tree.heading("categories", text="Categorias recebidas")
        tree.column("name", width=150)
        tree.column("chat", width=150)
        tree.column("categories", width=190)
        tree.pack(fill="both", expand=True)

        def refresh_destinations() -> None:
            for item in tree.get_children():
                tree.delete(item)
            for index, item in enumerate(destination_values):
                labels = ", ".join(categories.get(cat, cat) for cat in item["categories"])
                tree.insert("", "end", iid=str(index), values=(item["name"], item["chat"], labels))

        refresh_destinations()
        buttons = ttk.Frame(right)
        buttons.pack(fill="x", pady=(8, 0))

        def edit_destination(index: int | None = None) -> None:
            item = destination_values[index].copy() if index is not None else {"name": "", "chat": "", "categories": []}
            window = tk.Toplevel(self.root)
            window.title("Editar destino" if index is not None else "Adicionar destino")
            window.geometry("480x520")
            window.transient(self.root)
            window.grab_set()
            body = ttk.Frame(window, padding=16)
            body.pack(fill="both", expand=True)
            name_var = tk.StringVar(value=item["name"])
            chat_var = tk.StringVar(value=item["chat"])
            ttk.Label(body, text="Nome de exibição do canal").pack(anchor="w")
            ttk.Entry(body, textvariable=name_var).pack(fill="x", pady=(4, 10))
            ttk.Label(body, text="ID numérico (-100...) ou @username / link t.me").pack(anchor="w")
            ttk.Entry(body, textvariable=chat_var).pack(fill="x", pady=(4, 12))
            ttk.Label(body, text="Categorias que este destino receberá", font=("Segoe UI", 10, "bold")).pack(anchor="w")
            cat_vars = {key: tk.BooleanVar(value=key in item["categories"]) for key in categories}
            for key, label in categories.items():
                ttk.Checkbutton(body, text=label, variable=cat_vars[key]).pack(anchor="w", pady=2)

            def save_destination() -> None:
                name = name_var.get().strip()
                chat = chat_var.get().strip()
                selected = [key for key, value in cat_vars.items() if value.get()]
                if not name or not chat:
                    messagebox.showwarning("Campos obrigatórios", "Informe o nome e o ID/endereço do destino.", parent=window)
                    return
                if not selected:
                    messagebox.showwarning("Categorias", "Marque pelo menos uma categoria para este destino.", parent=window)
                    return
                if any(entry["chat"] == chat and i != index for i, entry in enumerate(destination_values)):
                    messagebox.showwarning("Destino duplicado", "Este ID/endereço já foi cadastrado.", parent=window)
                    return
                new_item = {"name": name, "chat": chat, "categories": selected}
                if index is None:
                    destination_values.append(new_item)
                else:
                    destination_values[index] = new_item
                refresh_destinations()
                window.destroy()

            ttk.Button(body, text="Salvar destino", command=save_destination).pack(anchor="e", pady=(14, 0))

        def add_destination() -> None:
            edit_destination(None)

        def edit_selected() -> None:
            selection = tree.selection()
            if not selection:
                return
            edit_destination(int(selection[0]))

        def remove_selected() -> None:
            selection = tree.selection()
            if not selection:
                return
            index = int(selection[0])
            destination_values.pop(index)
            refresh_destinations()

        ttk.Button(buttons, text="Adicionar destino", command=add_destination).pack(side="left")
        ttk.Button(buttons, text="Editar", command=edit_selected).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="Remover", command=remove_selected).pack(side="left", padx=(6, 0))

        footer = ttk.Frame(parent)
        footer.pack(fill="x", pady=(12, 0))

        def save_routing() -> None:
            source_categories = {key: tuple(source_values.get(key, [])) for key in categories}
            enabled_categories = tuple(key for key, value in enabled_vars.items() if value.get())
            destinations = tuple(item["chat"] for item in destination_values)
            destination_categories = {item["chat"]: tuple(item["categories"]) for item in destination_values}
            destination_names = {item["chat"]: item["name"] for item in destination_values}
            config = RoutingConfig(
                sources=(), destinations=destinations, routes={},
                publisher_mode=current.publisher_mode, bot_token=current.bot_token,
                category_mode=True, source_categories=source_categories,
                enabled_categories=enabled_categories, destination_names=destination_names,
                destination_categories=destination_categories,
            )
            errors = config.validate()
            if errors:
                messagebox.showerror("Configuração inválida", "\n".join(errors), parent=parent)
                return
            try:
                RoutingConfigStore(self.settings.routing_config_path).save(config)
                self._refresh_routing_details()
                messagebox.showinfo(
                    "Configuração salva",
                    "As categorias, origens e destinos foram salvos. A conexão será reiniciada para aplicar o roteamento.",
                    parent=parent,
                )
                self._restart_runtime()
            except Exception as exc:
                messagebox.showerror("Falha ao salvar", str(exc), parent=parent)

        ttk.Button(footer, text="Salvar origens e destinos", command=save_routing).pack(side="right")

    def _configure_category_sources(
        self, parent: ttk.Frame, category: str, label: str,
        source_values: dict[str, list[str]], count_var: tk.StringVar,
    ) -> None:
        window = tk.Toplevel(self.root)
        window.title(f"Origens — {label}")
        window.geometry("560x430")
        window.transient(self.root)
        window.grab_set()
        body = ttk.Frame(window, padding=14)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=f"Insira um canal ou grupo por linha para {label}:").pack(anchor="w")
        text = tk.Text(body, height=15, wrap="none", font=("Consolas", 10))
        text.pack(fill="both", expand=True, pady=(8, 10))
        text.insert("1.0", "\n".join(source_values.get(category, [])))

        def save() -> None:
            values = tuple(dict.fromkeys(line.strip() for line in text.get("1.0", "end").splitlines() if line.strip()))
            source_values[category] = list(values)
            count_var.set(f"{len(values)} origem(ns)")
            window.destroy()

        ttk.Button(body, text="Salvar origens", command=save).pack(anchor="e")

    def _build_templates_tab(self, parent: ttk.Frame) -> None:
        toolbar = ttk.Frame(parent)
        toolbar.pack(fill="x", pady=(0, 8))
        ttk.Label(
            toolbar,
            text="Cada categoria possui cinco modelos nativos. Você pode adicionar modelos próprios; a seleção é aleatória e evita repetir o último usado na mesma categoria.",
            wraplength=750,
        ).pack(side="left", fill="x", expand=True)
        ttk.Button(toolbar, text="Criar categoria", command=self._add_template_category).pack(side="right")
        self._rebuild_templates_tab()

    def _rebuild_templates_tab(self) -> None:
        parent = self.templates_tab
        if parent is None or not parent.winfo_exists():
            return
        for child in parent.winfo_children():
            if isinstance(child, ttk.Notebook):
                child.destroy()
        notebook = ttk.Notebook(parent)
        notebook.pack(fill="both", expand=True)
        for category, label in self.template_store.categories().items():
            page = ttk.Frame(notebook, padding=10)
            notebook.add(page, text=label)
            enabled_var = tk.BooleanVar(value=self.template_store.is_enabled(category))
            available_templates = self.template_store.templates_for(category)
            enabled_check = ttk.Checkbutton(
                page, text="Usar templates aleatórios nesta categoria",
                variable=enabled_var,
                command=lambda cat=category, var=enabled_var: self._set_template_category_enabled(cat, var.get()),
            )
            enabled_check.pack(anchor="w", pady=(0, 2))
            if len(available_templates) < 2 and not self.template_store.is_enabled(category):
                enabled_check.configure(state="disabled")
                ttk.Label(
                    page,
                    text="Cadastre pelo menos 2 templates para ativar a rotação sem repetição. Enquanto isso, será publicado apenas o nome do produto e o preço.",
                    foreground="#8a4b08", wraplength=850,
                ).pack(anchor="w", pady=(0, 8))
            else:
                ttk.Label(
                    page,
                    text=f"{len(available_templates)} template(s) disponíveis; a seleção evita repetir o último usado nesta categoria.",
                    foreground="#666666",
                ).pack(anchor="w", pady=(0, 8))
            columns = ("name", "type", "body")
            tree = ttk.Treeview(page, columns=columns, show="headings", height=15)
            tree.heading("name", text="Template")
            tree.heading("type", text="Tipo")
            tree.heading("body", text="Prévia da mensagem")
            tree.column("name", width=190)
            tree.column("type", width=90, stretch=False)
            tree.column("body", width=520)
            tree.pack(fill="both", expand=True)
            for template in self.template_store.templates_for(category):
                tree.insert("", "end", iid=template.template_id,
                            values=(template.name, "Nativo" if template.builtin else "Personalizado", template.body.replace("\n", " | ")))
            buttons = ttk.Frame(page)
            buttons.pack(fill="x", pady=(8, 0))
            ttk.Button(buttons, text="Adicionar template", command=lambda cat=category: self._add_offer_template(cat)).pack(side="left")

            def remove_selected(tree_widget: ttk.Treeview = tree) -> None:
                selected = tree_widget.selection()
                if not selected:
                    return
                template_id = selected[0]
                try:
                    self.template_store.remove_template(template_id)
                    self._template_store_changed()
                except Exception as exc:
                    messagebox.showerror("Não foi possível remover", str(exc), parent=parent)

            ttk.Button(buttons, text="Remover personalizado", command=remove_selected).pack(side="left", padx=(8, 0))
            ttk.Label(page, text="Variáveis: {product}, {link}, {price}, {price_line}, {promotion}, {promotion_line}",
                      foreground="#666666").pack(anchor="w", pady=(8, 0))

    def _set_template_category_enabled(self, category: str, enabled: bool) -> None:
        try:
            self.template_store.set_enabled(category, enabled)
            if self.runtime is not None:
                self.runtime.reload_templates()
        except Exception as exc:
            messagebox.showerror("Configuração de templates", str(exc), parent=self.root)

    def _add_template_category(self) -> None:
        window = tk.Toplevel(self.root)
        window.title("Nova categoria de templates")
        window.geometry("430x160")
        window.transient(self.root)
        window.grab_set()
        body = ttk.Frame(window, padding=16)
        body.pack(fill="both", expand=True)
        name_var = tk.StringVar()
        ttk.Label(body, text="Nome da nova categoria").pack(anchor="w")
        ttk.Entry(body, textvariable=name_var).pack(fill="x", pady=(5, 12))

        def create() -> None:
            try:
                self.template_store.add_category(name_var.get())
                window.destroy()
                self._template_store_changed()
            except Exception as exc:
                messagebox.showerror("Categoria não criada", str(exc), parent=window)

        ttk.Button(body, text="Criar categoria", command=create).pack(anchor="e")

    def _add_offer_template(self, category: str) -> None:
        window = tk.Toplevel(self.root)
        window.title("Novo template de oferta")
        window.geometry("620x500")
        window.transient(self.root)
        window.grab_set()
        body = ttk.Frame(window, padding=16)
        body.pack(fill="both", expand=True)
        name_var = tk.StringVar()
        ttk.Label(body, text="Nome do template").pack(anchor="w")
        ttk.Entry(body, textvariable=name_var).pack(fill="x", pady=(4, 10))
        ttk.Label(body, text="Conteúdo da mensagem").pack(anchor="w")
        text = tk.Text(body, height=13, wrap="word")
        text.pack(fill="both", expand=True, pady=(4, 8))
        text.insert("1.0", "✨ Novo achado!\n{product}\n{price_line}\n{promotion_line}\n🛒 {link}")
        ttk.Label(body, text="Variáveis: {product}, {link}, {price}, {price_line}, {promotion}, {promotion_line}",
                  foreground="#666666", wraplength=560).pack(anchor="w")

        def save() -> None:
            try:
                self.template_store.add_template(category, name_var.get(), text.get("1.0", "end").strip())
                window.destroy()
                self._template_store_changed()
            except Exception as exc:
                messagebox.showerror("Template inválido", str(exc), parent=window)

        ttk.Button(body, text="Salvar template", command=save).pack(anchor="e", pady=(8, 0))

    def _template_store_changed(self) -> None:
        if self.runtime is not None:
            self.runtime.reload_templates()
        self._rebuild_templates_tab()
        self._rebuild_sources_destinations_tab()

    def _rebuild_sources_destinations_tab(self) -> None:
        parent = self.sources_tab
        if parent is None or not parent.winfo_exists():
            return
        for child in parent.winfo_children():
            child.destroy()
        self._build_sources_destinations_tab(parent)

    def _build_pacing_controls(self, parent: ttk.Frame) -> None:
        card = ttk.LabelFrame(parent, text="Intervalo entre publicações", padding=12)
        card.pack(fill="x", pady=(0, 12))
        try:
            config = PostingPaceStore(self.settings.posting_preferences_path).load()
        except Exception:
            config = PostingPaceConfig()
        mode_var = tk.StringVar(value=config.mode)
        ttk.Radiobutton(
            card,
            text="Com delay aleatório (recomendado: 5 a 17 segundos entre publicações)",
            variable=mode_var,
            value="random",
        ).pack(anchor="w")
        ttk.Radiobutton(
            card,
            text="Sem delay configurado (modo de teste; repescagem tenta os 100 links em sequência, sem pausa artificial)",
            variable=mode_var,
            value="none",
        ).pack(anchor="w", pady=(4, 0))
        ttk.Label(
            card,
            text=(
                "O modo sem delay não envia em paralelo nem remove limites: Telegram FloodWait/HTTP 429 e "
                "retry_after sempre serão respeitados. Uma limitação pode pausar a fila automaticamente."
            ),
            wraplength=840,
            foreground="#8a4b08",
        ).pack(anchor="w", pady=(7, 5))
        self.pacing_status_var = tk.StringVar(
            value="Atual: delay aleatório 5–17 s" if config.mode == "random" else "Atual: sem delay manual"
        )
        ttk.Label(card, textvariable=self.pacing_status_var).pack(anchor="w")

        def apply_pacing() -> None:
            if self.runtime is None:
                return
            try:
                selected = PostingPaceConfig(mode=mode_var.get(), minimum_seconds=5, maximum_seconds=17)
                self.runtime.update_pacing(selected)
                self.pacing_status_var.set(
                    "Aplicado: delay aleatório 5–17 s" if selected.mode == "random" else "Aplicado: sem delay manual (limites oficiais ativos)"
                )
                messagebox.showinfo("Intervalo atualizado", "A nova opção será usada nas próximas publicações.", parent=parent)
            except Exception as exc:
                messagebox.showerror("Não foi possível aplicar", str(exc), parent=parent)

        ttk.Button(card, text="Aplicar intervalo", command=apply_pacing).pack(anchor="e", pady=(5, 0))

    def _refresh_routing_details(self) -> None:
        try:
            config = RoutingConfigStore(self.settings.routing_config_path).load(self.settings)
            lines = [f"Publicação: {'Bot API' if config.publisher_mode == 'bot' else 'conta pessoal (Telethon)'}"]
            lines.append(f"Origens ativas: {len(config.sources)} | Destinos cadastrados: {len(config.destinations)}")
            if config.category_mode:
                lines.append("Roteamento por categorias: " + ", ".join(config.enabled_categories))
                lines.extend(
                    f"  {source}  →  {', '.join(config.destination_names.get(dest, dest) for dest in destinations)}"
                    for source, destinations in config.routes.items()
                )
            else:
                lines.extend(f"  {source}  →  {', '.join(destinations)}" for source, destinations in config.routes.items())
            self.details_var.set("\n".join(lines))
        except Exception as exc:
            self.details_var.set(f"Configuração de canais inválida: {exc}")

    def _build_marketplaces_tab(self, parent: ttk.Frame) -> None:
        """Cria uma aba independente para cada programa de afiliados reconhecido."""
        ttk.Label(
            parent,
            text=(
                "Configure a estratégia por marketplace. O bot nunca inventa IDs: usa a API quando há "
                "conector documentado e credenciais válidas; nos demais casos usa uma referência gerada "
                "na sua própria conta de afiliado."
            ),
            wraplength=870,
        ).pack(anchor="w", pady=(0, 8))

        config_store = MarketplaceConfigStore(self.settings.affiliate_config_path, self.settings)
        config_persistence_available = True
        try:
            config = config_store.load()
        except Exception as exc:
            # Preserva o arquivo inválido antes de iniciar com padrões; não repete a leitura
            # que falhou nem descarta credenciais silenciosamente.
            config_path = self.settings.affiliate_config_path
            backup_path = config_path.with_name(
                f"{config_path.stem}.corrompido-{time.time_ns()}{config_path.suffix}.bak"
            )
            try:
                if config_path.exists():
                    config_path.replace(backup_path)
                messagebox.showwarning(
                    "Configuração de marketplaces recuperada",
                    f"O arquivo de configuração estava inválido ({exc}).\n"
                    f"Uma cópia foi preservada em: {backup_path.name}\n"
                    "As regras foram carregadas com os padrões; revise a aba de cada marketplace.",
                    parent=parent,
                )
                config = default_marketplace_config(self.settings)
            except OSError as backup_error:
                config_persistence_available = False
                messagebox.showerror(
                    "Configuração de marketplaces",
                    f"Não foi possível ler nem preservar o arquivo: {exc}\n{backup_error}",
                    parent=parent,
                )
                config = default_marketplace_config(self.settings)

        database = Database(self.settings.database_path)
        market_notebook = ttk.Notebook(parent)
        market_notebook.pack(fill="both", expand=True)

        labels = dict(MARKETPLACES)
        for marketplace, label in MARKETPLACES:
            page = ttk.Frame(market_notebook, padding=12)
            market_notebook.add(page, text=label)
            current = config.get(marketplace, {"mode": "manual"})

            heading = ttk.Label(page, text=f"Conversão de links — {label}", font=("Segoe UI", 13, "bold"))
            heading.pack(anchor="w")
            ttk.Label(
                page,
                text=self._marketplace_help(marketplace),
                wraplength=790,
                foreground="#555555",
            ).pack(anchor="w", pady=(4, 10))

            settings_box = ttk.LabelFrame(page, text="Regra de conversão", padding=10)
            settings_box.pack(fill="x", pady=(0, 10))
            mode_options = self._marketplace_modes(marketplace)
            mode_display = {value: f"{value} — {caption}" for value, caption in mode_options}
            mode_by_display = {display: value for value, display in mode_display.items()}
            current_mode = str(current.get("mode", "manual"))
            mode_var = tk.StringVar(value=mode_display.get(current_mode, mode_display["manual"]))
            ttk.Label(settings_box, text="Estratégia").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=4)
            mode_combo = ttk.Combobox(
                settings_box,
                textvariable=mode_var,
                state="readonly",
                values=list(mode_display.values()),
                width=64,
            )
            mode_combo.grid(row=0, column=1, sticky="w", pady=4)
            mode_help = ttk.Label(
                settings_box,
                text=" | ".join(f"{value}: {caption}" for value, caption in mode_options),
                wraplength=640,
                foreground="#666666",
            )
            mode_help.grid(row=1, column=0, columnspan=2, sticky="w", pady=(3, 5))

            app_id_var = tk.StringVar(value=str(current.get("app_id", "")))
            secret_var = tk.StringVar(value=str(current.get("secret", "")))
            sub_ids_var = tk.StringVar(value=", ".join(current.get("sub_ids", [])))
            tracking_tag_var = tk.StringVar(value=str(current.get("tracking_tag", "")))

            if marketplace == "shopee":
                self._add_labeled_entry(settings_box, "App ID da Shopee", app_id_var, 2, 0)
                self._add_labeled_entry(settings_box, "App Secret", secret_var, 3, 0, show="•")
                self._add_labeled_entry(settings_box, "Sub IDs (até 5, separados por vírgula)", sub_ids_var, 4, 0)
            elif marketplace == "amazon":
                self._add_labeled_entry(settings_box, "ID de rastreamento/tag dos Associados", tracking_tag_var, 2, 0)
                ttk.Label(
                    settings_box,
                    text="A tag é acrescentada como parâmetro ?tag=... somente em URLs diretas de produto com ASIN.",
                    wraplength=640,
                ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 2))

            def save_settings(
                market: str = marketplace,
                selected_mode: tk.StringVar = mode_var,
                available_modes: dict[str, str] = mode_by_display,
                shopee_app_id: tk.StringVar = app_id_var,
                shopee_secret: tk.StringVar = secret_var,
                shopee_sub_ids: tk.StringVar = sub_ids_var,
                amazon_tag: tk.StringVar = tracking_tag_var,
                parent_window: ttk.Frame = page,
                can_persist: bool = config_persistence_available,
            ) -> None:
                if not can_persist:
                    messagebox.showerror(
                        "Configuração somente leitura",
                        "O arquivo inválido não pôde ser preservado. Corrija ou faça backup manual de "
                        "data/marketplaces.json antes de salvar regras.",
                        parent=parent_window,
                    )
                    return
                try:
                    config_store.save_marketplace(
                        market,
                        {
                            "mode": available_modes.get(selected_mode.get(), "manual"),
                            "app_id": shopee_app_id.get(),
                            "secret": shopee_secret.get(),
                            "sub_ids": shopee_sub_ids.get(),
                            "tracking_tag": amazon_tag.get(),
                        },
                    )
                    messagebox.showinfo(
                        "Configuração salva",
                        f"Regras de {labels[market]} salvas. As próximas mensagens usarão a nova configuração sem reiniciar o Telegram.",
                        parent=parent_window,
                    )
                except Exception as exc:
                    messagebox.showerror("Não foi possível salvar", str(exc), parent=parent_window)

            ttk.Button(settings_box, text="Salvar regra do marketplace", command=save_settings).grid(
                row=5, column=1, sticky="e", pady=(8, 0)
            )

            reference_box = ttk.LabelFrame(page, text="Referências manuais de produtos", padding=10)
            reference_box.pack(fill="both", expand=True)
            ttk.Label(
                reference_box,
                text=(
                    "Cole a URL original e o link afiliado gerado no seu painel oficial. O sistema associa pelo "
                    "ID de produto detectável ou, se não existir, pela URL original exata."
                ),
                wraplength=790,
            ).pack(anchor="w", pady=(0, 6))
            original_var = tk.StringVar()
            affiliate_var = tk.StringVar()
            product_key_var = tk.StringVar()
            self._add_labeled_entry(reference_box, "URL original", original_var, 0, 0, width=76)
            self._add_labeled_entry(reference_box, "URL afiliada gerada na sua conta", affiliate_var, 1, 0, width=76)
            self._add_labeled_entry(reference_box, "ID do produto (opcional; ex. MLB...)", product_key_var, 2, 0, width=40)

            table_frame = ttk.Frame(reference_box)
            table_frame.pack(fill="both", expand=True, pady=(8, 0))
            columns = ("key", "original", "affiliate")
            table = ttk.Treeview(table_frame, columns=columns, show="headings", height=6)
            table.heading("key", text="Chave")
            table.heading("original", text="URL original")
            table.heading("affiliate", text="URL afiliada")
            table.column("key", width=160, stretch=False)
            table.column("original", width=280)
            table.column("affiliate", width=280)
            scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
            table.configure(yscrollcommand=scrollbar.set)
            table.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")

            def refresh_references(market: str = marketplace, tree: ttk.Treeview = table) -> None:
                for item_id in tree.get_children():
                    tree.delete(item_id)
                for reference in database.list_references(market):
                    tree.insert(
                        "",
                        "end",
                        values=(reference["product_key"], reference["original_url"], reference["affiliate_url"]),
                    )

            def add_reference(
                market: str = marketplace,
                original: tk.StringVar = original_var,
                affiliate: tk.StringVar = affiliate_var,
                key: tk.StringVar = product_key_var,
                tree: ttk.Treeview = table,
                parent_window: ttk.Frame = page,
            ) -> None:
                original_url = original.get().strip()
                affiliate_url = affiliate.get().strip()
                if not is_http_url(original_url) or identify_direct_product_marketplace(original_url) != market:
                    messagebox.showerror("URL original inválida", f"Informe uma URL válida de {labels[market]}.", parent=parent_window)
                    return
                if not is_http_url(affiliate_url) or identify_marketplace(affiliate_url) != market:
                    messagebox.showerror("URL afiliada inválida", "O link afiliado precisa ser HTTPS/HTTP e pertencer ao mesmo marketplace.", parent=parent_window)
                    return
                product_key = key.get().strip().upper() or reference_key(market, original_url)
                try:
                    database.add_reference(market, product_key, original_url, affiliate_url)
                    original.set("")
                    affiliate.set("")
                    key.set("")
                    refresh_references(market, tree)
                    messagebox.showinfo("Referência salva", f"Produto associado a {labels[market]}: {product_key}", parent=parent_window)
                except Exception as exc:
                    messagebox.showerror("Falha ao salvar referência", str(exc), parent=parent_window)

            ttk.Button(reference_box, text="Cadastrar referência afiliada", command=add_reference).pack(
                anchor="e", pady=(8, 0)
            )
            refresh_references()

    @staticmethod
    def _add_labeled_entry(
        parent: ttk.Frame,
        label: str,
        variable: tk.StringVar,
        row: int,
        column: int,
        *,
        width: int = 52,
        show: str | None = None,
    ) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=column, sticky="w", padx=(0, 8), pady=3)
        entry = ttk.Entry(parent, textvariable=variable, width=width, show=show or "")
        entry.grid(row=row, column=column + 1, sticky="ew", pady=3)
        parent.grid_columnconfigure(column + 1, weight=1)

    @staticmethod
    def _marketplace_modes(marketplace: str) -> list[tuple[str, str]]:
        modes = [("manual", "Usar somente referências manuais cadastradas")]
        if marketplace == "shopee":
            modes.insert(0, ("api_then_manual", "API Shopee habilitada + referência manual como fallback"))
        elif marketplace == "amazon":
            modes.insert(0, ("tag_then_manual", "Aplicar ID de Associado à URL direta + referência manual"))
        modes.append(("disabled", "Não tentar converter este marketplace"))
        return modes

    @staticmethod
    def _marketplace_help(marketplace: str) -> str:
        help_text = {
            "shopee": "Shopee: o conector GraphQL generateShortLink aceita URL original e Sub IDs. A referência técnica pública consultada não é oficial; confirme contrato e liberação de App ID/Secret no Portal Open API da Shopee. Se a API falhar, o bot tenta a referência manual do mesmo produto.",
            "mercadolivre": "Mercado Livre: gere o link no Gerador/Barra de Afiliados da sua conta e cadastre a associação abaixo. O bot não altera URLs nem inventa parâmetros de comissão.",
            "amazon": "Amazon: a tag de Associado é incluída como parâmetro tag em URLs diretas de produto com ASIN. URLs amzn.to e páginas sem ASIN precisam de referência pronta gerada no SiteStripe.",
            "aliexpress": "AliExpress: o método antigo Affiliate API está marcado como depreciado na documentação Alibaba consultada. Use links gerados no seu portal e cadastre a referência manual; não são chamadas APIs obsoletas.",
            "magalu": "Magalu: cadastre o link de divulgação gerado na sua conta/portal de afiliado. Não há conversor automático público validado nesta versão.",
            "shein": "Shein: cadastre o link rastreado gerado no seu portal de afiliado. Não transforme códigos ou parâmetros por suposição.",
            "temu": "Temu: use links/códigos de indicação disponibilizados pela sua conta aprovada. Links de campanha podem ser diferentes de links de produto; cadastre a URL exata correspondente.",
        }
        return help_text.get(
            marketplace,
            "Este marketplace é reconhecido, mas esta versão não possui API pública de conversão validada. Cadastre o link afiliado que você gerou na sua própria conta.",
        )

    def _open_routing_editor(self) -> None:
        try:
            current = RoutingConfigStore(self.settings.routing_config_path).load(self.settings)
        except Exception as exc:
            messagebox.showwarning(
                "Arquivo de roteamento inválido",
                f"O arquivo atual não pôde ser lido e será substituído ao salvar uma configuração válida.\n\n{exc}",
            )
            current = RoutingConfig(
                sources=self.settings.source_chats,
                destinations=(self.settings.destination_chat,) if self.settings.destination_chat else (),
                routes={
                    source: ((self.settings.destination_chat,) if self.settings.destination_chat else ())
                    for source in self.settings.source_chats
                },
                publisher_mode=self.settings.telegram_publisher_mode,
                bot_token=self.settings.telegram_bot_token,
            )

        window = tk.Toplevel(self.root)
        window.title("Origens, destinos e publicador")
        window.geometry("800x760")
        window.minsize(680, 650)
        window.transient(self.root)
        window.grab_set()

        outer = ttk.Frame(window, padding=16)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Roteamento de mensagens", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(
            outer,
            text=(
                "Cadastre um chat por linha. Cada origem pode enviar para um ou vários destinos. "
                "As alterações serão aplicadas reiniciando a conexão Telegram."
            ),
            wraplength=740,
        ).pack(anchor="w", pady=(4, 12))

        body = ttk.Frame(outer)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True, padx=(8, 0))

        ttk.Label(left, text="Canais/grupos de origem (um por linha)", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        sources_box = tk.Text(left, height=9, wrap="none", font=("Consolas", 9))
        sources_box.pack(fill="both", expand=True, pady=(5, 12))
        sources_box.insert("1.0", "\n".join(current.sources))

        ttk.Label(left, text="Canais/grupos de destino (um por linha)", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        destinations_box = tk.Text(left, height=9, wrap="none", font=("Consolas", 9))
        destinations_box.pack(fill="both", expand=True, pady=(5, 12))
        destinations_box.insert("1.0", "\n".join(current.destinations))

        ttk.Label(right, text="Relações de roteamento", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ttk.Label(
            right,
            text="Formato: @origem -> @destino1, @destino2\nUma regra por origem.",
            wraplength=350,
        ).pack(anchor="w", pady=(3, 5))
        routes_box = tk.Text(right, height=14, wrap="none", font=("Consolas", 9))
        routes_box.pack(fill="both", expand=True, pady=(0, 12))
        routes_box.insert("1.0", format_route_lines(current.routes))

        publisher = ttk.LabelFrame(right, text="Identidade que publica no destino", padding=10)
        publisher.pack(fill="x")
        mode_var = tk.StringVar(value=current.publisher_mode)
        ttk.Radiobutton(
            publisher, text="Minha conta pessoal (Telethon)", variable=mode_var, value="user"
        ).pack(anchor="w")
        ttk.Radiobutton(
            publisher, text="Meu bot (Telegram Bot API)", variable=mode_var, value="bot"
        ).pack(anchor="w", pady=(3, 0))
        ttk.Label(
            publisher,
            text="Token completo do BotFather (não é apenas o ID numérico):",
            wraplength=340,
        ).pack(anchor="w", pady=(10, 3))
        token_var = tk.StringVar(value=current.bot_token)
        token_entry = ttk.Entry(publisher, textvariable=token_var, show="•")
        token_entry.pack(fill="x")
        ttk.Label(
            publisher,
            text=(
                "A conta/telefone acima continua lendo as origens. O token define quem publica. "
                "No modo bot, adicione o bot como administrador dos destinos e dê permissão para enviar mensagens."
            ),
            wraplength=350,
            foreground="#555555",
        ).pack(anchor="w", pady=(7, 0))

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(12, 0))

        def read_lines(widget: tk.Text) -> tuple[str, ...]:
            return tuple(line.strip() for line in widget.get("1.0", "end").splitlines() if line.strip())

        def save() -> None:
            try:
                sources = read_lines(sources_box)
                destinations = read_lines(destinations_box)
                routes = parse_route_lines(routes_box.get("1.0", "end"))
                config = RoutingConfig(
                    sources=sources,
                    destinations=destinations,
                    routes=routes,
                    publisher_mode=mode_var.get(),
                    bot_token=token_var.get().strip(),
                )
                errors = config.validate()
                if errors:
                    messagebox.showerror("Revise o roteamento", "\n".join(errors), parent=window)
                    return
                RoutingConfigStore(self.settings.routing_config_path).save(config)
                self._refresh_routing_details()
                window.destroy()
                should_restart = messagebox.askyesno(
                    "Configuração salva",
                    "Deseja reiniciar a conexão Telegram agora para aplicar as novas origens, destinos e o publicador?",
                    parent=self.root,
                )
                if should_restart:
                    self._restart_runtime()
                else:
                    messagebox.showinfo(
                        "Reinicialização necessária",
                        "A configuração foi salva. Feche e abra o RelayAffiliatesBot para aplicar as alterações.",
                        parent=self.root,
                    )
            except Exception as exc:
                messagebox.showerror("Não foi possível salvar", str(exc), parent=window)

        ttk.Button(footer, text="Salvar configuração", command=save).pack(side="right")
        ttk.Button(footer, text="Cancelar", command=window.destroy).pack(side="right", padx=(0, 8))

    def _restart_runtime(self) -> None:
        self.status_var.set("REINICIANDO — aplicando origens, destinos e publicador")
        self._restart_attempts = 0
        try:
            if self.runtime is not None:
                self.runtime.request_stop()
        except Exception:
            logger.exception("Falha ao solicitar parada para reconfiguração.")
        self.root.after(250, self._finish_runtime_restart)

    def _finish_runtime_restart(self) -> None:
        self._restart_attempts += 1
        if self.runtime_thread is not None and self.runtime_thread.is_alive():
            if self._restart_attempts < 80:
                self.root.after(250, self._finish_runtime_restart)
                return
            messagebox.showerror(
                "Reinicialização pendente",
                "A conexão antiga não encerrou. Feche o programa e abra novamente para aplicar a configuração.",
            )
            return
        self._start_runtime()
        self.replay_future = None
        self.status_var.set("CONECTANDO — aplicando nova configuração")
        self._append_log("Reinício solicitado. O runtime está carregando o novo roteamento.")

    def _append_log(self, message: str) -> None:
        if self.log_widget is None or not self.log_widget.winfo_exists():
            return
        self.log_widget.configure(state="normal")
        self.log_widget.insert("end", message + "\n")
        line_count = int(self.log_widget.index("end-1c").split(".")[0])
        if line_count > 1200:
            self.log_widget.delete("1.0", f"{line_count - 1000}.0")
        self.log_widget.see("end")
        self.log_widget.configure(state="disabled")

    def _poll_runtime(self) -> None:
        try:
            while True:
                message = self.log_queue.get_nowait()
                if message.startswith("AUTH_INPUT_REQUIRED:"):
                    self._show_telegram_auth_prompt(message.split(":", 1)[1].strip())
                elif message.startswith("AUTH_FEEDBACK:"):
                    self._set_auth_feedback(message.split(":", 1)[1].strip())
                    self._append_log(message.split(":", 1)[1].strip())
                elif message.startswith("TELEGRAM_CODE_SENT:"):
                    detail = message.split(":", 1)[1].strip()
                    self._set_auth_feedback(detail)
                    self._append_log(detail)
                else:
                    self._append_log(message)
                if message.startswith("CONECTADO"):
                    self.status_var.set("CONECTADO — captura de novas mensagens ativa")
                elif message.startswith("Conexão Telegram encerrada"):
                    self.status_var.set("DESCONECTADO — captura pausada")
                elif message.startswith("ERRO FATAL"):
                    self.status_var.set("ERRO — verifique o registro de atividade")
                elif message.startswith("Conectando ao Telegram"):
                    self.status_var.set("CONECTANDO — autenticação e resolução dos canais")
        except queue.Empty:
            pass

        if time.monotonic() - self._last_conversion_refresh >= 3.0:
            self._refresh_conversion_log()

        if self.runtime is not None and self.replay_button is not None and self.replay_button.winfo_exists():
            if self.runtime.is_ready and self.replay_future is None:
                self.replay_button.configure(state="normal")
            elif not self.runtime.is_ready:
                self.replay_button.configure(state="disabled")

        if self.replay_future is not None and self.replay_future.done():
            future = self.replay_future
            self.replay_future = None
            try:
                summary = future.result()
                self.replay_status_var.set(summary.as_text())
                self._append_log("RESULTADO DA REPESCAGEM:\n" + summary.as_text())
                messagebox.showinfo("Repescagem concluída", summary.as_text())
            except Exception as exc:
                self.replay_status_var.set(f"Falha na repescagem: {exc}")
                self._append_log(f"FALHA NA REPESCAGEM: {type(exc).__name__}: {exc}")
                messagebox.showerror("Falha na repescagem", str(exc))

        self.root.after(200, self._poll_runtime)

    def _show_telegram_auth_prompt(self, kind: str) -> None:
        kind = kind.upper()
        if kind not in {"CODE", "PASSWORD"}:
            return
        if self.auth_dialog is not None and self.auth_dialog.winfo_exists():
            if self.auth_dialog_kind == kind:
                self.auth_dialog.lift()
                return
            self.auth_dialog.destroy()

        dialog = tk.Toplevel(self.root)
        dialog.title("Autenticação da conta Telegram")
        dialog.geometry("480x270" if kind == "CODE" else "480x230")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        self.auth_dialog = dialog
        self.auth_dialog_kind = kind

        card = ttk.Frame(dialog, padding=20)
        card.pack(fill="both", expand=True)
        title = "Código de verificação do Telegram" if kind == "CODE" else "Senha de verificação em duas etapas"
        ttk.Label(card, text=title, font=("Segoe UI", 14, "bold")).pack(anchor="w")
        if kind == "CODE":
            instruction = (
                "Confira a informação de entrega exibida abaixo: o Telegram decide se envia pelo aplicativo, SMS, "
                "ligação ou e-mail. Se indicar aplicativo, abra o Telegram em outro dispositivo já conectado. "
                "Digite apenas o código mais recente."
            )
        else:
            instruction = "Sua conta exige a senha de verificação em duas etapas (2FA). Ela não é a senha deste painel."
        ttk.Label(card, text=instruction, wraplength=430).pack(anchor="w", pady=(8, 12))

        value_var = tk.StringVar()
        entry = ttk.Entry(card, textvariable=value_var, width=42, show="•" if kind == "PASSWORD" else "")
        entry.pack(fill="x", pady=(0, 8))
        entry.focus_set()

        self.auth_feedback_var = tk.StringVar(value=self._auth_feedback_text)
        ttk.Label(
            card,
            textvariable=self.auth_feedback_var,
            wraplength=430,
            foreground="#9a3412",
        ).pack(anchor="w", pady=(0, 8))

        actions = ttk.Frame(card)
        actions.pack(fill="x", side="bottom")

        def submit(value: str | None = None) -> None:
            supplied = value if value is not None else value_var.get().strip()
            if not supplied:
                self._set_auth_feedback("Informe o valor solicitado para continuar.")
                return
            accepted = self.runtime.submit_auth_input(supplied) if self.runtime is not None else False
            if not accepted:
                self._set_auth_feedback("A solicitação expirou. Reinicie a conexão Telegram e tente novamente.")
                return
            dialog.destroy()
            self.auth_dialog = None
            self.auth_dialog_kind = None
            self._auth_feedback_text = ""

        if kind == "CODE":
            ttk.Button(actions, text="Solicitar novo código", command=lambda: submit("__RESEND__")).pack(side="left")
        ttk.Button(actions, text="Cancelar", command=lambda: submit("__CANCEL__")).pack(side="right", padx=(8, 0))
        ttk.Button(actions, text="Confirmar", command=submit).pack(side="right")
        entry.bind("<Return>", lambda _event: submit())
        dialog.protocol("WM_DELETE_WINDOW", lambda: submit("__CANCEL__"))

    def _set_auth_feedback(self, message: str) -> None:
        self._auth_feedback_text = message
        if self.auth_feedback_var is not None:
            self.auth_feedback_var.set(message)

    def _start_replay(self) -> None:
        if self.runtime is None or not self.runtime.is_ready:
            messagebox.showwarning("Telegram desconectado", "Aguarde a conexão Telegram ficar ativa.")
            return
        if self.replay_future is not None:
            messagebox.showinfo("Repescagem em andamento", "Já existe uma repescagem em execução.")
            return
        try:
            self.replay_future = self.runtime.request_replay_last_links(100)
            self.replay_status_var.set("Repescagem em andamento. A captura ao vivo continua ativa.")
            if self.replay_button is not None:
                self.replay_button.configure(state="disabled")
        except Exception as exc:
            messagebox.showerror("Não foi possível iniciar", str(exc))

    def _stop_runtime(self) -> None:
        if self.runtime is None or self.runtime.loop is None or not self.runtime.loop.is_running():
            self.status_var.set("Telegram já está desconectado.")
            return
        try:
            if self.runtime is not None:
                self.runtime.request_stop()
            self.status_var.set("ENCERRANDO — aguardando desconexão")
        except Exception as exc:
            messagebox.showerror("Falha ao encerrar", str(exc))

    def close(self) -> None:
        try:
            if self.auth_dialog is not None and self.auth_dialog.winfo_exists() and self.runtime is not None:
                self.runtime.submit_auth_input("__CANCEL__")
            if self.runtime is not None:
                stop_future = self.runtime.request_stop()
                if stop_future is not None:
                    stop_future.result(timeout=3)
            if self.runtime_thread is not None:
                self.runtime_thread.join(timeout=2)
        except Exception:
            logger.exception("Falha ao aguardar o encerramento do runtime.")
        self.root.destroy()


def launch_admin_panel(settings: Settings) -> None:
    AdminPanel(settings).run()
