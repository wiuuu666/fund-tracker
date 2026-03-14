// API 基础路径
const API = {
    funds: '/api/funds',
    estimate: (code) => `/api/estimate/${code}`,
    estimates: '/api/estimates',
    search: '/api/search',
    market: '/api/market',
    holdings: '/api/holdings',
    profit: '/api/profit',
    alerts: '/api/alerts',
    checkAlerts: '/api/alerts/check'
};

// 自动刷新定时器
let autoRefreshTimer = null;
let alertCheckTimer = null;

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', () => {
    initNavTabs();
    initSearchTabs();
    initEventListeners();
    initModals();
    loadMarketIndex();
    loadFundList();
    loadHoldings();
    loadAlerts();
    startAlertCheck();
});

// 初始化导航标签
function initNavTabs() {
    const navTabs = document.querySelectorAll('.nav-tab');
    navTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            navTabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');

            const pageId = tab.dataset.page;
            document.querySelectorAll('.page').forEach(page => {
                page.classList.remove('active');
            });
            document.getElementById(`page-${pageId}`).classList.add('active');
        });
    });
}

// 初始化搜索标签
function initSearchTabs() {
    const tabBtns = document.querySelectorAll('.tab-btn');
    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            tabBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');

            const tabId = btn.dataset.tab;
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
            });
            document.getElementById(`tab-${tabId}`).classList.add('active');
        });
    });
}

// 初始化事件监听
function initEventListeners() {
    // 添加基金
    document.getElementById('add-btn').addEventListener('click', addFund);
    document.getElementById('fund-code').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') addFund();
    });

    // 搜索基金
    document.getElementById('search-btn').addEventListener('click', searchFund);
    document.getElementById('search-keyword').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') searchFund();
    });

    // 刷新估值
    document.getElementById('refresh-btn').addEventListener('click', refreshEstimates);

    // 自动刷新
    document.getElementById('auto-refresh').addEventListener('change', (e) => {
        if (e.target.checked) {
            startAutoRefresh();
        } else {
            stopAutoRefresh();
        }
    });

    // 持仓页面
    document.getElementById('add-holding-btn').addEventListener('click', () => showModal('holding-modal'));
    document.getElementById('refresh-profit-btn').addEventListener('click', loadHoldings);
    document.getElementById('save-holding-btn').addEventListener('click', saveHolding);

    // OCR 截图识别
    document.getElementById('ocr-btn').addEventListener('click', () => {
        showModal('ocr-modal');
        initOCR();
    });

    // 提醒页面
    document.getElementById('add-alert-btn').addEventListener('click', () => showModal('alert-modal'));
    document.getElementById('save-alert-btn').addEventListener('click', saveAlert);
}

// 初始化弹窗
function initModals() {
    document.querySelectorAll('.modal-close, .modal-cancel').forEach(el => {
        el.addEventListener('click', () => {
            document.querySelectorAll('.modal').forEach(m => m.classList.remove('show'));
        });
    });

    document.querySelectorAll('.modal').forEach(modal => {
        modal.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.classList.remove('show');
            }
        });
    });
}

function showModal(id) {
    document.getElementById(id).classList.add('show');
}

function hideModal(id) {
    document.getElementById(id).classList.remove('show');
}

// ========== 大盘指数 ==========

async function loadMarketIndex() {
    try {
        const response = await fetch(API.market);
        const result = await response.json();

        if (result.success && result.data.length > 0) {
            const container = document.getElementById('market-index');
            container.innerHTML = result.data.map(index => {
                const isUp = index.change_pct > 0;
                const isDown = index.change_pct < 0;
                const changeClass = isUp ? 'up' : (isDown ? 'down' : 'flat');
                const sign = isUp ? '+' : '';

                return `
                    <div class="index-item ${changeClass}">
                        <span class="name">${index.name}</span>
                        <span class="price">${index.price}</span>
                        <span class="change">${sign}${index.change_pct}%</span>
                    </div>
                `;
            }).join('');
        }
    } catch (error) {
        console.error('加载大盘指数失败:', error);
    }
}

// ========== 自选基金 ==========

async function loadFundList() {
    try {
        const response = await fetch(API.funds);
        const result = await response.json();

        if (result.success) {
            if (result.data.length === 0) {
                renderEmptyTable();
            } else {
                await refreshEstimates();
            }
        }
    } catch (error) {
        showToast('加载基金列表失败', 'error');
    }
}

async function addFund() {
    const input = document.getElementById('fund-code');
    const code = input.value.trim();

    if (!code) {
        showToast('请输入基金代码', 'error');
        return;
    }

    if (!/^\d{6}$/.test(code)) {
        showToast('基金代码格式不正确，应为6位数字', 'error');
        return;
    }

    try {
        const response = await fetch(API.funds, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ code })
        });
        const result = await response.json();

        if (result.success) {
            showToast(result.message, 'success');
            input.value = '';
            await refreshEstimates();
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('添加失败，请稍后重试', 'error');
    }
}

async function searchFund() {
    const input = document.getElementById('search-keyword');
    const keyword = input.value.trim();

    if (!keyword) {
        showToast('请输入搜索关键词', 'error');
        return;
    }

    const resultsDiv = document.getElementById('search-results');
    resultsDiv.innerHTML = '<div class="search-item">搜索中...</div>';

    try {
        const response = await fetch(`${API.search}?keyword=${encodeURIComponent(keyword)}`);
        const result = await response.json();

        if (result.success && result.data.length > 0) {
            resultsDiv.innerHTML = result.data.map(fund => `
                <div class="search-item">
                    <div class="info">
                        <span class="code">${fund.code}</span>
                        <span class="name">${fund.name}</span>
                        <span class="type">${fund.type || ''}</span>
                    </div>
                    <button class="btn-add" onclick="addFundByCode('${fund.code}')">添加</button>
                </div>
            `).join('');
        } else {
            resultsDiv.innerHTML = '<div class="search-item">未找到相关基金</div>';
        }
    } catch (error) {
        resultsDiv.innerHTML = '<div class="search-item">搜索失败，请稍后重试</div>';
    }
}

async function addFundByCode(code) {
    try {
        const response = await fetch(API.funds, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ code })
        });
        const result = await response.json();

        if (result.success) {
            showToast(`${result.data.name} 添加成功`, 'success');
            await refreshEstimates();
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('添加失败，请稍后重试', 'error');
    }
}

async function refreshEstimates() {
    const tbody = document.getElementById('fund-table');
    tbody.innerHTML = '<tr><td colspan="6" class="empty-msg">加载中...</td></tr>';

    try {
        const fundsResponse = await fetch(API.funds);
        const fundsResult = await fundsResponse.json();

        if (!fundsResult.success || fundsResult.data.length === 0) {
            renderEmptyTable();
            return;
        }

        const estimatesResponse = await fetch(API.estimates);
        const estimatesResult = await estimatesResponse.json();

        if (estimatesResult.success) {
            renderFundTable(estimatesResult.data);
            updateTime();
            loadMarketIndex(); // 同时刷新大盘
        } else {
            tbody.innerHTML = '<tr><td colspan="6" class="empty-msg">获取估值失败</td></tr>';
        }
    } catch (error) {
        tbody.innerHTML = '<tr><td colspan="6" class="empty-msg">网络错误，请稍后重试</td></tr>';
    }
}

function renderFundTable(estimates) {
    const tbody = document.getElementById('fund-table');

    if (estimates.length === 0) {
        renderEmptyTable();
        return;
    }

    tbody.innerHTML = estimates.map(fund => {
        const changeValue = fund.gszzl || '0.00';
        const isUp = parseFloat(changeValue) > 0;
        const isDown = parseFloat(changeValue) < 0;
        const changeClass = isUp ? 'up' : (isDown ? 'down' : 'flat');

        return `
            <tr>
                <td><strong>${fund.code}</strong></td>
                <td>${fund.name}</td>
                <td>${fund.dwjz || '-'}</td>
                <td class="${changeClass}">${fund.gsz || '-'}</td>
                <td>
                    <span class="change-value ${changeClass}">
                        ${isUp ? '+' : ''}${changeValue}%
                    </span>
                </td>
                <td>
                    <button class="btn-delete btn-small" onclick="deleteFund('${fund.code}')">删除</button>
                </td>
            </tr>
        `;
    }).join('');
}

function renderEmptyTable() {
    document.getElementById('fund-table').innerHTML =
        '<tr><td colspan="6" class="empty-msg">暂无自选基金，请添加</td></tr>';
}

async function deleteFund(code) {
    if (!confirm('确定要删除该基金吗？')) return;

    try {
        const response = await fetch(`${API.funds}/${code}`, { method: 'DELETE' });
        const result = await response.json();

        if (result.success) {
            showToast(result.message, 'success');
            await refreshEstimates();
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('删除失败，请稍后重试', 'error');
    }
}

// ========== 持仓管理 ==========

async function loadHoldings() {
    try {
        const response = await fetch(API.profit);
        const result = await response.json();

        if (result.success) {
            renderProfitSummary(result.data);
            renderHoldingsTable(result.data.funds || []);
        }
    } catch (error) {
        console.error('加载持仓失败:', error);
    }
}

function renderProfitSummary(data) {
    const totalCost = document.getElementById('total-cost');
    const totalProfit = document.getElementById('total-profit');
    const totalProfitPct = document.getElementById('total-profit-pct');
    const todayProfit = document.getElementById('today-profit');

    totalCost.textContent = formatMoney(data.total_cost);
    totalProfitPct.textContent = formatPercent(data.total_profit_pct);

    // 累计收益
    totalProfit.textContent = formatMoney(data.total_profit);
    totalProfit.className = `value ${data.total_profit >= 0 ? 'up' : 'down'}`;

    // 今日收益
    todayProfit.textContent = formatMoney(data.total_today_profit);
    todayProfit.className = `value ${data.total_today_profit >= 0 ? 'up' : 'down'}`;
}

function renderHoldingsTable(funds) {
    const tbody = document.getElementById('holdings-table');

    if (funds.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" class="empty-msg">暂无持仓记录</td></tr>';
        return;
    }

    tbody.innerHTML = funds.map(fund => {
        const profitClass = fund.profit >= 0 ? 'up' : 'down';
        const todayClass = fund.today_profit >= 0 ? 'up' : 'down';
        const changeClass = fund.change_pct >= 0 ? 'up' : 'down';

        return `
            <tr>
                <td>
                    <strong>${fund.code}</strong>
                    <br><small style="color:#888">${fund.name}</small>
                </td>
                <td>${fund.shares.toFixed(2)}</td>
                <td>${fund.cost_price.toFixed(4)}</td>
                <td class="${changeClass}">${fund.current_nav.toFixed(4)}</td>
                <td class="${profitClass}">${formatMoney(fund.profit)}</td>
                <td class="${profitClass}">${formatPercent(fund.profit_pct)}</td>
                <td class="${todayClass}">${formatMoney(fund.today_profit)}</td>
                <td>
                    <button class="btn-delete btn-small" onclick="deleteHolding('${fund.code}')">删除</button>
                </td>
            </tr>
        `;
    }).join('');
}

async function saveHolding() {
    const code = document.getElementById('holding-code').value.trim();
    const amount = parseFloat(document.getElementById('holding-amount').value) || 0;
    const shares = parseFloat(document.getElementById('holding-shares').value) || 0;
    const costPrice = parseFloat(document.getElementById('holding-cost').value) || 0;

    if (!code || !/^\d{6}$/.test(code)) {
        showToast('请输入正确的6位基金代码', 'error');
        return;
    }

    if (amount <= 0 && shares <= 0) {
        showToast('请输入持有金额或份额', 'error');
        return;
    }

    try {
        const response = await fetch(`${API.holdings}/${code}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ amount, shares, cost_price: costPrice })
        });
        const result = await response.json();

        if (result.success) {
            showToast('持仓保存成功', 'success');
            hideModal('holding-modal');
            document.getElementById('holding-code').value = '';
            document.getElementById('holding-amount').value = '';
            document.getElementById('holding-shares').value = '';
            document.getElementById('holding-cost').value = '';
            loadHoldings();
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('保存失败，请稍后重试', 'error');
    }
}

async function deleteHolding(code) {
    if (!confirm('确定要删除该持仓吗？')) return;

    try {
        const response = await fetch(`${API.holdings}/${code}`, { method: 'DELETE' });
        const result = await response.json();

        if (result.success) {
            showToast(result.message, 'success');
            loadHoldings();
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('删除失败，请稍后重试', 'error');
    }
}

// ========== 涨跌提醒 ==========

async function loadAlerts() {
    try {
        const response = await fetch(API.alerts);
        const result = await response.json();

        if (result.success) {
            renderAlertsTable(result.data);
        }
    } catch (error) {
        console.error('加载提醒失败:', error);
    }
}

function renderAlertsTable(alerts) {
    const tbody = document.getElementById('alerts-table');
    const alertList = Object.values(alerts);

    if (alertList.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" class="empty-msg">暂无提醒设置</td></tr>';
        return;
    }

    tbody.innerHTML = alertList.map(alert => `
        <tr>
            <td>
                <strong>${alert.code}</strong>
                <br><small style="color:#888">${alert.name}</small>
            </td>
            <td class="${alert.up_threshold > 0 ? 'up' : ''}">${alert.up_threshold > 0 ? '+' + alert.up_threshold + '%' : '-'}</td>
            <td class="${alert.down_threshold > 0 ? 'down' : ''}">${alert.down_threshold > 0 ? '-' + alert.down_threshold + '%' : '-'}</td>
            <td>${alert.enabled ? '<span style="color:#00cc88">已启用</span>' : '<span style="color:#888">已禁用</span>'}</td>
            <td>
                <button class="btn-delete btn-small" onclick="deleteAlert('${alert.code}')">删除</button>
            </td>
        </tr>
    `).join('');
}

async function saveAlert() {
    const code = document.getElementById('alert-code').value.trim();
    const upThreshold = parseFloat(document.getElementById('alert-up').value) || 0;
    const downThreshold = parseFloat(document.getElementById('alert-down').value) || 0;

    if (!code || !/^\d{6}$/.test(code)) {
        showToast('请输入正确的6位基金代码', 'error');
        return;
    }

    if (upThreshold <= 0 && downThreshold <= 0) {
        showToast('请至少设置一个提醒阈值', 'error');
        return;
    }

    try {
        const response = await fetch(`${API.alerts}/${code}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ up_threshold: upThreshold, down_threshold: downThreshold })
        });
        const result = await response.json();

        if (result.success) {
            showToast('提醒设置成功', 'success');
            hideModal('alert-modal');
            document.getElementById('alert-code').value = '';
            document.getElementById('alert-up').value = '';
            document.getElementById('alert-down').value = '';
            loadAlerts();
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('设置失败，请稍后重试', 'error');
    }
}

async function deleteAlert(code) {
    if (!confirm('确定要删除该提醒吗？')) return;

    try {
        const response = await fetch(`${API.alerts}/${code}`, { method: 'DELETE' });
        const result = await response.json();

        if (result.success) {
            showToast(result.message, 'success');
            loadAlerts();
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('删除失败，请稍后重试', 'error');
    }
}

function startAlertCheck() {
    // 每30秒检查一次提醒
    alertCheckTimer = setInterval(async () => {
        try {
            const response = await fetch(API.checkAlerts);
            const result = await response.json();

            if (result.success && result.data.length > 0) {
                result.data.forEach(alert => {
                    showNotification(alert.message, alert.type);
                });
            }
        } catch (error) {
            console.error('检查提醒失败:', error);
        }
    }, 30000);
}

function showNotification(message, type) {
    // 先显示Toast
    showToast(message, type === 'up' ? 'success' : 'error');

    // 如果浏览器支持通知
    if ('Notification' in window && Notification.permission === 'granted') {
        new Notification('养基助手提醒', { body: message });
    } else if ('Notification' in window && Notification.permission !== 'denied') {
        Notification.requestPermission();
    }
}

// ========== 工具函数 ==========

function formatMoney(value) {
    if (value === null || value === undefined) return '--';
    const absValue = Math.abs(value);
    const sign = value >= 0 ? '' : '-';
    if (absValue >= 10000) {
        return sign + (absValue / 10000).toFixed(2) + '万';
    }
    return sign + absValue.toFixed(2);
}

function formatPercent(value) {
    if (value === null || value === undefined) return '--';
    const sign = value >= 0 ? '+' : '';
    return sign + value.toFixed(2) + '%';
}

function updateTime() {
    const now = new Date();
    const timeStr = now.toLocaleTimeString('zh-CN', { hour12: false });
    document.getElementById('update-time').textContent = `更新时间: ${timeStr}`;
}

function startAutoRefresh() {
    if (autoRefreshTimer) return;
    autoRefreshTimer = setInterval(() => {
        refreshEstimates();
        loadHoldings();
    }, 60000);
    showToast('已开启自动刷新', 'success');
}

function stopAutoRefresh() {
    if (autoRefreshTimer) {
        clearInterval(autoRefreshTimer);
        autoRefreshTimer = null;
        showToast('已关闭自动刷新', 'success');
    }
}

function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = `toast show ${type}`;

    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

// ========== OCR 截图识别 ==========

let ocrHoldings = []; // 临时存储识别结果

function initOCR() {
    const uploadArea = document.getElementById('ocr-upload-area');
    const fileInput = document.getElementById('ocr-file');

    // 点击上传
    uploadArea.addEventListener('click', () => fileInput.click());

    // 文件选择
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            uploadAndRecognize(e.target.files[0]);
        }
    });

    // 拖拽上传
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });

    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('dragover');
    });

    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        if (e.dataTransfer.files.length > 0) {
            uploadAndRecognize(e.dataTransfer.files[0]);
        }
    });

    // 确认导入
    document.getElementById('ocr-confirm-btn').addEventListener('click', confirmOCRImport);
}

async function uploadAndRecognize(file) {
    const uploadArea = document.getElementById('ocr-upload-area');
    const loadingDiv = document.getElementById('ocr-loading');
    const resultDiv = document.getElementById('ocr-result');
    const confirmBtn = document.getElementById('ocr-confirm-btn');

    // 显示加载状态
    uploadArea.style.display = 'none';
    loadingDiv.style.display = 'block';
    resultDiv.style.display = 'none';
    confirmBtn.style.display = 'none';

    // 构建表单数据
    const formData = new FormData();
    formData.append('image', file);

    try {
        const response = await fetch('/api/ocr', {
            method: 'POST',
            body: formData
        });
        const result = await response.json();

        loadingDiv.style.display = 'none';

        if (result.success && result.data.holdings.length > 0) {
            ocrHoldings = result.data.holdings;
            renderOCRResult(ocrHoldings);
            resultDiv.style.display = 'block';
            confirmBtn.style.display = 'block';
        } else {
            uploadArea.style.display = 'block';
            showToast(result.message || '未能识别出持仓信息', 'error');
        }
    } catch (error) {
        loadingDiv.style.display = 'none';
        uploadArea.style.display = 'block';
        showToast('识别失败，请稍后重试', 'error');
    }
}

function renderOCRResult(holdings) {
    const container = document.getElementById('ocr-holdings');

    container.innerHTML = holdings.map((h, index) => `
        <div class="ocr-holding-item" data-index="${index}">
            <div class="info">
                <span class="code">${h.code}</span>
                <span class="name">${h.name || '未知基金'}</span>
            </div>
            <input type="number" value="${h.amount || 0}" placeholder="金额"
                   onchange="updateOCRHolding(${index}, 'amount', this.value)">
            <span style="color:#888">元</span>
            <button class="remove-btn" onclick="removeOCRHolding(${index})">✕</button>
        </div>
    `).join('');
}

function updateOCRHolding(index, field, value) {
    if (ocrHoldings[index]) {
        ocrHoldings[index][field] = parseFloat(value) || 0;
    }
}

function removeOCRHolding(index) {
    ocrHoldings.splice(index, 1);
    renderOCRResult(ocrHoldings);

    if (ocrHoldings.length === 0) {
        document.getElementById('ocr-result').style.display = 'none';
        document.getElementById('ocr-confirm-btn').style.display = 'none';
        document.getElementById('ocr-upload-area').style.display = 'block';
    }
}

async function confirmOCRImport() {
    if (ocrHoldings.length === 0) {
        showToast('没有可导入的持仓', 'error');
        return;
    }

    try {
        const response = await fetch('/api/ocr/confirm', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ holdings: ocrHoldings })
        });
        const result = await response.json();

        if (result.success) {
            showToast(result.message, 'success');
            hideModal('ocr-modal');
            // 重置状态
            ocrHoldings = [];
            document.getElementById('ocr-upload-area').style.display = 'block';
            document.getElementById('ocr-loading').style.display = 'none';
            document.getElementById('ocr-result').style.display = 'none';
            document.getElementById('ocr-confirm-btn').style.display = 'none';
            document.getElementById('ocr-file').value = '';
            // 刷新持仓列表
            loadHoldings();
        } else {
            showToast(result.message, 'error');
        }
    } catch (error) {
        showToast('导入失败，请稍后重试', 'error');
    }
}