const API = 'http://127.0.0.1:5000/api';

// ── LOAD USER & POPULATE DASHBOARD ────────────────────
const stored = localStorage.getItem('ccs_user');

if (!stored) {
  // Not logged in — redirect to login
  window.location.href = '/login-register/index.html';
} else {
  const user = JSON.parse(stored);

  document.getElementById('dash-name').textContent    = user.fullname;
  document.getElementById('dash-sub').textContent     = user.email + ' | ' + user.course + ' — ' + user.level;
  document.getElementById('dash-course').textContent  = user.course;
  document.getElementById('dash-level').textContent   = user.level;
  document.getElementById('dash-email').textContent   = user.email;
  document.getElementById('nav-username').textContent = user.fullname.split(' ')[0];
  document.getElementById('nav-avatar').textContent   = user.fullname.charAt(0).toUpperCase();
}

// ── LOGOUT ─────────────────────────────────────────────
document.getElementById('logout-btn').addEventListener('click', async () => {
  try {
    await fetch(API + '/logout', { method: 'POST', credentials: 'include' });
  } catch {}
  localStorage.removeItem('ccs_user');
  window.location.href = '/login-register/index.html';
});
