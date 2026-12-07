/**
 * My Industry AI Pattern - Frontend Logic
 * Phase 1 + Phase 2
 */

const API = '';  // same origin
let token = localStorage.getItem('miap_token') || null;
let deviceInfo = JSON.parse(localStorage.getItem('miap_device') || 'null');
let deviceUUID = localStorage.getItem('miap_uuid');

if (!deviceUUID) {
  deviceUUID = crypto.randomUUID();
  localStorage.setItem('miap_uuid', deviceUUID);
}

// ---------- Helpers ----------
async function api(path, options = {}) {
  const headers = options.headers || {};
  if (token) headers['Authorization'] = `Bearer ${token}`;
  if (!(options.body instanceof FormData)) {
    headers['Content-Type'] = headers['Content-Type'] || 'application/json';
  }
  const res = await fetch(API + path, { ...options, headers });
  if (res.status === 401) {
    logout();
    throw new Error('Unauthorized');
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || res.statusText);
  return data;
}

function showView(name) {
  document.querySelectorAll('.view').forEach(v => v.classList.add('hidden'));
  const el = document.getElementById('view-' + name);
  if (el) el.classList.remove('hidden');
  document.querySelectorAll('.nav-btn').forEach(b => {
    b.classList.toggle('bg-blue-100', b.dataset.view === name);
    b.classList.toggle('text-blue-700', b.dataset.view === name);
  });
  if (name === 'projects') loadProjects();
  if (name === 'upload-images') { loadProjectsIntoSelects(); loadImages(); }
  if (name === 'upload-3d') { loadProjectsIntoSelects(); load3DModels(); }
  if (name === 'admin') loadAdmin();
  if (name === 'dashboard') loadDashboard();
}

// ---------- Auth ----------
async function doLogin() {
  const key = document.getElementById('master-key').value.trim();
  const name = document.getElementById('device-name').value.trim();
  const errEl = document.getElementById('login-error');
  errEl.classList.add('hidden');

  if (!key) {
    errEl.textContent = 'أدخل المفتاح الرئيسي';
    errEl.classList.remove('hidden');
    return;
  }

  try {
    const data = await api('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({
        master_key: key,
        device_uuid: deviceUUID,
        device_name: name || undefined,
        user_agent: navigator.userAgent,
      }),
    });
    token = data.access_token;
    deviceInfo = data.device;
    localStorage.setItem('miap_token', token);
    localStorage.setItem('miap_device', JSON.stringify(deviceInfo));
    enterApp();
  } catch (e) {
    errEl.textContent = e.message || 'فشل الدخول';
    errEl.classList.remove('hidden');
  }
}

function logout() {
  token = null;
  deviceInfo = null;
  localStorage.removeItem('miap_token');
  localStorage.removeItem('miap_device');
  document.getElementById('login-screen').classList.remove('hidden');
  document.getElementById('app-screen').classList.add('hidden');
}

function enterApp() {
  document.getElementById('login-screen').classList.add('hidden');
  document.getElementById('app-screen').classList.remove('hidden');
  document.getElementById('device-number').textContent = deviceInfo.device_number;
  if (deviceInfo.is_admin) {
    document.querySelectorAll('.admin-only').forEach(el => el.classList.remove('hidden'));
    document.getElementById('admin-badge').classList.remove('hidden');
  }
  showView('dashboard');
}

// ---------- Dashboard ----------
async function loadDashboard() {
  try {
    const projects = await api('/api/projects/');
    document.getElementById('stat-projects').textContent = projects.length;
    const images = await api('/api/images/');
    document.getElementById('stat-images').textContent = images.length;
    const models = await api('/api/models3d/');
    document.getElementById('stat-models3d').textContent = models.length;
    if (deviceInfo.is_admin) {
      const stats = await api('/api/admin/stats');
      document.getElementById('stat-devices').textContent = stats.devices.total;
    }
  } catch (e) {
    console.error(e);
  }
}

// ---------- Projects ----------
async function loadProjects() {
  const list = document.getElementById('projects-list');
  list.innerHTML = '<p class="text-slate-500">جاري التحميل...</p>';
  try {
    const projects = await api('/api/projects/');
    if (!projects.length) {
      list.innerHTML = '<p class="text-slate-500">لا توجد مشاريع بعد. أنشئ أول مشروع.</p>';
      return;
    }
    list.innerHTML = projects.map(p => `
      <div class="bg-white rounded-xl shadow p-4 flex items-center justify-between">
        <div>
          <h3 class="font-semibold text-lg">${escapeHtml(p.name)}</h3>
          <p class="text-sm text-slate-500">${p.client_name || ''} ${p.garment_type ? '• ' + p.garment_type : ''} • ${p.status}</p>
          <p class="text-xs text-slate-400 mt-1">صور: ${(p.image_ids||[]).length} | 3D: ${(p.model3d_ids||[]).length}</p>
        </div>
        <div class="flex gap-2">
          <button onclick="openProject(${p.id})" class="text-blue-600 text-sm hover:underline">فتح</button>
          <button onclick="deleteProject(${p.id})" class="text-red-500 text-sm hover:underline">حذف</button>
        </div>
      </div>
    `).join('');
  } catch (e) {
    list.innerHTML = `<p class="text-red-500">${e.message}</p>`;
  }
}

async function createProject() {
  const name = document.getElementById('proj-name').value.trim();
  if (!name) return alert('اسم المشروع مطلوب');
  try {
    await api('/api/projects/', {
      method: 'POST',
      body: JSON.stringify({
        name,
        client_name: document.getElementById('proj-client').value.trim() || null,
        garment_type: document.getElementById('proj-type').value.trim() || null,
        description: document.getElementById('proj-desc').value.trim() || null,
      }),
    });
    document.getElementById('new-project-form').classList.add('hidden');
    document.getElementById('proj-name').value = '';
    loadProjects();
    loadDashboard();
  } catch (e) {
    alert(e.message);
  }
}

async function deleteProject(id) {
  if (!confirm('حذف المشروع؟')) return;
  await api(`/api/projects/${id}`, { method: 'DELETE' });
  loadProjects();
  loadDashboard();
}

function openProject(id) {
  // For Phase 1-2 we just switch to uploads with project preselected
  showView('upload-images');
  setTimeout(() => {
    const sel = document.getElementById('img-project');
    if (sel) sel.value = id;
  }, 300);
}

// ---------- Images ----------
async function loadProjectsIntoSelects() {
  try {
    const projects = await api('/api/projects/');
    const opts = '<option value="">— بدون مشروع —</option>' +
      projects.map(p => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join('');
    document.getElementById('img-project').innerHTML = opts;
    document.getElementById('model3d-project').innerHTML = opts;
  } catch (e) {}
}

async function handleImageSelect(ev) {
  const files = Array.from(ev.target.files || []);
  const preview = document.getElementById('img-preview');
  preview.innerHTML = '';
  for (const file of files) {
    const form = new FormData();
    form.append('file', file);
    form.append('image_type', document.getElementById('img-type').value);
    const proj = document.getElementById('img-project').value;
    if (proj) form.append('project_id', proj);
    const notes = document.getElementById('img-notes').value;
    if (notes) form.append('notes', notes);

    const card = document.createElement('div');
    card.className = 'bg-slate-50 rounded-lg p-2 text-center text-sm';
    card.textContent = 'جاري الرفع: ' + file.name;
    preview.appendChild(card);

    try {
      const headers = { Authorization: `Bearer ${token}` };
      const res = await fetch('/api/images/upload', { method: 'POST', headers, body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Upload failed');
      card.innerHTML = `<img src="/api/images/${data.id}/file" class="w-full h-24 object-cover rounded mb-1" /><p class="truncate text-xs">${data.original_filename}</p>`;
    } catch (e) {
      card.textContent = 'خطأ: ' + e.message;
      card.classList.add('text-red-600');
    }
  }
  loadImages();
  loadDashboard();
  ev.target.value = '';
}

async function loadImages() {
  const list = document.getElementById('images-list');
  try {
    const images = await api('/api/images/');
    if (!images.length) {
      list.innerHTML = '<p class="text-slate-500">لا توجد صور مرفوعة بعد.</p>';
      return;
    }
    list.innerHTML = images.map(img => `
      <div class="bg-white rounded-lg shadow p-3 flex items-center gap-4">
        <img src="/api/images/${img.id}/file" class="w-16 h-16 object-cover rounded" onerror="this.src='data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22/>'" />
        <div class="flex-1 min-w-0">
          <p class="font-medium truncate">${escapeHtml(img.original_filename)}</p>
          <p class="text-xs text-slate-500">${img.image_type} • ${(img.file_size/1024).toFixed(1)} KB ${img.width ? '• '+img.width+'×'+img.height : ''}</p>
        </div>
        <button onclick="deleteImage(${img.id})" class="text-red-500 text-sm">حذف</button>
      </div>
    `).join('');
  } catch (e) {
    list.innerHTML = `<p class="text-red-500">${e.message}</p>`;
  }
}

async function deleteImage(id) {
  if (!confirm('حذف الصورة؟')) return;
  await api(`/api/images/${id}`, { method: 'DELETE' });
  loadImages();
  loadDashboard();
}

// ---------- 3D Models ----------
async function handle3DSelect(ev) {
  const file = ev.target.files?.[0];
  if (!file) return;

  const form = new FormData();
  form.append('file', file);
  form.append('model_type', document.getElementById('model3d-type').value);
  const proj = document.getElementById('model3d-project').value;
  if (proj) form.append('project_id', proj);
  const notes = document.getElementById('model3d-notes').value;
  if (notes) form.append('notes', notes);

  try {
    const headers = { Authorization: `Bearer ${token}` };
    const res = await fetch('/api/models3d/upload', { method: 'POST', headers, body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Upload failed');
    alert(`تم رفع النموذج بنجاح!\nVertices: ${data.vertex_count || '?'}\nFaces: ${data.face_count || '?'}`);
    load3DModels();
    loadDashboard();
  } catch (e) {
    alert('خطأ: ' + e.message);
  }
  ev.target.value = '';
}

async function load3DModels() {
  const list = document.getElementById('models3d-list');
  try {
    const models = await api('/api/models3d/');
    if (!models.length) {
      list.innerHTML = '<p class="text-slate-500">لا توجد نماذج 3D بعد.</p>';
      return;
    }
    list.innerHTML = models.map(m => {
      const dims = m.dimensions ? `${m.dimensions.x?.toFixed(2)} × ${m.dimensions.y?.toFixed(2)} × ${m.dimensions.z?.toFixed(2)} ${m.dimensions.unit || ''}` : '—';
      return `
        <div class="bg-white rounded-xl shadow p-4">
          <div class="flex items-start justify-between">
            <div>
              <h3 class="font-semibold">${escapeHtml(m.original_filename)}</h3>
              <p class="text-sm text-slate-500">${m.model_type} • ${m.file_format.toUpperCase()} • ${(m.file_size/1024).toFixed(1)} KB</p>
              <p class="text-xs text-slate-400 mt-1">Vertices: ${m.vertex_count ?? '?'} | Faces: ${m.face_count ?? '?'}</p>
              <p class="text-xs text-slate-400">أبعاد: ${dims}</p>
            </div>
            <div class="flex gap-2">
              <a href="/viewer/${m.id}" target="_blank" class="text-violet-600 text-sm hover:underline">عرض 3D</a>
              <button onclick="delete3D(${m.id})" class="text-red-500 text-sm">حذف</button>
            </div>
          </div>
        </div>
      `;
    }).join('');
  } catch (e) {
    list.innerHTML = `<p class="text-red-500">${e.message}</p>`;
  }
}

async function delete3D(id) {
  if (!confirm('حذف النموذج 3D؟')) return;
  await api(`/api/models3d/${id}`, { method: 'DELETE' });
  load3DModels();
  loadDashboard();
}

// ---------- Admin ----------
async function loadAdmin() {
  try {
    const stats = await api('/api/admin/stats');
    document.getElementById('admin-stats').innerHTML = `
      <div class="bg-white rounded-xl shadow p-4 text-center"><p class="text-2xl font-bold">${stats.devices.total}</p><p class="text-sm text-slate-500">أجهزة</p></div>
      <div class="bg-white rounded-xl shadow p-4 text-center"><p class="text-2xl font-bold">${stats.projects}</p><p class="text-sm text-slate-500">مشاريع</p></div>
      <div class="bg-white rounded-xl shadow p-4 text-center"><p class="text-2xl font-bold">${stats.images}</p><p class="text-sm text-slate-500">صور</p></div>
      <div class="bg-white rounded-xl shadow p-4 text-center"><p class="text-2xl font-bold">${stats.models_3d}</p><p class="text-sm text-slate-500">نماذج 3D</p></div>
    `;
    const devices = await api('/api/devices/');
    document.getElementById('devices-list').innerHTML = `
      <table class="w-full text-sm text-right">
        <thead><tr class="border-b"><th class="py-2">الرقم</th><th>الاسم</th><th>الحالة</th><th>آخر ظهور</th><th>إجراء</th></tr></thead>
        <tbody>
          ${devices.map(d => `
            <tr class="border-b">
              <td class="py-2 font-mono">${d.device_number}</td>
              <td>${escapeHtml(d.device_name || '—')}</td>
              <td>${d.is_active ? '<span class="text-green-600">نشط</span>' : '<span class="text-red-500">معطل</span>'} ${d.is_admin ? '• Admin' : ''}</td>
              <td class="text-xs">${new Date(d.last_seen).toLocaleString('ar')}</td>
              <td>
                ${d.is_active 
                  ? `<button onclick="toggleDevice(${d.id}, false)" class="text-red-500 text-xs">تعطيل</button>`
                  : `<button onclick="toggleDevice(${d.id}, true)" class="text-green-600 text-xs">تفعيل</button>`}
              </td>
            </tr>
          `).join('')}
        </tbody>
      </table>
    `;
  } catch (e) {
    console.error(e);
  }
}

async function toggleDevice(id, active) {
  await api(`/api/devices/${id}`, {
    method: 'PATCH',
    body: JSON.stringify({ is_active: active }),
  });
  loadAdmin();
}

function escapeHtml(str) {
  if (!str) return '';
  return str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

// ---------- Init ----------
if (token && deviceInfo) {
  // Verify token still valid
  api('/api/auth/me').then(() => enterApp()).catch(() => logout());
} else {
  document.getElementById('login-screen').classList.remove('hidden');
}
// ==================== PHASE 3: Knowledge Base ====================

let currentKBId = null;

async function loadKBModels() {
  const list = document.getElementById('kb-models-list');
  if (!list) return;
  try {
    const models = await api('/api/knowledge/models');
    if (!models.length) {
      list.innerHTML = '<p class="text-slate-500">لا توجد نماذج بعد. أنشئ أول نموذج مرجعي.</p>';
      return;
    }
    list.innerHTML = models.map(m => `
      <div class="bg-white rounded-xl shadow p-4 flex items-center justify-between cursor-pointer hover:bg-slate-50" onclick="openKBDetail(${m.id})">
        <div>
          <h3 class="font-semibold">${escapeHtml(m.name)}</h3>
          <p class="text-sm text-slate-500">${m.garment_type || ''} ${m.category ? '• ' + m.category : ''} • <span class="font-mono text-xs">${m.status}</span></p>
        </div>
        <span class="text-indigo-600 text-sm">فتح ←</span>
      </div>
    `).join('');
  } catch (e) {
    list.innerHTML = `<p class="text-red-500">${e.message}</p>`;
  }
}

async function createKBModel() {
  const name = document.getElementById('kb-name').value.trim();
  if (!name) return alert('الاسم مطلوب');
  try {
    await api('/api/knowledge/models', {
      method: 'POST',
      body: JSON.stringify({
        name,
        category: document.getElementById('kb-category').value.trim() || null,
        garment_type: document.getElementById('kb-type').value.trim() || null,
        description: document.getElementById('kb-desc').value.trim() || null,
      }),
    });
    document.getElementById('kb-new-form').classList.add('hidden');
    document.getElementById('kb-name').value = '';
    loadKBModels();
  } catch (e) { alert(e.message); }
}

async function openKBDetail(id) {
  currentKBId = id;
  try {
    const m = await api(`/api/knowledge/models/${id}`);
    document.getElementById('kb-detail').classList.remove('hidden');
    document.getElementById('kb-detail-title').textContent = m.name;
    document.getElementById('kb-detail-meta').textContent = `${m.garment_type || ''} • ${m.status}`;
    document.getElementById('kb-status').value = m.status;

    // presets
    const presets = await api('/api/knowledge/piece-presets');
    document.getElementById('kb-piece-preset').innerHTML =
      presets.presets.map(p => `<option value="${p}">${p}</option>`).join('');

    await loadKBPieces();
    await loadKBRules();
    await loadKBPatternFiles();
  } catch (e) { alert(e.message); }
}

function closeKBDetail() {
  currentKBId = null;
  document.getElementById('kb-detail').classList.add('hidden');
}

async function updateKBStatus() {
  if (!currentKBId) return;
  const status = document.getElementById('kb-status').value;
  await api(`/api/knowledge/models/${currentKBId}`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  });
  loadKBModels();
  document.getElementById('kb-detail-meta').textContent = status;
}

async function loadKBPieces() {
  const list = document.getElementById('kb-pieces-list');
  const pieces = await api(`/api/knowledge/models/${currentKBId}/pieces`);
  list.innerHTML = pieces.length ? pieces.map(p => `
    <div class="flex justify-between bg-slate-50 rounded px-2 py-1">
      <span>${escapeHtml(p.name)} ${p.piece_code ? '('+p.piece_code+')' : ''} ×${p.quantity}</span>
      <button onclick="deleteKBPiece(${p.id})" class="text-red-500 text-xs">حذف</button>
    </div>
  `).join('') : '<p class="text-slate-400">لا توجد قطع بعد</p>';
}

async function addKBPiece() {
  const name = document.getElementById('kb-piece-preset').value;
  await api(`/api/knowledge/models/${currentKBId}/pieces`, {
    method: 'POST',
    body: JSON.stringify({ name, quantity: 1 }),
  });
  loadKBPieces();
}

async function deleteKBPiece(id) {
  if (!confirm('حذف القطعة؟')) return;
  await api(`/api/knowledge/pieces/${id}`, { method: 'DELETE' });
  loadKBPieces();
}

async function loadKBRules() {
  const list = document.getElementById('kb-rules-list');
  const rules = await api(`/api/knowledge/models/${currentKBId}/construction-rules`);
  list.innerHTML = rules.length ? rules.map(r => `
    <div class="flex justify-between bg-slate-50 rounded px-2 py-1">
      <span><span class="text-xs bg-slate-200 px-1 rounded">${r.rule_type}</span> ${escapeHtml(r.name)}</span>
      <button onclick="deleteKBRule(${r.id})" class="text-red-500 text-xs">حذف</button>
    </div>
  `).join('') : '<p class="text-slate-400">لا توجد قواعد بعد</p>';
}

async function addKBRule() {
  const name = document.getElementById('kb-rule-name').value.trim();
  if (!name) return alert('اسم القاعدة مطلوب');
  await api(`/api/knowledge/models/${currentKBId}/construction-rules`, {
    method: 'POST',
    body: JSON.stringify({
      name,
      rule_type: document.getElementById('kb-rule-type').value,
    }),
  });
  document.getElementById('kb-rule-name').value = '';
  loadKBRules();
}

async function deleteKBRule(id) {
  await api(`/api/knowledge/construction-rules/${id}`, { method: 'DELETE' });
  loadKBRules();
}

async function loadKBPatternFiles() {
  const list = document.getElementById('kb-pattern-files');
  const files = await api(`/api/knowledge/models/${currentKBId}/pattern-files`);
  list.innerHTML = files.length ? files.map(f => `
    <div class="flex justify-between bg-slate-50 rounded px-2 py-1">
      <a href="/api/knowledge/pattern-files/${f.id}/download" class="text-indigo-600 truncate">${escapeHtml(f.original_filename)}</a>
      <span class="text-xs text-slate-400">${f.file_format.toUpperCase()}</span>
    </div>
  `).join('') : '<p class="text-slate-400">لا توجد ملفات باترون</p>';
}

async function uploadKBPattern() {
  const input = document.getElementById('kb-pattern-file');
  const file = input.files?.[0];
  if (!file) return alert('اختر ملفاً');
  const form = new FormData();
  form.append('file', file);
  const headers = { Authorization: `Bearer ${token}` };
  const res = await fetch(`/api/knowledge/models/${currentKBId}/pattern-files`, {
    method: 'POST', headers, body: form
  });
  const data = await res.json();
  if (!res.ok) return alert(data.detail || 'فشل الرفع');
  input.value = '';
  loadKBPatternFiles();
}

// Body Profiles
async function loadBodyProfiles() {
  const list = document.getElementById('bp-list');
  if (!list) return;
  try {
    const profiles = await api('/api/knowledge/body-profiles');
    if (!profiles.length) {
      list.innerHTML = '<p class="text-slate-500">لا توجد ملفات قياسات بعد.</p>';
      return;
    }
    list.innerHTML = profiles.map(p => {
      const m = p.measurements || {};
      return `
        <div class="bg-white rounded-xl shadow p-4">
          <div class="flex justify-between">
            <h3 class="font-semibold">${escapeHtml(p.name)}</h3>
            <button onclick="deleteBodyProfile(${p.id})" class="text-red-500 text-sm">حذف</button>
          </div>
          <p class="text-sm text-slate-500 mt-1">
            صدر: ${m.chest || '—'} | خصر: ${m.waist || '—'} | ورك: ${m.hips || '—'} |
            كتف: ${m.shoulders || '—'} | ظهر: ${m.back_length || '—'} | كم: ${m.arm_length || '—'}
          </p>
        </div>
      `;
    }).join('');
  } catch (e) {
    list.innerHTML = `<p class="text-red-500">${e.message}</p>`;
  }
}

async function createBodyProfile() {
  const name = document.getElementById('bp-name').value.trim();
  if (!name) return alert('الاسم مطلوب');
  const measurements = {};
  const map = {
    'bp-chest': 'chest', 'bp-waist': 'waist', 'bp-hips': 'hips',
    'bp-shoulders': 'shoulders', 'bp-back': 'back_length',
    'bp-arm': 'arm_length', 'bp-height': 'height'
  };
  for (const [elId, key] of Object.entries(map)) {
    const v = parseFloat(document.getElementById(elId).value);
    if (!isNaN(v)) measurements[key] = v;
  }
  await api('/api/knowledge/body-profiles', {
    method: 'POST',
    body: JSON.stringify({ name, measurements, unit: 'cm' }),
  });
  document.getElementById('bp-form').classList.add('hidden');
  document.getElementById('bp-name').value = '';
  loadBodyProfiles();
}

async function deleteBodyProfile(id) {
  if (!confirm('حذف الملف؟')) return;
  await api(`/api/knowledge/body-profiles/${id}`, { method: 'DELETE' });
  loadBodyProfiles();
}

// Hook into showView
const _origShowView = showView;
showView = function(name) {
  _origShowView(name);
  if (name === 'knowledge') loadKBModels();
  if (name === 'body-profiles') loadBodyProfiles();
};

// ==================== PHASE 4: Parametric Pattern ====================

let shirtPresets = null;

async function ensurePresets() {
  if (shirtPresets) return;
  try {
    shirtPresets = await api('/api/patterns/presets/shirt');
  } catch (e) {
    shirtPresets = {};
  }
}

async function loadPreset(key) {
  await ensurePresets();
  const p = shirtPresets[key];
  if (!p) return;
  document.getElementById('p-chest').value = p.chest;
  document.getElementById('p-waist').value = p.waist;
  document.getElementById('p-hips').value = p.hips;
  document.getElementById('p-back').value = p.back_length;
  document.getElementById('p-front').value = p.front_length;
  document.getElementById('p-shoulder').value = p.shoulder_width;
  document.getElementById('p-across').value = p.across_back;
  document.getElementById('p-neck').value = p.neck_circ;
  document.getElementById('p-sleeve').value = p.sleeve_length;
  document.getElementById('p-arm').value = p.arm_circ;
  document.getElementById('p-wrist').value = p.wrist_circ;
  document.getElementById('p-fit').value = p.fit || 'regular';
  generatePattern();
}

function collectShirtParams() {
  return {
    chest: parseFloat(document.getElementById('p-chest').value) || 100,
    waist: parseFloat(document.getElementById('p-waist').value) || 90,
    hips: parseFloat(document.getElementById('p-hips').value) || 100,
    back_length: parseFloat(document.getElementById('p-back').value) || 75,
    front_length: parseFloat(document.getElementById('p-front').value) || 72,
    shoulder_width: parseFloat(document.getElementById('p-shoulder').value) || 15,
    across_back: parseFloat(document.getElementById('p-across').value) || 38,
    neck_circ: parseFloat(document.getElementById('p-neck').value) || 40,
    sleeve_length: parseFloat(document.getElementById('p-sleeve').value) || 62,
    arm_circ: parseFloat(document.getElementById('p-arm').value) || 32,
    wrist_circ: parseFloat(document.getElementById('p-wrist').value) || 22,
    armhole_depth: parseFloat(document.getElementById('p-armhole').value) || 22,
    fit: document.getElementById('p-fit').value || 'regular',
  };
}

async function generatePattern() {
  const params = collectShirtParams();
  const meta = document.getElementById('pattern-meta');
  const svgBox = document.getElementById('pattern-svg');
  const info = document.getElementById('pattern-pieces-info');
  meta.textContent = 'جاري الحساب...';
  try {
    const data = await api('/api/patterns/shirt/generate', {
      method: 'POST',
      body: JSON.stringify(params),
    });
    meta.textContent = `الإصدار ${data.version} • ${data.pieces_count} قطع • Ease صدر تقريباً حسب الـ fit`;

    // SVG
    const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };
    const svgRes = await fetch('/api/patterns/shirt/svg?scale=7', {
      method: 'POST', headers, body: JSON.stringify(params),
    });
    if (svgRes.ok) {
      const svgText = await svgRes.text();
      svgBox.innerHTML = svgText;
    } else {
      svgBox.innerHTML = '<p class="text-red-500">تعذر تحميل SVG</p>';
    }

    info.innerHTML = data.pieces.map(p => {
      const bb = p.bbox_cm || [0,0,0,0];
      const w = (bb[2]-bb[0]).toFixed(1);
      const h = (bb[3]-bb[1]).toFixed(1);
      return `<div class="bg-slate-50 rounded px-2 py-1 flex justify-between">
        <span><strong>${escapeHtml(p.name)}</strong> (${p.code}) ×${p.quantity}${p.mirrored ? ' — مرآة' : ''}</span>
        <span class="text-slate-500">${w} × ${h} سم</span>
      </div>`;
    }).join('') + (data.notes || []).map(n => `<p class="text-xs text-amber-700 mt-1">⚠ ${escapeHtml(n)}</p>`).join('');
  } catch (e) {
    meta.textContent = '';
    svgBox.innerHTML = `<p class="text-red-500 py-10">${e.message}</p>`;
  }
}

// extend showView hook
(function() {
  const prev = showView;
  showView = function(name) {
    prev(name);
    if (name === 'pattern') {
      ensurePresets();
    }
  };
})();

// ==================== PHASE 5: Grading from Body Profile ====================

async function gradeFromProfile(profileId) {
  try {
    const data = await api('/api/grading/shirt/from-profile', {
      method: 'POST',
      body: JSON.stringify({
        profile_id: profileId,
        fit: (document.getElementById('p-fit') && document.getElementById('p-fit').value) || 'regular',
      }),
    });
    // Switch to pattern view and show results
    showView('pattern');
    applyGradedResult(data);
  } catch (e) {
    alert(e.message);
  }
}

function applyGradedResult(data) {
  const meta = document.getElementById('pattern-meta');
  const svgBox = document.getElementById('pattern-svg');
  const info = document.getElementById('pattern-pieces-info');
  if (!meta) return;

  // Fill parameter inputs with graded values
  const g = data.graded_parameters || {};
  const set = (id, key) => {
    const el = document.getElementById(id);
    if (el && g[key] != null) el.value = g[key];
  };
  set('p-chest', 'chest');
  set('p-waist', 'waist');
  set('p-hips', 'hips');
  set('p-back', 'back_length');
  set('p-front', 'front_length');
  set('p-shoulder', 'shoulder_width');
  set('p-across', 'across_back');
  set('p-neck', 'neck_circ');
  set('p-sleeve', 'sleeve_length');
  set('p-arm', 'arm_circ');
  set('p-wrist', 'wrist_circ');
  set('p-armhole', 'armhole_depth');
  if (g.fit && document.getElementById('p-fit')) document.getElementById('p-fit').value = g.fit;

  meta.innerHTML = `تدرج من: <strong>${escapeHtml(data.body_profile_name || '')}</strong> • خوارزمية دقيقة (بدون uniform scale)`;

  // Comparison table
  let table = '<div class="overflow-x-auto mt-2"><table class="w-full text-xs text-right border"><thead><tr class="bg-slate-100"><th class="p-1">Parameter</th><th>أساس</th><th>بعد التدرج</th><th>Δ</th></tr></thead><tbody>';
  (data.comparison || []).forEach(row => {
    const cls = Math.abs(row.delta) > 0.05 ? 'text-blue-700 font-semibold' : '';
    table += `<tr class="border-t"><td class="p-1">${row.parameter}</td><td>${row.base}</td><td class="${cls}">${row.graded}</td><td class="${cls}">${row.delta > 0 ? '+' : ''}${row.delta}</td></tr>`;
  });
  table += '</tbody></table></div>';

  // Rules applied (summary)
  const rulesN = (data.applied_rules || []).length;
  table += `<p class="text-xs text-slate-500 mt-2">قواعد مطبّقة: ${rulesN} (كل قياس يؤثر بنسبة مختلفة على الهندسة)</p>`;

  if (info) {
    const pieces = (data.pattern && data.pattern.pieces) || [];
    info.innerHTML = table + pieces.map(p => {
      const bb = p.bbox_cm || [0,0,0,0];
      return `<div class="bg-slate-50 rounded px-2 py-1 flex justify-between mt-1">
        <span><strong>${escapeHtml(p.name)}</strong> (${p.code}) ×${p.quantity}</span>
        <span class="text-slate-500">${(bb[2]-bb[0]).toFixed(1)} × ${(bb[3]-bb[1]).toFixed(1)} سم</span>
      </div>`;
    }).join('');
  }

  // SVG from graded body measurements
  fetchGradedSvg(data.body_measurements || {}, data.graded_parameters?.fit || 'regular');
}

async function fetchGradedSvg(measurements, fit) {
  const svgBox = document.getElementById('pattern-svg');
  if (!svgBox) return;
  try {
    const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };
    const res = await fetch('/api/grading/shirt/svg?scale=7', {
      method: 'POST',
      headers,
      body: JSON.stringify({ measurements, fit, profile_name: 'graded' }),
    });
    if (res.ok) {
      svgBox.innerHTML = await res.text();
    }
  } catch (e) {
    console.error(e);
  }
}

// Enhance body profile list cards with grade button
async function loadBodyProfiles() {
  const list = document.getElementById('bp-list');
  if (!list) return;
  try {
    const profiles = await api('/api/knowledge/body-profiles');
    if (!profiles.length) {
      list.innerHTML = '<p class="text-slate-500">لا توجد ملفات قياسات بعد. أنشئ ملفاً ثم اضغط «توليد باترون متدرج».</p>';
      return;
    }
    list.innerHTML = profiles.map(p => {
      const m = p.measurements || {};
      return `
        <div class="bg-white rounded-xl shadow p-4">
          <div class="flex justify-between items-start gap-2">
            <div>
              <h3 class="font-semibold">${escapeHtml(p.name)}</h3>
              <p class="text-sm text-slate-500 mt-1">
                صدر: ${m.chest ?? '—'} | خصر: ${m.waist ?? '—'} | ورك: ${m.hips ?? '—'} |
                كتف: ${m.shoulders ?? '—'} | ظهر: ${m.back_length ?? '—'} | كم: ${m.arm_length ?? '—'}
              </p>
            </div>
            <div class="flex flex-col gap-1 shrink-0">
              <button onclick="gradeFromProfile(${p.id})" class="bg-blue-600 text-white text-xs px-3 py-1.5 rounded-lg hover:bg-blue-700">توليد باترون متدرج</button>
              <button onclick="deleteBodyProfile(${p.id})" class="text-red-500 text-xs">حذف</button>
            </div>
          </div>
        </div>
      `;
    }).join('');
  } catch (e) {
    list.innerHTML = `<p class="text-red-500">${e.message}</p>`;
  }
}

// ==================== PHASE 6: AI Recognition ====================

async function analyzeImage(imageId) {
  try {
    const data = await api('/api/recognition/image', {
      method: 'POST',
      body: JSON.stringify({ image_id: imageId, use_ollama: false }),
    });
    showRecognitionPanel(data);
  } catch (e) {
    alert(e.message);
  }
}

function showRecognitionPanel(data) {
  let panel = document.getElementById('recognition-panel');
  if (!panel) {
    panel = document.createElement('div');
    panel.id = 'recognition-panel';
    panel.className = 'bg-white rounded-xl shadow p-4 mt-4';
    const host = document.getElementById('view-upload-images');
    if (host) host.appendChild(panel);
  }
  const attrs = data.attributes || [];
  const statusColor = {
    confirmed: 'bg-green-100 text-green-800',
    probable: 'bg-amber-100 text-amber-800',
    to_confirm: 'bg-orange-100 text-orange-800',
    unknown: 'bg-slate-100 text-slate-600',
  };
  let html = `<div class="flex justify-between items-center mb-3">
    <h3 class="font-semibold text-lg">تحليل الصورة #${data.image_id || ''}</h3>
    <span class="text-xs text-slate-400">${escapeHtml(data.provider || '')}</span>
  </div>`;
  html += `<p class="text-xs text-amber-700 mb-3">${escapeHtml(data.disclaimer || '')}</p>`;
  html += '<div class="space-y-2 text-sm">';
  attrs.forEach(a => {
    const sc = statusColor[a.status] || statusColor.unknown;
    html += `<div class="flex flex-wrap items-center gap-2 border-b border-slate-100 pb-2">
      <span class="font-medium w-28">${escapeHtml(a.key)}</span>
      <input id="rec-${a.key}" value="${escapeHtml(String(a.value ?? ''))}" class="border rounded px-2 py-1 flex-1 min-w-[100px] text-sm" />
      <span class="text-xs px-2 py-0.5 rounded ${sc}">${a.status}</span>
    </div>`;
  });
  html += '</div>';

  if (data.missing_requests && data.missing_requests.length) {
    html += '<div class="mt-3 text-xs text-slate-600"><strong>مطلوب للتأكيد:</strong><ul class="list-disc mr-5 mt-1">';
    data.missing_requests.forEach(r => { html += `<li>${escapeHtml(r)}</li>`; });
    html += '</ul></div>';
  }

  if (data.similar_models && data.similar_models.length) {
    html += '<div class="mt-3"><strong class="text-sm">نماذج مشابهة في قاعدة المعرفة:</strong>';
    data.similar_models.forEach(m => {
      html += `<div class="text-sm bg-slate-50 rounded px-2 py-1 mt-1 flex justify-between">
        <span>${escapeHtml(m.name)} <span class="text-xs text-slate-400">${m.garment_type || ''} • ${m.status}</span></span>
        <span class="text-xs font-mono">${(m.score * 100).toFixed(0)}%</span>
      </div>`;
    });
    html += '</div>';
  } else {
    html += '<p class="text-xs text-slate-400 mt-3">لا نماذج مشابهة في قاعدة المعرفة بعد — أضف نماذج من لوحة Admin.</p>';
  }

  html += `<div class="mt-4 flex gap-2">
    <button onclick="confirmRecognition(${data.image_id})" class="bg-emerald-600 text-white px-4 py-2 rounded-lg text-sm">تأكيد التصحيحات</button>
    <button onclick="document.getElementById('recognition-panel').remove()" class="text-slate-500 text-sm px-3">إغلاق</button>
  </div>`;
  panel.innerHTML = html;
  panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

async function confirmRecognition(imageId) {
  const keys = ['category', 'sleeve', 'collar', 'closure', 'fit', 'image_view', 'image_quality', 'detail_level'];
  const attributes = {};
  keys.forEach(k => {
    const el = document.getElementById('rec-' + k);
    if (el && el.value.trim()) attributes[k] = el.value.trim();
  });
  try {
    await api('/api/recognition/correct', {
      method: 'POST',
      body: JSON.stringify({ image_id: imageId, attributes }),
    });
    alert('تم حفظ التصحيحات (لا تُستخدم كقياسات هندسية)');
  } catch (e) {
    alert(e.message);
  }
}

// Patch loadImages to add Analyze button
const _loadImagesOriginal = loadImages;
loadImages = async function() {
  await _loadImagesOriginal();
  const list = document.getElementById('images-list');
  if (!list) return;
  // Re-fetch to rebuild with buttons if list has content
  try {
    const images = await api('/api/images/');
    if (!images.length) return;
    list.innerHTML = images.map(img => `
      <div class="bg-white rounded-lg shadow p-3 flex items-center gap-4">
        <img src="/api/images/${img.id}/file" class="w-16 h-16 object-cover rounded" onerror="this.style.display='none'" />
        <div class="flex-1 min-w-0">
          <p class="font-medium truncate">${escapeHtml(img.original_filename)}</p>
          <p class="text-xs text-slate-500">${img.image_type} • ${(img.file_size/1024).toFixed(1)} KB ${img.width ? '• '+img.width+'×'+img.height : ''}</p>
        </div>
        <div class="flex flex-col gap-1">
          <button onclick="analyzeImage(${img.id})" class="text-indigo-600 text-xs hover:underline">تحليل AI</button>
          <button onclick="deleteImage(${img.id})" class="text-red-500 text-xs">حذف</button>
        </div>
      </div>
    `).join('');
  } catch (e) {}
};

// ==================== PHASE 7: Validation + Editor recalculate ====================

async function validateCurrentPattern() {
  const params = collectShirtParams();
  const meta = document.getElementById('pattern-meta');
  const info = document.getElementById('pattern-pieces-info');
  try {
    const data = await api('/api/validation/shirt/full?scale=7', {
      method: 'POST',
      body: JSON.stringify(params),
    });
    if (data.svg) {
      document.getElementById('pattern-svg').innerHTML = data.svg;
    }
    const v = data.validation || {};
    const overall = v.overall || 'unknown';
    const colors = {
      valid: 'text-emerald-700 bg-emerald-50',
      warning: 'text-amber-800 bg-amber-50',
      error: 'text-red-700 bg-red-50',
      needs_expert_review: 'text-purple-800 bg-purple-50',
    };
    const cls = colors[overall] || 'bg-slate-50';
    if (meta) {
      meta.innerHTML = `<span class="px-2 py-1 rounded text-sm font-semibold ${cls}">Validation: ${overall}</span>
        <span class="text-xs text-slate-500 mr-2">errors=${(v.summary||{}).error||0} warnings=${(v.summary||{}).warning||0}</span>`;
    }
    let html = '';
    if (v.disclaimer) {
      html += `<p class="text-xs text-slate-500 mb-2">${escapeHtml(v.disclaimer)}</p>`;
    }
    (v.checks || []).forEach(c => {
      const badge = {
        info: 'bg-slate-100 text-slate-600',
        warning: 'bg-amber-100 text-amber-800',
        error: 'bg-red-100 text-red-700',
        needs_expert_review: 'bg-purple-100 text-purple-800',
      }[c.severity] || 'bg-slate-100';
      html += `<div class="text-xs flex gap-2 items-start border-b border-slate-100 py-1">
        <span class="px-1.5 rounded shrink-0 ${badge}">${c.severity}</span>
        <span>${escapeHtml(c.message)}${c.piece_code ? ' <span class="text-slate-400">['+c.piece_code+']</span>' : ''}</span>
      </div>`;
    });
    (data.pieces || []).forEach(p => {
      const bb = p.bbox_cm || [0,0,0,0];
      const w = (bb[2]-bb[0]).toFixed?.(1) || (bb[2]-bb[0]);
      const h = (bb[3]-bb[1]).toFixed?.(1) || (bb[3]-bb[1]);
      html += `<div class="text-sm bg-slate-50 rounded px-2 py-1 mt-1 flex justify-between">
        <span>${escapeHtml(p.name || p.code)} (${p.code})</span>
        <span class="text-slate-500">${w} × ${h} سم</span>
      </div>`;
    });
    if (info) info.innerHTML = html;
  } catch (e) {
    if (meta) meta.textContent = e.message;
  }
}

async function editorRecalculate() {
  // Same as validate but uses editor endpoint (overrides path for future point edits)
  const params = collectShirtParams();
  try {
    const data = await api('/api/validation/editor/recalculate?scale=7', {
      method: 'POST',
      body: JSON.stringify({ base: params, overrides: {} }),
    });
    if (data.svg) document.getElementById('pattern-svg').innerHTML = data.svg;
    const v = data.validation || {};
    const meta = document.getElementById('pattern-meta');
    if (meta) {
      meta.innerHTML = `إعادة حساب + تحقق: <strong>${v.overall}</strong>`;
    }
    // reuse display via validateCurrentPattern style
    await validateCurrentPattern();
  } catch (e) {
    alert(e.message);
  }
}

// Hook buttons into pattern view when shown
(function enhancePatternView() {
  const prev = showView;
  showView = function(name) {
    prev(name);
    if (name === 'pattern') {
      const controls = document.querySelector('#view-pattern .bg-white.rounded-xl.shadow.p-4');
      if (controls && !document.getElementById('btn-validate')) {
        const wrap = document.createElement('div');
        wrap.className = 'flex flex-col gap-2 mt-2';
        wrap.innerHTML = `
          <button id="btn-validate" onclick="validateCurrentPattern()" class="w-full bg-slate-800 text-white py-2 rounded-lg text-sm hover:bg-slate-900">تحقق هندسي (Validation)</button>
          <button onclick="generatePattern()" class="w-full bg-blue-600 text-white py-2 rounded-lg text-sm">توليد فقط</button>
        `;
        // insert after generate button if exists
        const genBtn = controls.querySelector('button[onclick="generatePattern()"]');
        if (genBtn) {
          genBtn.className = 'w-full bg-blue-600 text-white py-2.5 rounded-lg font-semibold hover:bg-blue-700';
        }
        controls.appendChild(wrap);
      }
    }
  };
})();

// ==================== PHASE 8: Export ====================

async function downloadExport(fmt) {
  const params = collectShirtParams();
  const headers = { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };
  let url = `/api/export/shirt/${fmt}`;
  if (fmt === 'pdf') {
    const paper = (document.getElementById('pdf-paper') || {}).value || 'A0';
    const orientation = (document.getElementById('pdf-orientation') || {}).value || 'landscape';
    url += `?paper=${encodeURIComponent(paper)}&orientation=${encodeURIComponent(orientation)}`;
  }
  try {
    const res = await fetch(url, { method: 'POST', headers, body: JSON.stringify(params) });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || res.statusText);
    }
    const blob = await res.blob();
    const isPdf = (res.headers.get('content-type') || '').includes('pdf');
    const paper = (document.getElementById('pdf-paper') || {}).value || 'A0';
    const ext = fmt === 'pdf' ? (isPdf ? 'pdf' : 'svg') : fmt;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = fmt === 'pdf' ? `shirt_pattern_${paper}_1to1.${ext}` : `shirt_pattern.${ext}`;
    a.click();
    URL.revokeObjectURL(a.href);
  } catch (e) {
    alert('تصدير فشل: ' + e.message);
  }
}

function open2d3d() {
  window.open('/view-2d3d', '_blank');
}

// Add export buttons when pattern view shows
(function phase8Buttons() {
  const prev = showView;
  showView = function(name) {
    prev(name);
    if (name !== 'pattern') return;
    if (document.getElementById('export-bar')) return;
    const view = document.getElementById('view-pattern');
    if (!view) return;
    const bar = document.createElement('div');
    bar.id = 'export-bar';
    bar.className = 'mt-4 bg-white rounded-xl shadow p-4 flex flex-wrap gap-2 items-center';
    bar.innerHTML = `
      <span class="text-sm font-semibold text-slate-700 ml-2">تصدير إنتاجي:</span>
      <button onclick="downloadExport('svg')" class="bg-emerald-600 text-white text-sm px-3 py-1.5 rounded-lg">SVG</button>
      <button onclick="downloadExport('dxf')" class="bg-indigo-600 text-white text-sm px-3 py-1.5 rounded-lg">DXF (CAD)</button>
      <label class="text-xs text-slate-600">مقاس PDF
        <select id="pdf-paper" class="border rounded px-2 py-1 text-sm mr-1">
          <option value="A0" selected>A0 (841×1189 مم)</option>
          <option value="A1">A1</option>
          <option value="A2">A2</option>
          <option value="A3">A3</option>
          <option value="A4">A4</option>
        </select>
      </label>
      <select id="pdf-orientation" class="border rounded px-2 py-1 text-sm">
        <option value="landscape" selected>عرضي</option>
        <option value="portrait">طولي</option>
      </select>
      <button onclick="downloadExport('pdf')" class="bg-rose-600 text-white text-sm px-3 py-1.5 rounded-lg">PDF 1:1</button>
      <button onclick="open2d3d()" class="bg-slate-700 text-white text-sm px-3 py-1.5 rounded-lg">عرض 2D + 3D</button>
      <span class="text-xs text-slate-400">A0→A4 · تحقّق من شريط 10 سم بمسطرة</span>
    `;
    view.appendChild(bar);
  };
})();
