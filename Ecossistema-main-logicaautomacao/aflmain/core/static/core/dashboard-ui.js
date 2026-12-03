(function () {
  const storage = {
    theme: 'scallora-theme',
    sidebar: 'scallora-sidebar',
    advanced: 'scallora-advanced-nav',
  };

  function setTheme(theme, persist = true) {
    const chosen = theme === 'dark' ? 'dark' : 'light';
    const root = document.documentElement;
    root.dataset.appTheme = chosen;
    root.dataset.bsTheme = chosen;
    try { localStorage.setItem(storage.theme, chosen); } catch (_) {}
    const csrf = document.cookie.split('; ').find((row) => row.startsWith('csrftoken='));
    const csrfToken = csrf ? decodeURIComponent(csrf.split('=')[1]) : '';
    if (persist && csrfToken && document.querySelector('.app-sidebar[data-user-theme]')) {
      fetch('/perfil/tema/', {
        method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/x-www-form-urlencoded', 'X-CSRFToken': csrfToken, 'X-Requested-With': 'XMLHttpRequest'},
        body: 'theme=' + encodeURIComponent(chosen),
      }).catch(() => {});
    }

    document.querySelectorAll('[data-theme-toggle]').forEach((button) => {
      const icon = button.querySelector('.bi');
      const label = button.querySelector('.action-label');
      const nextLabel = chosen === 'dark' ? 'Usar tema claro' : 'Usar tema escuro';
      button.setAttribute('aria-label', nextLabel);
      button.setAttribute('title', nextLabel);
      if (icon) icon.className = chosen === 'dark' ? 'bi bi-sun' : 'bi bi-moon-stars';
      if (label) label.textContent = chosen === 'dark' ? 'Tema claro' : 'Tema escuro';
    });
  }

  function setAdvancedExpanded(expanded, persist = true) {
    const trigger = document.querySelector('[data-sidebar-section-toggle="advanced"]');
    const panel = document.querySelector('[data-sidebar-section="advanced"]');
    if (!trigger || !panel) return;
    trigger.setAttribute('aria-expanded', String(Boolean(expanded)));
    panel.hidden = !expanded;
    if (persist) {
      try { localStorage.setItem(storage.advanced, expanded ? 'expanded' : 'collapsed'); } catch (_) {}
    }
  }

  function setSidebarCollapsed(collapsed) {
    const aside = document.querySelector('.app-sidebar');
    document.body.classList.toggle('sidebar-collapsed', collapsed);
    if (aside) aside.classList.toggle('is-collapsed', collapsed);
    const button = document.querySelector('[data-sidebar-toggle]');
    if (button) {
      button.setAttribute('aria-expanded', String(!collapsed));
      const icon = button.querySelector('.bi');
      const label = button.querySelector('.action-label');
      if (icon) icon.className = collapsed ? 'bi bi-layout-sidebar-inset' : 'bi bi-layout-sidebar';
      if (label) label.textContent = collapsed ? 'Expandir menu' : 'Recolher menu';
      button.setAttribute('title', collapsed ? 'Expandir menu' : 'Recolher menu');
    }
    try { localStorage.setItem(storage.sidebar, collapsed ? 'collapsed' : 'expanded'); } catch (_) {}
  }

  let theme = document.querySelector('.app-sidebar[data-user-theme]')?.dataset.userTheme || 'light';
  let collapsed = false;
  try {
    if (!document.querySelector('.app-sidebar[data-user-theme]')) {
      const savedTheme = localStorage.getItem(storage.theme);
      if (savedTheme === 'dark' || savedTheme === 'light') theme = savedTheme;
    }
    collapsed = localStorage.getItem(storage.sidebar) === 'collapsed';
  } catch (_) {}
  setTheme(theme, false);

  document.addEventListener('DOMContentLoaded', function () {
    setSidebarCollapsed(collapsed);

    const advancedTrigger = document.querySelector('[data-sidebar-section-toggle="advanced"]');
    if (advancedTrigger) {
      let advancedExpanded = advancedTrigger.dataset.active === 'true';
      try {
        const savedAdvanced = localStorage.getItem(storage.advanced);
        if (advancedTrigger.dataset.active !== 'true' && savedAdvanced) advancedExpanded = savedAdvanced === 'expanded';
      } catch (_) {}
      setAdvancedExpanded(advancedExpanded, false);
      advancedTrigger.addEventListener('click', () => {
        setAdvancedExpanded(advancedTrigger.getAttribute('aria-expanded') !== 'true');
      });
    }

    document.querySelectorAll('[data-theme-toggle]').forEach((button) => {
      button.addEventListener('click', function () {
        setTheme(document.documentElement.dataset.appTheme === 'dark' ? 'light' : 'dark');
        // Redraw existing Google Charts with colors matching the selected theme.
        window.dispatchEvent(new Event('scallora:themechange'));
      });
    });

    document.querySelectorAll('[data-sidebar-toggle]').forEach((button) => {
      button.addEventListener('click', function () {
        setSidebarCollapsed(!document.body.classList.contains('sidebar-collapsed'));
      });
    });

    document.querySelectorAll('.app-sidebar .nav-link').forEach((link) => {
      const label = link.querySelector('.nav-label');
      if (label && label.textContent.trim()) link.title = label.textContent.trim();
    });
  });
})();
