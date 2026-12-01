import inspect

from nicegui import ui


def safe_html(content: str):
    """Compatibilité automatique entre NiceGUI 2.x et 3.x."""
    if "sanitize" in inspect.signature(ui.html).parameters:
        return ui.html(content, sanitize=False)
    return ui.html(content)


THEME_HEAD_HTML = """
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet" />

<style>
:root, html[data-theme="dark"] {
  --bg: #080d0d;
  --surface-1: rgba(13, 21, 22, 0.84);
  --surface-2: rgba(18, 29, 30, 0.68);
  --card-solid: #0f1717;
  --card-glass: rgba(13, 21, 22, 0.82);
  --modal-bg: rgba(11, 18, 19, 0.92);
  --sub-card: rgba(18, 29, 30, 0.64);
  --txt: #edf2f7;
  --sub-txt: #94a3b8;
  --border: rgba(148, 163, 184, 0.16);
  --border-accent: rgba(56, 189, 248, 0.28);
  --border-solid: #1d2d2d;
  --accent: #10b981;
  --accent-soft: rgba(16, 185, 129, 0.13);
  --cyan: #38bdf8;
  --cyan-soft: rgba(56, 189, 248, 0.12);
  --warn: #f59e0b;
  --danger: #fb7185;
  --danger-solid: #e11d48;
  --dot-color: rgba(148, 163, 184, 0.11);
  --nav-bg: rgba(10, 16, 17, 0.82);
  --sidebar-bg: rgba(9, 15, 16, 0.90);
  --nav-border: rgba(148, 163, 184, 0.14);
  --pill-bg: linear-gradient(135deg, rgba(56, 189, 248, 0.18), rgba(16, 185, 129, 0.16));
  --pill-border: rgba(56, 189, 248, 0.30);
  --pill-shadow: 0 4px 16px rgba(0, 0, 0, 0.26), inset 0 1px 0 rgba(255, 255, 255, 0.12);
  --btn-bg: rgba(18, 29, 30, 0.82);
  --btn-border: rgba(148, 163, 184, 0.20);
  --skel-a: rgba(148, 163, 184, 0.08);
  --skel-b: rgba(56, 189, 248, 0.16);
  --shadow-sm: 0 2px 10px rgba(0, 0, 0, 0.18);
  --shadow-md: 0 10px 30px rgba(0, 0, 0, 0.28);
  --shadow-lg: 0 24px 64px rgba(0, 0, 0, 0.52);
  color-scheme: dark;
}

html[data-theme="light"] {
  --bg: #f3f6f7;
  --surface-1: rgba(255, 255, 255, 0.92);
  --surface-2: rgba(241, 245, 249, 0.86);
  --card-solid: #ffffff;
  --card-glass: rgba(255, 255, 255, 0.90);
  --modal-bg: rgba(250, 252, 252, 0.95);
  --sub-card: rgba(241, 246, 247, 0.84);
  --txt: #0f172a;
  --sub-txt: #334155;
  --border: rgba(15, 23, 42, 0.11);
  --border-accent: rgba(2, 132, 199, 0.26);
  --border-solid: #cbd5e1;
  --accent: #059669;
  --accent-soft: rgba(5, 150, 105, 0.10);
  --cyan: #0284c7;
  --cyan-soft: rgba(2, 132, 199, 0.10);
  --warn: #d97706;
  --danger: #e11d48;
  --danger-solid: #dc2626;
  --dot-color: rgba(15, 23, 42, 0.08);
  --nav-bg: rgba(255, 255, 255, 0.84);
  --sidebar-bg: rgba(248, 250, 251, 0.94);
  --nav-border: rgba(15, 23, 42, 0.10);
  --pill-bg: linear-gradient(135deg, rgba(2, 132, 199, 0.12), rgba(5, 150, 105, 0.10));
  --pill-border: rgba(2, 132, 199, 0.28);
  --pill-shadow: 0 3px 12px rgba(2, 132, 199, 0.10), inset 0 1px 0 rgba(255, 255, 255, 0.9);
  --btn-bg: rgba(255, 255, 255, 0.92);
  --btn-border: rgba(15, 23, 42, 0.14);
  --skel-a: rgba(15, 23, 42, 0.05);
  --skel-b: rgba(2, 132, 199, 0.12);
  --shadow-sm: 0 2px 8px rgba(15, 23, 42, 0.05);
  --shadow-md: 0 8px 24px rgba(15, 23, 42, 0.08);
  --shadow-lg: 0 22px 54px rgba(15, 23, 42, 0.16);
  color-scheme: light;
}

/* Transition onde circulaire (View Transitions API) */
::view-transition-old(root),
::view-transition-new(root) {
  animation: none;
  mix-blend-mode: normal;
  will-change: clip-path;
}
::view-transition-old(root) { z-index: 1; }
::view-transition-new(root) { z-index: 9999; }

html.cb-no-trans,
html.cb-no-trans *,
html.cb-no-trans *::before,
html.cb-no-trans *::after {
  transition: none !important;
}

html, body {
  margin: 0;
  padding: 0;
  min-height: 100vh;
  background-color: var(--bg) !important;
  color: var(--txt) !important;
  font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
  -webkit-font-smoothing: antialiased;
}
body::before {
  content: "";
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background-image:
    radial-gradient(circle at 14% 0%, var(--cyan-soft) 0%, transparent 40%),
    radial-gradient(circle at 86% 6%, var(--accent-soft) 0%, transparent 38%),
    radial-gradient(var(--dot-color) 1.3px, transparent 1.3px);
  background-size: 100% 100%, 100% 100%, 26px 26px;
}

.q-page, .q-layout, .nicegui-content {
  background: transparent !important;
  padding: 0 !important;
  margin: 0 !important;
  max-width: 100% !important;
}

::-webkit-scrollbar { width: 7px; height: 7px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--border-solid); border-radius: 99px; }
::-webkit-scrollbar-thumb:hover { background: var(--cyan); }

/* Notifications Quasar harmonisées */
.q-notification {
  background: var(--modal-bg) !important;
  color: var(--txt) !important;
  border: 1px solid var(--border-accent) !important;
  border-radius: 12px !important;
  backdrop-filter: blur(18px) saturate(160%);
  box-shadow: var(--shadow-md) !important;
  font-family: 'Plus Jakarta Sans', sans-serif !important;
}
.q-notification--positive { border-left: 3.5px solid var(--accent) !important; }
.q-notification--negative { border-left: 3.5px solid var(--danger-solid) !important; }
.q-notification--warning { border-left: 3.5px solid var(--warn) !important; }
.q-notification--info { border-left: 3.5px solid var(--cyan) !important; }
.q-notification .q-icon { opacity: 0.9; }

/* Champs Quasar harmonisés */
.q-field--outlined .q-field__control {
  background: var(--card-glass) !important;
  border-radius: 10px !important;
}
.q-field--outlined .q-field__control:before { border-color: var(--border) !important; }
.q-field--outlined.q-field--highlighted .q-field__control:after {
  border-color: var(--cyan) !important;
  border-width: 1.5px !important;
}
.q-field__label, .q-field__native, .q-field__input, .q-select__dropdown-icon { color: var(--txt) !important; }
.q-menu {
  background: var(--card-solid) !important;
  border: 1px solid var(--border) !important;
  border-radius: 12px !important;
  color: var(--txt) !important;
  box-shadow: var(--shadow-md) !important;
}

/* Dialogues & Slide-over Drawers Quasar */
.q-dialog__backdrop {
  background: rgba(5, 10, 12, 0.42) !important;
  backdrop-filter: blur(4px);
  transition: opacity 0.24s ease !important;
}
.q-dialog__inner--right {
  padding: 0 !important;
}
.q-transition--fade-enter-active,
.q-transition--fade-leave-active {
  transition: opacity 0.22s cubic-bezier(0.22, 1, 0.36, 1), transform 0.22s cubic-bezier(0.22, 1, 0.36, 1) !important;
}
.q-transition--fade-enter-from,
.q-transition--fade-leave-to {
  opacity: 0 !important;
  transform: scale(0.975) translateY(6px);
}

/* Chiffres tabulaires (alignement précis des tableaux et métriques) */
.tabular-nums, .kpi-value, .mono-tag, .yield-tag, .stock-pill,
.stock-table-row, .cat-table-row {
  font-variant-numeric: tabular-nums;
}

/* Skeleton Loaders */
@keyframes cbShimmer {
  0% { background-position: -220% 0; }
  100% { background-position: 220% 0; }
}
.skeleton-box, .skeleton-line {
  background: linear-gradient(90deg, var(--skel-a) 25%, var(--skel-b) 50%, var(--skel-a) 75%);
  background-size: 220% 100%;
  animation: cbShimmer 1.35s ease-in-out infinite;
  border-radius: 8px;
}
.skeleton-line { height: 13px; margin-bottom: 9px; }
.skeleton-box { width: 100%; height: 108px; }

/* Badges copiables en 1 clic + Toast */
.copyable-tag {
  cursor: pointer;
  transition: border-color 0.16s ease, box-shadow 0.16s ease, transform 0.12s ease;
  user-select: none;
}
.copyable-tag:hover {
  border-color: var(--cyan) !important;
  box-shadow: 0 0 10px var(--cyan-soft);
  transform: translateY(-1px);
}
#cb-copy-toast {
  position: fixed;
  bottom: 24px;
  right: 26px;
  z-index: 99999;
  padding: 9px 15px;
  border-radius: 10px;
  background: var(--modal-bg);
  backdrop-filter: blur(18px);
  border: 1px solid var(--accent);
  color: var(--txt);
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.78rem;
  font-weight: 600;
  box-shadow: var(--shadow-md);
  opacity: 0;
  transform: translateY(10px);
  pointer-events: none;
  transition: opacity 0.2s ease, transform 0.2s ease;
}
#cb-copy-toast.show { opacity: 1; transform: translateY(0); }

#mol-canvas {
  position: fixed;
  inset: 0;
  width: 100vw;
  height: 100vh;
  pointer-events: none;
  z-index: 0;
  opacity: 0.65;
}

/* =================================================================
   ARCHITECTURE HYBRIDE : SIDEBAR RÉTRACTABLE + TOPBAR FIXE COMPACTE
   ================================================================= */
.app-layout {
  position: relative;
  z-index: 1;
  display: flex;
  min-height: 100vh;
  width: 100%;
}

.cb-sidebar {
  position: sticky;
  top: 0;
  height: 100vh;
  width: 248px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: var(--sidebar-bg);
  backdrop-filter: blur(22px) saturate(165%);
  -webkit-backdrop-filter: blur(22px) saturate(165%);
  border-right: 1px solid var(--nav-border);
  z-index: 60;
  transition: width 0.24s cubic-bezier(0.22, 1, 0.36, 1), transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.sb-brand {
  height: 56px;
  padding: 0 14px;
  display: flex;
  align-items: center;
  gap: 10px;
  border-bottom: 1px solid var(--nav-border);
  flex-shrink: 0;
  cursor: pointer;
}
.sb-logo svg {
  width: 34px;
  height: 34px;
  display: block;
  flex-shrink: 0;
}
.sb-brand-title {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 1.08rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--txt);
  white-space: nowrap;
  overflow: hidden;
}

.sb-lab-zone {
  padding: 12px 12px 6px 12px;
  flex-shrink: 0;
}
.sb-lab-btn {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 11px;
  border-radius: 10px;
  background: var(--accent-soft);
  border: 1px solid rgba(16, 185, 129, 0.30);
  color: var(--txt);
  font-family: 'Plus Jakarta Sans', sans-serif;
  font-size: 0.80rem;
  font-weight: 700;
  cursor: pointer;
  text-align: left;
  transition: border-color 0.16s ease, box-shadow 0.16s ease;
}
.sb-lab-btn:hover {
  border-color: var(--accent);
  box-shadow: 0 0 12px var(--accent-soft);
}
.sb-lab-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sb-nav {
  flex: 1;
  overflow-y: auto;
  padding: 10px 10px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.sb-section-lbl {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.64rem;
  text-transform: uppercase;
  letter-spacing: 0.10em;
  color: var(--sub-txt);
  padding: 8px 10px 4px 10px;
  opacity: 0.78;
}
.sb-item {
  position: relative;
  width: 100%;
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 9px 11px;
  border: 1px solid transparent;
  border-radius: 10px;
  background: transparent;
  color: var(--sub-txt);
  font-family: 'Plus Jakarta Sans', sans-serif;
  font-size: 0.85rem;
  font-weight: 600;
  cursor: pointer;
  text-align: left;
  white-space: nowrap;
  transition: background-color 0.16s ease, color 0.16s ease, border-color 0.16s ease;
}
.sb-item svg {
  width: 18px;
  height: 18px;
  flex-shrink: 0;
  opacity: 0.82;
}
.sb-item:hover {
  color: var(--txt);
  background: var(--sub-card);
}
.sb-item.active {
  color: var(--txt);
  background: var(--pill-bg);
  border-color: var(--pill-border);
  box-shadow: var(--pill-shadow);
}
.sb-item.active svg {
  color: var(--cyan);
  opacity: 1;
}
.sb-item-lbl {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sb-footer {
  padding: 12px;
  border-top: 1px solid var(--nav-border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-shrink: 0;
}

/* État Sidebar repliée (bureau) */
html.sb-collapsed .cb-sidebar { width: 70px; }
html.sb-collapsed .sb-hide { display: none !important; }
html.sb-collapsed .sb-brand { justify-content: center; padding: 0 8px; }
html.sb-collapsed .sb-lab-zone { padding: 10px 10px 4px 10px; }
html.sb-collapsed .sb-lab-btn { justify-content: center; padding: 9px 6px; }
html.sb-collapsed .sb-item { justify-content: center; padding: 10px; }
html.sb-collapsed .sb-item .tab-badge {
  position: absolute;
  top: 3px;
  right: 4px;
  padding: 0 4px;
  font-size: 0.60rem;
}
html.sb-collapsed .sb-footer { justify-content: center; padding: 10px 8px; }

/* Backdrop mobile pour la sidebar */
.cb-sb-backdrop {
  display: none;
  position: fixed;
  inset: 0;
  background: rgba(5, 10, 12, 0.52);
  backdrop-filter: blur(3px);
  z-index: 55;
}
.cb-mobile-btn { display: none !important; }

/* Colonne principale + Topbar fixe ultra-compacte */
.cb-main-wrap {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}
.cb-topbar {
  position: sticky;
  top: 0;
  z-index: 40;
  height: 56px;
  padding: 0 22px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  background: var(--nav-bg);
  backdrop-filter: blur(20px) saturate(165%);
  -webkit-backdrop-filter: blur(20px) saturate(165%);
  border-bottom: 1px solid var(--nav-border);
}
.cb-topbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.cb-topbar-title {
  margin: 0;
  font-size: 0.98rem;
  font-weight: 700;
  color: var(--txt);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.cb-topbar-sub {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.68rem;
  color: var(--sub-txt);
  white-space: nowrap;
}
.cb-topbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.cb-content {
  flex: 1;
  width: 100%;
  max-width: 1440px;
  margin: 0 auto;
  padding: 20px 24px 32px 24px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
}

/* Responsive Sidebar -> Tiroir mobile sous 960px */
@media (max-width: 960px) {
  .cb-sidebar {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    width: 260px !important;
    transform: translateX(-100%);
    box-shadow: var(--shadow-lg);
  }
  html.sb-mobile-open .cb-sidebar { transform: translateX(0); }
  html.sb-mobile-open .cb-sb-backdrop { display: block; }
  html.sb-collapsed .sb-hide { display: initial !important; }
  html.sb-collapsed .sb-brand { justify-content: flex-start; padding: 0 14px; }
  html.sb-collapsed .sb-item { justify-content: flex-start; padding: 9px 11px; }
  html.sb-collapsed .sb-lab-btn { justify-content: space-between; padding: 8px 11px; }
  .cb-desktop-collapse { display: none !important; }
  .cb-mobile-btn { display: inline-flex !important; }
  .cb-topbar { padding: 0 14px; }
  .cb-topbar-sub { display: none; }
  .cb-content { padding: 16px 14px 28px 14px; }
}
@media (max-width: 600px) {
  .spot-label-txt, .user-role-hide { display: none; }
}

.version-pill {
  display: inline-flex;
  align-items: center;
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.68rem;
  font-weight: 600;
  line-height: 1.2;
  color: var(--cyan);
  background: var(--cyan-soft);
  border: 1px solid var(--border-accent);
  padding: 2px 7px;
  border-radius: 999px;
  letter-spacing: 0.04em;
}
.auth-card h1, .onboarding-shell h1 { line-height: 1.15; }

.section-kicker {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.68rem;
  text-transform: uppercase;
  letter-spacing: 0.10em;
  color: var(--cyan);
  font-weight: 600;
}

.cb-logo-wrap {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  user-select: none;
}
.cb-logo-wrap svg { width: 96px; height: 96px; overflow: visible; }

.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 11px;
  border-radius: 999px;
  background: var(--sub-card);
  border: 1px solid var(--border);
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.71rem;
  color: var(--sub-txt);
  max-width: 100%;
  overflow: hidden;
  white-space: nowrap;
}
.kbd-hint {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.68rem;
  padding: 2px 6px;
  border-radius: 5px;
  background: var(--sub-card);
  border: 1px solid var(--border);
  color: var(--cyan);
}
.status-dot { width: 7.5px; height: 7.5px; border-radius: 50%; display: inline-block; flex-shrink: 0; }
.status-ok { background: #10b981; box-shadow: 0 0 7px rgba(16, 185, 129, 0.7); }
.status-warn { background: #d97706; box-shadow: 0 0 7px rgba(217, 119, 6, 0.7); }
.status-err { background: #e11d48; box-shadow: 0 0 7px rgba(225, 29, 72, 0.7); }

.glass-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  background: var(--btn-bg);
  border: 1px solid var(--btn-border);
  color: var(--txt);
  border-radius: 9px;
  padding: 7px 13px;
  font-family: 'Plus Jakarta Sans', sans-serif;
  font-size: 0.81rem;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: border-color 0.16s ease, box-shadow 0.16s ease, color 0.16s ease, background-color 0.16s ease;
}
.glass-btn:hover { border-color: var(--cyan); color: var(--cyan); box-shadow: 0 0 12px var(--cyan-soft); }
.glass-btn-accent {
  background: linear-gradient(135deg, var(--accent), var(--cyan));
  color: #ffffff !important;
  border-color: transparent;
}
.glass-btn-accent:hover { filter: brightness(1.07); color: #ffffff !important; box-shadow: 0 4px 16px var(--accent-soft); }
.glass-btn-danger {
  border-color: rgba(225, 29, 72, 0.42);
  color: var(--danger);
}
.glass-btn-danger:hover {
  border-color: var(--danger-solid);
  color: var(--danger-solid);
  box-shadow: 0 0 12px rgba(225, 29, 72, 0.18);
}
.icon-btn { width: 36px; height: 36px; padding: 0; }
.icon-btn svg { width: 18px; height: 18px; }

.tab-badge {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.66rem;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(225, 29, 72, 0.16);
  color: #fb7185;
  border: 1px solid rgba(225, 29, 72, 0.35);
}
html[data-theme="light"] .tab-badge { color: #be123c; background: rgba(225, 29, 72, 0.10); }

.main-content { flex: 1; }
.tab-panel { display: none; }
.tab-panel.active { display: block; animation: panelFadeIn 0.2s ease-out; }
@keyframes panelFadeIn {
  from { opacity: 0; transform: translateY(4px); }
  to { opacity: 1; transform: translateY(0); }
}

/* Barre de filtres fixe (sticky) sous la topbar */
.sticky-bar {
  position: sticky;
  top: 56px;
  z-index: 25;
  background: var(--nav-bg);
  backdrop-filter: blur(18px) saturate(160%);
  -webkit-backdrop-filter: blur(18px) saturate(160%);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 12px 14px;
  margin-bottom: 16px;
  box-shadow: var(--shadow-sm);
}

/* Sélecteur segmenté (Cartes / Tableau / Vue scindée) */
.view-seg {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 3px;
  border-radius: 10px;
  background: var(--sub-card);
  border: 1px solid var(--border);
}
.view-seg-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 10px;
  border: 1px solid transparent;
  border-radius: 7px;
  background: transparent;
  color: var(--sub-txt);
  font-family: 'Plus Jakarta Sans', sans-serif;
  font-size: 0.76rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s ease;
}
.view-seg-btn:hover { color: var(--txt); }
.view-seg-btn.active {
  background: var(--card-solid);
  border-color: var(--border-accent);
  color: var(--cyan);
  box-shadow: var(--shadow-sm);
}

/* Tuiles KPI */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(205px, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}
.kpi-card {
  background: var(--card-glass);
  border: 1px solid var(--border);
  border-radius: 13px;
  padding: 15px 18px;
  box-shadow: var(--shadow-sm);
  transition: transform 0.16s ease, border-color 0.16s ease;
}
.kpi-card:hover { transform: translateY(-2px); border-color: var(--border-accent); }
.kpi-label {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.68rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--sub-txt);
  margin-bottom: 5px;
}
.kpi-value { font-family: 'JetBrains Mono', monospace; font-size: 1.65rem; font-weight: 600; color: var(--txt); }

/* Cartes épurées (sans surcouches décoratives superflues) */
.hud-card {
  position: relative;
  background: var(--card-glass);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 20px 22px;
  box-shadow: var(--shadow-sm);
}
.hud-card h2 { margin: 4px 0 10px 0; font-size: 1.2rem; font-weight: 700; color: var(--txt); }
.muted-text { margin: 0; color: var(--sub-txt); font-size: 0.90rem; line-height: 1.6; }
.muted-small { color: var(--sub-txt); font-size: 0.77rem; }

/* État vide guidé */
.empty-state {
  background: var(--card-glass);
  border: 1px dashed var(--border-accent);
  border-radius: 16px;
  padding: 36px 24px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}
.empty-state h3 { margin: 4px 0 0 0; font-size: 1.12rem; font-weight: 700; color: var(--txt); }
.empty-state p { margin: 0 0 8px 0; max-width: 480px; color: var(--sub-txt); font-size: 0.87rem; line-height: 1.55; }

/* Grilles responsives partagées (demi-écran, tablette, mobile) */
.filter-bar {
  display: grid;
  grid-template-columns: 2fr 1fr 1fr 1fr auto;
  gap: 10px;
  align-items: center;
  margin-bottom: 10px;
}
.filter-subbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}
.r-grid-quickmove {
  display: grid;
  grid-template-columns: 2fr 0.9fr 0.7fr auto auto;
  gap: 10px;
  align-items: center;
}
.r-grid-stock-filters {
  display: grid;
  grid-template-columns: 2fr 1.2fr auto auto auto;
  gap: 10px;
  align-items: center;
}
.r-grid-stock-filters-ro {
  display: grid;
  grid-template-columns: 2fr 1.2fr auto auto;
  gap: 10px;
  align-items: center;
}
.r-grid-admin-lab {
  display: grid;
  grid-template-columns: 1.2fr 1fr auto auto auto;
  gap: 10px;
  align-items: center;
}
.r-grid-activity {
  display: grid;
  grid-template-columns: 1fr 1fr auto;
  gap: 10px;
  align-items: center;
  margin-bottom: 14px;
}
.r-grid-4 {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}
@media (max-width: 1080px) {
  .filter-bar { grid-template-columns: 1fr 1fr; }
  .r-grid-quickmove { grid-template-columns: 1fr 1fr; }
  .r-grid-stock-filters, .r-grid-stock-filters-ro { grid-template-columns: 1fr 1fr; }
  .r-grid-admin-lab { grid-template-columns: 1fr 1fr; }
}
@media (max-width: 640px) {
  .filter-bar, .r-grid-quickmove, .r-grid-stock-filters,
  .r-grid-stock-filters-ro, .r-grid-admin-lab, .r-grid-activity {
    grid-template-columns: 1fr;
  }
  .r-grid-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

.catalog-meta-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.74rem;
  color: var(--sub-txt);
}

/* Grille Cartes Catalogue */
.catalog-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}
@media (max-width: 860px) { .catalog-grid { grid-template-columns: 1fr; } }

.mol-card {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background: var(--card-glass);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 16px 18px;
  cursor: pointer;
  overflow: hidden;
  box-shadow: var(--shadow-sm);
  transition: transform 0.16s ease, border-color 0.16s ease, box-shadow 0.18s ease;
}
.mol-card:hover {
  transform: translateY(-2px);
  border-color: var(--border-accent);
  box-shadow: var(--shadow-md);
}
.mol-card-missing { border-left: 4px solid var(--danger-solid) !important; }
.mol-card-missing:hover { border-color: var(--danger); }
.hex-watermark { display: none; }

/* Vue Tableau dense du Catalogue */
.cat-table-wrap {
  background: var(--card-glass);
  border: 1px solid var(--border);
  border-radius: 14px;
  overflow: hidden;
  box-shadow: var(--shadow-sm);
}
.cat-table-head, .cat-table-row {
  display: grid;
  grid-template-columns: 2.1fr 1.2fr 1.4fr 0.75fr 1.1fr auto;
  gap: 12px;
  align-items: center;
  padding: 10px 16px;
}
.cat-table-head {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.67rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--sub-txt);
  background: var(--sub-card);
  border-bottom: 1px solid var(--border);
}
.cat-table-row {
  border-bottom: 1px solid var(--border);
  cursor: pointer;
  transition: background-color 0.14s ease;
}
.cat-table-row:last-child { border-bottom: none; }
.cat-table-row:hover { background: var(--cyan-soft); }
.cat-table-row-missing { border-left: 3.5px solid var(--danger-solid); }
@media (max-width: 900px) {
  .cat-table-head { display: none; }
  .cat-table-row { grid-template-columns: 1fr; gap: 6px; padding: 12px 14px; }
}

/* Vue Scindée (Master-Detail) du Catalogue */
.split-layout {
  display: grid;
  grid-template-columns: minmax(270px, 340px) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.split-list {
  background: var(--card-glass);
  border: 1px solid var(--border);
  border-radius: 14px;
  max-height: calc(100vh - 210px);
  overflow-y: auto;
  padding: 6px;
  position: sticky;
  top: 175px;
}
.split-item {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--txt);
  text-align: left;
  cursor: pointer;
  margin-bottom: 4px;
  transition: background-color 0.14s ease, border-color 0.14s ease;
}
.split-item:hover { background: var(--sub-card); }
.split-item.active {
  background: var(--pill-bg);
  border-color: var(--pill-border);
}
.split-item-missing { border-left: 3px solid var(--danger-solid); }
.split-detail {
  background: var(--card-glass);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 20px 22px;
  min-height: 460px;
  box-shadow: var(--shadow-sm);
}
@media (max-width: 900px) {
  .split-layout { grid-template-columns: 1fr; }
  .split-list { position: static; max-height: 280px; }
}

.mol-card-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; margin-bottom: 10px; }
.mol-title { margin: 0; font-size: 1.06rem; font-weight: 700; color: var(--txt); line-height: 1.25; }
.mol-subrow { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 5px; }
.mono-tag {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.70rem;
  color: var(--cyan);
  background: var(--cyan-soft);
  border: 1px solid var(--border-accent);
  padding: 2px 7px;
  border-radius: 6px;
}
.yield-tag {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.70rem;
  color: var(--accent);
  background: var(--accent-soft);
  border: 1px solid rgba(16, 185, 129, 0.28);
  padding: 2px 7px;
  border-radius: 6px;
}
.stock-pill {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.68rem;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
}
.stock-ok { background: rgba(16, 185, 129, 0.13); color: var(--accent); border: 1px solid rgba(16, 185, 129, 0.30); }
.stock-low { background: rgba(245, 158, 11, 0.13); color: var(--warn); border: 1px solid rgba(245, 158, 11, 0.32); }
.stock-empty { background: rgba(225, 29, 72, 0.14); color: var(--danger); border: 1px solid rgba(225, 29, 72, 0.35); }

.fav-btn {
  background: transparent;
  border: 1px solid var(--border);
  border-radius: 8px;
  width: 30px;
  height: 30px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: var(--sub-txt);
  font-size: 0.95rem;
  flex-shrink: 0;
  transition: all 0.16s ease;
}
.fav-btn:hover { border-color: #f59e0b; color: #f59e0b; }
.fav-btn.is-fav { background: rgba(245, 158, 11, 0.13); border-color: rgba(245, 158, 11, 0.42); color: #f59e0b; }

.mol-card-body { display: grid; grid-template-columns: 1fr 138px; gap: 12px; align-items: center; }
@media (max-width: 520px) { .mol-card-body { grid-template-columns: 1fr; } }
.mol-preview-box {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 112px;
  border-radius: 10px;
  background: var(--sub-card);
  border: 1px solid var(--border);
  padding: 6px;
  overflow: hidden;
}
.mol-preview-box img { max-width: 100%; max-height: 100%; object-fit: contain; }

html[data-theme="dark"] .mol-2d-adaptive,
html[data-theme="dark"] .rxn-svg-adaptive {
  filter: invert(1) hue-rotate(180deg) brightness(1.08) contrast(1.10);
  mix-blend-mode: screen;
}
html[data-theme="light"] .mol-2d-adaptive,
html[data-theme="light"] .rxn-svg-adaptive { mix-blend-mode: multiply; }

.rx-line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-bottom: 7px; }
.rx-pill {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--txt);
  background: var(--sub-card);
  border: 1px solid var(--border);
  padding: 3px 8px;
  border-radius: 7px;
}
.rx-pill-click {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 0.79rem;
  font-weight: 600;
  color: var(--cyan);
  background: var(--cyan-soft);
  border: 1px solid var(--border-accent);
  padding: 5px 10px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.16s ease;
}
.rx-pill-click:hover { border-color: var(--cyan); box-shadow: 0 0 10px var(--cyan-soft); }
.rea-pill-click {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.79rem;
  font-weight: 600;
  color: var(--txt);
  background: var(--sub-card);
  border: 1px solid var(--border);
  padding: 5px 10px;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.16s ease;
}
.rea-pill-click:hover { border-color: var(--accent); color: var(--accent); }
.mol-info-line { font-size: 0.79rem; color: var(--sub-txt); margin: 4px 0; line-height: 1.45; }
.mol-info-line strong { color: var(--txt); font-weight: 600; }

/* Pictogrammes SGH SVG */
.sgh-row { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin-top: 7px; }
.sgh-item {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 3px 5px;
  border-radius: 7px;
  background: var(--sub-card);
  border: 1px solid var(--border);
}
.sgh-svg { width: 30px; height: 30px; display: block; }
.sgh-item span { font-family: 'JetBrains Mono', monospace; font-size: 0.59rem; color: var(--sub-txt); }

/* Panneaux latéraux glissants (Slide-over Drawers) + Modales */
.cb-drawer-card {
  width: min(860px, 95vw) !important;
  max-width: 95vw !important;
  height: 100vh !important;
  max-height: 100vh !important;
  overflow-y: auto;
  background: var(--modal-bg) !important;
  backdrop-filter: blur(26px) saturate(170%);
  -webkit-backdrop-filter: blur(26px) saturate(170%);
  border-left: 1px solid var(--border-accent) !important;
  border-radius: 18px 0 0 18px !important;
  padding: 22px 26px !important;
  color: var(--txt) !important;
  box-shadow: var(--shadow-lg) !important;
  margin: 0 !important;
}
.cb-drawer-sm {
  width: min(560px, 95vw) !important;
}
@media (max-width: 640px) {
  .cb-drawer-card, .cb-drawer-sm {
    width: 100vw !important;
    max-width: 100vw !important;
    border-radius: 0 !important;
    padding: 16px 16px !important;
  }
}

.cb-modal-card {
  width: min(1020px, 94vw) !important;
  max-width: 94vw !important;
  max-height: 90vh;
  overflow-y: auto;
  background: var(--modal-bg) !important;
  backdrop-filter: blur(24px) saturate(170%);
  border: 1px solid var(--border-accent) !important;
  border-radius: 16px !important;
  padding: 22px 24px !important;
  color: var(--txt) !important;
  box-shadow: var(--shadow-lg) !important;
}
.cb-inspector-card {
  width: min(820px, 92vw) !important;
  max-width: 92vw !important;
  max-height: 88vh;
  overflow-y: auto;
  background: var(--modal-bg) !important;
  backdrop-filter: blur(24px) saturate(175%);
  border: 1px solid var(--border-accent) !important;
  border-radius: 16px !important;
  padding: 22px 24px !important;
  color: var(--txt) !important;
  box-shadow: var(--shadow-lg) !important;
}
.cb-confirm-card {
  width: min(440px, 92vw) !important;
  max-width: 92vw !important;
  background: var(--modal-bg) !important;
  backdrop-filter: blur(24px) saturate(175%);
  border: 1px solid var(--danger) !important;
  border-radius: 16px !important;
  padding: 22px 24px !important;
  color: var(--txt) !important;
  box-shadow: var(--shadow-lg) !important;
}
.cb-spotlight-card {
  width: min(620px, 92vw) !important;
  max-width: 92vw !important;
  background: var(--modal-bg) !important;
  backdrop-filter: blur(26px) saturate(180%);
  border: 1px solid var(--border-accent) !important;
  border-radius: 16px !important;
  padding: 18px 20px !important;
  color: var(--txt) !important;
  box-shadow: var(--shadow-lg) !important;
}
.spotlight-item {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 12px;
  border-radius: 9px;
  border: 1px solid transparent;
  background: var(--sub-card);
  color: var(--txt);
  cursor: pointer;
  text-align: left;
  margin-bottom: 6px;
  transition: all 0.14s ease;
}
.spotlight-item:hover,
.spotlight-item.is-selected {
  border-color: var(--cyan);
  background: var(--cyan-soft);
}

.modal-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 16px;
  flex-wrap: wrap;
}
.modal-grid { display: grid; grid-template-columns: 1.2fr 1fr; gap: 16px; }
@media (max-width: 820px) { .modal-grid { grid-template-columns: 1fr; } }

.detail-box {
  background: var(--sub-card);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 14px 16px;
  margin-bottom: 14px;
}
.detail-title {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.70rem;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  color: var(--cyan);
  font-weight: 600;
  margin-bottom: 10px;
}
.kv-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
@media (max-width: 520px) { .kv-grid { grid-template-columns: 1fr; } }
.kv-item {
  background: var(--card-glass);
  border: 1px solid var(--border);
  border-radius: 9px;
  padding: 9px 11px;
}
.kv-label { font-family: 'JetBrains Mono', monospace; font-size: 0.65rem; text-transform: uppercase; color: var(--sub-txt); }
.kv-val { font-size: 0.85rem; font-weight: 600; color: var(--txt); margin-top: 2px; word-break: break-word; }

.rxn-canvas-box {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 12px;
  border-radius: 10px;
  background: var(--card-glass);
  border: 1px solid var(--border);
  min-height: 108px;
  overflow: hidden;
}
.rxn-canvas-box img { max-width: 100%; max-height: 170px; object-fit: contain; }
.viewer-3d-frame { width: 100%; height: 245px; border: 1px solid var(--border); border-radius: 10px; background: var(--card-solid); }

/* Tableau compact Inventaire */
.stock-table-wrap {
  background: var(--card-glass);
  border: 1px solid var(--border);
  border-radius: 14px;
  overflow: hidden;
  box-shadow: var(--shadow-sm);
}
.stock-table-head, .stock-table-row {
  display: grid;
  grid-template-columns: 2.1fr 1.1fr 1.4fr 1.1fr auto;
  gap: 12px;
  align-items: center;
  padding: 10px 16px;
}
.stock-table-head {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.67rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--sub-txt);
  background: var(--sub-card);
  border-bottom: 1px solid var(--border);
}
.stock-table-row {
  border-bottom: 1px solid var(--border);
  transition: background-color 0.14s ease;
}
.stock-table-row:last-child { border-bottom: none; }
.stock-table-row:hover { background: var(--cyan-soft); }
@media (max-width: 920px) {
  .stock-table-head { display: none; }
  .stock-table-row { grid-template-columns: 1fr; gap: 8px; padding: 12px 14px; }
}
.gauge-track {
  width: 100%;
  height: 6.5px;
  border-radius: 99px;
  background: var(--border-solid);
  overflow: hidden;
  margin-top: 5px;
}
.gauge-fill-ok { height: 100%; background: linear-gradient(90deg, var(--accent), var(--cyan)); border-radius: 99px; }
.gauge-fill-low { height: 100%; background: linear-gradient(90deg, #f59e0b, #fbbf24); border-radius: 99px; }
.gauge-fill-empty { height: 100%; background: var(--danger-solid); border-radius: 99px; }

.form-grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
@media (max-width: 720px) { .form-grid-2 { grid-template-columns: 1fr; } }

.warning-banner {
  background: rgba(225, 29, 72, 0.12);
  border: 1px solid rgba(225, 29, 72, 0.38);
  border-left: 4px solid var(--danger-solid);
  border-radius: 12px;
  padding: 12px 16px;
  margin-bottom: 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.app-footer {
  margin-top: 28px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.69rem;
  letter-spacing: 0.06em;
  color: var(--sub-txt);
}

/* Portail de connexion & Onboarding */
.auth-shell {
  position: relative;
  z-index: 1;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 28px 18px;
  box-sizing: border-box;
}
.auth-card {
  width: min(460px, 94vw);
  background: var(--modal-bg);
  backdrop-filter: blur(24px) saturate(170%);
  border: 1px solid var(--border);
  border-radius: 20px;
  padding: 28px 30px;
  box-shadow: var(--shadow-lg);
}
.auth-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
  padding: 4px;
  border-radius: 12px;
  background: var(--sub-card);
  border: 1px solid var(--border);
  margin: 16px 0 18px 0;
}
.auth-tab {
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  color: var(--sub-txt);
  padding: 8px 10px;
  font-family: 'Plus Jakarta Sans', sans-serif;
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.16s ease;
}
.auth-tab.active {
  background: var(--pill-bg);
  border-color: var(--pill-border);
  color: var(--txt);
  box-shadow: var(--pill-shadow);
}
.user-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 11px;
  border-radius: 999px;
  background: var(--btn-bg);
  border: 1px solid var(--btn-border);
  font-size: 0.78rem;
  font-weight: 600;
  color: var(--txt);
  cursor: pointer;
  transition: border-color 0.16s ease;
}
.user-pill:hover { border-color: var(--cyan); }
.root-badge {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.63rem;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 999px;
  background: rgba(245, 158, 11, 0.15);
  color: var(--warn);
  border: 1px solid rgba(245, 158, 11, 0.42);
}
.onboarding-shell { width: min(860px, 94vw); margin: 0 auto; }
.onboarding-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  margin-top: 22px;
}
@media (max-width: 760px) { .onboarding-grid { grid-template-columns: 1fr; } }

/* Impression directe */
@media print {
  #mol-canvas, .cb-sidebar, .cb-topbar, .app-footer, .sticky-bar, .filter-bar, .filter-subbar, #cb-copy-toast {
    display: none !important;
  }
  html, body { background: #ffffff !important; color: #0f172a !important; }
  .hud-card, .mol-card, .detail-box, .kv-item {
    background: #ffffff !important;
    color: #0f172a !important;
    border-color: #cbd5e1 !important;
    box-shadow: none !important;
  }
}
</style>
"""


THEME_ENGINE_JS = """
<script>
(function() {
  try {
    if (localStorage.getItem("cb_sb_collapsed") === "1") {
      document.documentElement.classList.add("sb-collapsed");
    }
  } catch (e) {}

  window.cbMovePill = function() {};

  window.cbToggleSidebar = function() {
    const collapsed = document.documentElement.classList.toggle("sb-collapsed");
    try { localStorage.setItem("cb_sb_collapsed", collapsed ? "1" : "0"); } catch (e) {}
    setTimeout(() => window.dispatchEvent(new Event("resize")), 260);
  };

  window.cbToggleMobileNav = function() {
    document.documentElement.classList.toggle("sb-mobile-open");
  };

  window.cbCloseMobileNav = function() {
    document.documentElement.classList.remove("sb-mobile-open");
  };

  let toastTimer = null;
  window.cbCopyText = function(text, label) {
    if (!text) return;
    const showToast = () => {
      let el = document.getElementById("cb-copy-toast");
      if (!el) {
        el = document.createElement("div");
        el.id = "cb-copy-toast";
        document.body.appendChild(el);
      }
      el.textContent = "✓ Copié : " + (label || text);
      el.classList.add("show");
      if (toastTimer) clearTimeout(toastTimer);
      toastTimer = setTimeout(() => el.classList.remove("show"), 1800);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(showToast).catch(() => {
        const ta = document.createElement("textarea");
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        document.body.removeChild(ta);
        showToast();
      });
    } else {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      showToast();
    }
  };

  function startMoleculeCanvas() {
    let cvs = document.getElementById("mol-canvas");
    if (!cvs) {
      cvs = document.createElement("canvas");
      cvs.id = "mol-canvas";
      document.body.prepend(cvs);
    }
    if (cvs.dataset.running === "1") return;
    cvs.dataset.running = "1";

    const ctx = cvs.getContext("2d");
    let W = cvs.width = window.innerWidth;
    let H = cvs.height = window.innerHeight;
    const mouse = { x: -9999, y: -9999 };
    let pageHidden = document.hidden;

    document.addEventListener("visibilitychange", () => { pageHidden = document.hidden; });
    window.addEventListener("resize", () => {
      W = cvs.width = window.innerWidth;
      H = cvs.height = window.innerHeight;
    });
    document.addEventListener("mousemove", (e) => { mouse.x = e.clientX; mouse.y = e.clientY; });
    document.addEventListener("mouseleave", () => { mouse.x = -9999; mouse.y = -9999; });

    const mols = [];
    for (let i = 0; i < 9; i++) {
      mols.push({
        x: Math.random() * W, y: Math.random() * H,
        vx: (Math.random() - 0.5) * 0.36, vy: (Math.random() - 0.5) * 0.36,
        angle: Math.random() * Math.PI * 2, vAngle: (Math.random() - 0.5) * 0.0045,
        size: 24 + Math.random() * 22, type: i % 3, useCyan: i % 2 === 0
      });
    }

    function drawHex(cx, cy, r, doubleBonds) {
      ctx.beginPath();
      for (let k = 0; k < 6; k++) {
        const a = (Math.PI / 3) * k - Math.PI / 2;
        const px = cx + r * Math.cos(a), py = cy + r * Math.sin(a);
        if (k === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
      }
      ctx.closePath();
      ctx.stroke();
      if (doubleBonds) {
        for (let k = 0; k < 6; k += 2) {
          const a1 = (Math.PI / 3) * k - Math.PI / 2;
          const a2 = (Math.PI / 3) * (k + 1) - Math.PI / 2;
          ctx.beginPath();
          ctx.moveTo(cx + r * 0.74 * Math.cos(a1), cy + r * 0.74 * Math.sin(a1));
          ctx.lineTo(cx + r * 0.74 * Math.cos(a2), cy + r * 0.74 * Math.sin(a2));
          ctx.stroke();
        }
      }
      for (let k = 0; k < 6; k++) {
        const a = (Math.PI / 3) * k - Math.PI / 2;
        ctx.beginPath();
        ctx.arc(cx + r * Math.cos(a), cy + r * Math.sin(a), 2.1, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    function drawMolecule(m, isDark, boost) {
      ctx.save();
      ctx.translate(m.x, m.y);
      ctx.rotate(m.angle);
      const alpha = isDark ? (0.11 + boost * 0.20) : (0.09 + boost * 0.16);
      const col = m.useCyan
        ? (isDark ? `rgba(56, 189, 248, ${alpha})` : `rgba(2, 132, 199, ${alpha})`)
        : (isDark ? `rgba(16, 185, 129, ${alpha})` : `rgba(5, 150, 105, ${alpha})`);
      ctx.strokeStyle = col;
      ctx.fillStyle = col;
      ctx.lineWidth = 1.35 + boost * 0.7;
      const r = m.size;
      if (m.type === 0) {
        drawHex(0, 0, r, true);
        ctx.beginPath();
        ctx.moveTo(0, -r); ctx.lineTo(0, -r * 1.55); ctx.lineTo(r * 0.45, -r * 1.85);
        ctx.stroke();
        ctx.beginPath(); ctx.arc(r * 0.45, -r * 1.85, 2.4, 0, Math.PI * 2); ctx.fill();
      } else if (m.type === 1) {
        const dx = r * Math.cos(Math.PI / 6);
        drawHex(-dx, 0, r, true); drawHex(dx, 0, r, false);
      } else {
        const pts = [[-r*1.4, r*0.3], [-r*0.7, -r*0.3], [0, r*0.3], [r*0.7, -r*0.3], [r*1.4, r*0.3]];
        ctx.beginPath();
        pts.forEach((pt, idx) => idx === 0 ? ctx.moveTo(pt[0], pt[1]) : ctx.lineTo(pt[0], pt[1]));
        ctx.stroke();
        ctx.beginPath(); ctx.moveTo(0, r * 0.3); ctx.lineTo(0, r * 0.95); ctx.stroke();
        pts.forEach((pt) => { ctx.beginPath(); ctx.arc(pt[0], pt[1], 2.2, 0, Math.PI * 2); ctx.fill(); });
        ctx.beginPath(); ctx.arc(0, r * 0.95, 2.4, 0, Math.PI * 2); ctx.fill();
      }
      ctx.restore();
    }

    function renderCanvasFrame(advance) {
      const isDark = document.documentElement.getAttribute("data-theme") !== "light";
      ctx.clearRect(0, 0, W, H);
      for (let i = 0; i < mols.length; i++) {
        const m = mols[i];
        const dx = m.x - mouse.x, dy = m.y - mouse.y;
        const dist = Math.hypot(dx, dy);
        let boost = 0;
        if (advance) {
          if (dist < 200 && dist > 1) {
            boost = 1 - (dist / 200);
            const force = boost * 0.5;
            m.x += (dx / dist) * force; m.y += (dy / dist) * force;
            m.angle += m.vAngle * (1 + boost * 3.0);
          } else {
            m.angle += m.vAngle;
          }
          m.x += m.vx; m.y += m.vy;
          const pad = m.size * 2.2;
          if (m.x < -pad) m.x = W + pad;
          if (m.x > W + pad) m.x = -pad;
          if (m.y < -pad) m.y = H + pad;
          if (m.y > H + pad) m.y = -pad;
        }
        drawMolecule(m, isDark, boost);
      }
    }

    window.cbRedrawCanvasOnce = () => renderCanvasFrame(false);

    function animate() {
      if (!window.__cbPauseCanvas && !pageHidden) {
        renderCanvasFrame(true);
      }
      requestAnimationFrame(animate);
    }
    animate();
  }

  window.cbApplyTheme = function(mode) {
    const isDark = mode !== "light";
    document.documentElement.setAttribute("data-theme", isDark ? "dark" : "light");
    const sun = document.getElementById("icon-sun");
    const moon = document.getElementById("icon-moon");
    const toggleBtn = document.getElementById("theme-toggle");
    if (sun && moon) {
      sun.style.display = isDark ? "block" : "none";
      moon.style.display = isDark ? "none" : "block";
    }
    if (toggleBtn) toggleBtn.title = isDark ? "Passer en mode clair" : "Passer en mode sombre";

    const palette = isDark
      ? ["#0f766e", "#34d399", "#38bdf8", "#1d4ed8"]
      : ["#065f46", "#10b981", "#0284c7", "#1e3a8a"];
    const [c1, c2, c3, c4] = palette;
    [
      ["lg-s1", "lg-a1", c1, `${c1};${c3};${c4};${c2};${c1}`],
      ["lg-s2", "lg-a2", c2, `${c2};${c4};${c1};${c3};${c2}`],
      ["lg-s3", "lg-a3", c3, `${c3};${c1};${c2};${c4};${c3}`],
      ["lg-s4", "lg-a4", c4, `${c4};${c2};${c3};${c1};${c4}`],
    ].forEach(([sid, aid, col, vals]) => {
      const s = document.getElementById(sid), a = document.getElementById(aid);
      if (s) s.setAttribute("stop-color", col);
      if (a) a.setAttribute("values", vals);
    });
    const logoText = document.getElementById("cb-logo-text");
    if (logoText) logoText.setAttribute("fill", isDark ? "#f8fafc" : "#0f172a");
  };

  window.__cbThemeTid = 0;
  window.cbToggleThemeWave = function(mode) {
    const btn = document.getElementById("theme-toggle");
    const isDark = mode !== "light";
    const applyAll = () => {
      window.cbApplyTheme(mode);
      document.body.classList.toggle("body--dark", isDark);
      document.body.classList.toggle("body--light", !isDark);
      if (window.Quasar && window.Quasar.Dark) {
        window.Quasar.Dark.set(isDark);
      }
      if (typeof window.cbRedrawCanvasOnce === "function") {
        window.cbRedrawCanvasOnce();
      }
    };

    if (!document.startViewTransition || !btn) {
      applyAll();
      return;
    }

    const rect = btn.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    const endRadius = Math.hypot(
      Math.max(x, window.innerWidth - x),
      Math.max(y, window.innerHeight - y)
    );

    const tid = ++window.__cbThemeTid;
    window.__cbPauseCanvas = true;
    document.documentElement.classList.add("cb-no-trans");

    const transition = document.startViewTransition(() => {
      applyAll();
    });

    transition.ready.then(() => {
      document.documentElement.animate(
        {
          clipPath: [
            `circle(0px at ${x}px ${y}px)`,
            `circle(${endRadius}px at ${x}px ${y}px)`
          ]
        },
        {
          duration: 300,
          easing: "cubic-bezier(0.22, 1, 0.36, 1)",
          pseudoElement: "::view-transition-new(root)"
        }
      );
    }).catch(() => {});

    transition.finished.finally(() => {
      if (window.__cbThemeTid === tid) {
        document.documentElement.classList.remove("cb-no-trans");
        window.__cbPauseCanvas = false;
      }
    });
  };

  // Spotlight Ctrl + K + Navigation Clavier + Raccourci Échap mobile
  window.cbSpotResetSelection = function() {
    const box = document.getElementById("spotlight-results");
    if (!box) return;
    const items = box.querySelectorAll(".spotlight-item");
    items.forEach((it, idx) => it.classList.toggle("is-selected", idx === 0));
  };

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      const trigger = document.getElementById("spotlight-trigger");
      if (trigger) trigger.click();
      return;
    }
    if (e.key === "Escape") {
      window.cbCloseMobileNav();
    }
    const box = document.getElementById("spotlight-results");
    if (!box || box.offsetParent === null) return;
    const items = Array.from(box.querySelectorAll(".spotlight-item"));
    if (!items.length) return;

    let idx = items.findIndex((el) => el.classList.contains("is-selected"));
    if (e.key === "ArrowDown") {
      e.preventDefault();
      idx = idx < 0 ? 0 : (idx + 1) % items.length;
      items.forEach((el, i) => el.classList.toggle("is-selected", i === idx));
      items[idx].scrollIntoView({ block: "nearest" });
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      idx = idx <= 0 ? items.length - 1 : idx - 1;
      items.forEach((el, i) => el.classList.toggle("is-selected", i === idx));
      items[idx].scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter") {
      e.preventDefault();
      const target = items[idx >= 0 ? idx : 0];
      if (target) target.click();
    }
  });

  function boot() {
    startMoleculeCanvas();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
</script>
"""


LOGO_SVG = """
<svg viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="ChemBase">
  <defs>
    <linearGradient id="cbLiveGrad" gradientUnits="userSpaceOnUse" x1="-120" y1="-40" x2="120" y2="120" spreadMethod="reflect">
      <animate attributeName="x1" values="-120;120;-120" dur="5.5s" repeatCount="indefinite" />
      <animate attributeName="x2" values="120;360;120" dur="5.5s" repeatCount="indefinite" />
      <animate attributeName="y1" values="-40;80;-40" dur="5.5s" repeatCount="indefinite" />
      <animate attributeName="y2" values="120;240;120" dur="5.5s" repeatCount="indefinite" />
      <stop id="lg-s1" offset="0%" stop-color="#0f766e">
        <animate id="lg-a1" attributeName="stop-color" values="#0f766e;#38bdf8;#1d4ed8;#34d399;#0f766e" dur="6s" repeatCount="indefinite" />
      </stop>
      <stop id="lg-s2" offset="35%" stop-color="#34d399">
        <animate id="lg-a2" attributeName="stop-color" values="#34d399;#1d4ed8;#0f766e;#38bdf8;#34d399" dur="6s" repeatCount="indefinite" />
      </stop>
      <stop id="lg-s3" offset="70%" stop-color="#38bdf8">
        <animate id="lg-a3" attributeName="stop-color" values="#38bdf8;#0f766e;#34d399;#1d4ed8;#38bdf8" dur="6s" repeatCount="indefinite" />
      </stop>
      <stop id="lg-s4" offset="100%" stop-color="#1d4ed8">
        <animate id="lg-a4" attributeName="stop-color" values="#1d4ed8;#34d399;#38bdf8;#0f766e;#1d4ed8" dur="6s" repeatCount="indefinite" />
      </stop>
    </linearGradient>
  </defs>
  <polygon points="60,16 98.1,38 98.1,82 60,104 21.9,82 21.9,38" fill="none" stroke="url(#cbLiveGrad)" stroke-width="6.2" stroke-linejoin="round" stroke-linecap="round"/>
  <line x1="31.5" y1="43.5" x2="54" y2="30.5" stroke="url(#cbLiveGrad)" stroke-width="4.5" stroke-linecap="round"/>
  <line x1="88.5" y1="45" x2="88.5" y2="75" stroke="url(#cbLiveGrad)" stroke-width="4.5" stroke-linecap="round"/>
  <line x1="88" y1="77" x2="66" y2="89.8" stroke="url(#cbLiveGrad)" stroke-width="4.5" stroke-linecap="round"/>
  <line x1="54" y1="89.8" x2="32" y2="77" stroke="url(#cbLiveGrad)" stroke-width="4.5" stroke-linecap="round"/>
  <line x1="21.9" y1="38" x2="35" y2="45.6" stroke="url(#cbLiveGrad)" stroke-width="4.5" stroke-linecap="round"/>
  <line x1="98.1" y1="38" x2="85" y2="45.6" stroke="url(#cbLiveGrad)" stroke-width="4.5" stroke-linecap="round"/>
  <line x1="21.9" y1="82" x2="35" y2="74.4" stroke="url(#cbLiveGrad)" stroke-width="4.5" stroke-linecap="round"/>
  <circle cx="60" cy="16" r="8.8" fill="url(#cbLiveGrad)"/>
  <circle cx="98.1" cy="38" r="8.8" fill="url(#cbLiveGrad)"/>
  <circle cx="98.1" cy="82" r="8.8" fill="url(#cbLiveGrad)"/>
  <circle cx="60" cy="104" r="8.8" fill="url(#cbLiveGrad)"/>
  <circle cx="21.9" cy="82" r="8.8" fill="url(#cbLiveGrad)"/>
  <circle cx="21.9" cy="38" r="8.8" fill="url(#cbLiveGrad)"/>
  <text id="cb-logo-text" x="60" y="70.5" text-anchor="middle" font-family="'Plus Jakarta Sans', sans-serif" font-size="33" font-weight="800" letter-spacing="-1.2" fill="#f8fafc">CB</text>
</svg>
"""


NAV_ICONS = {
    "recherche": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 21 7 21 17 12 22 3 17 3 7 12 2"/><circle cx="12" cy="12" r="3"/></svg>',
    "stocks": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/></svg>',
    "labo": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3h6"/><path d="M10 3v6.5L4.5 18.5A2 2 0 0 0 6.2 21h11.6a2 2 0 0 0 1.7-2.5L14 9.5V3"/><path d="M8.5 14h7"/></svg>',
    "dashboard": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>',
    "proposition": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><line x1="12" y1="8" x2="12" y2="16"/><line x1="8" y1="12" x2="16" y2="12"/></svg>',
    "admin": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
    "sidebar": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="9" y1="3" x2="9" y2="21"/></svg>',
    "menu": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>',
    "search": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',
}


THEME_TOGGLE_SVGS = """
<svg id="icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <circle cx="12" cy="12" r="4"></circle>
  <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"></path>
</svg>
<svg id="icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" style="display:none;">
  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>
</svg>
"""


def inject_theme():
    ui.add_head_html(THEME_HEAD_HTML)
    ui.add_body_html(THEME_ENGINE_JS)