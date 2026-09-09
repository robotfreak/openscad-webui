/**
 * OpenSCAD Web Customizer - Phase 3 Frontend
 * Features: Design Gallery, Preview, Three.js STL viewer, Presets
 */

let designs = [];
let currentDesign = null;
let currentPreviewUrl = null;
let threeScene = null, threeRenderer = null, threeCamera = null;
let threeControls = null, threeMesh = null, animationId = null;

// UI refs
const loadingDiv = document.getElementById('loading');
const appDiv = document.getElementById('app');
const gallerySection = document.getElementById('gallery-section');
const galleryGrid = document.getElementById('gallery-grid');
const customizerPanel = document.getElementById('customizer-panel');
const backBtn = document.getElementById('back-to-gallery');
const mainLayout = document.getElementById('main-layout');
const paramsSection = document.getElementById('params-section');
const paramsForm = document.getElementById('params-form');
const designNameEl = document.getElementById('design-name');
const previewBtn = document.getElementById('preview-btn');
const renderBtn = document.getElementById('render-btn');
const statusSection = document.getElementById('status-section');
const statusDiv = document.getElementById('status');
const progressFill = document.getElementById('progress-fill');
const downloadArea = document.getElementById('download-area');
const previewImg = document.getElementById('preview-img');
const previewPlaceholder = document.getElementById('preview-placeholder');
const previewLoading = document.getElementById('preview-loading');
const viewerSection = document.getElementById('viewer-section');

// Presets
const presetRow = document.getElementById('preset-row');
const presetSelect = document.getElementById('preset-select');
const presetLoadBtn = document.getElementById('preset-load-btn');
const presetSaveBtn = document.getElementById('preset-save-btn');
const presetDeleteBtn = document.getElementById('preset-delete-btn');

async function init() {
    try {
        const resp = await fetch('/api/designs');
        designs = await resp.json();
    } catch (e) {
        loadingDiv.textContent = 'Fehler beim Laden der Designs.';
        return;
    }

    loadingDiv.style.display = 'none';
    appDiv.style.display = 'block';

    buildGallery();

    // Preset buttons
    presetSelect.addEventListener('change', onPresetSelectChange);
    presetLoadBtn.addEventListener('click', onPresetLoad);
    presetSaveBtn.addEventListener('click', onPresetSave);
    presetDeleteBtn.addEventListener('click', onPresetDelete);
    backBtn.addEventListener('click', backToGallery);
    previewBtn.addEventListener('click', onPreview);
    renderBtn.addEventListener('click', onRender);

    // Upload buttons
    uploadBtn.addEventListener('click', showUploadModal);
    uploadCancel.addEventListener('click', closeUploadModal);
    uploadSubmit.addEventListener('click', onUploadSubmit);
    // Close modal on overlay click
    uploadModal.addEventListener('click', (e) => {
        if (e.target === uploadModal) closeUploadModal();
    });
}

// ===================== GALLERY =====================

function buildGallery() {
    galleryGrid.innerHTML = '';
    if (!designs.length) {
        galleryGrid.innerHTML = '<p>Keine Designs im Ordner <code>designs/</code> gefunden.</p>';
        return;
    }

    designs.forEach(d => {
        const card = document.createElement('div');
        card.className = 'gallery-card';
        card.dataset.name = d.name;
        card.onclick = () => openDesign(d.name);

        const img = document.createElement('img');
        img.src = `/api/designs/${encodeURIComponent(d.name)}/thumbnail`;
        img.alt = d.name;
        img.loading = 'lazy';
        img.onerror = () => { img.style.display = 'none'; };

        const title = document.createElement('div');
        title.className = 'gallery-title';
        title.textContent = d.name;

        const params = document.createElement('div');
        params.className = 'gallery-params';
        const n = d.parameters ? d.parameters.length : 0;
        params.textContent = n > 0 ? `${n} Parameter` : 'Keine Parameter';

        const delBtn = document.createElement('button');
        delBtn.className = 'card-delete-btn';
        delBtn.textContent = '🗑️';
        delBtn.title = 'Design löschen';
        delBtn.onclick = (e) => {
            e.stopPropagation();
            onDeleteDesign(d.name);
        };

        card.appendChild(img);
        card.appendChild(title);
        card.appendChild(params);
        card.appendChild(delBtn);
        galleryGrid.appendChild(card);
    });
}

function openDesign(name) {
    currentDesign = designs.find(d => d.name === name);
    if (!currentDesign) return;

    // Switch views
    gallerySection.style.display = 'none';
    customizerPanel.style.display = 'block';
    mainLayout.style.display = 'flex';
    paramsSection.style.display = 'block';
    statusSection.style.display = 'none';
    viewerSection.style.display = 'none';

    // Build form
    designNameEl.textContent = currentDesign.name;
    buildForm(currentDesign);

    // Presets
    presetRow.style.display = 'flex';
    loadPresetsForDesign(name);

    // Reset preview
    previewImg.style.display = 'none';
    previewImg.src = '';
    previewPlaceholder.style.display = 'block';
    previewPlaceholder.textContent = 'Wähle ein Design und klicke "Vorschau aktualisieren"';
    currentPreviewUrl = null;

    // Scroll top
    window.scrollTo(0, 0);
}

function backToGallery() {
    gallerySection.style.display = 'block';
    customizerPanel.style.display = 'none';
    mainLayout.style.display = 'none';
    statusSection.style.display = 'none';
    viewerSection.style.display = 'none';

    // Clear viewer to save resources
    if (threeMesh) {
        threeScene.remove(threeMesh);
        threeMesh = null;
    }
}

// ===================== FORM BUILDING =====================

function buildForm(design) {
    paramsForm.innerHTML = '';
    document.getElementById('design-name').textContent = design.name;

    if (!design.parameters || design.parameters.length === 0) {
        paramsForm.innerHTML = '<p>Keine Customizer-Parameter gefunden.</p>';
        return;
    }

    const groups = {};
    design.parameters.forEach(p => {
        const g = p.group || 'Parameters';
        if (!groups[g]) groups[g] = [];
        groups[g].push(p);
    });

    for (const [groupName, params] of Object.entries(groups)) {
        const fieldset = document.createElement('fieldset');
        const legend = document.createElement('legend');
        legend.textContent = groupName;
        fieldset.appendChild(legend);

        params.forEach(p => {
            const row = document.createElement('div');
            row.className = 'param-row';

            const label = document.createElement('label');
            label.textContent = p.label || p.name;
            label.htmlFor = `param-${p.name}`;

            const input = createInput(p);
            input.id = `param-${p.name}`;
            input.dataset.paramName = p.name;

            row.appendChild(label);
            row.appendChild(input);
            fieldset.appendChild(row);
        });

        paramsForm.appendChild(fieldset);
    }
}

function createInput(param) {
    const type = param.type;
    let el;

    if (type === 'slider') {
        el = document.createElement('div');
        el.className = 'slider-wrap';
        const range = document.createElement('input');
        range.type = 'range';
        range.min = param.min !== undefined ? param.min : 0;
        range.max = param.max !== undefined ? param.max : 100;
        range.step = param.step !== undefined ? param.step : 1;
        range.value = param.default !== undefined ? param.default : range.min;
        range.className = 'slider-input';

        const num = document.createElement('input');
        num.type = 'number';
        num.className = 'slider-number';
        num.min = range.min;
        num.max = range.max;
        num.step = range.step;
        num.value = range.value;

        range.addEventListener('input', () => { num.value = range.value; });
        num.addEventListener('input', () => { range.value = num.value; });

        el.appendChild(range);
        el.appendChild(num);
        return el;

    } else if (type === 'dropdown') {
        el = document.createElement('select');
        if (param.options) {
            param.options.forEach(opt => {
                const o = document.createElement('option');
                o.value = opt;
                o.textContent = opt;
                if (opt === param.default) o.selected = true;
                el.appendChild(o);
            });
        }
        return el;

    } else if (type === 'checkbox') {
        el = document.createElement('input');
        el.type = 'checkbox';
        el.checked = param.default === true;
        return el;

    } else if (type === 'vector') {
        el = document.createElement('div');
        el.className = 'vector-wrap';
        const dims = param.dimensions || 3;
        const defaults = Array.isArray(param.default) ? param.default : Array(dims).fill(0);
        for (let i = 0; i < dims; i++) {
            const inp = document.createElement('input');
            inp.type = 'number';
            inp.className = 'vector-part';
            inp.value = defaults[i] !== undefined ? defaults[i] : 0;
            inp.dataset.index = i;
            el.appendChild(inp);
        }
        return el;

    } else if (type === 'number' || type === 'spinbox') {
        el = document.createElement('input');
        el.type = 'number';
        el.value = param.default !== undefined ? param.default : 0;
        if (param.min !== undefined) el.min = param.min;
        if (param.max !== undefined) el.max = param.max;
        if (param.step !== undefined) el.step = param.step;
        return el;

    } else {
        // Simple text input — Font Awesome font makes Unicode icons visible
        el = document.createElement('input');
        el.type = 'text';
        el.value = param.default !== undefined ? param.default : '';
        el.className = 'text-input';
        return el;
    }
}

function getParamValue(el, type) {
    if (type === 'slider') {
        return parseFloat(el.querySelector('.slider-input').value);
    }
    if (type === 'checkbox') {
        return el.checked;
    }
    if (type === 'dropdown') {
        return el.value;
    }
    if (type === 'vector') {
        const parts = el.querySelectorAll('.vector-part');
        return Array.from(parts).map(p => parseFloat(p.value));
    }
    if (type === 'number' || type === 'spinbox') {
        const v = parseFloat(el.value);
        return Number.isNaN(v) ? el.value : v;
    }
    return el.value;
}

function collectParams() {
    const params = {};
    if (!currentDesign) return params;
    currentDesign.parameters.forEach(p => {
        const el = document.getElementById(`param-${p.name}`);
        if (el) {
            params[p.name] = getParamValue(el, p.type);
        }
    });
    return params;
}

// ===================== PREVIEW =====================

async function onPreview(e) {
    if (e) e.preventDefault();
    if (!currentDesign) return;

    previewBtn.disabled = true;
    previewBtn.textContent = 'Rendere Vorschau...';
    previewLoading.style.display = 'block';
    previewImg.style.display = 'none';
    previewPlaceholder.style.display = 'none';

    const params = collectParams();

    try {
        const resp = await fetch('/api/preview', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ design: currentDesign.name, params }),
        });

        const data = await resp.json();
        if (!resp.ok || data.error) {
            previewPlaceholder.textContent = 'Fehler: ' + (data.error || resp.statusText);
            previewPlaceholder.style.display = 'block';
            return;
        }

        currentPreviewUrl = data.preview_url;
        previewImg.src = currentPreviewUrl + '?t=' + Date.now();
        previewImg.style.display = 'block';
        previewImg.onload = () => { previewPlaceholder.style.display = 'none'; };

    } catch (err) {
        previewPlaceholder.textContent = 'Fehler: ' + err.message;
        previewPlaceholder.style.display = 'block';
    }

    previewBtn.disabled = false;
    previewBtn.textContent = '🖼️ Vorschau aktualisieren';
    previewLoading.style.display = 'none';
}

// ===================== RENDER + 3D VIEWER =====================

async function onRender(e) {
    e.preventDefault();
    if (!currentDesign) return;

    renderBtn.disabled = true;
    renderBtn.textContent = 'Generiere...';
    previewBtn.disabled = true;
    statusSection.style.display = 'block';
    statusDiv.textContent = 'OpenSCAD rendert STL...';
    progressFill.className = 'indeterminate';
    downloadArea.innerHTML = '';

    viewerSection.style.display = 'none';
    if (threeMesh) {
        threeScene.remove(threeMesh);
        threeMesh = null;
    }

    const params = collectParams();

    try {
        const resp = await fetch('/api/render', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ design: currentDesign.name, params }),
        });

        const data = await resp.json();
        if (!resp.ok || data.error) {
            statusDiv.textContent = '❌ Fehler: ' + (data.error || resp.statusText);
            progressFill.className = '';
            progressFill.style.width = '0%';
            renderBtn.disabled = false;
            renderBtn.textContent = '📦 STL generieren';
            previewBtn.disabled = false;
            return;
        }

        statusDiv.textContent = '✅ STL fertig!';
        progressFill.className = '';
        progressFill.style.width = '100%';

        const dl = document.createElement('a');
        dl.href = data.download_url;
        dl.textContent = `📥 ${data.filename} herunterladen`;
        dl.className = 'btn-primary';
        dl.download = data.filename;
        downloadArea.appendChild(dl);

        // Show 3D viewer
        viewerSection.style.display = 'block';
        initThreeJS();
        loadStl(data.stl_url);

    } catch (err) {
        statusDiv.textContent = '❌ Fehler: ' + err.message;
        progressFill.className = '';
        progressFill.style.width = '0%';
    }

    renderBtn.disabled = false;
    renderBtn.textContent = '📦 STL generieren';
    previewBtn.disabled = false;
}

// ===================== THREE.JS VIEWER =====================

function initThreeJS() {
    if (threeRenderer) return;

    const container = document.getElementById('viewer-container');
    const width = container.clientWidth;
    const height = container.clientHeight;

    threeScene = new THREE.Scene();
    threeScene.background = new THREE.Color(0x0a0a1a);
    threeScene.add(new THREE.AmbientLight(0x666666));

    const dirLight = new THREE.DirectionalLight(0xffffff, 1);
    dirLight.position.set(10, 20, 10);
    threeScene.add(dirLight);

    const dirLight2 = new THREE.DirectionalLight(0xffffff, 0.5);
    dirLight2.position.set(-10, -10, -5);
    threeScene.add(dirLight2);

    threeCamera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000);
    threeCamera.position.set(0, 0, 100);

    threeRenderer = new THREE.WebGLRenderer({ antialias: true });
    threeRenderer.setSize(width, height);
    container.appendChild(threeRenderer.domElement);

    threeControls = new THREE.OrbitControls(threeCamera, threeRenderer.domElement);
    threeControls.enableDamping = true;
    threeControls.dampingFactor = 0.05;

    const gridHelper = new THREE.GridHelper(200, 20, 0x444444, 0x222222);
    threeScene.add(gridHelper);

    animate();
}

function loadStl(url) {
    if (!threeScene) initThreeJS();

    const loader = new THREE.STLLoader();
    loader.load(url, geometry => {
        if (threeMesh) {
            threeScene.remove(threeMesh);
        }

        const material = new THREE.MeshPhongMaterial({
            color: 0x00d4aa,
            specular: 0x111111,
            shininess: 30,
        });

        threeMesh = new THREE.Mesh(geometry, material);

        geometry.computeBoundingBox();
        const center = new THREE.Vector3();
        geometry.boundingBox.getCenter(center);
        threeMesh.position.sub(center);

        const size = new THREE.Vector3();
        geometry.boundingBox.getSize(size);
        const maxDim = Math.max(size.x, size.y, size.z);
        const scale = maxDim > 0 ? 80 / maxDim : 1;
        threeMesh.scale.set(scale, scale, scale);

        threeScene.add(threeMesh);
        threeControls.reset();
        threeCamera.position.set(0, 0, 120);
    }, undefined, err => {
        console.error('STL load error:', err);
        document.getElementById('viewer-info').textContent = 'Fehler beim Laden des 3D-Modells.';
    });
}

function animate() {
    animationId = requestAnimationFrame(animate);
    if (threeControls) threeControls.update();
    if (threeRenderer && threeScene && threeCamera) {
        threeRenderer.render(threeScene, threeCamera);
    }
}

// ===================== PRESETS =====================

async function loadPresetsForDesign(designName) {
    presetSelect.innerHTML = '<option value="">— wählen —</option>';
    presetLoadBtn.disabled = true;
    presetDeleteBtn.disabled = true;
    if (!designName) return;

    try {
        const resp = await fetch(`/api/presets?design=${encodeURIComponent(designName)}`);
        const presets = await resp.json();
        presets.forEach(pr => {
            const opt = document.createElement('option');
            opt.value = pr.id;
            opt.textContent = pr.preset_name;
            opt.dataset.params = JSON.stringify(pr.params);
            presetSelect.appendChild(opt);
        });
    } catch (e) {
        console.error('Fehler beim Laden der Presets:', e);
    }
}

function onPresetSelectChange() {
    const hasSelection = presetSelect.value !== '';
    presetLoadBtn.disabled = !hasSelection;
    presetDeleteBtn.disabled = !hasSelection;
}

function onPresetLoad() {
    const selected = presetSelect.selectedOptions[0];
    if (!selected || !selected.dataset.params) return;
    const params = JSON.parse(selected.dataset.params);
    applyPresetValues(params);
    statusDiv.textContent = `✅ Preset "${selected.textContent}" geladen`;
    statusSection.style.display = 'block';
    progressFill.className = '';
    progressFill.style.width = '0%';
    downloadArea.innerHTML = '';
}

function onPresetSave() {
    showPromptModal('Preset speichern', 'Mein Preset').then(name => {
        if (!name) return;
        const params = collectParams();
        fetch('/api/presets', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ design: currentDesign.name, preset_name: name, params }),
        }).then(r => r.json()).then(data => {
            statusDiv.textContent = `✅ Preset "${name}" gespeichert`;
            statusSection.style.display = 'block';
            loadPresetsForDesign(currentDesign.name);
        }).catch(e => {
            statusDiv.textContent = '❌ Fehler beim Speichern: ' + e.message;
            statusSection.style.display = 'block';
        });
    });
}

function onPresetDelete() {
    const selected = presetSelect.selectedOptions[0];
    if (!selected || !selected.value) return;
    if (!confirm(`Preset "${selected.textContent}" löschen?`)) return;

    fetch(`/api/presets/${selected.value}`, { method: 'DELETE' })
        .then(r => {
            if (!r.ok) throw new Error(r.statusText);
            statusDiv.textContent = `✅ Preset "${selected.textContent}" gelöscht`;
            statusSection.style.display = 'block';
            loadPresetsForDesign(currentDesign.name);
        })
        .catch(e => {
            statusDiv.textContent = '❌ Fehler beim Löschen: ' + e.message;
            statusSection.style.display = 'block';
        });
}

function applyPresetValues(params) {
    for (const [key, value] of Object.entries(params)) {
        const el = document.getElementById(`param-${key}`);
        if (!el) continue;
        const param = currentDesign.parameters.find(p => p.name === key);
        const type = param ? param.type : 'text';

        if (type === 'slider') {
            el.querySelector('.slider-input').value = value;
            el.querySelector('.slider-number').value = value;
        } else if (type === 'checkbox') {
            el.checked = value;
        } else if (type === 'dropdown') {
            el.value = value;
        } else if (type === 'vector') {
            const parts = el.querySelectorAll('.vector-part');
            if (Array.isArray(value)) {
                parts.forEach((p, i) => { p.value = value[i] !== undefined ? value[i] : 0; });
            }
        } else {
            el.value = value;
        }
    }
}

// ===================== MODAL =====================

function showPromptModal(title, defaultValue = '') {
    return new Promise(resolve => {
        const overlay = document.createElement('div');
        overlay.className = 'modal-overlay';

        const box = document.createElement('div');
        box.className = 'modal-box';

        const h = document.createElement('h3');
        h.textContent = title;

        const inp = document.createElement('input');
        inp.type = 'text';
        inp.value = defaultValue;

        const actions = document.createElement('div');
        actions.className = 'modal-actions';

        const ok = document.createElement('button');
        ok.className = 'btn-primary';
        ok.textContent = 'Speichern';
        ok.onclick = () => { document.body.removeChild(overlay); resolve(inp.value.trim()); };

        const cancel = document.createElement('button');
        cancel.className = 'btn-secondary';
        cancel.textContent = 'Abbrechen';
        cancel.onclick = () => { document.body.removeChild(overlay); resolve(null); };

        inp.addEventListener('keydown', e => {
            if (e.key === 'Enter') { ok.click(); }
            if (e.key === 'Escape') { cancel.click(); }
        });

        actions.appendChild(cancel);
        actions.appendChild(ok);
        box.appendChild(h);
        box.appendChild(inp);
        box.appendChild(actions);
        overlay.appendChild(box);
        document.body.appendChild(overlay);
        inp.focus();
        inp.select();
    });
}

// ===================== UPLOAD + DELETE =====================

const uploadBtn = document.getElementById('upload-btn');
const uploadModal = document.getElementById('upload-modal');
const uploadFile = document.getElementById('upload-file');
const uploadName = document.getElementById('upload-name');
const uploadSubmit = document.getElementById('upload-submit');
const uploadCancel = document.getElementById('upload-cancel');
const uploadStatus = document.getElementById('upload-status');

function showUploadModal() {
    uploadFile.value = '';
    uploadName.value = '';
    uploadStatus.textContent = '';
    uploadStatus.className = 'upload-status';
    uploadModal.style.display = 'flex';
}

function closeUploadModal() {
    uploadModal.style.display = 'none';
}

async function onUploadSubmit() {
    const file = uploadFile.files[0];
    if (!file) {
        uploadStatus.textContent = 'Bitte eine Datei auswaehlen.';
        uploadStatus.className = 'upload-status error';
        return;
    }
    if (!file.name.toLowerCase().endsWith('.scad')) {
        uploadStatus.textContent = 'Nur .scad Dateien sind erlaubt.';
        uploadStatus.className = 'upload-status error';
        return;
    }

    uploadSubmit.disabled = true;
    uploadSubmit.textContent = 'Lade hoch...';
    uploadStatus.textContent = '';
    uploadStatus.className = 'upload-status';

    const formData = new FormData();
    formData.append('file', file);
    const customName = uploadName.value.trim();
    if (customName) {
        formData.append('name', customName);
    }

    try {
        const resp = await fetch('/api/designs/upload', {
            method: 'POST',
            body: formData,
        });
        const data = await resp.json();
        if (!resp.ok) {
            uploadStatus.textContent = 'Fehler: ' + (data.error || resp.statusText);
            uploadStatus.className = 'upload-status error';
            return;
        }
        uploadStatus.textContent = '✅ ' + data.message;
        uploadStatus.className = 'upload-status success';

        // Reload designs and rebuild gallery
        setTimeout(async () => {
            const designResp = await fetch('/api/designs');
            designs = await designResp.json();
            buildGallery();
            closeUploadModal();
        }, 1200);
    } catch (err) {
        uploadStatus.textContent = 'Fehler: ' + err.message;
        uploadStatus.className = 'upload-status error';
    }

    uploadSubmit.disabled = false;
    uploadSubmit.textContent = 'Hochladen';
}

async function onDeleteDesign(name) {
    if (!confirm(`Design "${name}" wirklich loeschen?`)) return;

    try {
        const resp = await fetch(`/api/designs/${encodeURIComponent(name)}`, { method: 'DELETE' });
        const data = await resp.json();
        if (!resp.ok) {
            alert('Fehler: ' + (data.error || resp.statusText));
            return;
        }
        // Reload designs
        const designResp = await fetch('/api/designs');
        designs = await designResp.json();
        buildGallery();
    } catch (err) {
        alert('Fehler: ' + err.message);
    }
}

// ===================== INIT =====================

init();
