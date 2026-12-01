/* SeatWise front-end helpers.
 * SECURITY: every piece of user-provided text (event names, usernames...) is inserted with
 * textContent via h(), never innerHTML, so it can never run as HTML or script. */
(function () {
  'use strict';

  const config = window.SEATWISE || { holdSeconds: 120, maxSeats: 6, loggedIn: false };

  // ---------------------------------------------------------------- tiny DOM builder
  function h(tag, attrs, ...children) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k === 'style') el.setAttribute('style', v);
      else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? '' : String(v));
    }
    for (const c of children.flat()) {
      if (c === null || c === undefined || c === false) continue;
      el.append(c.nodeType ? c : document.createTextNode(String(c)));
    }
    return el;
  }

  // ---------------------------------------------------------------- API calls
  // Every request carries X-Requested-With (the server's CSRF defence for bodiless POST/DELETE).
  async function api(method, url, body, extraHeaders) {
    const headers = Object.assign({ 'X-Requested-With': 'fetch', Accept: 'application/json' }, extraHeaders || {});
    const opts = { method, headers, credentials: 'same-origin' };
    if (body !== undefined) { headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    let res;
    try { res = await fetch(url, opts); }
    catch (e) { return { ok: false, status: 0, data: { error: 'network', message: 'Network problem. Please try again.' } }; }
    let data = {};
    try { data = await res.json(); } catch (e) { /* non-JSON response */ }
    return { ok: res.ok, status: res.status, data };
  }

  function messageFrom(res) {
    const d = res.data || {};
    if (d.details && typeof d.details === 'object') {
      const first = Object.values(d.details).find(v => typeof v === 'string');
      if (first) return first;
    }
    return d.message || 'Something went wrong. Please try again.';
  }

  // ---------------------------------------------------------------- notifications
  function toast(message, kind) {
    const box = document.getElementById('toasts');
    if (!box || !window.bootstrap) { window.alert(message); return; }
    const color = kind === 'error' ? 'danger' : kind === 'success' ? 'success' : 'dark';
    const el = h('div', { class: `toast align-items-center text-bg-${color} border-0`, role: kind === 'error' ? 'alert' : 'status' },
      h('div', { class: 'd-flex' },
        h('div', { class: 'toast-body' }, message),
        h('button', { type: 'button', class: 'btn-close btn-close-white me-2 m-auto', 'data-bs-dismiss': 'toast', 'aria-label': 'Close' })));
    box.append(el);
    el.addEventListener('hidden.bs.toast', () => el.remove());
    new bootstrap.Toast(el, { delay: kind === 'error' ? 6500 : 3500 }).show();
  }

  // ---------------------------------------------------------------- formatting
  function fmtDate(iso) {
    return new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
  }
  function seats(n) { return n + (n === 1 ? ' seat' : ' seats'); }

  const STATUS = {
    ACTIVE: 'On hold', CONFIRMED: 'Booked', EXPIRED: 'Expired', CANCELLED: 'Cancelled', AVAILABLE: 'Available',
  };
  function status(s) { return h('span', { class: 'badge status status-' + s }, STATUS[s] || s); }

  // ---------------------------------------------------------------- seat visuals
  function seatBar(ev) {
    const cap = ev.capacity || 1;
    const pct = n => (n * 100 / cap).toFixed(2);
    return h('div', { class: 'seat-bar', role: 'img',
        'aria-label': `${ev.booked_seats} booked, ${ev.held_seats} on hold, ${ev.available_seats} available of ${ev.capacity}` },
      h('span', { class: 'seg seg-booked', style: `width:${pct(ev.booked_seats)}%` }),
      h('span', { class: 'seg seg-held', style: `width:${pct(ev.held_seats)}%` }),
      h('span', { class: 'seg seg-available', style: `width:${pct(ev.available_seats)}%` }));
  }

  // One square per seat (small events only). Seats are allocated by quantity, so the order is illustrative.
  function seatGrid(ev) {
    if (ev.capacity > 120) return null;
    const cells = [];
    for (let i = 0; i < ev.capacity; i++) {
      const state = i < ev.booked_seats ? 'booked' : i < ev.booked_seats + ev.held_seats ? 'held' : 'available';
      cells.push(h('span', { class: 'seat seat-' + state, title: STATUS[state === 'held' ? 'ACTIVE' : state === 'booked' ? 'CONFIRMED' : 'AVAILABLE'] }));
    }
    return h('div', { class: 'seat-grid', 'aria-hidden': 'true' }, cells);
  }

  function legend(all) {
    const chip = (cls, text) => h('span', { class: 'legend-chip' }, h('span', { class: 'seat seat-' + cls }), text);
    return h('div', { class: 'legend d-flex flex-wrap gap-3 small text-body-secondary' },
      chip('available', 'Available'), chip('held', 'Temporarily held'), chip('booked', 'Booked'),
      all ? chip('expired', 'Expired hold') : null, all ? chip('cancelled', 'Cancelled') : null);
  }

  function eventCard(ev) {
    const started = new Date(ev.starts_at) <= new Date();
    const fewLeft = ev.capacity && ev.available_seats / ev.capacity <= 0.1;
    const b = started ? ['Started', 'secondary'] : ev.available_seats === 0 ? ['Sold out', 'dark']
      : fewLeft ? ['Almost full', 'warning'] : ['Seats available', 'success'];
    return h('div', { class: 'col-md-6 col-lg-4' },
      h('a', { class: 'card event-card h-100 text-decoration-none', href: '/events/' + ev.id },
        h('div', { class: 'card-body' },
          h('div', { class: 'd-flex justify-content-between align-items-start gap-2 mb-2' },
            h('h3', { class: 'h5 mb-0 text-body' }, ev.name),
            h('span', { class: 'badge text-bg-' + b[1] }, b[0])),
          h('p', { class: 'text-body-secondary small mb-3' }, fmtDate(ev.starts_at) + ' \u00b7 ' + ev.location),
          seatBar(ev),
          h('div', { class: 'd-flex justify-content-between small mt-2' },
            h('span', { class: 'fw-semibold text-body' }, `${ev.available_seats} of ${ev.capacity} seats left`),
            ev.held_seats ? h('span', { class: 'text-warning-emphasis' }, `${ev.held_seats} on hold`) : null))));
  }

  // ---------------------------------------------------------------- countdown
  // Driven by the SERVER's "seconds_remaining" and the browser's monotonic clock, so changing
  // the computer's date or time cannot extend a hold.
  function countdown(anchor, seconds, onTick, onDone) {
    const end = performance.now() + seconds * 1000;
    let seen = false;
    function tick() {
      if (anchor.isConnected) seen = true; else if (seen) return;   // stop once removed from the page
      const left = Math.max(0, Math.ceil((end - performance.now()) / 1000));
      onTick(left);
      if (left <= 0) { if (onDone) onDone(); return; }
      setTimeout(tick, 250);
    }
    setTimeout(tick, 0);
  }
  const mmss = left => `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`;

  // One idempotency key per hold, kept for the browser session. If the network drops and the
  // user presses Confirm again, the SAME key is sent, so the server returns the same booking.
  function idemKey(holdId) {
    const k = 'idem:' + holdId;
    let v = sessionStorage.getItem(k);
    if (!v) {
      v = (window.crypto && crypto.randomUUID) ? crypto.randomUUID()
        : 'k' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
      sessionStorage.setItem(k, v);
    }
    return v;
  }

  // ---------------------------------------------------------------- cards
  function holdCard(hold, opts) {
    opts = opts || {};
    const total = config.holdSeconds || 120;
    const timer = h('span', { class: 'countdown' }, '--:--');
    const bar = h('div', { class: 'progress-bar bg-warning', role: 'progressbar' });
    const confirmBtn = h('button', { class: 'btn btn-primary', type: 'button' }, 'Confirm booking');
    const releaseBtn = h('button', { class: 'btn btn-outline-secondary', type: 'button' }, 'Release seats');
    const busy = on => { confirmBtn.disabled = on; releaseBtn.disabled = on; };

    const card = h('div', { class: 'card hold-card mb-3' }, h('div', { class: 'card-body' },
      h('div', { class: 'd-flex justify-content-between align-items-start gap-3' },
        h('div', {},
          opts.showEvent ? h('a', { class: 'fw-semibold text-decoration-none d-block', href: '/events/' + hold.event_id }, hold.event_name) : null,
          h('div', {}, seats(hold.quantity) + ' ', status('ACTIVE')),
          opts.showEvent ? h('div', { class: 'small text-body-secondary' }, fmtDate(hold.event_starts_at) + ' \u00b7 ' + hold.event_location) : null),
        h('div', { class: 'text-end' }, h('div', { class: 'small text-body-secondary' }, 'Time left'), timer)),
      h('div', { class: 'progress hold-progress my-3', 'aria-hidden': 'true' }, bar),
      h('div', { class: 'd-flex flex-wrap gap-2' }, confirmBtn, releaseBtn)));

    countdown(card, hold.seconds_remaining, left => {
      timer.textContent = mmss(left);
      timer.classList.toggle('urgent', left <= 20);
      bar.style.width = Math.min(100, left * 100 / total) + '%';
    }, () => {
      card.replaceWith(h('div', { class: 'alert alert-secondary' }, 'This hold expired and the seats were released.'));
      if (opts.onChange) setTimeout(opts.onChange, 1500);
    });

    confirmBtn.addEventListener('click', async () => {
      busy(true);
      const res = await api('POST', `/api/holds/${hold.id}/confirm`, undefined, { 'Idempotency-Key': idemKey(hold.id) });
      if (res.ok) { location.href = '/bookings/' + encodeURIComponent(res.data.booking.booking_ref); return; }
      if (res.status === 0) toast('Connection problem. Press Confirm again: a retry is safe and cannot book twice.', 'error');
      else toast(messageFrom(res), 'error');
      busy(false);
      if ([404, 409, 410].includes(res.status) && opts.onChange) opts.onChange();
    });
    releaseBtn.addEventListener('click', async () => {
      busy(true);
      const res = await api('DELETE', `/api/holds/${hold.id}`);
      if (res.ok) toast('Seats released.', 'success'); else toast(messageFrom(res), 'error');
      busy(false);
      if (opts.onChange) opts.onChange();
    });
    return card;
  }

  function bookingCard(b, opts) {
    opts = opts || {};
    const cancelBtn = b.status === 'CONFIRMED' ? h('button', { class: 'btn btn-outline-danger btn-sm', type: 'button' }, 'Cancel booking') : null;
    if (cancelBtn) cancelBtn.addEventListener('click', async () => {
      if (!window.confirm('Cancel this booking? The seats go back on sale immediately.')) return;
      cancelBtn.disabled = true;
      const res = await api('DELETE', '/api/bookings/' + encodeURIComponent(b.booking_ref));
      if (res.ok) toast('Booking cancelled.', 'success'); else toast(messageFrom(res), 'error');
      if (opts.onChange) opts.onChange();
    });
    return h('div', { class: 'card mb-3 booking-card status-border-' + b.status }, h('div', { class: 'card-body' },
      h('div', { class: 'd-flex justify-content-between align-items-start gap-2' },
        h('div', {},
          h('a', { class: 'fw-semibold text-decoration-none', href: '/events/' + b.event_id }, b.event_name),
          h('div', { class: 'small text-body-secondary' }, fmtDate(b.event_starts_at) + ' \u00b7 ' + b.event_location)),
        status(b.status)),
      h('div', { class: 'd-flex flex-wrap justify-content-between align-items-center gap-2 mt-3' },
        h('div', { class: 'small' },
          h('a', { class: 'ref', href: '/bookings/' + encodeURIComponent(b.booking_ref) }, b.booking_ref), ' \u00b7 ' + seats(b.quantity),
          b.cancelled_at ? h('span', { class: 'text-body-secondary' }, ' \u00b7 cancelled ' + fmtDate(b.cancelled_at)) : null),
        cancelBtn)));
  }

  function historyCard(hold) {
    return h('div', { class: 'card mb-2 history-card' }, h('div', { class: 'card-body py-2 d-flex justify-content-between align-items-center gap-2' },
      h('div', {},
        h('a', { class: 'fw-semibold text-decoration-none', href: '/events/' + hold.event_id }, hold.event_name),
        h('div', { class: 'small text-body-secondary' }, seats(hold.quantity) + ' \u00b7 held ' + fmtDate(hold.created_at))),
      status(hold.status)));
  }

  // ---------------------------------------------------------------- forms
  function clearFieldErrors(form) {
    form.querySelectorAll('.is-invalid').forEach(i => i.classList.remove('is-invalid'));
    form.querySelectorAll('.invalid-feedback').forEach(f => { f.textContent = ''; });
    const box = document.getElementById('form-error');
    if (box) box.classList.add('d-none');
  }
  function showFieldErrors(form, details) {
    let general = null;
    for (const [field, msg] of Object.entries(details)) {
      const input = form.elements[field];
      const fb = input && input.parentElement ? input.parentElement.querySelector('.invalid-feedback') : null;
      if (input && fb) { input.classList.add('is-invalid'); fb.textContent = String(msg); }
      else general = String(msg);
    }
    const box = document.getElementById('form-error');
    if (general && box) { box.textContent = general; box.classList.remove('d-none'); }
  }
  // Only ever go to a path on THIS site after login (blocks open-redirect tricks).
  function safeNext(fallback) {
    const n = new URLSearchParams(location.search).get('next');
    return n && n.startsWith('/') && !n.startsWith('//') && !n.startsWith('/\\') ? n : fallback;
  }

  document.addEventListener('DOMContentLoaded', () => {
    const out = document.getElementById('logout-btn');
    if (out) out.addEventListener('click', async () => { await api('POST', '/api/auth/logout'); location.href = '/'; });
  });

  window.SeatWise = { config, h, api, messageFrom, toast, fmtDate, status, seatBar, seatGrid, legend,
    eventCard, holdCard, bookingCard, historyCard, countdown, idemKey, clearFieldErrors, showFieldErrors, safeNext };
})();
