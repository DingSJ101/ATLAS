/* ATLAS Frontend — Vanilla JS SPA */

// ── State ────────────────────────────────────────────────────
let currentResults = [];
let allPapers = [];
let kbPapersCount = 0;

// ── DOM Elements ─────────────────────────────────────────────
const searchInput = document.getElementById('search-input');
const searchBtn = document.getElementById('search-btn');
const suggestionsDiv = document.getElementById('suggestions');
const keywordTagsDiv = document.getElementById('keyword-tags');
const resultsSection = document.getElementById('results-section');
const resultsList = document.getElementById('results-list');
const resultCount = document.getElementById('result-count');
const emptyState = document.getElementById('empty-state');
const statusBar = document.getElementById('status-bar');
const statusText = document.getElementById('status-text');
const spinner = document.getElementById('spinner');
const paperModal = document.getElementById('paper-modal');
const modalBody = document.getElementById('modal-body');
const kbPanel = document.getElementById('kb-panel');
const kbSearchInput = document.getElementById('kb-search-input');
const kbSearchBtn = document.getElementById('kb-search-btn');
const kbResults = document.getElementById('kb-results');
const kbCount = document.getElementById('kb-count');
const sortSelect = document.getElementById('sort-select');
const expandToggle = document.getElementById('expand-toggle');

// ── Event Listeners ──────────────────────────────────────────
searchBtn.addEventListener('click', () => doSearch());
searchInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') doSearch();
});
searchInput.addEventListener('input', () => {
    // Debounced keyword suggestions
    clearTimeout(searchInput._debounce);
    if (searchInput.value.trim().length >= 3 && expandToggle.checked) {
        searchInput._debounce = setTimeout(fetchSuggestions, 500);
    } else {
        suggestionsDiv.classList.add('hidden');
    }
});
sortSelect.addEventListener('change', () => {
    renderResults(currentResults);
});
kbSearchBtn.addEventListener('click', () => searchKnowledgeBase());
kbSearchInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') searchKnowledgeBase();
});

// ── Search ───────────────────────────────────────────────────
async function doSearch() {
    const query = searchInput.value.trim();
    if (!query) return;

    showLoading(`正在搜索：${query}...`);
    emptyState.classList.add('hidden');
    resultsSection.classList.add('hidden');
    suggestionsDiv.classList.add('hidden');

    // Gather selected sources
    const sourceCheckboxes = document.querySelectorAll('.source-chip input[type="checkbox"]');
    const sources = Array.from(sourceCheckboxes)
        .filter(cb => cb.checked)
        .map(cb => cb.value)
        .join(',');

    const expand = expandToggle.checked ? 'true' : 'false';

    try {
        const url = `/api/search?q=${encodeURIComponent(query)}&sources=${sources}&max=20&expand=${expand}`;
        const response = await fetch(url);
        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || 'Search failed');
        }
        const data = await response.json();

        // Show keyword suggestions
        if (data.keywords && data.keywords.length > 1) {
            keywordTagsDiv.innerHTML = data.keywords.map(kw =>
                `<span class="keyword-tag" onclick="searchKeyword('${escapeHTML(kw)}')">${escapeHTML(kw)}</span>`
            ).join('');
            suggestionsDiv.classList.remove('hidden');
        }

        currentResults = data.papers;
        renderResults(currentResults);

        if (data.total_count === 0) {
            emptyState.classList.remove('hidden');
            resultsSection.classList.add('hidden');
        } else {
            resultsSection.classList.remove('hidden');
        }
    } catch (err) {
        showToast(`搜索失败：${err.message}`);
    } finally {
        hideLoading();
    }
}

function searchKeyword(keyword) {
    searchInput.value = keyword;
    doSearch();
}

async function fetchSuggestions() {
    const query = searchInput.value.trim();
    if (!query || query.length < 3) return;

    try {
        const url = `/api/keywords/suggest?q=${encodeURIComponent(query)}`;
        const response = await fetch(url);
        if (!response.ok) return;
        const data = await response.json();
        if (data.keywords && data.keywords.length > 0) {
            keywordTagsDiv.innerHTML = data.keywords.map(kw =>
                `<span class="keyword-tag" onclick="searchKeyword('${escapeHTML(kw)}')">${escapeHTML(kw)}</span>`
            ).join('');
            suggestionsDiv.classList.remove('hidden');
        }
    } catch {
        // Silently fail for suggestions
    }
}

// ── Rendering ────────────────────────────────────────────────
function renderResults(papers) {
    const sortKey = sortSelect.value;
    papers = [...papers].sort((a, b) => {
        if (sortKey === 'citation_count') return (b.citation_count || 0) - (a.citation_count || 0);
        if (sortKey === 'year') return (b.year || 0) - (a.year || 0);
        if (sortKey === 'source') return a.source.localeCompare(b.source);
        return 0;
    });

    resultCount.textContent = `${papers.length} 篇`;
    resultsList.innerHTML = papers.map(paper => `
        <div class="paper-card">
            <div class="paper-title" onclick="openPaperDetail('${escapeHTML(paper.source)}', '${escapeHTML(paper.source_id)}')">
                ${escapeHTML(paper.title)}
            </div>
            <div class="paper-meta">
                <span>${paper.authors && paper.authors.length > 0 ? paper.authors.slice(0, 3).map(a => escapeHTML(a)).join(', ') + (paper.authors.length > 3 ? ' et al.' : '') : 'Unknown'}</span>
                ${paper.year ? `<span>(${paper.year})</span>` : ''}
                ${paper.venue ? `<span class="venue">${escapeHTML(paper.venue)}</span>` : ''}
                <span class="source-badge">${escapeHTML(paper.source)}</span>
                ${paper.citation_count ? `<span>引用: ${paper.citation_count}</span>` : ''}
            </div>
            <div class="paper-abstract" id="abstract-${escapeHTML(paper.source_id)}">
                ${escapeHTML(paper.abstract || 'No abstract available.')}
            </div>
            <div class="paper-actions">
                ${paper.abstract && paper.abstract.length > 300 ? `
                    <button class="btn btn-small btn-outline" onclick="toggleAbstract('${escapeHTML(paper.source_id)}')">
                        展开/收起
                    </button>
                ` : ''}
                ${paper.pdf_url ? `
                    <button class="btn btn-small btn-download" id="download-btn-${escapeHTML(paper.source_id)}"
                            onclick="downloadPaper('${escapeHTML(paper.source)}', '${escapeHTML(paper.source_id)}', '${escapeHTML(paper.pdf_url)}', '${escapeHTML(paper.title)}')">
                        ⬇ 下载PDF
                    </button>
                ` : ''}
                <button class="btn btn-small btn-outline" onclick="copyCitation('${escapeHTML(paper.title)}', '${escapeHTML((paper.authors || ['Unknown']).join(', '))}', ${paper.year || 'null'}, '${escapeHTML(paper.doi || '')}')">
                    📋 引用
                </button>
            </div>
        </div>
    `).join('');
}

function toggleAbstract(sourceId) {
    const el = document.getElementById(`abstract-${sourceId}`);
    if (el) el.classList.toggle('expanded');
}

// ── Paper Detail ─────────────────────────────────────────────
async function openPaperDetail(source, sourceId) {
    // Show basic info from current results
    const paper = currentResults.find(p => p.source_id === sourceId);
    if (!paper) return;

    modalBody.innerHTML = `
        <h2 class="modal-paper-title">${escapeHTML(paper.title)}</h2>
        <div class="modal-paper-meta">
            <span>👤 ${paper.authors && paper.authors.length > 0 ? paper.authors.map(a => escapeHTML(a)).join(', ') : 'Unknown'}</span>
            <span>📅 ${paper.year || 'N/A'}</span>
            <span>📊 引用: ${paper.citation_count || 'N/A'}</span>
            <span>🏷 ${escapeHTML(paper.source)}</span>
        </div>
        ${paper.venue ? `<div class="modal-section"><h4>发表信息</h4><p>${escapeHTML(paper.venue)}</p></div>` : ''}
        <div class="modal-section">
            <h4>摘要</h4>
            <p>${escapeHTML(paper.abstract || 'No abstract available.')}</p>
        </div>
        ${paper.doi ? `<div class="modal-section"><h4>DOI</h4><p><a href="https://doi.org/${escapeHTML(paper.doi)}" target="_blank">${escapeHTML(paper.doi)}</a></p></div>` : ''}
        <div class="modal-section">
            <h4>链接</h4>
            <p><a href="${escapeHTML(paper.url)}" target="_blank">${escapeHTML(paper.url)}</a></p>
        </div>
        <div class="paper-actions">
            ${paper.pdf_url ? `
                <button class="btn btn-primary" onclick="downloadPaper('${escapeHTML(paper.source)}', '${escapeHTML(paper.source_id)}', '${escapeHTML(paper.pdf_url)}', '${escapeHTML(paper.title)}')">
                    ⬇ 下载PDF并索引
                </button>
            ` : ''}
            <button class="btn btn-outline" onclick="copyCitation('${escapeHTML(paper.title)}', '${escapeHTML((paper.authors || ['Unknown']).join(', '))}', ${paper.year || 'null'}, '${escapeHTML(paper.doi || '')}')">
                📋 复制引用
            </button>
        </div>
    `;
    paperModal.classList.remove('hidden');
}

function closeModal() {
    paperModal.classList.add('hidden');
}

// ── Download PDF ─────────────────────────────────────────────
async function downloadPaper(source, sourceId, pdfUrl, title) {
    const btn = document.getElementById(`download-btn-${sourceId}`);
    if (btn) {
        btn.disabled = true;
        btn.textContent = '⏳ 下载中...';
    }

    showLoading(`正在下载并索引：${title}...`);

    try {
        const response = await fetch(`/api/papers/download`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                source: source,
                source_id: sourceId,
                pdf_url: pdfUrl,
                title: title,
            }),
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || 'Download failed');
        }

        if (btn) {
            btn.textContent = '✅ 已索引';
            btn.classList.add('downloaded');
        }
        showToast('✅ 下载并索引成功！');
        updateKBStats();
    } catch (err) {
        if (btn) {
            btn.disabled = false;
            btn.textContent = '⬇ 下载PDF';
        }
        showToast(`下载失败：${err.message}`);
    } finally {
        hideLoading();
    }
}

// ── Citation ─────────────────────────────────────────────────
function copyCitation(title, authors, year, doi) {
    const citation = `${authors} (${year || 'n.d.'}). ${title}.${doi ? ` DOI: ${doi}` : ''}`;
    navigator.clipboard.writeText(citation).then(() => {
        showToast('📋 引用已复制到剪贴板');
    }).catch(() => {
        showToast('复制失败，请手动复制');
    });
}

// ── Knowledge Base ───────────────────────────────────────────
function toggleKnowledgeBase() {
    kbPanel.classList.toggle('hidden');
    if (!kbPanel.classList.contains('hidden')) {
        updateKBStats();
    }
}

async function updateKBStats() {
    try {
        const response = await fetch('/api/papers?has_fulltext=true&limit=1');
        if (response.ok) {
            const data = await response.json();
            kbPapersCount = data.total;
            kbCount.textContent = `已索引：${kbPapersCount} 篇`;
        }
    } catch {
        // Silently fail
    }
}

async function searchKnowledgeBase() {
    const query = kbSearchInput.value.trim();
    if (!query) return;

    kbResults.innerHTML = '<div class="spinner"></div>';

    try {
        const response = await fetch(`/api/knowledge/search?q=${encodeURIComponent(query)}`);
        if (!response.ok) throw new Error('Search failed');
        const data = await response.json();

        if (!data.results || data.results.length === 0) {
            kbResults.innerHTML = '<div class="kb-empty"><p>未找到匹配结果</p></div>';
            return;
        }

        kbResults.innerHTML = data.results.map(r => `
            <div class="kb-result-item" onclick="scrollToPaper('${escapeHTML(r.source_id || '')}')">
                <div class="paper-title">${escapeHTML(r.title)}</div>
                <div class="chunk-label">${escapeHTML(r.section_label || '正文')}</div>
                <div class="chunk-text">${escapeHTML(r.chunk_text?.substring(0, 200) || '')}...</div>
            </div>
        `).join('');
    } catch (err) {
        kbResults.innerHTML = `<div class="kb-empty"><p>搜索出错：${err.message}</p></div>`;
    }
}

// ── Utilities ─────────────────────────────────────────────────
function showLoading(msg) {
    statusBar.classList.remove('hidden');
    statusText.textContent = msg;
    spinner.classList.remove('hidden');
}

function hideLoading() {
    statusBar.classList.add('hidden');
    spinner.classList.add('hidden');
}

function showToast(msg) {
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = msg;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}

function escapeHTML(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

// ── Initial Load ─────────────────────────────────────────────
updateKBStats();
