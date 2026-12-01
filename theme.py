"""
AEROsense Design System — Professional 60-30-10 Color Architecture
Theme: Deep Midnight & Environmental Intelligence
Color Distribution:
  - 60% MAIN: Deep Charcoal (#101820)
    Primary backgrounds, navigation shell, sidebar, and major interface canvas.
  - 30% SECONDARY: Soft Off-White (#E8EDEB)
    Content surfaces, readable editorial sections, panels, cards, and secondary contrast.
  - 10% ACCENT: Electric Lime (#B7F34A)
    Selectively applied to primary CTA buttons, active navigation, glowing status dots,
    and key interactive highlights.
"""

PALETTE_60_30_10 = {
    # 60% MAIN (Deep Charcoal)
    "main": "#101820",
    "main_darker": "#0B1117",
    "main_surface": "#17232D",
    "main_panel": "#1B2934",
    "main_card": "#17232D",

    # 30% SECONDARY (Soft Off-White)
    "secondary": "#E8EDEB",
    "secondary_surface": "#F4F7F6",
    "secondary_muted": "#AAB6B2",
    "secondary_border": "rgba(232, 237, 235, 0.12)",
    "text_dark": "#101820",

    # 10% ACCENT (Electric Lime)
    "accent": "#B7F34A",
    "accent_hover": "#C8F76B",
    "accent_glow": "rgba(183, 243, 74, 0.25)",
    "accent_subtle": "rgba(183, 243, 74, 0.10)",
    "accent_border": "rgba(183, 243, 74, 0.35)",

    # Meaningful Status Colors ONLY
    "text_main": "#E8EDEB",
    "text_secondary": "#AAB6B2",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "info": "#38BDF8",
}

# Backward compatibility aliases
STRATUM_PALETTE = PALETTE_60_30_10
MIDNIGHT_PALETTE = PALETTE_60_30_10

THEME_CSS = """
<style>
/* ── Typography & Global Reset ── */
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;600&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
}

/* 60% MAIN: Deep Charcoal Background */
.stApp {
    background-color: #101820 !important;
    color: #F1F5F9 !important;
}

.block-container {
    padding: 1.2rem 2.2rem 3rem !important;
    max-width: 1720px !important;
}

/* ── Typography & Gradient Headings ── */
.gradient-heading-lime {
    background: linear-gradient(135deg, #FFFFFF 0%, #E8EDEB 45%, #B7F34A 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    display: inline-block;
}

.gradient-heading-purple {
    background: linear-gradient(135deg, #FFFFFF 0%, #E8EDEB 50%, #B7F34A 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    display: inline-block;
}

.gradient-heading {
    background: linear-gradient(135deg, #B7F34A 0%, #E8EDEB 50%, #FFFFFF 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    display: inline-block;
}

/* 10% ACCENT: Badges & Tags */
.badge-tag {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: rgba(183, 243, 74, 0.1);
    border: 1px solid rgba(183, 243, 74, 0.35);
    color: #B7F34A;
    font-size: 0.74rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1px;
    padding: 5px 14px;
    border-radius: 24px;
    margin-bottom: 14px;
}

.badge-tag-purple {
    background: rgba(232, 237, 235, 0.08);
    border: 1px solid rgba(232, 237, 235, 0.25);
    color: #E8EDEB;
}

/* ── SaaS Navigation Bar ── */
.saas-navbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #16222F;
    border: 1px solid rgba(232, 237, 235, 0.16);
    border-radius: 16px;
    padding: 12px 24px;
    margin-bottom: 1.8rem;
    box-shadow: 0 8px 36px rgba(0, 0, 0, 0.5);
    backdrop-filter: blur(18px);
}

/* ── 30% SECONDARY: Soft Off-White Editorial Panels ── */
.surface-secondary {
    background: #E8EDEB !important;
    color: #101820 !important;
    border-radius: 18px !important;
    padding: 26px 28px !important;
    box-shadow: 0 10px 36px rgba(0, 0, 0, 0.35) !important;
    margin-bottom: 20px !important;
}

.surface-secondary h1,
.surface-secondary h2,
.surface-secondary h3,
.surface-secondary h4 {
    color: #101820 !important;
}

.surface-secondary p,
.surface-secondary span,
.surface-secondary div {
    color: #1E293B;
}

/* ── Modern Glassmorphism Cards ── */
.glass-panel {
    background: linear-gradient(135deg, rgba(22, 34, 47, 0.9) 0%, rgba(16, 24, 32, 0.98) 100%);
    border: 1px solid rgba(232, 237, 235, 0.15);
    border-radius: 16px;
    padding: 22px 26px;
    box-shadow: 0 6px 30px rgba(0, 0, 0, 0.45);
    backdrop-filter: blur(16px);
    transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
    margin-bottom: 16px;
}

.glass-panel:hover {
    border-color: rgba(183, 243, 74, 0.4);
    box-shadow: 0 12px 36px rgba(0, 0, 0, 0.55), 0 0 24px rgba(183, 243, 74, 0.1);
    transform: translateY(-2px);
}

/* ── Feature Cards (60-30-10 Grid) ── */
.feature-card {
    background: #16222F;
    border: 1px solid rgba(232, 237, 235, 0.14);
    border-radius: 16px;
    padding: 24px 22px;
    height: 100%;
    transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
    position: relative;
    overflow: hidden;
    box-sizing: border-box;
}

.feature-card::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3px;
    background: linear-gradient(90deg, #B7F34A 0%, #E8EDEB 100%);
    opacity: 0.7;
    transition: opacity 0.25s ease;
}

.feature-card:hover {
    transform: translateY(-4px);
    border-color: rgba(183, 243, 74, 0.45);
    box-shadow: 0 14px 40px rgba(0, 0, 0, 0.55), 0 0 28px rgba(183, 243, 74, 0.15);
}

.feature-card:hover::before {
    opacity: 1;
}

.feature-icon-wrapper {
    width: 46px;
    height: 46px;
    border-radius: 12px;
    background: rgba(183, 243, 74, 0.12);
    border: 1px solid rgba(183, 243, 74, 0.3);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.4rem;
    margin-bottom: 16px;
}

.feature-title {
    font-size: 1.15rem;
    font-weight: 800;
    color: #F1F5F9;
    letter-spacing: -0.3px;
    margin-bottom: 8px;
}

.feature-desc {
    font-size: 0.88rem;
    color: #94A3B8;
    line-height: 1.6;
}

/* ── Interactive Sensor KPI Cards ── */
.sensor-card {
    background: #16222F;
    border: 1px solid rgba(232, 237, 235, 0.15);
    border-radius: 14px;
    padding: 16px 18px 12px 18px;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
    transition: all 0.22s ease;
    position: relative;
    overflow: hidden;
    margin-bottom: 12px;
}

.sensor-card::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3px;
    background: var(--sensor-accent, #B7F34A);
}

.sensor-card:hover {
    transform: translateY(-3px);
    border-color: rgba(183, 243, 74, 0.5);
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.5), 0 0 20px rgba(183, 243, 74, 0.12);
}

.sensor-card-value {
    font-size: 2.1rem;
    font-weight: 800;
    letter-spacing: -0.6px;
    line-height: 1.1;
    color: #F8FAFC;
}

.sensor-card-unit {
    font-size: 0.86rem;
    font-weight: 500;
    color: #94A3B8;
    margin-left: 4px;
}

/* ── Centered Admin Login Card ── */
.admin-card-container {
    max-width: 480px;
    margin: 0 auto;
    background: #16222F;
    border: 1px solid rgba(232, 237, 235, 0.18);
    border-radius: 18px;
    padding: 32px 30px;
    box-shadow: 0 16px 48px rgba(0, 0, 0, 0.65), 0 0 30px rgba(183, 243, 74, 0.1);
    backdrop-filter: blur(20px);
}

/* ── Left Sidebar Overrides (60% Main Deep Charcoal) ── */
[data-testid="stSidebar"] {
    background: #101820 !important;
    border-right: 1px solid rgba(232, 237, 235, 0.08) !important;
}

[data-testid="stSidebar"] * {
    color: #CBD5E1 !important;
}

.sidebar-brand-box {
    padding: 10px 8px 16px 8px;
    border-bottom: 1px solid rgba(232, 237, 235, 0.1);
    margin-bottom: 14px;
}

.sidebar-title {
    font-size: 1.45rem;
    font-weight: 900;
    letter-spacing: -0.5px;
    color: #B7F34A !important;
    margin: 0;
    display: flex;
    align-items: center;
    gap: 8px;
}

.sidebar-subtitle {
    font-size: 0.70rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1.2px;
    color: #AAB6B2 !important;
    margin-top: 4px;
}

.sidebar-section-header {
    font-size: 0.68rem;
    font-weight: 800;
    letter-spacing: 1.4px;
    color: #B7F34A !important;
    text-transform: uppercase;
    margin: 14px 4px 5px 4px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}

/* Sidebar Nav Buttons */
[data-testid="stSidebar"] div[data-testid="stButton"] > button {
    width: 100% !important;
    justify-content: flex-start !important;
    text-align: left !important;
    padding: 7px 12px !important;
    border-radius: 8px !important;
    font-size: 0.85rem !important;
    font-weight: 600 !important;
    transition: all 0.18s cubic-bezier(0.16, 1, 0.3, 1) !important;
    margin-bottom: 2px !important;
}

[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="primary"] {
    background: #B7F34A !important;
    color: #101820 !important;
    font-weight: 800 !important;
    border: none !important;
    box-shadow: 0 2px 14px rgba(183, 243, 74, 0.32) !important;
}

[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="primary"] * {
    color: #101820 !important;
}

[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="secondary"] {
    background: rgba(232, 237, 235, 0.03) !important;
    color: #CBD5E1 !important;
    border: 1px solid rgba(232, 237, 235, 0.07) !important;
}

[data-testid="stSidebar"] div[data-testid="stButton"] > button[kind="secondary"]:hover {
    background: rgba(183, 243, 74, 0.08) !important;
    color: #FFFFFF !important;
    border-color: rgba(183, 243, 74, 0.4) !important;
    transform: translateX(3px) !important;
}

/* Sidebar Collapse / Expand Button */
[data-testid="stSidebarCollapseButton"] button {
    color: #B7F34A !important;
}

/* ── Authenticated Top Bar ── */
.top-nav-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #16222F;
    border: 1px solid rgba(232, 237, 235, 0.15);
    border-radius: 14px;
    padding: 12px 22px;
    margin-bottom: 1.25rem;
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.5);
    backdrop-filter: blur(16px);
}

.user-badge {
    display: flex;
    align-items: center;
    gap: 8px;
    background: #101820;
    border: 1px solid rgba(183, 243, 74, 0.35);
    padding: 4px 12px;
    border-radius: 20px;
    font-size: 0.78rem;
    color: #E2E8F0;
}

.user-avatar {
    width: 22px;
    height: 22px;
    border-radius: 50%;
    background: #B7F34A;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-weight: 800;
    font-size: 0.65rem;
    color: #101820;
}

/* ── Badges ── */
.badge-pill {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 3px 9px;
    border-radius: 6px;
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

.badge-live {
    background: rgba(183, 243, 74, 0.15);
    color: #B7F34A;
    border: 1px solid rgba(183, 243, 74, 0.5);
}

.badge-offline {
    background: rgba(239, 68, 68, 0.15);
    color: #EF4444;
    border: 1px solid rgba(239, 68, 68, 0.5);
}

.badge-stale {
    background: rgba(245, 158, 11, 0.15);
    color: #F59E0B;
    border: 1px solid rgba(245, 158, 11, 0.5);
}

.badge-hist {
    background: rgba(232, 237, 235, 0.12);
    color: #E8EDEB;
    border: 1px solid rgba(232, 237, 235, 0.4);
}

/* ── Streamlit UI Elements: 10% Electric Lime Primary Action ── */
#MainMenu, footer, header { visibility: hidden; }
.stDeployButton { display: none; }

div[data-testid="stButton"] > button {
    border-radius: 8px !important;
    font-weight: 600 !important;
    transition: all 0.2s ease !important;
}

div[data-testid="stButton"] > button[kind="primary"] {
    background: #B7F34A !important;
    color: #101820 !important;
    font-weight: 800 !important;
    border: none !important;
    box-shadow: 0 4px 18px rgba(183, 243, 74, 0.35) !important;
}

div[data-testid="stButton"] > button[kind="primary"]:hover {
    background: #C8F76B !important;
    box-shadow: 0 6px 26px rgba(183, 243, 74, 0.55) !important;
    transform: translateY(-1px) !important;
    color: #101820 !important;
}

div[data-testid="stButton"] > button[kind="secondary"] {
    background: rgba(232, 237, 235, 0.05) !important;
    color: #E8EDEB !important;
    border: 1px solid rgba(232, 237, 235, 0.2) !important;
}

div[data-testid="stButton"] > button[kind="secondary"]:hover {
    border-color: #B7F34A !important;
    color: #FFFFFF !important;
    background: rgba(232, 237, 235, 0.12) !important;
    transform: translateY(-1px) !important;
}

/* ── Minimal SaaS-Style Back Navigation Button ── */
.st-key-btn_back_navigation {
    margin-top: 0px !important;
    margin-bottom: 0px !important;
    display: inline-block !important;
    width: auto !important;
}

.st-key-btn_back_navigation div[data-testid="stButton"] > button,
.st-key-btn_back_navigation div[data-testid="stButton"] > button[kind="secondary"] {
    background: rgba(16, 24, 32, 0.65) !important;
    color: #CBD5E1 !important;
    border: 1px solid rgba(232, 237, 235, 0.16) !important;
    border-radius: 8px !important;
    padding: 4px 12px !important;
    font-size: 0.80rem !important;
    font-weight: 600 !important;
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif !important;
    min-height: 28px !important;
    height: 30px !important;
    line-height: 1 !important;
    letter-spacing: 0.2px !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 6px !important;
    white-space: nowrap !important;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.22) !important;
    transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1) !important;
    cursor: pointer !important;
    width: auto !important;
}

.st-key-btn_back_navigation div[data-testid="stButton"] > button:not(:disabled):hover,
.st-key-btn_back_navigation div[data-testid="stButton"] > button[kind="secondary"]:not(:disabled):hover {
    border-color: #B7F34A !important;
    color: #B7F34A !important;
    background: rgba(183, 243, 74, 0.08) !important;
    box-shadow: 0 0 12px rgba(183, 243, 74, 0.22), 0 2px 6px rgba(0, 0, 0, 0.32) !important;
    transform: translateX(-2px) !important;
}

.st-key-btn_back_navigation div[data-testid="stButton"] > button:not(:disabled):active,
.st-key-btn_back_navigation div[data-testid="stButton"] > button[kind="secondary"]:not(:disabled):active {
    transform: translateX(-1px) scale(0.98) !important;
    background: rgba(183, 243, 74, 0.14) !important;
}

.st-key-btn_back_navigation div[data-testid="stButton"] > button:disabled,
.st-key-btn_back_navigation div[data-testid="stButton"] > button[kind="secondary"]:disabled,
.st-key-btn_back_navigation div[data-testid="stButton"] > button[disabled] {
    opacity: 0.38 !important;
    cursor: not-allowed !important;
    border-color: rgba(232, 237, 235, 0.10) !important;
    background: rgba(16, 24, 32, 0.35) !important;
    color: rgba(203, 213, 225, 0.45) !important;
    box-shadow: none !important;
    transform: none !important;
}

.st-key-btn_back_navigation div[data-testid="stButton"] > button p,
.st-key-btn_back_navigation div[data-testid="stButton"] > button[kind="secondary"] p {
    font-size: 0.80rem !important;
    font-weight: 600 !important;
    margin: 0 !important;
    padding: 0 !important;
    line-height: 1 !important;
    white-space: nowrap !important;
}

div[data-testid="metric-container"] {
    background: #16222F !important;
    border: 1px solid rgba(232, 237, 235, 0.14) !important;
    border-radius: 14px !important;
    padding: 16px 20px !important;
    box-shadow: 0 4px 18px rgba(0, 0, 0, 0.3) !important;
}

div[data-testid="metric-container"]:hover {
    border-color: rgba(183, 243, 74, 0.45) !important;
}

/* ── Alert Boxes ── */
.alert-banner {
    padding: 12px 18px;
    border-radius: 10px;
    font-size: 0.85rem;
    margin-bottom: 14px;
    display: flex;
    align-items: center;
    gap: 12px;
}

.alert-warning {
    background: rgba(245, 158, 11, 0.12);
    border: 1px solid #F59E0B;
    color: #FDE68A;
}

.alert-danger {
    background: rgba(239, 68, 68, 0.12);
    border: 1px solid #EF4444;
    color: #FECACA;
}

.alert-info {
    background: rgba(183, 243, 74, 0.1);
    border: 1px solid rgba(183, 243, 74, 0.35);
    color: #B7F34A;
}

/* ── Editorial Typography & Storytelling System ── */
.hero-title {
    font-size: clamp(2.4rem, 4.4vw, 3.8rem) !important;
    font-weight: 900 !important;
    line-height: 1.12 !important;
    letter-spacing: -1.2px !important;
    color: #F1F5F9 !important;
    margin: 0 0 16px 0 !important;
}

.section-title {
    font-size: clamp(1.85rem, 3vw, 2.5rem) !important;
    font-weight: 800 !important;
    line-height: 1.2 !important;
    letter-spacing: -0.6px !important;
    color: #F1F5F9 !important;
    margin: 8px 0 12px 0 !important;
}

.section-subtitle {
    font-size: 1.05rem !important;
    color: #E8EDEB !important;
    opacity: 0.85;
    line-height: 1.65 !important;
    max-width: 660px !important;
}

.body-editorial {
    font-size: 1.02rem !important;
    color: #CBD5E1 !important;
    line-height: 1.75 !important;
}

/* ── Parameter Showcase Pills (No heavy card boxes) ── */
.param-pill {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 14px 18px;
    background: #16222F;
    border: 1px solid rgba(232, 237, 235, 0.16);
    border-radius: 14px;
    transition: all 0.22s ease;
}

.param-pill:hover {
    background: #1A2837;
    border-color: #B7F34A;
    transform: translateY(-2px);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4), 0 0 16px rgba(183, 243, 74, 0.1);
}

.param-icon {
    font-size: 1.6rem;
    line-height: 1;
}

.param-name {
    font-weight: 700;
    font-size: 0.98rem;
    color: #F1F5F9;
    letter-spacing: -0.2px;
}

.param-desc {
    font-size: 0.76rem;
    color: #CBD5E1;
    margin-top: 2px;
}

/* ── Connected Architecture Pipeline ── */
.arch-flow-container {
    display: flex;
    justify-content: space-between;
    align-items: center;
    position: relative;
    padding: 24px 12px;
    margin: 18px 0;
    gap: 12px;
    flex-wrap: wrap;
}

.arch-step-node {
    flex: 1;
    min-width: 140px;
    background: #16222F;
    border: 1px solid rgba(232, 237, 235, 0.18);
    border-radius: 14px;
    padding: 16px 14px;
    text-align: center;
    transition: all 0.25s ease;
    position: relative;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}

.arch-step-node:hover {
    border-color: #B7F34A;
    transform: translateY(-3px);
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.5), 0 0 20px rgba(183, 243, 74, 0.18);
}

.arch-node-num {
    display: inline-block;
    font-size: 0.65rem;
    font-weight: 800;
    color: #B7F34A;
    background: rgba(183, 243, 74, 0.12);
    border: 1px solid rgba(183, 243, 74, 0.35);
    padding: 2px 7px;
    border-radius: 10px;
    margin-bottom: 6px;
    letter-spacing: 0.8px;
}

.arch-arrow {
    color: #B7F34A;
    font-size: 1.25rem;
    font-weight: 900;
    opacity: 0.8;
}

/* ── Asymmetric Platform Capabilities ── */
.capability-card {
    background: #16222F;
    border: 1px solid rgba(232, 237, 235, 0.15);
    border-radius: 16px;
    padding: 26px 24px;
    height: 100%;
    transition: all 0.25s ease;
    box-shadow: 0 6px 26px rgba(0, 0, 0, 0.38);
    position: relative;
}

.capability-card:hover {
    border-color: rgba(183, 243, 74, 0.45);
    transform: translateY(-3px);
    box-shadow: 0 12px 36px rgba(0, 0, 0, 0.5), 0 0 24px rgba(183, 243, 74, 0.12);
}

/* ── Mockup Window Frame (60-30-10) ── */
.mockup-frame {
    background: #101820;
    border: 1px solid rgba(232, 237, 235, 0.2);
    border-radius: 16px;
    overflow: hidden;
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.75), 0 0 40px rgba(183, 243, 74, 0.08);
}

.mockup-header {
    background: #16222F;
    padding: 12px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid rgba(232, 237, 235, 0.08);
}

.mockup-dots {
    display: flex;
    gap: 7px;
}

.mockup-dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
}

/* ── Compact Tech Logo Badge ── */
.tech-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 8px 16px;
    background: #16222F;
    border: 1px solid rgba(232, 237, 235, 0.16);
    border-radius: 20px;
    font-size: 0.86rem;
    font-weight: 600;
    color: #E8EDEB;
    transition: all 0.2s ease;
}

.tech-pill:hover {
    border-color: #B7F34A;
    background: rgba(183, 243, 74, 0.08);
    color: #FFFFFF;
    transform: translateY(-1px);
}

/* ── Numbered Editorial List ── */
.editorial-num-row {
    display: flex;
    gap: 18px;
    align-items: flex-start;
    padding: 14px 0;
    border-bottom: 1px solid rgba(232, 237, 235, 0.08);
}

.editorial-num-badge {
    font-size: 1.1rem;
    font-weight: 900;
    color: #B7F34A;
    min-width: 34px;
    height: 34px;
    border-radius: 8px;
    background: rgba(183, 243, 74, 0.12);
    border: 1px solid rgba(183, 243, 74, 0.35);
    display: flex;
    align-items: center;
    justify-content: center;
}

/* ═══════════════════════════════════════════════════════════════════════════
   PREMIUM ENTERPRISE SAAS OVERRIDES (Strict 60/30/10 Tokens)
   60%: #101820 / #17232D / #1B2934 | 30%: #E8EDEB / #AAB6B2 | 10%: #B7F34A
   ═══════════════════════════════════════════════════════════════════════════ */

/* Normalize Surface Tokens */
.glass-panel {
    background: #17232D !important;
    border: 1px solid rgba(232, 237, 235, 0.11) !important;
    border-radius: 14px !important;
    padding: 18px 20px !important;
    box-shadow: 0 4px 18px rgba(0, 0, 0, 0.28) !important;
    backdrop-filter: blur(10px) !important;
    transition: border-color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease !important;
    margin-bottom: 14px !important;
}

.glass-panel:hover {
    border-color: rgba(183, 243, 74, 0.34) !important;
    box-shadow: 0 8px 26px rgba(0, 0, 0, 0.38) !important;
    transform: translateY(-1px) !important;
}

/* Style Streamlit Native Bordered Containers cleanly (eliminates orphan HTML divs) */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: #17232D !important;
    border: 1px solid rgba(232, 237, 235, 0.11) !important;
    border-radius: 14px !important;
    padding: 16px 18px !important;
    box-shadow: 0 4px 18px rgba(0, 0, 0, 0.25) !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}

div[data-testid="stVerticalBlockBorderWrapper"]:hover {
    border-color: rgba(183, 243, 74, 0.28) !important;
}

/* Metric Containers */
div[data-testid="metric-container"] {
    background: #17232D !important;
    border: 1px solid rgba(232, 237, 235, 0.11) !important;
    border-radius: 12px !important;
    padding: 14px 16px !important;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.24) !important;
    transition: border-color 0.2s ease, transform 0.2s ease !important;
}

div[data-testid="metric-container"]:hover {
    border-color: rgba(183, 243, 74, 0.35) !important;
    transform: translateY(-1px) !important;
}

/* Numerical Counter Reveal Animation & Tabular Lining Numbers */
@keyframes kpiCountReveal {
    from {
        opacity: 0;
        transform: translateY(4px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

/* Enterprise KPI Card */
.kpi-card-saas {
    background: #17232D;
    border: 1px solid rgba(232, 237, 235, 0.11);
    border-radius: 14px;
    padding: 15px 16px 13px 16px;
    min-height: 124px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
    transition: border-color 0.2s ease, transform 0.2s ease, box-shadow 0.2s ease;
    position: relative;
    overflow: hidden;
    margin-bottom: 10px;
}

.kpi-card-saas:hover {
    border-color: rgba(183, 243, 74, 0.40);
    background: #1B2934;
    transform: translateY(-2px);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.36);
}

.kpi-card-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
}

.kpi-card-label {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.65px;
    color: #AAB6B2;
}

.kpi-card-value-row {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 8px;
    margin: 6px 0 4px 0;
}

.kpi-card-value {
    font-size: 1.48rem;
    font-weight: 800;
    color: #E8EDEB;
    letter-spacing: -0.4px;
    font-variant-numeric: tabular-nums;
    animation: kpiCountReveal 0.35s cubic-bezier(0.16, 1, 0.3, 1);
    line-height: 1.15;
}

.kpi-card-footer {
    font-size: 0.74rem;
    color: #AAB6B2;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
}

.kpi-status-chip {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 0.67rem;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 999px;
    letter-spacing: 0.3px;
    text-transform: uppercase;
    white-space: nowrap;
}

/* Redesigned Sensor Intelligence Cards */
.sensor-intel-card {
    background: #17232D;
    border: 1px solid rgba(232, 237, 235, 0.11);
    border-radius: 14px;
    padding: 15px 16px 12px 16px;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.25);
    transition: border-color 0.2s ease, background 0.2s ease, transform 0.2s ease;
    position: relative;
    overflow: hidden;
    margin-bottom: 6px;
}

.sensor-intel-card::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 3px;
    background: var(--sensor-accent, #B7F34A);
    opacity: 0.85;
}

.sensor-intel-card:hover {
    background: #1B2934;
    border-color: rgba(183, 243, 74, 0.42);
    transform: translateY(-2px);
}

.sensor-intel-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
    gap: 6px;
}

.sensor-intel-title {
    font-size: 0.84rem;
    font-weight: 700;
    color: #E8EDEB;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.sensor-intel-value-wrap {
    display: flex;
    align-items: baseline;
    gap: 5px;
    margin: 4px 0 10px 0;
}

.sensor-intel-value {
    font-size: 1.85rem;
    font-weight: 800;
    color: #E8EDEB;
    letter-spacing: -0.5px;
    font-variant-numeric: tabular-nums;
    animation: kpiCountReveal 0.35s ease;
    line-height: 1.05;
}

.sensor-intel-unit {
    font-size: 0.82rem;
    font-weight: 600;
    color: #AAB6B2;
}

.sensor-intel-stats {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.72rem;
    color: #AAB6B2;
    border-top: 1px solid rgba(232, 237, 235, 0.08);
    padding-top: 8px;
    font-variant-numeric: tabular-nums;
}

.sensor-intel-ts {
    font-size: 0.68rem;
    color: #82908C;
    margin-top: 4px;
    display: flex;
    justify-content: space-between;
}

/* Tabs, Dropdowns & Input Polish */
div[data-baseweb="tab-list"] {
    background: #17232D !important;
    border-radius: 10px !important;
    padding: 4px !important;
    border: 1px solid rgba(232, 237, 235, 0.09) !important;
    gap: 4px !important;
}

button[data-baseweb="tab"] {
    border-radius: 7px !important;
    color: #AAB6B2 !important;
    font-weight: 600 !important;
    font-size: 0.84rem !important;
    padding: 6px 14px !important;
    transition: all 0.15s ease !important;
}

button[data-baseweb="tab"][aria-selected="true"] {
    background: #1B2934 !important;
    color: #B7F34A !important;
    border-bottom: 2px solid #B7F34A !important;
}

div[data-baseweb="select"] > div,
div[data-baseweb="input"] > div {
    background-color: #1B2934 !important;
    border-color: rgba(232, 237, 235, 0.15) !important;
    color: #E8EDEB !important;
    border-radius: 8px !important;
}

div[data-baseweb="select"] > div:hover,
div[data-baseweb="input"] > div:hover {
    border-color: rgba(183, 243, 74, 0.45) !important;
}

/* Skeleton Loader Utility */
@keyframes shimmerSlide {
    0% { background-position: -400px 0; }
    100% { background-position: 400px 0; }
}

.aerosense-skeleton {
    height: 18px;
    border-radius: 6px;
    background: linear-gradient(90deg, #17232D 0%, #1B2934 50%, #17232D 100%);
    background-size: 800px 100%;
    animation: shimmerSlide 1.6s infinite linear;
}

/* Clean Empty & Error States */
.saas-empty-state {
    background: #17232D;
    border: 1px dashed rgba(232, 237, 235, 0.18);
    border-radius: 14px;
    padding: 28px 20px;
    text-align: center;
    margin: 12px 0;
}
</style>
"""
