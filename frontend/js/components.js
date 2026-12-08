/* VidyaPravah — Reusable UI Components & Pure Helpers */
(function (global) {
  'use strict';

  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function formatDateTime(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    if (isNaN(d.getTime())) return String(iso);
    return d.toLocaleString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false
    });
  }

  function formatDate(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    if (isNaN(d.getTime())) return String(iso);
    return d.toLocaleDateString('en-IN', {
      day: '2-digit',
      month: 'short',
      year: 'numeric'
    });
  }

  function statusBadge(status) {
    const s = String(status || '').toUpperCase();
    let cls = 'badge-neutral';
    if (['RESOLVED', 'APPROVED', 'ACTIVE', 'PRESENT', 'VALID', 'COMPLETED', 'FREE', 'ENROLLED'].includes(s)) {
      cls = 'badge-success';
    } else if (['IN_PROGRESS', 'IN PROGRESS', 'PENDING', 'SUBMITTED', 'PENDING_OTP', 'PARTNER', 'CONSENT GRANTED'].includes(s)) {
      cls = 'badge-warning';
    } else if (['ASSIGNED', 'REOPENED', 'INFO'].includes(s)) {
      cls = 'badge-secondary';
    } else if (['OVERDUE', 'REJECTED', 'SUSPENDED', 'EXPIRED', 'INVALID', 'ALREADY_USED', 'FAILED', 'REVOKED', 'NOT_APPROVED', 'CONSENT REVOKED', 'DELETED'].includes(s)) {
      cls = 'badge-danger';
    }
    const label = String(status || 'Unknown').replace(/_/g, ' ');
    return `<span class="badge ${cls}"><span class="badge-dot" aria-hidden="true"></span><span>${escapeHtml(label)}</span></span>`;
  }

  function emptyState(icon, title, message, ctaHtml) {
    return `
      <div class="empty-state">
        <div class="empty-state-icon"><span class="material-symbols-outlined">${escapeHtml(icon)}</span></div>
        <h3 class="headline-sm text-main">${escapeHtml(title)}</h3>
        <p class="body-sm text-muted" style="max-width:420px;">${escapeHtml(message)}</p>
        ${ctaHtml || ''}
      </div>
    `;
  }

  function ensureToastContainer() {
    let el = document.getElementById('vp-toast-container');
    if (!el) {
      el = document.createElement('div');
      el.id = 'vp-toast-container';
      el.className = 'toast-container';
      el.setAttribute('aria-live', 'polite');
      document.body.appendChild(el);
    }
    return el;
  }

  function showToast(message, type) {
    const container = ensureToastContainer();
    const t = type || 'info';
    const iconMap = {
      success: 'check_circle',
      danger: 'error',
      warning: 'warning',
      info: 'info'
    };
    const toast = document.createElement('div');
    toast.className = `toast toast--${t}`;
    toast.innerHTML = `
      <span class="material-symbols-outlined text-${t}" style="font-size:20px;">${iconMap[t] || 'info'}</span>
      <span class="body-sm" style="flex:1;">${escapeHtml(message)}</span>
      <button type="button" aria-label="Dismiss notification" style="background:none;border:none;color:var(--text-on-surface-muted);cursor:pointer;padding:2px;">
        <span class="material-symbols-outlined" style="font-size:16px;">close</span>
      </button>
    `;
    toast.querySelector('button').onclick = () => toast.remove();
    container.appendChild(toast);
    setTimeout(() => {
      if (toast.parentNode) toast.remove();
    }, 4000);
  }

  function confirmDialog({ title, message, confirmText, danger, onConfirm }) {
    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.innerHTML = `
      <div class="modal-panel">
        <h3 class="headline-md text-main">${escapeHtml(title)}</h3>
        <p class="body-md text-muted">${escapeHtml(message)}</p>
        <div class="flex justify-end gap-3 pt-4 border-top">
          <button type="button" class="btn btn-secondary" data-action="cancel">Cancel</button>
          <button type="button" class="btn ${danger ? 'btn-danger' : 'btn-primary'}" data-action="confirm">${escapeHtml(confirmText || 'Confirm')}</button>
        </div>
      </div>
    `;
    overlay.querySelector('[data-action="cancel"]').onclick = () => overlay.remove();
    overlay.querySelector('[data-action="confirm"]').onclick = () => {
      overlay.remove();
      if (typeof onConfirm === 'function') onConfirm();
    };
    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) overlay.remove();
    });
    document.body.appendChild(overlay);
  }

  function renderQR(containerEl, text) {
    if (!containerEl) return;
    const payload = String(text || 'VP-EMPTY');
    if (typeof global.qrcode === 'function') {
      try {
        const qr = global.qrcode(0, 'M');
        qr.addData(payload);
        qr.make();
        containerEl.innerHTML = qr.createSvgTag({ scalable: true, margin: 2 });
        return;
      } catch (e) {
        // Fallback below
      }
    }
    // Deterministic pure-SVG visual QR matrix fallback when offline/CDN unavailable
    const size = 21;
    let hash = 2166136261;
    for (let i = 0; i < payload.length; i++) {
      hash ^= payload.charCodeAt(i);
      hash = Math.imul(hash, 16777619);
    }
    let rects = '';
    const isFinder = (r, c) =>
      (r < 7 && c < 7) || (r < 7 && c >= size - 7) || (r >= size - 7 && c < 7);
    const finderCell = (r, c) => {
      const lr = r >= size - 7 ? r - (size - 7) : r;
      const lc = c >= size - 7 ? c - (size - 7) : c;
      if (lr === 0 || lr === 6 || lc === 0 || lc === 6) return true;
      if (lr >= 2 && lr <= 4 && lc >= 2 && lc <= 4) return true;
      return false;
    };
    for (let r = 0; r < size; r++) {
      for (let c = 0; c < size; c++) {
        let on = false;
        if (isFinder(r, c)) {
          on = finderCell(r, c);
        } else {
          const bit = ((hash >>> ((r * size + c) % 24)) ^ (r * 31 + c * 17)) & 1;
          on = bit === 1;
        }
        if (on) rects += `<rect x="${c}" y="${r}" width="1" height="1" fill="#07070F"/>`;
      }
    }
    containerEl.innerHTML = `<svg viewBox="0 0 ${size} ${size}" role="img" aria-label="QR Code for ${escapeHtml(payload)}"><rect width="${size}" height="${size}" fill="#FFFFFF"/>${rects}</svg>`;
  }

  function renderServerQR(containerEl, qrPayload, fallbackToken) {
    if (!containerEl) return;
    if (qrPayload && qrPayload.qr_data_uri) {
      containerEl.innerHTML = `<img src="${qrPayload.qr_data_uri}" alt="Server-generated QR code" style="width:210px;height:210px;display:block;border-radius:8px;background:#FFFFFF;">`;
      return;
    }
    if (qrPayload && qrPayload.qr_svg && qrPayload.qr_svg.trim().startsWith('<svg')) {
      containerEl.innerHTML = qrPayload.qr_svg;
      return;
    }
    renderQR(containerEl, fallbackToken || '');
  }

  function isComplaintOverdue(complaint) {
    if (!complaint) return false;
    const status = String(complaint.status || '').toUpperCase();
    if (status === 'RESOLVED' || status === 'REJECTED') return false;
    if (!complaint.slaDeadline) return false;
    return new Date(complaint.slaDeadline).getTime() < Date.now();
  }

  function calculateReadiness(studentSkills, roleObj) {
    if (!roleObj || !Array.isArray(roleObj.requiredSkills) || roleObj.requiredSkills.length === 0) {
      return { score: 0, matchedWeight: 0, totalWeight: 0, matched: [], missing: [] };
    }
    const ownedSet = new Set((studentSkills || []).map(s => String(s).trim().toLowerCase()));
    let totalWeight = 0;
    let matchedWeight = 0;
    const matched = [];
    const missing = [];

    roleObj.requiredSkills.forEach(req => {
      const w = Number(req.weight) || 0;
      totalWeight += w;
      if (ownedSet.has(String(req.name || '').trim().toLowerCase())) {
        matchedWeight += w;
        matched.push(req);
      } else {
        missing.push(req);
      }
    });

    const score = totalWeight > 0 ? Math.round((matchedWeight / totalWeight) * 100) : 0;
    return { score, matchedWeight, totalWeight, matched, missing };
  }

  global.VP = global.VP || {};
  global.VP.ui = {
    escapeHtml,
    formatDateTime,
    formatDate,
    statusBadge,
    emptyState,
    showToast,
    confirmDialog,
    renderQR,
    renderServerQR,
    isComplaintOverdue,
    calculateReadiness
  };
})(window);
