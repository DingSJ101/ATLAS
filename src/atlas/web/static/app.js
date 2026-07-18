/* ATLAS Frontend — Vanilla JS SPA (4-page) */

// ── State ────────────────────────────────────────────────────
let currentResults = [];
let libPapers = [];
let libPage = 1;
let libTotal = 0;
const LIB_PAGE_SIZE = 20;

// ── DOM Elements: Navigation ─────────────────────────────────
const navTabs = document.querySelectorAll('.nav-tab');
const pageHome = document.getElementById('page-home');
const pageSearch = document.getElementById('page-search');
const pageLibrary = document.getElementById('page-library');
const pageQA = document.getElementById('page-qa');
const allPages = [pageHome, pageSearch, pageLibrary, pageQA];

// ── DOM Elements: Home Page ──────────────────────────────────
const homeSearchInput = document.getElementById('home-search-input');
const homeSearchBtn = document.getElementById('home-search-btn');
const statTotalPapers = document.getElementById('stat-total-papers');
const statFulltextCount = document.getElementById('stat-fulltext-count');
const statRecentCount = document.getElementById('stat-recent-count');
const statSourceCount = document.getElementById('stat-source-count');
const sourceDistribution = document.getElementById('source-distribution');
const recentPapersList = document.getElementById('recent-papers');

// ── DOM Elements: Search Page ────────────────────────────────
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
const sortSelect = document.getElementById('sort-select');
const expandToggle = document.getElementById('expand-toggle');

// ── DOM Elements: Library Page ──────────────────────────────
const libSearchInput = document.getElementById('lib-search-input');
const libSearchBtn = document.getElementById('lib-search-btn');
const libRefreshBtn = document.getElementById('lib-refresh-btn');
const libSourceFilter = document.getElementById('lib-source-filter');
const libYearFilter = document.getElementById('lib-year-filter');
const libFulltextFilter = document.getElementById('lib-fulltext-filter');
const libResultsList = document.getElementById('lib-results-list');
const libEmptyState = document.getElementById('lib-empty-state');
const libTotalCount = document.getElementById('lib-total-count');
const libFulltextCount = document.getElementById('lib-fulltext-count');
const libPagination = document.getElementById('lib-pagination');
const libPrevBtn = document.getElementById('lib-prev-btn');
const libNextBtn = document.getElementById('lib-next-btn');
const libPageInfo = document.getElementById('lib-page-info');

// ── DOM Elements: Q&A Page ──────────────────────────────────
const qaMessages = document.getElementById('qa-messages');
const qaThinking = document.getElementById('qa-thinking');
const qaThinkingText = document.getElementById('qa-thinking-text');
const qaInput = document.getElementById('qa-input');
const qaSendBtn = document.getElementById('qa-send-btn');

// ── DOM Elements: Shared Modal ──────────────────────────────
const paperModal = document.getElementById('paper-modal');
const modalBody = document.getElementById('modal-body');

// ═══════════════════════════════════════════════════════════════
// Page Navigation
// ═══════════════════════════════════════════════════════════════

function switchPage(pageName) {
    const targetId = `page-${pageName}`;
    const targetPage = document.getElementById(targetId);

    // Toggle page visibility
    allPages.forEach(p => p.classList.remove('active'));
    if (targetPage) targetPage.classList.add('active');

    // Update nav tab highlights
    navTabs.forEach(tab => {
        tab.classList.toggle('active', tab.dataset.page === pageName);
    });

    // Per-page init hooks
    if (pageName === 'home') loadHomeStats();
    if (pageName === 'library') loadLibrary();
    if (pageName === 'qa') initQAPage();
}

navTabs.forEach(tab => {
    tab.addEventListener('click', () => switchPage(tab.dataset.page));
});

// ═══════════════════════════════════════════════════════════════
// Home Page
// ═══════════════════════════════════════════════════════════════

homeSearchBtn.addEventListener('click', () => {
    const query = homeSearchInput.value.trim();
    if (query) {
        switchPage('search');
        searchInput.value = query;
        doSearch();
    }
});

homeSearchInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
        const query = homeSearchInput.value.trim();
        if (query) {
            switchPage('search');
            searchInput.value = query;
            doSearch();
        }
    }
});

async function loadHomeStats() {
    try {
        // Fetch total papers
        const totalResp = await fetch('/api/papers?limit=1');
        if (totalResp.ok) {
            const totalData = await totalResp.json();
            statTotalPapers.textContent = totalData.total || 0;
        }

        // Fetch fulltext count
        const ftResp = await fetch('/api/papers?has_fulltext=true&limit=1');
        if (ftResp.ok) {
            const ftData = await ftResp.json();
            statFulltextCount.textContent = ftData.total || 0;
        }

        // Fetch up to 500 papers for distribution + recent + source analysis
        const allResp = await fetch('/api/papers?limit=500');
        if (allResp.ok) {
            const allData = await allResp.json();
            const papers = allData.papers || [];

            // Source distribution
            const sourceCounts = {};
            papers.forEach(p => {
                const src = p.source || 'unknown';
                sourceCounts[src] = (sourceCounts[src] || 0) + 1;
            });
            const uniqueSources = Object.keys(sourceCounts).length;
            statSourceCount.textContent = uniqueSources;

            // Render source bars
            const maxCount = Math.max(...Object.values(sourceCounts), 1);
            const sourceIcons = { arxiv: '📐', semantic_scholar: '🎓' };
            sourceDistribution.innerHTML = Object.entries(sourceCounts)
                .sort((a, b) => b[1] - a[1])
                .map(([name, count]) => {
                    const pct = Math.round((count / maxCount) * 100);
                    const displayName = name === 'arxiv' ? 'arXiv' : (name === 'semantic_scholar' ? 'Semantic Scholar' : name);
                    const icon = sourceIcons[name] || '📄';
                    return `
                        <div class="source-bar">
                            <div class="source-bar-icon">${icon}</div>
                            <div class="source-bar-info">
                                <div class="source-bar-name">${escapeHTML(displayName)}</div>
                                <div class="source-bar-track">
                                    <div class="source-bar-fill" style="width: ${pct}%"></div>
                                </div>
                                <div class="source-bar-count">${count} 篇</div>
                            </div>
                        </div>
                    `;
                }).join('');

            // Recent week count
            const now = new Date();
            const weekAgo = new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000);
            const recentCount = papers.filter(p => {
                if (!p.created_at) return false;
                return new Date(p.created_at) >= weekAgo;
            }).length;
            statRecentCount.textContent = recentCount;

            // Recent 5 papers
            const recent = papers.slice(0, 5);
            if (recent.length === 0) {
                recentPapersList.innerHTML = '<div class="recent-paper-placeholder">暂无文献，去搜索页添加吧</div>';
            } else {
                recentPapersList.innerHTML = recent.map(p => `
                    <div class="recent-paper-item" onclick="viewLibraryPaper(${p.id})">
                        <span class="recent-paper-title">${escapeHTML(p.title)}</span>
                        <span class="recent-paper-meta">
                            ${p.year || '—'} · ${escapeHTML(p.source)}
                            ${p.has_fulltext ? ' · 📄' : ''}
                        </span>
                    </div>
                `).join('');
            }
        }
    } catch {
        // Silently fail for stats — show placeholder
        statTotalPapers.textContent = '—';
        statFulltextCount.textContent = '—';
        statRecentCount.textContent = '—';
        statSourceCount.textContent = '—';
    }
}

// ═══════════════════════════════════════════════════════════════
// Search Page
// ═══════════════════════════════════════════════════════════════

searchBtn.addEventListener('click', () => doSearch());
searchInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') doSearch();
});
searchInput.addEventListener('input', () => {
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

async function doSearch() {
    const query = searchInput.value.trim();
    if (!query) return;

    showLoading(`正在搜索：${query}...`);
    emptyState.classList.add('hidden');
    resultsSection.classList.add('hidden');
    suggestionsDiv.classList.add('hidden');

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

        if (data.keywords && data.keywords.length > 1) {
            keywordTagsDiv.innerHTML = data.keywords.map(kw =>
                `<span class="keyword-tag" onclick="searchKeyword('${escapeAttr(kw)}')">${escapeHTML(kw)}</span>`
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
                `<span class="keyword-tag" onclick="searchKeyword('${escapeAttr(kw)}')">${escapeHTML(kw)}</span>`
            ).join('');
            suggestionsDiv.classList.remove('hidden');
        }
    } catch {
        // Silently fail for suggestions
    }
}

// ── Search Results Rendering ─────────────────────────────────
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
            <div class="paper-title" onclick="openPaperDetail('${escapeAttr(paper.source)}', '${escapeAttr(paper.source_id)}')">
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
                    <button class="btn btn-small btn-outline" onclick="toggleAbstract('${escapeAttr(paper.source_id)}')">
                        展开/收起
                    </button>
                ` : ''}
                ${paper.pdf_url ? `
                    <button class="btn btn-small btn-download" id="download-btn-${escapeHTML(paper.source_id)}"
                            onclick="downloadPaper('${escapeAttr(paper.source)}', '${escapeAttr(paper.source_id)}', '${escapeAttr(paper.pdf_url)}', '${escapeAttr(paper.title)}')">
                        ⬇ 下载PDF
                    </button>
                ` : ''}
                <button class="btn btn-small btn-outline" onclick="copyCitation('${escapeAttr(paper.title)}', '${escapeAttr((paper.authors || ['Unknown']).join(', '))}', ${paper.year || 'null'}, '${escapeAttr(paper.doi || '')}')">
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

// ── Paper Detail Modal (for search results) ──────────────────
async function openPaperDetail(source, sourceId) {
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
                <button class="btn btn-primary" onclick="downloadPaper('${escapeAttr(paper.source)}', '${escapeAttr(paper.source_id)}', '${escapeAttr(paper.pdf_url)}', '${escapeAttr(paper.title)}')">
                    ⬇ 下载PDF并索引
                </button>
            ` : ''}
            <button class="btn btn-outline" onclick="copyCitation('${escapeAttr(paper.title)}', '${escapeAttr((paper.authors || ['Unknown']).join(', '))}', ${paper.year || 'null'}, '${escapeAttr(paper.doi || '')}')">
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
        // Refresh stats if home page or library page is active
        if (pageHome.classList.contains('active')) loadHomeStats();
        if (pageLibrary.classList.contains('active')) loadLibrary();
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

// ═══════════════════════════════════════════════════════════════
// Library / Knowledge Base Page
// ═══════════════════════════════════════════════════════════════

libSearchBtn.addEventListener('click', () => { libPage = 1; loadLibrary(); });
libSearchInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { libPage = 1; loadLibrary(); }
});
libRefreshBtn.addEventListener('click', () => loadLibrary());
libSourceFilter.addEventListener('change', () => { libPage = 1; loadLibrary(); });
libYearFilter.addEventListener('change', () => { libPage = 1; loadLibrary(); });
libFulltextFilter.addEventListener('change', () => { libPage = 1; loadLibrary(); });
libPrevBtn.addEventListener('click', () => {
    if (libPage > 1) { libPage--; loadLibrary(); }
});
libNextBtn.addEventListener('click', () => {
    const maxPage = Math.ceil(libTotal / LIB_PAGE_SIZE);
    if (libPage < maxPage) { libPage++; loadLibrary(); }
});

async function loadLibrary() {
    libResultsList.innerHTML = '<div style="text-align:center;padding:40px;"><div class="spinner"></div></div>';
    libEmptyState.classList.add('hidden');

    const params = new URLSearchParams();
    params.set('limit', String(LIB_PAGE_SIZE));
    params.set('offset', String((libPage - 1) * LIB_PAGE_SIZE));

    const q = libSearchInput.value.trim();
    if (q) params.set('q', q);

    const source = libSourceFilter.value;
    if (source) params.set('source', source);

    const year = libYearFilter.value;
    if (year) params.set('year', year);

    if (libFulltextFilter.checked) params.set('has_fulltext', 'true');

    try {
        const response = await fetch(`/api/papers?${params.toString()}`);
        if (!response.ok) throw new Error('Failed to load library');
        const data = await response.json();

        libPapers = data.papers;
        libTotal = data.total;

        libTotalCount.textContent = `共 ${data.total} 篇文献`;

        // Get fulltext count
        try {
            const ftResp = await fetch('/api/papers?has_fulltext=true&limit=1');
            if (ftResp.ok) {
                const ftData = await ftResp.json();
                libFulltextCount.textContent = `其中 ${ftData.total} 篇已索引全文`;
            }
        } catch {
            libFulltextCount.textContent = '';
        }

        if (libPapers.length === 0) {
            libResultsList.innerHTML = '';
            libEmptyState.classList.remove('hidden');
            libPagination.classList.add('hidden');
        } else {
            libEmptyState.classList.add('hidden');
            renderLibraryPapers(libPapers);
            renderPagination();
        }

        populateYearFilter();
    } catch (err) {
        libResultsList.innerHTML = `<div class="empty-state"><p>加载失败：${err.message}</p></div>`;
    }
}

function renderLibraryPapers(papers) {
    libResultsList.innerHTML = papers.map(paper => `
        <div class="paper-card">
            <div class="paper-title" onclick="viewLibraryPaper(${paper.id})">
                ${escapeHTML(paper.title)}
                ${paper.has_fulltext ? '<span class="badge-fulltext-sm">📄 全文</span>' : ''}
            </div>
            <div class="paper-meta">
                <span>${paper.authors && paper.authors.length > 0 ? paper.authors.slice(0, 3).map(a => escapeHTML(a)).join(', ') + (paper.authors.length > 3 ? ' et al.' : '') : 'Unknown'}</span>
                ${paper.year ? `<span>(${paper.year})</span>` : ''}
                ${paper.venue ? `<span class="venue">${escapeHTML(paper.venue)}</span>` : ''}
                <span class="source-badge">${escapeHTML(paper.source)}</span>
                ${paper.citation_count ? `<span>引用: ${paper.citation_count}</span>` : ''}
                ${paper.created_at ? `<span class="lib-date">添加于: ${new Date(paper.created_at).toLocaleDateString('zh-CN')}</span>` : ''}
            </div>
            <div class="paper-abstract">
                ${escapeHTML(paper.abstract || 'No abstract available.')}
            </div>
            <div class="paper-actions">
                <button class="btn btn-small btn-outline" onclick="viewLibraryPaper(${paper.id})">
                    📋 详情
                </button>
                ${paper.doi ? `
                    <button class="btn btn-small btn-outline" onclick="copyCitation('${escapeAttr(paper.title)}', '${escapeAttr((paper.authors || ['Unknown']).join(', '))}', ${paper.year || 'null'}, '${escapeAttr(paper.doi || '')}')">
                        📋 引用
                    </button>
                ` : ''}
                <button class="btn btn-small btn-danger-outline" onclick="deleteLibraryPaper(${paper.id})">
                    🗑 删除
                </button>
            </div>
        </div>
    `).join('');
}

function renderPagination() {
    const maxPage = Math.ceil(libTotal / LIB_PAGE_SIZE);
    if (maxPage <= 1) {
        libPagination.classList.add('hidden');
        return;
    }

    libPagination.classList.remove('hidden');
    libPageInfo.textContent = `第 ${libPage} / ${maxPage} 页`;
    libPrevBtn.disabled = libPage <= 1;
    libNextBtn.disabled = libPage >= maxPage;
}

// ── Library Paper Detail Modal ───────────────────────────────
async function viewLibraryPaper(paperId) {
    showLoading('正在加载论文详情...');
    try {
        const [paperResp, fulltextResp] = await Promise.all([
            fetch(`/api/papers/${paperId}`),
            fetch(`/api/papers/${paperId}/fulltext`).catch(() => null),
        ]);

        if (!paperResp.ok) throw new Error('Paper not found');
        const paper = await paperResp.json();

        let fulltextHTML = '';
        if (fulltextResp && fulltextResp.ok) {
            const ftData = await fulltextResp.json();
            fulltextHTML = `
                <div class="modal-section">
                    <h4>📄 全文内容（${ftData.chunks ? ftData.chunks.length : 0} 个片段）</h4>
                    <div class="chunks-container">
                        ${ftData.chunks.map((c, i) => `
                            <div class="chunk-item">
                                <div class="chunk-label">${escapeHTML(c.section_label || `片段 ${i + 1}`)}</div>
                                <div class="chunk-text">${escapeHTML(c.chunk_text)}</div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            `;
        }

        modalBody.innerHTML = `
            <h2 class="modal-paper-title">${escapeHTML(paper.title)}</h2>
            <div class="modal-paper-meta">
                <span>👤 ${paper.authors && paper.authors.length > 0 ? paper.authors.map(a => escapeHTML(a)).join(', ') : 'Unknown'}</span>
                <span>📅 ${paper.year || 'N/A'}</span>
                <span>📊 引用: ${paper.citation_count || 'N/A'}</span>
                <span>🏷 ${escapeHTML(paper.source)}</span>
                ${paper.has_fulltext ? '<span class="badge-fulltext">✅ 已索引全文</span>' : '<span class="badge-no-fulltext">⚠ 未索引</span>'}
            </div>
            ${paper.venue ? `<div class="modal-section"><h4>发表信息</h4><p>${escapeHTML(paper.venue)}</p></div>` : ''}
            <div class="modal-section">
                <h4>摘要</h4>
                <p>${escapeHTML(paper.abstract || 'No abstract available.')}</p>
            </div>
            ${paper.doi ? `<div class="modal-section"><h4>DOI</h4><p><a href="https://doi.org/${escapeHTML(paper.doi)}" target="_blank">${escapeHTML(paper.doi)}</a></p></div>` : ''}
            ${paper.url ? `<div class="modal-section"><h4>链接</h4><p><a href="${escapeHTML(paper.url)}" target="_blank">${escapeHTML(paper.url)}</a></p></div>` : ''}
            ${fulltextHTML}
            <div class="paper-actions">
                <button class="btn btn-danger btn-small" onclick="deleteLibraryPaper(${paper.id})">
                    🗑 删除文献
                </button>
            </div>
        `;
        paperModal.classList.remove('hidden');
    } catch (err) {
        showToast(`加载论文详情失败：${err.message}`);
    } finally {
        hideLoading();
    }
}

async function deleteLibraryPaper(paperId) {
    if (!confirm('确定要删除这篇文献吗？删除后将同时移除 PDF 文件和索引。此操作不可撤销。')) {
        return;
    }

    try {
        const response = await fetch(`/api/papers/${paperId}`, { method: 'DELETE' });
        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || 'Delete failed');
        }
        showToast('✅ 文献已删除');
        closeModal();
        loadLibrary();
    } catch (err) {
        showToast(`删除失败：${err.message}`);
    }
}

async function populateYearFilter() {
    try {
        const response = await fetch('/api/papers?limit=500');
        if (!response.ok) return;
        const data = await response.json();
        const years = new Set();
        data.papers.forEach(p => {
            if (p.year) years.add(p.year);
        });
        const sortedYears = [...years].sort((a, b) => b - a);

        const currentValue = libYearFilter.value;
        libYearFilter.innerHTML = '<option value="">全部年份</option>' +
            sortedYears.map(y => `<option value="${y}">${y}</option>`).join('');
        libYearFilter.value = currentValue;
    } catch {
        // Silently fail
    }
}

// ═══════════════════════════════════════════════════════════════
// Intelligent Q&A Page (Mock Data)
// ═══════════════════════════════════════════════════════════════

// ── Mock Response Data ────────────────────────────────────────
const QA_MOCK_RESPONSES = [
    {
        keywords: ['transformer', 'attention'],
        response: {
            tools: [
                { tool: 'search_papers', params: { query: 'transformer attention mechanism', max: 5 } },
                { tool: 'query_knowledge_base', params: { query: 'transformer self-attention multi-head' } },
            ],
            answer: '基于检索结果，Transformer 架构的核心是**自注意力机制（Self-Attention）**。Vaswani et al. (2017) 在 "Attention Is All You Need" 中首次提出该架构，彻底改变了自然语言处理领域。\n\n关键创新包括：\n\n1. **多头注意力（Multi-Head Attention）**：并行计算多组注意力权重，使模型能够同时关注不同表示子空间的信息。\n2. **位置编码（Positional Encoding）**：通过正弦/余弦函数为序列注入位置信息，弥补自注意力对顺序不敏感的缺陷。\n3. **残差连接与层归一化**：稳定深层网络训练，缓解梯度消失问题。\n4. **前馈网络（FFN）**：每个位置独立应用相同的全连接层，增强非线性表达能力。\n\n自注意力机制的计算公式为：Attention(Q,K,V) = softmax(QK^T/√d_k)V\n\n该架构已成为现代大语言模型（如 GPT、BERT、Claude 等）的基础组件。',
            citations: [
                'Vaswani, A., Shazeer, N., Parmar, N., et al. (2017). Attention Is All You Need. NeurIPS.',
                'Devlin, J., Chang, M. W., Lee, K., & Toutanova, K. (2019). BERT: Pre-training of Deep Bidirectional Transformers. NAACL.',
                'Brown, T. B., Mann, B., Ryder, N., et al. (2020). Language Models are Few-Shot Learners. NeurIPS.',
            ],
        },
    },
    {
        keywords: ['graph', 'neural', 'network', 'gnn'],
        response: {
            tools: [
                { tool: 'search_papers', params: { query: 'graph neural networks survey', max: 10 } },
                { tool: 'query_knowledge_base', params: { query: 'graph neural network message passing' } },
                { tool: 'compare_papers', params: { paper_ids: [1, 2, 3] } },
            ],
            answer: '图神经网络（GNN）是处理图结构数据的深度学习方法，近年来在社交网络分析、分子性质预测、推荐系统等领域取得了显著成果。\n\n主要发展脉络：\n\n- **GCN（Kipf & Welling, 2017）**：谱域卷积方法，通过图拉普拉斯矩阵的特征分解实现卷积操作，计算高效。\n- **GraphSAGE（Hamilton et al., 2017）**：归纳式节点嵌入方法，通过采样邻居节点并聚合特征来生成嵌入，可泛化到未见过的节点。\n- **GAT（Veličković et al., 2018）**：引入注意力机制到图结构中，使模型能够自适应地为不同邻居分配权重。\n- **GIN（Xu et al., 2019）**：从理论上分析了 GNN 的表达能力上限，证明其与 Weisfeiler-Lehman 图同构检验等价。\n\n消息传递范式是 GNN 的核心：每个节点聚合邻居信息 → 更新自身表示 → 迭代多轮。\n\n本地知识库中，我找到了 5 篇相关论文的全文可供进一步阅读。',
            citations: [
                'Kipf, T. N. & Welling, M. (2017). Semi-Supervised Classification with Graph Convolutional Networks. ICLR.',
                'Veličković, P., Cucurull, G., Casanova, A., et al. (2018). Graph Attention Networks. ICLR.',
                'Hamilton, W. L., Ying, R., & Leskovec, J. (2017). Inductive Representation Learning on Large Graphs. NeurIPS.',
                'Xu, K., Hu, W., Leskovec, J., & Jegelka, S. (2019). How Powerful are Graph Neural Networks? ICLR.',
            ],
        },
    },
    {
        keywords: ['large', 'language', 'model', 'llm'],
        response: {
            tools: [
                { tool: 'search_papers', params: { query: 'large language models survey 2023', max: 10 } },
                { tool: 'query_knowledge_base', params: { query: 'LLM scaling laws emergence' } },
                { tool: 'extract_paper_content', params: { paper_id: 'survey_paper_id' } },
            ],
            answer: '大语言模型（LLM）是当前 AI 领域最重要的发展方向之一。以下是对该领域的关键洞察：\n\n**规模定律（Scaling Laws）**：Kaplan et al. (2020) 发现模型性能与参数量、数据量、计算量之间遵循幂律关系，这为 "更大即更好" 提供了理论支撑。\n\n**涌现能力（Emergent Abilities）**：Wei et al. (2022) 发现当模型规模超过某个临界点时，会突然展现出小模型所不具备的能力，如上下文学习、思维链推理等。\n\n**对齐技术（Alignment）**：InstructGPT（Ouyang et al., 2022）提出了 RLHF（基于人类反馈的强化学习）方法，使模型输出更符合人类意图。\n\n**主要挑战**：幻觉问题、事实准确性、推理能力、长上下文处理、推理效率。\n\n在 ATLAS 知识库中可以找到相关的综述论文和最新研究进展。',
            citations: [
                'Kaplan, J., McCandlish, S., Henighan, T., et al. (2020). Scaling Laws for Neural Language Models. arXiv.',
                'Wei, J., Tay, Y., Bommasani, R., et al. (2022). Emergent Abilities of Large Language Models. TMLR.',
                'Ouyang, L., Wu, J., Jiang, X., et al. (2022). Training Language Models to Follow Instructions with Human Feedback. NeurIPS.',
            ],
        },
    },
];

function getDefaultMockResponse(query) {
    return {
        tools: [
            { tool: 'search_papers', params: { query: query, max: 5 } },
            { tool: 'query_knowledge_base', params: { query: query } },
        ],
        answer: `关于「${query}」的相关研究，我进行了检索和分析。\n\n目前知识库中有部分相关论文。建议你：\n\n1. 在**文献搜索**页面使用更精确的关键词进行搜索\n2. 将感兴趣的论文下载并索引到**本地知识库**中\n3. 索引后再次向我提问，我可以深入分析论文全文内容\n\n如果你能提供更具体的研究方向或关键词，我可以给出更精准的文献推荐。`,
        citations: [],
    };
}

function findMockResponse(query) {
    const lower = query.toLowerCase();
    for (const entry of QA_MOCK_RESPONSES) {
        if (entry.keywords.some(kw => lower.includes(kw))) {
            return entry.response;
        }
    }
    return getDefaultMockResponse(query);
}

// ── QA Event Listeners ───────────────────────────────────────
qaSendBtn.addEventListener('click', () => sendQAMessage());
qaInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') sendQAMessage();
});

function initQAPage() {
    // Scroll messages to bottom
    if (qaMessages) qaMessages.scrollTop = qaMessages.scrollHeight;
}

function sendQAMessage() {
    const query = qaInput.value.trim();
    if (!query) return;

    // Append user message bubble
    appendQAMessage('user', query);
    qaInput.value = '';
    qaInput.disabled = true;
    qaSendBtn.disabled = true;

    // Show thinking
    showQAThinking('正在分析你的问题...');

    // Simulate agent processing delay (1.5-3s)
    const thinkingDelay = 1500 + Math.random() * 1500;
    setTimeout(() => {
        const mock = findMockResponse(query);

        updateQAThinking('正在检索相关文献...');

        // Show tool calls sequentially
        setTimeout(() => {
            hideQAThinking();

            mock.tools.forEach((tc, i) => {
                setTimeout(() => {
                    appendQAToolCall(tc);
                }, i * 700);
            });

            // Append final answer after all tool calls
            const totalToolDelay = mock.tools.length * 700 + 500;
            setTimeout(() => {
                appendQAMessage('assistant', mock.answer, mock.citations);
                qaInput.disabled = false;
                qaSendBtn.disabled = false;
                qaInput.focus();
            }, totalToolDelay);
        }, 800);
    }, thinkingDelay);
}

function appendQAMessage(role, content, citations) {
    const container = qaMessages;
    const div = document.createElement('div');
    div.className = `qa-message qa-message-${role}`;

    const avatarEmoji = role === 'user' ? '👤' : '🤖';
    const citationsHTML = citations && citations.length > 0
        ? `<div class="qa-citation">📚 参考文献：<br>${citations.map(c => `• ${escapeHTML(c)}`).join('<br>')}</div>`
        : '';

    // Convert markdown-like bold (**text**) to <strong>
    const formattedContent = escapeHTML(content)
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/\n/g, '<br>');

    div.innerHTML = `
        <div class="qa-avatar">${avatarEmoji}</div>
        <div class="qa-bubble">
            <p>${formattedContent}</p>
            ${citationsHTML}
        </div>
    `;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
}

function appendQAToolCall(toolCall) {
    const container = qaMessages;
    const div = document.createElement('div');
    div.className = 'qa-tool-call';
    div.innerHTML = `
        <div class="qa-tool-call-header">🔧 ${escapeHTML(toolCall.tool)}</div>
        <div class="qa-tool-call-params">参数：${escapeHTML(JSON.stringify(toolCall.params))}</div>
    `;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
}

function showQAThinking(text) {
    qaThinkingText.textContent = text;
    qaThinking.classList.remove('hidden');
}

function updateQAThinking(text) {
    qaThinkingText.textContent = text;
}

function hideQAThinking() {
    qaThinking.classList.add('hidden');
}

// ═══════════════════════════════════════════════════════════════
// Utilities
// ═══════════════════════════════════════════════════════════════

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

// Escape for use inside JS string literals within HTML attributes (onclick handlers).
// escapeHTML handles HTML entities; this additionally escapes backslash and single-quote
// to prevent premature JS string termination.
function escapeAttr(str) {
    return escapeHTML(str).replace(/\\/g, '\\\\').replace(/'/g, "\\'");
}

// ═══════════════════════════════════════════════════════════════
// Initial Load
// ═══════════════════════════════════════════════════════════════
loadHomeStats();
