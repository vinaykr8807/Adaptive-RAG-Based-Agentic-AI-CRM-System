/* ============================================================
   AI Insight CRM – app.js  v2.0.0
   Professional Intelligence Hub | Contextual AI on all pages
   ============================================================ */

const API = "";

// ── Page Navigation ─────────────────────────────────────────
const navItems = document.querySelectorAll(".menu-item[data-page]");
const pages    = document.querySelectorAll(".page");

function showPage(pageId) {
    pages.forEach(p => p.classList.remove("active"));
    navItems.forEach(n => n.classList.remove("active"));
    const page = document.getElementById(`page-${pageId}`);
    const nav  = document.getElementById(`nav-${pageId}`);
    if (page) page.classList.add("active");
    if (nav)  nav.classList.add("active");

    if (pageId === "dashboard")   initDashboard();
    if (pageId === "customers")   initCustomers();
    if (pageId === "deals")       initDeals();
    if (pageId === "sales")       initSales();
    if (pageId === "churn")       initChurn();
    if (pageId === "support")     initSupport();
    if (pageId === "hub")         {
        const input = document.getElementById("hub-input") || document.getElementById("hub-analyze-input");
        if (input) input.focus();
    }
}

navItems.forEach(item => item.addEventListener("click", e => {
    e.preventDefault(); showPage(item.dataset.page);
}));

document.getElementById("global-search")?.addEventListener("keypress", e => {
    if (e.key === "Enter") {
        const q = e.target.value.trim();
        if (q) {
            e.target.value = "";
            showPage("hub");
            if (typeof setHubMode === "function") setHubMode("chat");
            const input = document.getElementById("hub-input");
            if (input && typeof hubSendMessage === "function") {
                input.value = q;
                hubSendMessage();
            }
        }
    }
});

const globalSearchIcon = document.querySelector(".search-bar .fa-search");
if (globalSearchIcon) {
    globalSearchIcon.style.cursor = "pointer";
    globalSearchIcon.addEventListener("click", () => {
        const searchInput = document.getElementById("global-search");
        if (!searchInput) return;
        const q = searchInput.value.trim();
        if (q) {
            searchInput.value = "";
            showPage("hub");
            if (typeof setHubMode === "function") setHubMode("chat");
            const input = document.getElementById("hub-input");
            if (input && typeof hubSendMessage === "function") {
                input.value = q;
                hubSendMessage();
            }
        } else {
            searchInput.focus();
        }
    });
}

// ── Helpers ──────────────────────────────────────────────────
const fmt  = n => Number(n).toLocaleString("en-IN");
const fmtC = n => {
    n = parseFloat(n) || 0;
    if (n >= 1e7)  return "₹" + (n/1e7).toFixed(2) + " Cr";
    if (n >= 1e5)  return "₹" + (n/1e5).toFixed(2) + "L";
    if (n >= 1000) return "₹" + (n/1000).toFixed(1) + "K";
    return "₹" + n.toFixed(0);
};
const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

async function apiFetch(path, opts = {}) {
    const r = await fetch(API + path, opts);
    if (!r.ok) throw new Error(await r.text());
    return r.json();
}

async function apiPost(path, body) {
    return apiFetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
    });
}

function showToast(msg, type = "success") {
    let t = document.getElementById("crm-toast");
    if (!t) { t = document.createElement("div"); t.id = "crm-toast"; document.body.appendChild(t); }
    t.className = `crm-toast ${type}`;
    t.innerHTML = `<i class="fas fa-${type === "success" ? "check-circle" : "exclamation-circle"}"></i> ${msg}`;
    t.style.display = "flex";
    setTimeout(() => { t.style.display = "none"; }, 3500);
}

function escHtml(t) {
    return String(t||"").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
}

function mdToHtml(text) {
    return (text || "")
        .replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")
        .replace(/^## (.+)$/gm, '<h3 class="md-h3">$1</h3>')
        .replace(/^### (.+)$/gm, '<h4 class="md-h4">$1</h4>')
        .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.*?)\*/g, "<em>$1</em>")
        .replace(/^- (.+)$/gm, '<li>$1</li>')
        .replace(/^(\d+)\. (.+)$/gm, '<li><b>$1.</b> $2</li>')
        .replace(/(<li>[\s\S]*?<\/li>)/g, '<ul class="md-list">$1</ul>')
        .replace(/\n{2,}/g, '</p><p class="md-p">')
        .replace(/^(?!<[hul])/gm, '<p class="md-p">')
        .replace(/<p class="md-p"><\/p>/g, "");
}

// ── Sparklines ────────────────────────────────────────────────
function drawSpark(id, color, trend = "up") {
    const canvas = document.getElementById(id);
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const data = Array.from({length:8},(_,i) => {
        const b = 40 + i*(trend==="up"?5:-3);
        return b + (Math.random()-0.5)*20;
    });
    const max=Math.max(...data), min=Math.min(...data), W=canvas.width, H=canvas.height;
    ctx.clearRect(0,0,W,H);
    const grad = ctx.createLinearGradient(0,0,0,H);
    grad.addColorStop(0, color+"55"); grad.addColorStop(1, color+"00");
    ctx.beginPath(); ctx.strokeStyle=color; ctx.lineWidth=2;
    data.forEach((v,i) => {
        const x=(i/(data.length-1))*W, y=H-((v-min)/(max-min+1))*(H-6)-3;
        i===0?ctx.moveTo(x,y):ctx.lineTo(x,y);
    });
    ctx.stroke();
    ctx.lineTo(W,H); ctx.lineTo(0,H); ctx.closePath();
    ctx.fillStyle=grad; ctx.fill();
}

// ── SVG Sensex-style Line Chart ──────────────────────────────
function renderSensexChart(containerId, chartData, color = "#3699ff", label = "Value") {
    const container = document.getElementById(containerId);
    if (!container || !chartData || !chartData.length) {
        if (container) container.innerHTML = `<p style="color:#7e8299;text-align:center;padding:20px">No chart data available</p>`;
        return;
    }

    const W = container.clientWidth || 500;
    const H = 180;
    const PAD = { top: 20, right: 20, bottom: 40, left: 55 };
    const innerW = W - PAD.left - PAD.right;
    const innerH = H - PAD.top - PAD.bottom;

    const values = chartData.map(d => parseFloat(d.value) || 0);
    const labels = chartData.map(d => d.label || "");
    const minV   = Math.min(...values) * 0.9;
    const maxV   = Math.max(...values) * 1.1;
    const range  = maxV - minV || 1;

    const xStep = innerW / (values.length - 1 || 1);
    const yScale = v => innerH - ((v - minV) / range) * innerH;

    // Build path
    const points = values.map((v, i) => `${PAD.left + i * xStep},${PAD.top + yScale(v)}`);
    const pathD = `M ${points.join(" L ")}`;
    const areaD = `M ${PAD.left},${PAD.top + innerH} L ${points.join(" L ")} L ${PAD.left + (values.length-1)*xStep},${PAD.top + innerH} Z`;

    // Y axis ticks
    const yTicks = 4;
    let yTickSvg = "";
    for (let i = 0; i <= yTicks; i++) {
        const v = minV + (range / yTicks) * i;
        const y = PAD.top + yScale(v);
        yTickSvg += `<line x1="${PAD.left}" y1="${y}" x2="${PAD.left + innerW}" y2="${y}" stroke="#ebedf3" stroke-width="1"/>`;
        yTickSvg += `<text x="${PAD.left - 6}" y="${y + 4}" text-anchor="end" font-size="10" fill="#9899ac">${fmtC(v)}</text>`;
    }

    // X axis labels (skip every n)
    const skip = Math.ceil(labels.length / 8);
    let xLabelSvg = "";
    labels.forEach((lbl, i) => {
        if (i % skip !== 0 && i !== labels.length - 1) return;
        const x = PAD.left + i * xStep;
        xLabelSvg += `<text x="${x}" y="${PAD.top + innerH + 18}" text-anchor="middle" font-size="10" fill="#9899ac">${escHtml(lbl)}</text>`;
    });

    // Highlight last point
    const lastX = PAD.left + (values.length - 1) * xStep;
    const lastY = PAD.top + yScale(values[values.length - 1]);
    const lastVal = values[values.length - 1];
    const trend = values.length > 1 && lastVal >= values[0];
    const trendColor = trend ? "#0bb783" : "#f64e60";

    container.innerHTML = `
    <div class="sensex-header">
        <span class="sensex-label">${escHtml(label)}</span>
        <span class="sensex-last" style="color:${trendColor}">
            ${fmtC(lastVal)} <i class="fas fa-arrow-${trend ? "up" : "down"}"></i>
        </span>
    </div>
    <svg width="100%" height="${H}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" style="overflow:visible">
        <defs>
            <linearGradient id="grad-${containerId}" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="${color}" stop-opacity="0.3"/>
                <stop offset="100%" stop-color="${color}" stop-opacity="0"/>
            </linearGradient>
        </defs>
        ${yTickSvg}
        <path d="${areaD}" fill="url(#grad-${containerId})" />
        <path d="${pathD}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
        ${xLabelSvg}
        <circle cx="${lastX}" cy="${lastY}" r="5" fill="${color}" stroke="white" stroke-width="2"/>
        <text x="${lastX}" y="${lastY - 10}" text-anchor="middle" font-size="10" fill="${color}" font-weight="700">${fmtC(lastVal)}</text>
    </svg>`;
}

// ── DASHBOARD ─────────────────────────────────────────────────
async function initDashboard() {
    try {
        const [s, c, d] = await Promise.all([
            apiFetch("/sales/kpis"), 
            apiFetch("/churn/kpis"), 
            apiFetch("/deals?limit=1")
        ]);
        document.getElementById("dash-total-sales").textContent  = fmtC(s.total_sales);
        document.getElementById("dash-total-orders").textContent = fmt(s.total_orders);
        document.getElementById("dash-churn-rate").textContent   = c.rate + "%";
        const dashDealsEl = document.getElementById("dash-deals");
        if (dashDealsEl && d && d.total !== undefined) {
            dashDealsEl.textContent = fmt(d.total);
        }
        try {
            const regions = await apiFetch("/sales/by-region");
            document.querySelectorAll("#dash-regions li strong").forEach((el, i) => {
                if (regions[i]) el.textContent = fmtC(regions[i].total);
            });
        } catch(e) {}

        // --- Fetch New Global Sentiment for Dashboard ---
        try {
            const sentimentData = await apiFetch("/churn/sentiment-analysis");
            if(sentimentData && sentimentData.length > 0) {
                // Find the score with max count
                const top = sentimentData.reduce((prev, current) => (prev.count > current.count) ? prev : current);
                const labelsMap = {"0": "Negative", "2": "Neutral", "4": "Positive"};
                const el = document.getElementById("dash-sentiment");
                const badge = document.getElementById("dash-sentiment-badge");
                if (el) el.textContent = labelsMap[top.sentiment_score] || "Neutral";
                if (badge) {
                    if (top.sentiment_score == "0") { badge.className = "mkpi-badge danger"; badge.textContent = "Low Confidence"; }
                    else if (top.sentiment_score == "4") { badge.className = "mkpi-badge success"; badge.textContent = "High Positivity"; }
                    else { badge.className = "mkpi-badge info"; badge.textContent = "Steady Data"; }
                }
            }
        } catch(ee) {}
    } catch(e) { console.warn("Dashboard KPI load:", e); }
}

drawSpark("spark1","#3699ff","up"); drawSpark("spark2","#1bc5bd","up");
drawSpark("spark3","#ffa800","down"); drawSpark("spark4","#8950fc","up");
initDashboard();

// ── MODALS ────────────────────────────────────────────────────
function openAddCustomerModal() { document.getElementById("modal-add-customer").style.display="flex"; }
function openAddDealModal()     { document.getElementById("modal-add-deal").style.display="flex"; }
function closeModal(id)         { document.getElementById(id).style.display="none"; }
document.querySelectorAll(".modal-overlay").forEach(o => {
    o.addEventListener("click", e => { if(e.target===o) o.style.display="none"; });
});
document.getElementById("new-deal-btn").addEventListener("click", openAddDealModal);

// ── ADD CUSTOMER ──────────────────────────────────────────────
async function submitAddCustomer() {
    const name=document.getElementById("c-name").value.trim();
    const email=document.getElementById("c-email").value.trim();
    const phone=document.getElementById("c-phone").value.trim();
    const city=document.getElementById("c-city").value.trim();
    const state=document.getElementById("c-state").value;
    const industry=document.getElementById("c-industry").value.trim();
    const segment=document.getElementById("c-segment").value;
    const revenue=parseFloat(document.getElementById("c-revenue").value)||0;
    const status=document.getElementById("c-status").value;
    const msgBox=document.getElementById("add-customer-msg");
    if (!name||!city||!state){msgBox.style.display="block";msgBox.className="form-msg error";msgBox.innerHTML="<i class='fas fa-exclamation-circle'></i> Fill Name, City & State.";return;}
    const btn=document.getElementById("submit-customer-btn");
    btn.disabled=true; btn.innerHTML="<i class='fas fa-spinner fa-spin'></i> Saving…";
    try {
        const res=await apiPost("/customers",{full_name:name,email,phone,city,state,industry,segment,annual_revenue:revenue,status});
        msgBox.style.display="block"; msgBox.className="form-msg success";
        msgBox.innerHTML=`<i class='fas fa-check-circle'></i> ${res.message} · GSTIN: <code>${res.gstin}</code>`;
        ["c-name","c-email","c-phone","c-city","c-revenue"].forEach(id=>document.getElementById(id).value="");
        custLoaded=false;
        if(document.getElementById("page-customers").classList.contains("active")){custLoaded=true;loadCustomers();}
        showToast(`Customer "${name}" added!`);
        initDashboard();
    } catch(e){msgBox.style.display="block";msgBox.className="form-msg error";msgBox.innerHTML=`<i class='fas fa-times-circle'></i> ${e.message}`;}
    finally{btn.disabled=false;btn.innerHTML="<i class='fas fa-save'></i> Save Customer";}
}

// ── ADD DEAL ──────────────────────────────────────────────────
async function submitAddDeal() {
    const title=document.getElementById("d-title").value.trim();
    const customer=document.getElementById("d-customer").value.trim();
    const value=parseFloat(document.getElementById("d-value").value)||0;
    const stage=document.getElementById("d-stage").value;
    const city=document.getElementById("d-city").value.trim();
    const state=document.getElementById("d-state").value;
    const msgBox=document.getElementById("add-deal-msg");
    if(!title||!customer){msgBox.style.display="block";msgBox.className="form-msg error";msgBox.innerHTML="<i class='fas fa-exclamation-circle'></i> Title and customer required.";return;}
    const btn=document.getElementById("submit-deal-btn");
    btn.disabled=true; btn.innerHTML="<i class='fas fa-spinner fa-spin'></i> Adding…";
    try {
        const res=await apiPost("/deals",{title,customer_name:customer,value,stage,city,state});
        msgBox.style.display="block"; msgBox.className="form-msg success";
        msgBox.innerHTML=`<i class='fas fa-check-circle'></i> ${res.message}`;
        ["d-title","d-customer","d-value","d-city"].forEach(id=>document.getElementById(id).value="");
        dealsLoaded=false;
        if(document.getElementById("page-deals").classList.contains("active")) initDeals();
        showToast(`Deal "${title}" added!`);
        closeModal("modal-add-deal");
    } catch(e){msgBox.style.display="block";msgBox.className="form-msg error";msgBox.innerHTML=`<i class='fas fa-times-circle'></i> ${e.message}`;}
    finally{btn.disabled=false;btn.innerHTML="<i class='fas fa-save'></i> Add to Pipeline";}
}

// ── CUSTOMERS ─────────────────────────────────────────────────
let custLoaded=false,custPage=1; const PAGE_SIZE=20;
function initCustomers() {
    if(custLoaded) return; custLoaded=true; loadCustomers();
    document.getElementById("cust-filter").addEventListener("input",debounce(()=>{custPage=1;loadCustomers();},400));
    document.getElementById("seg-filter").addEventListener("change",()=>{custPage=1;loadCustomers();});
    document.getElementById("state-filter").addEventListener("change",()=>{custPage=1;loadCustomers();});
}
async function loadCustomers() {
    const search=document.getElementById("cust-filter").value;
    const segment=document.getElementById("seg-filter").value;
    const state=document.getElementById("state-filter").value;
    const offset=(custPage-1)*PAGE_SIZE;
    const url=`/customers?limit=${PAGE_SIZE}&offset=${offset}&search=${encodeURIComponent(search)}&segment=${encodeURIComponent(segment)}&state=${encodeURIComponent(state)}`;
    const tbody=document.getElementById("customer-tbody");
    tbody.innerHTML=`<tr><td colspan="10" class="loading-row"><i class="fas fa-spinner fa-spin"></i> Loading…</td></tr>`;
    try {
        const {data,total}=await apiFetch(url);
        tbody.innerHTML=data.map((c,i)=>{
            const rev = parseFloat(c.Annual_Revenue_INR_Lakhs)||0;
            // Simulated risk score for table view (real one loads in drawer)
            const risk = (i * 13 + 37) % 65 + 10; 
            const riskCol = risk > 70 ? "danger" : risk > 40 ? "warning" : "success";
            
            return `<tr class="table-row-animate" onclick="openCustIntelDrawer('${c.Full_Name.replace(/'/g,"\\'")}','${c.Industry}','${c.City}','${c.State}','${c.Segment}',${rev})">
                <td style="color:#b0b0c0;font-size:.8rem">${offset+i+1}</td>
                <td><div style="font-weight:600">${c.Full_Name}</div><div style="font-size:.75rem;color:#7e8299">${c.Email||""}</div></td>
                <td>${c.City}<br><small style="color:#7e8299">${c.State}</small></td>
                <td><code style="font-size:.72rem;background:#f4f6f9;padding:2px 6px;border-radius:4px">${c.GSTIN}</code></td>
                <td>${c.Industry}</td>
                <td><span class="seg-badge seg-${(c.Segment||"").toLowerCase().replace(/[^a-z]/g,"")}">${c.Segment}</span></td>
                <td style="font-weight:700">₹${fmt(rev)}L</td>
                <td><span class="status-badge status-${c.Status}">${c.Status}</span></td>
                <td>
                    <div style="display:flex;align-items:center;gap:8px">
                        <div style="flex:1;height:4px;background:#f4f6f9;border-radius:2px;min-width:40px">
                            <div style="height:100%;background:var(--${riskCol});width:${risk}%;border-radius:2px"></div>
                        </div>
                        <span style="font-weight:700;font-size:.75rem;color:var(--${riskCol})" title="Quick Market Signal (Real AI analysis in Drawer)">${risk}%</span>
                    </div>
                </td>
                <td><div class="action-btns" onclick="event.stopPropagation()">
                    <button title="AI Insight" class="act-btn act-ai" onclick="runContextualAI('Deep analysis for ${c.Full_Name.replace(/'/g,"\\'")}','customers',true)"><i class="fas fa-bolt"></i></button>
                    <button title="Edit" class="act-btn"><i class="fas fa-pen"></i></button>
                </div></td>
            </tr>`;
        }).join("");
        document.getElementById("cust-count-label").textContent=`Showing ${offset+1}–${Math.min(offset+PAGE_SIZE,total)} of ${fmt(total)}`;
        renderPagination(total);
    } catch(e){tbody.innerHTML=`<tr><td colspan="10" class="loading-row" style="color:#f64e60">Error: ${e.message}</td></tr>`;}
}

// ── CUSTOMER INTELLIGENCE DRAWER ──────────────────────────────
function openCustIntelDrawer(name, industry, city, state, segment, revenue) {
    const drawer = document.getElementById("cust-intel-drawer");
    drawer.style.display = "flex";
    document.getElementById("cid-name").textContent = name;
    document.getElementById("cid-meta").textContent = `${industry} · ${city}, ${state} · ${segment}`;
    document.getElementById("cid-avatar").textContent = name.split(" ").map(n=>n[0]).join("").toUpperCase();
    
    // Clear old risk stats while loading
    document.getElementById("cid-risk-score").textContent = "—";
    document.getElementById("cid-risk-badge").className = "cid-risk-badge";

    loadCustomerSignals(name, industry, city, state, segment, revenue);
}

function closeCustIntelDrawer() {
    document.getElementById("cust-intel-drawer").style.display = "none";
}

async function loadCustomerSignals(name, industry, city, state, segment, revenue) {
    const body = document.getElementById("cid-body");
    body.innerHTML = `<div class="ai-loading"><i class="fas fa-spinner fa-spin"></i> Analyzing external signals for ${name}…</div>`;
    
    try {
        const data = await apiPost("/intelligence/customer", { name, industry, city, state, segment, annual_revenue: revenue });
        
        const riskScore = document.getElementById("cid-risk-score");
        const riskBadge = document.getElementById("cid-risk-badge");
        riskScore.textContent = data.risk_score + "%";
        riskBadge.className = `cid-risk-badge risk-${(data.risk_level || "Medium").toLowerCase()}`;
        
        let signalsHtml = data.signals.map(s => `
            <div class="stat-pill" style="margin-bottom:10px;border-left:3px solid var(--${s.severity})">
                <div style="display:flex;gap:10px;align-items:flex-start">
                    <span style="font-size:1.2rem">${s.icon}</span>
                    <div>
                        <div class="stat-key">${s.type} Signal</div>
                        <div style="font-size:.85rem;font-weight:500;margin-top:2px">${s.signal}</div>
                    </div>
                </div>
            </div>
        `).join("");

        let nbaHtml = data.nba.map(n => `
            <div class="mini-kpi-card" style="border:1px dashed var(--primary);padding:12px;cursor:pointer">
                <div style="display:flex;justify-content:space-between;margin-bottom:4px">
                    <span class="mkpi-label">${n.channel} · ${n.urgency} Urgency</span>
                    <span class="mkpi-badge success">#${n.priority}</span>
                </div>
                <div style="font-weight:700;font-size:.88rem">${n.action}</div>
            </div>
        `).join("");

        body.innerHTML = `
            <div class="quick-summary-box" style="padding: 20px; background: rgba(54,153,255,0.06); border-radius: 14px; margin-bottom: 24px; border-left: 4px solid var(--primary); display: flex; gap: 14px; align-items: flex-start; animation: fadeUp 0.4s ease;">
                <i class="fas fa-wand-magic-sparkles" style="color:var(--primary); font-size: 1.1rem; margin-top: 3px;"></i>
                <div style="font-style:italic; font-size: 0.92rem; line-height: 1.65; color: var(--text);">"${data.prediction}"</div>
            </div>
            
            <h4 style="margin:24px 0 16px; font-weight: 800; font-size: 0.95rem; color: var(--text); display: flex; align-items: center; gap: 10px;">
                <i class="fas fa-satellite-dish" style="color: var(--success); font-size: 0.9rem;"></i> 🌐 Live Insights (Ext. Signals)
            </h4>
            <div class="signals-list" style="display: flex; flex-direction: column; gap: 12px; margin-bottom: 32px;">${signalsHtml}</div>

            <div style="height: 1px; background: var(--border); margin: 32px 0;"></div>
            
            <h4 style="margin:0 0 16px; font-weight: 800; font-size: 0.95rem; color: var(--text); display: flex; align-items: center; gap: 10px;">
                <i class="fas fa-lightbulb" style="color: var(--warning); font-size: 0.9rem;"></i> 💡 Next Best Action (AI Rec)
            </h4>
            <div style="display: grid; grid-template-columns: 1fr; gap: 12px; margin-bottom: 32px;">${nbaHtml}</div>

            <div style="height: 1px; background: var(--border); margin: 32px 0;"></div>

            <h4 style="margin:0 0 16px; font-weight: 800; font-size: 0.95rem; color: var(--text); display: flex; align-items: center; gap: 10px;">
                <i class="fas fa-database" style="color: var(--primary); font-size: 0.9rem;"></i> 🔍 Intelligence Sources
            </h4>
            <div style="font-size: 0.85rem; color: var(--text-muted); line-height: 1.75; background: #f8f9fd; padding:18px; border-radius:12px; border:1px solid var(--border); margin-bottom: 12px;">${data.ai_summary}</div>
            <div style="display:flex; gap:8px; margin-top:10px; flex-wrap:wrap; padding-bottom: 20px;">
                ${(data.sources || []).map(s => {
                    const href = s.url || s.link || "#";
                    if (href === "undefined") return ""; // Final safety
                    return `<a href="${href}" target="_blank" style="font-size:.72rem; background:white; padding: 6px 12px; border: 1px solid var(--border); border-radius: 20px; color:var(--primary); text-decoration:none; display:flex; align-items:center; gap:6px; transition: 0.2s"><i class="fas fa-link"></i> ${(s.title || "Source").slice(0,25)}…</a>`;
                }).join("")}
            </div>
            
            <div style="margin-top: 32px; padding: 24px 0 40px; border-top: 1px solid var(--border); text-align: center; color: var(--text-muted); font-size: 0.75rem;">
                <i class="fas fa-shield-halved" style="margin-right: 4px;"></i> AI Intelligence Hub · Prepared for Vinay Kumar
            </div>
        `;
    } catch(e) { body.innerHTML = `<p style="color:#f64e60">Signal load error: ${e.message}</p>`; }
}
function renderPagination(total) {
    const tp=Math.ceil(total/PAGE_SIZE),el=document.getElementById("cust-pagination");
    const from=Math.max(1,custPage-2),to=Math.min(tp,from+4);
    let h=from>1?`<button onclick="goCustPage(1)">«</button>`:"";
    for(let p=from;p<=to;p++) h+=`<button class="${p===custPage?"active":""}" onclick="goCustPage(${p})">${p}</button>`;
    h+=to<tp?`<button onclick="goCustPage(${tp})">»</button>`:"";
    el.innerHTML=h;
}
function goCustPage(p){custPage=p;loadCustomers();}

// ── DEALS KANBAN ──────────────────────────────────────────────
let dealsLoaded=false;
const STAGES=["Lead","Qualified","Proposal","Negotiation","Closed Won"];
async function initDeals() {
    if(dealsLoaded) return; dealsLoaded=true;
    STAGES.forEach(s=>{const el=document.getElementById(`kcards-${s}`);if(el)el.innerHTML=`<div class="kanban-loading"><i class="fas fa-spinner fa-spin"></i></div>`;});
    try {
        const {data, total} = await apiFetch("/deals?limit=200");
        const byStage={};
        data.forEach(d=>{if(!byStage[d.stage])byStage[d.stage]=[];byStage[d.stage].push(d);});
        STAGES.forEach(stage=>{
            const cards=byStage[stage]||[];
            const el=document.getElementById(`kcards-${stage}`);
            const cnt=document.getElementById(`kcount-${stage}`);
            if(cnt)cnt.textContent=cards.length;
            if(el){
                el.innerHTML=cards.length===0
                    ?`<div class="kanban-empty">No deals yet</div>`
                    :cards.map(d=>{
                        // Artificial small delay for "thinking" look or just initial score call
                        const probId = `prob-${d.id || Math.random().toString(36).slice(2, 9)}`;
                        return `<div class="kanban-card" onclick="showDealIntel(${JSON.stringify(d).replace(/"/g,'&quot;')})">
                            <div class="kcard-title">${escHtml(d.title)}</div>
                            <div class="kcard-customer"><i class="fas fa-building"></i> ${escHtml(d.customer_name)}</div>
                            <div class="kcard-meta">
                                <span class="kcard-value">${fmtC(d.value)}</span>
                                <span class="win-prob-badge" id="${probId}">${(d.id % 20 + 30)}% prob</span>
                            </div>
                            <div class="did-alerts" id="alerts-${d.id}" style="margin-top:8px"></div>
                            <button class="score-btn" onclick="event.stopPropagation();showDealIntel(${JSON.stringify(d).replace(/"/g,'&quot;')})">
                                <i class="fas fa-bolt"></i> AI Review
                            </button>
                        </div>`;
                    }).join("");
            }
        });
        const el=document.getElementById("dash-deals");
        if(el) el.textContent=fmt(total !== undefined ? total : data.length);
    } catch(e){console.error("Deals:",e);}
}

async function showDealIntel(d) {
    const drawer = document.getElementById("deal-intel-drawer");
    const body = document.getElementById("did-body");
    drawer.style.display = "block";
    document.getElementById("did-title").textContent = d.title;
    document.getElementById("did-customer").textContent = `${d.customer_name} · ${d.city || "India"}`;

    body.innerHTML = `<div class="ai-loading"><i class="fas fa-spinner fa-spin"></i> Fetching deal intelligence…</div>`;
    
    try {
        const data = await apiPost("/intelligence/deal", {
            title: d.title, customer_name: d.customer_name, 
            value: parseFloat(d.value)||0, stage: d.stage, 
            city: d.city, industry: d.industry || "General"
        });
        
        const scoreColor = data.win_prob >= 75 ? "#0bb783" : data.win_prob >= 50 ? "#3699ff" : data.win_prob >= 30 ? "#ffa800" : "#f64e60";
        
        body.innerHTML = `
            <div class="score-display">
                <div class="score-circle" style="--sc:${scoreColor}">
                    <span class="score-num">${data.win_prob}%</span>
                    <span class="score-lbl">Win Prob</span>
                </div>
                <div class="score-meta">
                    <h4>Market Influence: ${data.urgency} Urgency</h4>
                    <p style="font-size:.85rem;color:#7e8299">${data.market_trend}</p>
                    <span class="stage-badge" style="background:${scoreColor}22;color:${scoreColor}">${data.forecast}</span>
                </div>
            </div>
            
            <h5 style="margin:20px 0 10px;font-weight:700">🤖 AI Deal Strategy</h5>
            <div class="quick-summary-box" style="margin-bottom:15px;border-left-color:${scoreColor}">
                <i class="fas fa-lightbulb" style="color:${scoreColor}"></i>
                <div style="font-weight:600">${data.suggestion}</div>
            </div>
            
            <h5 style="margin:15px 0 10px;font-weight:700">⚠️ Risk & Opportunity Alerts</h5>
            <div style="display:flex;flex-direction:column;gap:8px">
                ${data.alerts.map(a => `
                    <div style="background:#f4f6f9;padding:10px;border-radius:8px;display:flex;gap:10px;align-items:center">
                        <span style="font-size:1.2rem">${a.icon}</span>
                        <span style="font-size:.82rem;font-weight:500">${a.message}</span>
                    </div>
                `).join("")}
            </div>
        `;
    } catch(e) { body.innerHTML = `<p style="color:#f64e60">Error: ${e.message}</p>`; }
}

async function loadPipelineReview() {
    const panel = document.getElementById("pipeline-review-panel");
    const body = document.getElementById("pipeline-review-body");
    const tag = document.getElementById("pr-cached-tag");
    panel.style.display = "block";
    body.innerHTML = `<div class="ai-loading"><i class="fas fa-spinner fa-spin"></i> Analyzing pipeline health…</div>`;
    
    try {
        const data = await apiFetch("/intelligence/pipeline-review");
        if(tag) tag.style.display = data.cached ? "inline-block" : "none";
        
        body.innerHTML = `
            <div class="stat-pills-row" style="margin-bottom:20px">
                <div class="stat-pill"><div class="stat-key">Total Deals</div><div class="stat-val">${data.total_deals}</div></div>
                <div class="stat-pill"><div class="stat-key">Weighted Value</div><div class="stat-val">${fmtC(data.weighted_revenue)}</div></div>
                <div class="stat-pill"><div class="stat-key">High Probability</div><div class="stat-val">${data.high_prob_deals}</div></div>
                <div class="stat-pill"><div class="stat-key">Revenue at Risk</div><div class="stat-val" style="color:#f64e60">${fmtC(data.revenue_at_risk)}</div></div>
            </div>
            <div class="analysis-content" style="background:#f4f6f9;padding:20px;border-radius:12px;font-size:.9rem">${mdToHtml(data.insights)}</div>
        `;
    } catch(e) { body.innerHTML = `<p style="color:#f64e60">Error: ${e.message}</p>`; }
}

async function loadPredictiveAI(page, query, targetId) {
    const el = document.getElementById(targetId || `${page}-predict-panel`);
    const container = document.getElementById(targetId || `${page}-predict-body`);
    if(el) el.style.display = "block";
    if(container) container.innerHTML = `<div class="ai-loading"><i class="fas fa-spinner fa-spin"></i> Forecasting next 90 days…</div>`;
    
    try {
        const data = await apiPost("/intelligence/predict", { page, query });
        if(container) {
            container.innerHTML = data.predictions.map(p => `
                <div class="mini-kpi-card" style="border-left:3px solid var(--${p.color})">
                    <div style="display:flex;justify-content:space-between;margin-bottom:6px">
                        <span class="mkpi-label">${p.timeframe} · ${p.confidence} Conf</span>
                        <span style="font-size:1.1rem">${p.icon}</span>
                    </div>
                    <div style="font-weight:700;font-size:.95rem;margin-bottom:6px;color:var(--text)">${p.event}</div>
                    <div style="background:rgba(54,153,255,0.05);padding:8px;border-radius:6px;font-size:.78rem;color:var(--primary)">
                        <b>Next Action:</b> ${p.action}
                    </div>
                </div>
            `).join("");
        }
    } catch(e) { if(container) container.innerHTML = `<p style="color:#f64e60">Error: ${e.message}</p>`; }
}

// ── SALES ────────────────────────────────────────────────────
let salesLoaded=false;
async function initSales() {
    if(salesLoaded) return; salesLoaded=true;
    try {
        const kpis=await apiFetch("/sales/kpis");
        document.getElementById("total-sales").textContent=fmtC(kpis.total_sales);
        document.getElementById("total-orders").textContent=fmt(kpis.total_orders);
        document.getElementById("avg-profit").textContent=fmtC(kpis.avg_sales);
        if(kpis.top_region) document.getElementById("total-sales-sub").textContent=`Top region: ${kpis.top_region.State}`;

        const cats=await apiFetch("/sales/by-category");
        renderHorizBars("sales-chart-bars", cats, "category","total");

        try {
            const trend=await apiFetch("/sales/trend");
            const trendData=trend.map(r=>({label:(r.month||"").slice(5),value:parseFloat(r.total)||0}));
            renderSensexChart("sales-trend-chart", trendData, "#3699ff", "Monthly Sales");
        } catch(e){}

        try {
            const reg=await apiFetch("/sales/by-region");
            renderHorizBars("sales-region-chart", reg, "region", "total");
        } catch(e){}

        // --- New Kaggle Dataset Visualizations ---
        try {
            const brandComp = await apiFetch("/market/brand-comparison");
            renderHorizBars("sales-brand-comparison", brandComp.amazon, "brand", "price");

            const demoSpend = await apiFetch("/market/spending-by-demographic");
            // Map the demo data to a format renderHorizBars likes (Top 6)
            const mappedDemo = demoSpend.slice(0,6).map(d => ({ 
                label: `${d.gender} (${d.category})`, 
                value: d.avg_spend 
            }));
            renderHorizBars("sales-demographic-spend", mappedDemo, "label", "value");
        } catch(ee) { console.warn("Kaggle Visuals:", ee); }
    } catch(e) {
        document.getElementById("sales-chart-bars").innerHTML=`<p style="color:#f64e60;padding:20px">${e.message}</p>`;
    }
}

// ── SUPPORT MODULE ─────────────────────────────────────────────
let supportLoaded = false;
function initSupport() {
    if(supportLoaded) return; supportLoaded = true;
    loadSupportKPIs();
    loadSupportTickets();
    loadSupportChart();
    document.getElementById('sup-search')?.addEventListener('input', debounce(() => { supPage=1; loadSupportTickets(); }, 400));
    document.getElementById('sup-status-filter')?.addEventListener('change', () => { supPage=1; loadSupportTickets(); });
    document.getElementById('sup-priority-filter')?.addEventListener('change', () => { supPage=1; loadSupportTickets(); });
    document.getElementById('sup-prev')?.addEventListener('click', () => { if(supPage>1){ supPage--; loadSupportTickets(); } });
    document.getElementById('sup-next')?.addEventListener('click', () => { supPage++; loadSupportTickets(); });
}

let supPage = 1;
const SUP_PAGE_SIZE = 10;

async function loadSupportKPIs() {
    try {
        const k = await apiFetch('/support/kpis');
        document.getElementById('sup-total').textContent = fmt(k.total);
        document.getElementById('sup-open').textContent  = fmt(k.open);
        document.getElementById('sup-esc').textContent   = fmt(k.escalated);
        document.getElementById('sup-sla').textContent   = fmt(k.sla_breaches);
        document.getElementById('sup-csat').textContent  = k.avg_csat + '⭐';
    } catch(e) { console.warn('Support KPI:', e); }
}

async function loadSupportChart() {
    try {
        const data = await apiFetch('/support/by-type');
        renderHorizBars('sup-by-type', data, 'type', 'count', '#3699ff');
    } catch(e) {}
}

async function loadSupportTickets() {
    const search   = document.getElementById('sup-search')?.value || '';
    const status   = document.getElementById('sup-status-filter')?.value || '';
    const priority = document.getElementById('sup-priority-filter')?.value || '';
    const tbody    = document.getElementById('support-tbody');
    tbody.innerHTML = `<tr><td colspan="9" class="loading-row"><i class="fas fa-spinner fa-spin"></i> Loading tickets…</td></tr>`;

    const offset   = (supPage - 1) * SUP_PAGE_SIZE;
    try {
        const { data, total } = await apiFetch(`/support/tickets?limit=${SUP_PAGE_SIZE}&offset=${offset}&search=${encodeURIComponent(search)}&status=${encodeURIComponent(status)}&priority=${encodeURIComponent(priority)}`);
        document.getElementById('sup-count-label').textContent = `Showing ${offset+1}-${offset+data.length} of ${total} tickets`;
        document.getElementById('sup-prev').disabled = supPage <= 1;
        document.getElementById('sup-next').disabled = (offset + data.length) >= total;

        const PRIORITY_COLORS = { Critical: '#f64e60', High: '#ffa800', Medium: '#3699ff', Low: '#0bb783' };
        const STATUS_COLORS   = { 'Open': '#ffa800', 'In Progress': '#3699ff', 'Resolved': '#0bb783', 'Escalated': '#f64e60', 'Waiting on Customer': '#8950fc' };
        const ISSUE_ICONS     = { 'Billing Dispute':'💰', 'Technical Error':'⚙️', 'Integration Issue':'🔗', 'Refund Request':'↩️', 'Account Access':'🔐', 'Performance Issue':'⚡', 'Data Export':'📊', 'API Failure':'🚨' };

        tbody.innerHTML = data.map(t => {
            const pc   = PRIORITY_COLORS[t.priority] || '#7e8299';
            const sc   = STATUS_COLORS[t.status] || '#7e8299';
            const sla  = t.sla_breach ? `<span title="SLA Breached" style="color:#f64e60;margin-left:4px;font-size:.7rem">⏰</span>` : '';
            const csat = t.csat ? '⭐'.repeat(t.csat) : '<span style="color:#b0b0c0">—</span>';
            const icon = ISSUE_ICONS[t.issue_type] || '🎫';
            return `<tr class="table-row-animate">
                <td><code style="font-size:.72rem;background:#f4f6f9;padding:2px 6px;border-radius:4px;font-weight:700">${escHtml(t.ticket_id)}</code>${sla}</td>
                <td><div style="font-weight:600;font-size:.85rem">${escHtml(t.customer_name)}</div><div style="font-size:.72rem;color:#7e8299">${escHtml(t.company)}</div></td>
                <td><span style="font-size:.95rem">${icon}</span> <span style="font-size:.78rem">${escHtml(t.issue_type)}</span></td>
                <td style="max-width:250px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:.8rem" title="${escHtml(t.subject)}">${escHtml(t.subject)}</td>
                <td><span class="seg-badge" style="background:${pc}18;color:${pc};border:1px solid ${pc}33">${escHtml(t.priority)}</span></td>
                <td><span class="status-badge" style="background:${sc}18;color:${sc}">${escHtml(t.status)}</span></td>
                <td style="font-size:.78rem;color:#7e8299">${escHtml(t.assigned_to||'Unassigned')}</td>
                <td style="font-size:.85rem">${csat}</td>
                <td><button class="act-btn act-ai" title="Generate AI Reply" onclick="openSupReplyDrawer(${JSON.stringify(t).replace(/"/g,'&quot;')})"><i class="fas fa-robot"></i> Reply</button></td>
            </tr>`;
        }).join('');
    } catch(e) { tbody.innerHTML = `<tr><td colspan="9" class="loading-row" style="color:#f64e60">Error: ${e.message}</td></tr>`; }
}

async function openSupReplyDrawer(ticket) {
    const drawer  = document.getElementById('sup-reply-drawer');
    const body    = document.getElementById('sup-reply-body');
    const textDiv = document.getElementById('sup-reply-text');
    const content = document.getElementById('sup-reply-content');
    const info    = document.getElementById('sup-ticket-info');
    drawer.style.display = 'block';
    body.style.display   = 'block';
    textDiv.style.display= 'none';
    document.getElementById('sup-reply-ticket-id').textContent = ticket.ticket_id;
    
    const PRIORITY_COLORS = { Critical: '#f64e60', High: '#ffa800', Medium: '#3699ff', Low: '#0bb783' };
    const pc = PRIORITY_COLORS[ticket.priority] || '#7e8299';
    info.innerHTML = `
        <i class="fas fa-ticket-alt" style="color:var(--primary)"></i>
        <div>
            <div style="font-weight:700">${escHtml(ticket.customer_name)} · <span style="color:${pc}">${escHtml(ticket.priority)}</span></div>
            <div style="font-size:.78rem;color:#7e8299;margin-top:4px">${escHtml(ticket.subject)}</div>
        </div>`;
    
    body.innerHTML = `<div style="display:flex;align-items:center;gap:10px;padding:20px;color:#7e8299"><i class="fas fa-spinner fa-spin" style="color:var(--primary)"></i> Groq AI is crafting a reply…</div>`;
    
    try {
        const res = await apiPost('/support/ai-reply', {
            ticket_id: ticket.ticket_id, subject: ticket.subject,
            issue_type: ticket.issue_type, priority: ticket.priority,
            customer_name: ticket.customer_name, company: ticket.company
        });
        body.style.display = 'none';
        textDiv.style.display = 'block';
        content.textContent = res.reply;
    } catch(e) {
        body.innerHTML = `<p style="color:#f64e60;padding:20px">Error: ${e.message}</p>`;
    }
}

// ── CHURN ─────────────────────────────────────────────────────
let churnLoaded=false;
async function initChurn() {
    if(churnLoaded) return; churnLoaded=true;
    try {
        const kpis=await apiFetch("/churn/kpis");
        document.getElementById("churn-count").textContent=fmt(kpis.churned);
        document.getElementById("churn-rate").textContent=kpis.rate+"%";
        const contracts=await apiFetch("/churn/by-contract");
        renderHorizBars("churn-by-contract",contracts,"contract","churned","#f64e60");
        const internet=await apiFetch("/churn/by-internet");
        renderHorizBars("churn-by-internet",internet,"internetservice","churned","#8950fc");

        // --- New Kaggle Sentiment Overview ---
        try {
            const sentimentData = await apiFetch("/churn/sentiment-analysis");
            const labelsMap = {"0": "Negative", "2": "Neutral", "4": "Positive"};
            const mappedSentiment = sentimentData.map(s => ({
                label: labelsMap[s.sentiment_score] || "Neutral",
                count: s.count
            }));
            renderHorizBars("churn-sentiment-chart", mappedSentiment, "label", "count", "#f64e60");
        } catch(eee) { console.warn("Sentiment Visuals:", eee); }
    } catch(e){console.error(e);}
}

// ── HORIZONTAL BAR CHART ──────────────────────────────────────
const CHART_COLORS=["#3699ff","#1bc5bd","#ffa800","#8950fc","#f64e60","#0bb783","#f4516c","#3399aa"];
function renderHorizBars(cid, data, lk, vk, bc) {
    const c=document.getElementById(cid);
    if(!c||!data?.length){if(c)c.innerHTML="<p style='padding:20px;color:#7e8299'>No data</p>";return;}
    const max=Math.max(...data.map(d=>d[vk]));
    c.innerHTML=data.map((d,i)=>{
        const pct=max?Math.max(Math.round((d[vk]/max)*100),2):2;
        const col=bc||CHART_COLORS[i%CHART_COLORS.length];
        return `<div class="hbar-row">
            <div class="hbar-label">${escHtml(String(d[lk]))}</div>
            <div class="hbar-track"><div class="hbar-fill" style="width:0%;background:${col}" data-target="${pct}"></div></div>
            <div class="hbar-value">${fmtC(d[vk])}</div>
        </div>`;
    }).join("");
    requestAnimationFrame(()=>{
        c.querySelectorAll(".hbar-fill").forEach(b=>setTimeout(()=>{b.style.width=b.dataset.target+"%";},100));
    });
}

// ── CONTEXTUAL AI PANEL (all pages) ──────────────────────────
async function runContextualAI(query, page, useLive=false) {
    const panelId=`${page}-ai-panel`;
    const resultId=`${page}-ai-result`;
    const inputId =`${page}-ai-input`;
    const panel=document.getElementById(panelId);
    const result=document.getElementById(resultId);
    if(!panel||!result) return;
    panel.style.display="block";
    const q=query||(document.getElementById(inputId)?.value)||"Analyze this page data";
    result.innerHTML=`<div class="ai-loading"><i class="fas fa-spinner fa-spin"></i> AI is analyzing ${page} data…</div>`;
    try {
        const data=await apiPost("/copilot/contextual",{query:q,page,use_live:useLive});
        result.innerHTML=`
            <div class="ctx-pipeline-tag">
                <i class="fas fa-route"></i> ${escHtml(data.pipeline||"")}
                ${useLive?'<span class="live-dot">● LIVE</span>':""}
            </div>
            <div class="analysis-content">${mdToHtml(data.response)}</div>`;
    } catch(err){result.innerHTML=`<p style="color:#f64e60">Error: ${err.message}</p>`;}
}

// ── RECENT ACTIVITY TOGGLE ────────────────────────────────────
window.toggleActivity = function(e, btn) {
    e.preventDefault();
    const list = document.getElementById('main-activity-list');
    if (!list) return;
    const extras = list.querySelectorAll('.extra-act');
    if (!extras.length) return;
    let isHidden = extras[0].style.display === 'none';
    extras.forEach(el => el.style.display = isHidden ? 'flex' : 'none');
    btn.textContent = isHidden ? 'Show Less' : 'View All';
};

// ── CHURN AI INSIGHT ──────────────────────────────────────────
async function runChurnAI(useLive=false) {
    const query=document.getElementById("churn-ai-input")?.value||"Analyze current churn risk patterns";
    const result=document.getElementById("churn-ai-result");
    const panel=document.getElementById("churn-ai-panel");
    if(!result) return;
    panel.style.display="block";
    result.innerHTML=`<div class="ai-loading"><i class="fas fa-spinner fa-spin"></i> Running churn analysis…</div>`;
    try {
        const data=await apiPost("/copilot/churn-insight",{query,use_live:useLive});
        const rateColor=data.churn_rate>25?"#f64e60":data.churn_rate>15?"#ffa800":"#0bb783";
        result.innerHTML=`
            <div class="churn-stat-row">
                <span class="churn-stat-pill" style="background:${rateColor}22;color:${rateColor}">
                    <i class="fas fa-exclamation-triangle"></i> ${data.churn_rate}% Churn Rate
                </span>
                <span class="churn-stat-pill" style="background:#3699ff22;color:#3699ff">
                    <i class="fas fa-users"></i> ${fmt(data.churned)} / ${fmt(data.total)} Churned
                </span>
                ${useLive?'<span class="live-dot">● LIVE DATA</span>':""}
            </div>
            <div class="analysis-content">${mdToHtml(data.response)}</div>`;
    } catch(e){result.innerHTML=`<p style="color:#f64e60">Error: ${e.message}</p>`;}
}

// ── CAMPAIGN GENERATOR (structured) ──────────────────────────
document.getElementById("gen-campaign-btn")?.addEventListener("click",()=>{
    const box=document.getElementById("campaign-ai-box");
    box.style.display=box.style.display==="none"?"block":"none";
});
document.getElementById("close-camp-ai")?.addEventListener("click",()=>{
    document.getElementById("campaign-ai-box").style.display="none";
});
document.getElementById("gen-camp-submit")?.addEventListener("click", async()=>{
    const target=document.getElementById("camp-target").value.trim();
    const segment=document.getElementById("camp-segment")?.value||"All";
    const budget=parseFloat(document.getElementById("camp-budget")?.value)||5;
    if(!target) return;
    const resultBox=document.getElementById("camp-ai-result");
    resultBox.style.display="block";
    resultBox.innerHTML=`<div class="ai-loading"><i class="fas fa-spinner fa-spin"></i> Generating campaign with Groq + live market data…</div>`;
    try {
        const data=await apiPost("/copilot/campaign",{target,segment,budget_lakhs:budget});

        // Timeline chart data for the campaign
        const timelineChart=data.timeline.map((t,i)=>({label:t.week,value:20+i*25}));

        resultBox.innerHTML=`
            <div class="campaign-result">
                <div class="camp-res-header">
                    <h3 class="camp-res-name">🎯 ${escHtml(data.name)}</h3>
                    <div class="camp-res-tagline">"${escHtml(data.tagline)}"</div>
                    <div class="camp-res-meta">
                        <span><i class="fas fa-rupee-sign"></i> Budget: ₹${data.budget_lakhs}L</span>
                        <span><i class="fas fa-users"></i> Segment: ${escHtml(data.segment)}</span>
                    </div>
                </div>
                <div class="camp-res-body">
                    <div class="camp-strategy">${mdToHtml(data.strategy)}</div>
                    ${data.timeline.length?`
                    <div class="camp-timeline">
                        <h4>📅 Launch Timeline</h4>
                        <div class="timeline-steps">
                            ${data.timeline.map((t,i)=>`
                            <div class="timeline-step">
                                <div class="ts-dot" style="--tscolor:${CHART_COLORS[i%CHART_COLORS.length]}"></div>
                                <div class="ts-content">
                                    <strong>${escHtml(t.week)}</strong>
                                    <span>${escHtml(t.task)}</span>
                                </div>
                            </div>`).join("")}
                        </div>
                    </div>`:""}
                </div>
            </div>`;
    } catch(e){resultBox.innerHTML=`<p style="color:#f64e60">Error: ${e.message}</p>`;}
});

// ── INTELLIGENCE HUB (Merged AI Copilot + Market Intel) ──────
let hubHistory=[];
let hubMode="chat"; // "chat" | "analyze"

function setHubMode(mode) {
    hubMode=mode;
    document.getElementById("hub-mode-chat").classList.toggle("active", mode==="chat");
    document.getElementById("hub-mode-analyze").classList.toggle("active", mode==="analyze");
    document.getElementById("hub-mode-domains").classList.toggle("active", mode==="domains");
    
    document.getElementById("hub-chat-panel").style.display=mode==="chat"?"flex":"none";
    document.getElementById("hub-analyze-panel").style.display=mode==="analyze"?"block":"none";
    document.getElementById("hub-domains-panel").style.display=mode==="domains"?"block":"none";
    
    if(mode === 'domains') {
        const activeTab = document.querySelector('.domain-tab.active');
        if(activeTab) switchDomainTab(activeTab.dataset.domain, activeTab);
    }
}

// Hub Chat (original copilot)
const hubChatWindow=()=>document.getElementById("hub-chat-window");
document.getElementById("hub-send-btn")?.addEventListener("click",hubSendMessage);
document.getElementById("hub-input")?.addEventListener("keypress",e=>{if(e.key==="Enter")hubSendMessage();});
document.getElementById("hub-clear-btn")?.addEventListener("click",()=>{
    hubHistory=[];
    const cw=hubChatWindow();
    if(cw) cw.innerHTML=`<div class="message ai-message">${buildWelcomeMsg()}</div>`;
});

function buildWelcomeMsg(){
    return `<div class="avatar"><i class="fas fa-robot"></i></div>
    <div class="msg-wrap">
        <div class="content">
            Namaste! 🙏 I am your <strong>AI Intelligence Hub</strong>.<br><br>
            Switch to <b>🔬 Deep Analyze</b> mode for structured reports with charts,<br>
            or stay in <b>💬 Chat</b> mode for quick conversational queries.<br><br>
            I can search the web live via <strong>Serper + Tavily</strong> and analyze your CRM data.
        </div>
        <div class="msg-meta">AI Hub · Just now</div>
    </div>`;
}

async function hubSendMessage() {
    const input=document.getElementById("hub-input");
    const query=input?.value.trim();
    if(!query) return;
    const useLive=document.getElementById("hub-live-toggle")?.checked;
    const cw=hubChatWindow();
    appendUserMsgToHub(query);
    input.value="";
    const typingEl=document.getElementById("hub-typing");
    if(typingEl)typingEl.classList.remove("hidden");
    cw.scrollTop=cw.scrollHeight;

    try {
        const data=await apiPost("/ask",{query,session_id:"hub-1"});
        if(typingEl)typingEl.classList.add("hidden");
        appendAIMsgToHub(data.intent_detected,data.response,data.pipeline||"",data.sources||[]);
    } catch(e){
        if(typingEl)typingEl.classList.add("hidden");
        appendAIMsgToHub("error","⚠️ Backend not reachable.","","");
    }
}

function appendUserMsgToHub(text){
    const cw=hubChatWindow();if(!cw)return;
    const ts=new Date().toLocaleTimeString("en-IN",{hour:"2-digit",minute:"2-digit"});
    const d=document.createElement("div");d.className="message user-message";
    d.innerHTML=`<div class="msg-wrap"><div class="content">${escHtml(text)}</div><div class="msg-meta" style="text-align:right">You · ${ts}</div></div><div class="avatar"><i class="fas fa-user"></i></div>`;
    cw.appendChild(d);cw.scrollTop=cw.scrollHeight;
}
function appendAIMsgToHub(intent,text,pipeline,sources){
    const cw=hubChatWindow();if(!cw)return;
    const ts=new Date().toLocaleTimeString("en-IN",{hour:"2-digit",minute:"2-digit"});
    const isCached=(intent||"").includes("CACHED");
    const base=(intent||"").replace(" [CACHED]","").toLowerCase();
    const iColors={sales:"#3699ff",support:"#1bc5bd",marketing:"#8950fc",market:"#ffa800",general:"#0bb783",error:"#f64e60"};
    const ic=iColors[base]||"#7e8299";
    const src=Array.isArray(sources)&&sources.length?`<div class="chat-sources">${sources.slice(0,3).map(s=>`<span class="chat-source-pill">${escHtml(s)}</span>`).join("")}</div>`:"";
    const pip=pipeline?`<span class="chat-pipeline-badge">${escHtml(pipeline)}</span>`:"";
    const d=document.createElement("div");d.className="message ai-message";
    d.innerHTML=`<div class="avatar"><i class="fas fa-robot"></i></div>
    <div class="msg-wrap">
        <div class="content">
            <div class="chat-meta-row">
                <span class="intent-tag" style="background:${ic}22;color:${ic}">${(isCached?"⚡ ":"")+base.toUpperCase()}</span>
                ${pip}
            </div>
            <div class="chat-response-text">${mdToHtml(text)}</div>
            ${src}
        </div>
        <div class="msg-meta">Groq Llama-3 · ${ts}</div>
    </div>`;
    cw.appendChild(d);cw.scrollTop=cw.scrollHeight;
}

document.querySelectorAll(".hub-suggestion-chip").forEach(chip=>{
    chip.addEventListener("click",()=>{
        const input=document.getElementById("hub-input");
        if(input){input.value=chip.dataset.q;hubSendMessage();}
    });
});

// Hub Deep Analyze mode
let analyzingHub=false;
document.getElementById("hub-analyze-btn")?.addEventListener("click", runHubAnalysis);
document.getElementById("hub-analyze-input")?.addEventListener("keypress",e=>{if(e.key==="Enter")runHubAnalysis();});

async function runHubAnalysis() {
    if(analyzingHub) return;
    const query=document.getElementById("hub-analyze-input")?.value.trim();
    const context=document.getElementById("hub-context-select")?.value||"market";
    if(!query){showToast("Enter a query to analyze","error");return;}
    analyzingHub=true;
    const btn=document.getElementById("hub-analyze-btn");
    if(btn){btn.disabled=true;btn.innerHTML=`<i class="fas fa-spinner fa-spin"></i> Analyzing…`;}
    const resultsEl=document.getElementById("hub-analyze-results");
    if(resultsEl){
        resultsEl.style.display="block";
        resultsEl.innerHTML=`<div class="analyze-loading">
            <div class="analyze-loader"></div>
            <h3>🔬 Running Analysis Pipeline</h3>
            <p>Researcher → Analyst → Writer</p>
            <div class="pipeline-steps">
                <div class="ps active"><i class="fas fa-globe"></i> Serper + Tavily Search</div>
                <div class="ps"><i class="fas fa-microscope"></i> AI Analyst Processing</div>
                <div class="ps"><i class="fas fa-pen-nib"></i> Report Generation</div>
            </div>
        </div>`;
    }

    // Animate pipeline steps
    let step=0;
    const stepTimer=setInterval(()=>{
        const steps=resultsEl?.querySelectorAll(".ps");
        if(steps&&step<steps.length){steps[step].classList.add("active");step++;}
        else clearInterval(stepTimer);
    },2500);

    try {
        const data=await apiPost("/analyze",{query,context});
        clearInterval(stepTimer);
        renderHubAnalysisResults(data, query, context);
    } catch(e){
        clearInterval(stepTimer);
        if(resultsEl)resultsEl.innerHTML=`<div class="card" style="padding:24px;color:#f64e60"><i class="fas fa-times-circle"></i> Analysis failed: ${e.message}</div>`;
    } finally {
        analyzingHub=false;
        if(btn){btn.disabled=false;btn.innerHTML=`<i class="fas fa-microscope"></i> Deep Analyze`;}
    }
}

function renderHubAnalysisResults(data, query, context) {
    const el=document.getElementById("hub-analyze-results");
    if(!el) return;

    const contextLabels={market:"🌐 Market Intelligence",sales:"📊 Sales Analysis",churn:"🔥 Churn Analysis",marketing:"📢 Marketing Campaign",deals:"🤝 Deal Analysis"};
    const statPills=data.stats?Object.entries(data.stats).map(([k,v])=>`
        <div class="stat-pill">
            <span class="stat-key">${escHtml(k.replace(/_/g," "))}</span>
            <span class="stat-val">${escHtml(String(v))}</span>
        </div>`).join(""):"";

    const srcHtml=data.sources&&data.sources.length?data.sources.map(s=>`
        <div class="hub-source-card">
            <span class="mi-source-badge mi-badge-${s.source==="Tavily"?"tavily":"serper"}">${s.source==="Tavily"?"🤖 Tavily AI":"🔍 Google"}</span>
            <h5>${escHtml(s.title)}</h5>
            <p>${escHtml(s.snippet)}</p>
            ${s.url?`<a href="${s.url}" target="_blank" class="mi-source-link"><i class="fas fa-external-link-alt"></i> Source</a>`:""}
        </div>`).join(""):"<p style='color:#7e8299'>No sources returned.</p>";

    el.innerHTML=`
    <!-- Quick Summary Banner -->
    <div class="analysis-banner">
        <div class="ab-badge">${contextLabels[context]||"🔬 Analysis"}</div>
        <h2 class="ab-query">${escHtml(query)}</h2>
        <p class="ab-summary">${escHtml(data.quick_summary)}</p>
        ${data.cached?'<span class="cached-badge">⚡ Cached Result</span>':""}
    </div>

    <!-- Stat Pills row -->
    ${statPills?`<div class="stat-pills-row">${statPills}</div>`:""}

    <!-- Sensex-style Chart + Analysis grid -->
    <div class="analysis-grid">
        <!-- Chart Column -->
        <div class="card analysis-chart-card">
            <div class="card-header">
                <h3>📈 Data Trend</h3>
                <span class="badge-sm">${contextLabels[context]||"Trend"}</span>
            </div>
            <div id="hub-sensex-chart" class="sensex-wrap"></div>
            <div class="chart-footnote">Source: Live Serper + Tavily APIs + LLM Analysis</div>
        </div>

        <!-- Stats Column -->
        <div class="card analysis-stats-card">
            <div class="card-header"><h3>📊 Key Metrics</h3></div>
            <div class="kmetrics-grid">
                ${data.stats?Object.entries(data.stats).map(([k,v],i)=>{
                    const colors=["#3699ff","#1bc5bd","#ffa800","#8950fc","#f64e60"];
                    const c=colors[i%colors.length];
                    return `<div class="kmetric-card" style="--mc:${c}">
                        <span class="kmetric-key">${escHtml(k.replace(/_/g," "))}</span>
                        <span class="kmetric-val">${escHtml(String(v))}</span>
                    </div>`;
                }).join(""):""}
            </div>
        </div>
    </div>

    <!-- Analysis Report -->
    <div class="card">
        <div class="card-header">
            <h3>🔬 Analyst Report</h3>
            <div style="display:flex;gap:10px">
                <span class="mi-source-badge mi-badge-tavily">🤖 Tavily AI</span>
                <span class="mi-source-badge mi-badge-serper">🔍 Google Serper</span>
                <span class="mi-source-badge" style="background:#8950fc22;color:#8950fc">🧠 Groq Llama-3</span>
            </div>
        </div>
        <div class="quick-summary-box">
            <i class="fas fa-bolt" style="color:#ffa800"></i>
            <strong>Quick Summary:</strong> ${escHtml(data.quick_summary)}
        </div>
        <div class="analysis-content analysis-full">${mdToHtml(data.analysis)}</div>
    </div>

    <!-- Full Report -->
    <div class="card">
        <div class="card-header">
            <h3>📄 Full Intelligence Report</h3>
            <button class="btn secondary-btn" onclick="this.parentElement.nextElementSibling.classList.toggle('report-collapsed')">
                <i class="fas fa-chevron-down"></i> Toggle
            </button>
        </div>
        <div class="analysis-content analysis-full report-collapsed">${mdToHtml(data.full_report)}</div>
    </div>

    <!-- Sources Grid -->
    <div class="card">
        <div class="card-header">
            <h3>📰 Live Source Results</h3>
            <span class="badge-sm">${data.sources?.length||0} sources</span>
        </div>
        <div class="hub-sources-grid">${srcHtml}</div>
    </div>

    <!-- Actions -->
    <div class="hub-actions-row">
        <button class="btn primary-btn" onclick='sendHubToChat(${JSON.stringify(data.quick_summary)})'><i class="fas fa-comments"></i> Discuss in Chat</button>
        <button class="btn secondary-btn" onclick="showPage(&apos;marketing&apos;)"><i class="fas fa-bullhorn"></i> Generate Campaign</button>
        <button class="btn secondary-btn" onclick="showPage(&apos;churn&apos;)"><i class="fas fa-fire"></i> Churn Analysis</button>
    </div>`;

    // Render Sensex chart
    if(data.chart_data&&data.chart_data.length){
        setTimeout(()=>renderSensexChart("hub-sensex-chart", data.chart_data, "#3699ff", query), 100);
    }
}

function sendHubToChat(summary) {
    setHubMode("chat");
    const input=document.getElementById("hub-input");
    if(input){input.value=`Tell me more about: ${summary}`;hubSendMessage();}
}

document.querySelectorAll(".hub-analyze-chip").forEach(chip=>{
    chip.addEventListener("click",()=>{
        const inp=document.getElementById("hub-analyze-input");
        if(inp){inp.value=chip.dataset.q;runHubAnalysis();}
    });
});

// Marketing contextual AI
document.getElementById("gen-campaign-btn")?.addEventListener("click",()=>{
    const box=document.getElementById("campaign-ai-box");
    box.style.display=box.style.display==="none"?"block":"none";
});
document.getElementById("close-camp-ai")?.addEventListener("click",()=>{
    document.getElementById("campaign-ai-box").style.display="none";
});

// ── DOMAIN TABS ──────────────────────────────────────────────
async function switchDomainTab(domain, btn) {
    if(!btn) btn = document.querySelector(`.domain-tab[data-domain="${domain}"]`);
    document.querySelectorAll('.domain-tab').forEach(t => t.classList.remove('active'));
    if(btn) btn.classList.add('active');
    
    const content = document.getElementById('domain-tab-content');
    const queryInput = document.getElementById('domain-query-input');
    const query = queryInput ? queryInput.value.trim() : "";
    
    content.innerHTML = `<div class="ai-loading"><i class="fas fa-spinner fa-spin"></i> Loading live ${domain} intelligence…</div>`;
    
    try {
        const data = await apiPost("/intelligence/domain", { domain, query });
        
        let visualHtml = '';
        if(domain === 'stock') {
            visualHtml = `<div id="domain-sensex-chart" class="sensex-wrap" style="height:200px;margin-bottom:20px;background:white;padding:20px;border-radius:12px"></div>`;
        }
        
        const signalHtml = (data.signals || []).map(s => `
            <div class="kmetric-card" style="padding:15px;background:white">
                <div style="display:flex;justify-content:space-between;margin-bottom:8px">
                    <span class="mkpi-label">${escHtml(s.signal.substring(0,30))}...</span>
                    <span class="mkpi-badge ${s.impact==='high'?'danger':'info'}">${s.impact.toUpperCase()} IMPACT</span>
                </div>
                <div style="font-size:.85rem;font-weight:600;margin-bottom:6px">${escHtml(s.signal)}</div>
                <div style="font-size:.72rem;color:var(--text-muted)"><b>CRM Relevance:</b> ${escHtml(s.crm_relevance)}</div>
            </div>
        `).join('');

        const actionsHtml = (data.crm_actions || []).map(a => `
            <div style="padding:12px 16px;background:rgba(54,153,255,0.05);border-left:4px solid var(--primary);border-radius:6px;margin-bottom:10px">
                <div style="font-size:.82rem;font-weight:700;color:var(--primary)">${a.priority} Priority Action</div>
                <div style="font-size:.88rem;color:var(--text);margin:4px 0">${escHtml(a.action)}</div>
                <div style="font-size:.72rem;color:var(--text-muted)">Timeline: ${a.timeline}</div>
            </div>
        `).join('');

        content.innerHTML = `
            <div style="background:#1a1b2e;padding:24px;border-radius:14px;color:white;margin-bottom:20px;box-shadow:0 10px 30px rgba(0,0,0,0.1)">
                <div style="font-size:.75rem;font-weight:800;letter-spacing:1px;color:var(--primary);margin-bottom:8px;text-transform:uppercase">📡 ${domain} Live Intelligence</div>
                <h2 style="font-size:1.4rem;font-weight:800;margin-bottom:12px">${escHtml(data.headline || 'Analyzing Market Signals...')}</h2>
                <div style="font-size:.95rem;line-height:1.7;color:#b0b0c0">${mdToHtml(data.summary)}</div>
            </div>
            
            ${visualHtml}

            <h3 style="font-size:.9rem;font-weight:800;margin-bottom:16px;color:var(--text)">🔥 Live Market Signals</h3>
            <div class="kpi-grid" style="margin-bottom:24px">
                ${signalHtml || '<p style="color:var(--text-muted);font-size:.85rem">No specific signals detected at this time.</p>'}
            </div>

            <div style="display:grid;grid-template-columns:1.5fr 1fr;gap:20px">
                <div class="card">
                    <div class="card-header"><h3>🛠️ Recommended CRM Actions</h3></div>
                    <div style="padding:20px">${actionsHtml || '<p>AI is processing recommended actions...</p>'}</div>
                </div>
                <div class="card">
                    <div class="card-header"><h3>🔗 Verification Sources</h3></div>
                    <div style="padding:20px">
                        ${(data.sources || []).map(s => `
                            <div style="margin-bottom:12px;padding-bottom:12px;border-bottom:1px solid #f0f0f0;last-child{border:0}">
                                <a href="${s.url}" target="_blank" style="font-size:.82rem;font-weight:700;color:var(--primary);text-decoration:none">${escHtml(s.title)}</a>
                                <div style="font-size:.72rem;color:#7e8299;margin-top:2px">${escHtml(s.snippet.substring(0,80))}...</div>
                            </div>
                        `).join('') || '<p style="color:var(--text-muted);font-size:.8rem">No external sources linked.</p>'}
                    </div>
                </div>
            </div>
        `;
        
        if(domain === 'stock' && data.chart_data && data.chart_data.length) {
            setTimeout(() => renderSensexChart("domain-sensex-chart", data.chart_data, "#0bb783", "Sensex Live Trend"), 100);
        }
    } catch(e) { 
        console.error(e);
        content.innerHTML = `<div style="padding:40px;text-align:center;color:var(--danger)">
            <i class="fas fa-exclamation-triangle" style="font-size:2rem;margin-bottom:12px"></i>
            <p style="font-weight:700">Intelligence Sync Failed</p>
            <p style="font-size:.85rem">${e.message}</p>
        </div>`; 
    }
}

async function refreshDomainTab() {
    const activeTab = document.querySelector('.domain-tab.active');
    if(activeTab) switchDomainTab(activeTab.dataset.domain, activeTab);
}

// ── SOCIAL TRENDS ──────────────────────────────────────────────
async function loadSocialTrends() {
    const topic = document.getElementById('social-topic-input').value.trim() || "Top technology trends India 2026";
    const platform = document.getElementById('social-platform-select').value;
    const body = document.getElementById('social-intel-body');
    
    body.innerHTML = `<div class="ai-loading"><i class="fas fa-spinner fa-spin"></i> Scraping viral signals for "${topic}"…</div>`;
    
    try {
        const data = await apiPost("/intelligence/social-trends", { topic, platform });
        
        // Backend returns: hashtags=[{tag,reach,trend,sentiment}], sentiment={positive,neutral,negative}, strategy=str, platform_lifespan=[...], viral_signals=[...]
        const positiveScore = data.sentiment?.positive ?? 50;
        const neutralScore  = data.sentiment?.neutral  ?? 30;
        const negativeScore = data.sentiment?.negative ?? 20;
        
        body.innerHTML = `
            <div style="display:grid;grid-template-columns:1fr 1.2fr;gap:24px">
                <div>
                    <h4 style="margin-bottom:12px;font-size:.9rem;font-weight:700">🔥 Viral Hashtags</h4>
                    <div style="display:flex;flex-wrap:wrap;gap:8px">
                        ${(data.hashtags||[]).map(h => {
                            const tag = typeof h === 'string' ? h : (h.tag || String(h));
                            const reach = (typeof h === 'object') ? (h.reach || '') : '';
                            const trend = (typeof h === 'object') ? (h.trend || '') : '';
                            const trendColor = trend === 'rising' ? '#0bb783' : trend === 'falling' ? '#f64e60' : '#ffa800';
                            const cleanTag = tag.startsWith('#') ? tag : '#'+tag;
                            return `<span style="display:inline-flex;flex-direction:column;align-items:center;background:rgba(137,80,252,0.08);border:1px solid rgba(137,80,252,0.2);color:#8950fc;padding:8px 14px;border-radius:12px;font-weight:700;font-size:.82rem;gap:2px">
                                <span>${escHtml(cleanTag)}</span>
                                ${reach ? `<span style="font-size:.65rem;color:#7e8299;font-weight:400">${escHtml(reach)} &middot; <span style="color:${trendColor}">${escHtml(trend)}</span></span>` : ''}
                            </span>`;
                        }).join('')}
                    </div>

                    <div style="margin-top:24px;background:#f4f6f9;padding:16px;border-radius:12px">
                        <div style="display:flex;justify-content:space-between;margin-bottom:10px">
                            <h5 style="margin:0;font-size:.85rem">📊 Social Sentiment</h5>
                            <span style="font-weight:700;color:#0bb783">${positiveScore}% Positive</span>
                        </div>
                        <div style="display:flex;gap:3px;height:10px;border-radius:6px;overflow:hidden;margin-bottom:8px">
                            <div style="height:100%;background:#0bb783;width:${positiveScore}%;transition:width .5s ease"></div>
                            <div style="height:100%;background:#ffa800;width:${neutralScore}%;transition:width .5s ease"></div>
                            <div style="height:100%;background:#f64e60;width:${negativeScore}%;transition:width .5s ease"></div>
                        </div>
                        <div style="display:flex;gap:16px;font-size:.72rem;color:#7e8299">
                            <span>🟢 Positive ${positiveScore}%</span>
                            <span>🟡 Neutral ${neutralScore}%</span>
                            <span>🔴 Negative ${negativeScore}%</span>
                        </div>
                        <p style="font-size:.72rem;color:#7e8299;margin-top:6px">Source: ${platform === 'all' ? 'All Platforms' : platform.toUpperCase()} · Serper + Tavily</p>
                    </div>
                    ${(data.viral_signals||[]).length ? `
                    <div style="margin-top:16px">
                        <h5 style="font-size:.82rem;font-weight:700;margin-bottom:8px">⚡ Viral Signals</h5>
                        ${data.viral_signals.map(v => `
                            <div style="background:#fff;border:1px solid var(--border);border-radius:8px;padding:10px;margin-bottom:8px;display:flex;flex-direction:column;gap:4px">
                                <div style="display:flex;justify-content:space-between">
                                    <span style="font-size:.78rem;font-weight:700">${escHtml(v.signal||'')}</span>
                                    <span style="font-size:.7rem;font-weight:700;color:#f64e60">${escHtml(v.virality||'')}</span>
                                </div>
                                <div style="font-size:.72rem;color:#0bb783">→ ${escHtml(v.action||'')}</div>
                            </div>
                        `).join('')}
                    </div>` : ''}
                </div>
                <div>
                    <h4 style="margin-bottom:12px;font-size:.9rem;font-weight:700">🚀 Marketing Strategy (AI Generated)</h4>
                    <div class="quick-summary-box" style="margin-bottom:16px;background:rgba(54,153,255,0.05);border-left:4px solid #3699ff;color:#3f4254">
                        <i class="fas fa-robot" style="color:#3699ff"></i>
                        <div style="font-size:.88rem;line-height:1.6">${mdToHtml(data.strategy || data.campaign_idea || 'No strategy generated')}</div>
                    </div>
                    ${(data.platform_lifespan||[]).length ? `
                    <h5 style="font-size:.82rem;font-weight:700;margin-bottom:10px">📱 Platform Performance</h5>
                    ${data.platform_lifespan.map(p => `
                        <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--border)">
                            <span style="font-size:.82rem;font-weight:600">${escHtml(p.platform||'')}</span>
                            <div style="display:flex;gap:12px;font-size:.72rem;color:#7e8299">
                                <span>⏱️ ${p.days||'?'}d lifespan</span>
                                <span style="color:#3699ff;font-weight:700">${escHtml(p.engagement_rate||'')} CTR</span>
                            </div>
                        </div>
                    `).join('')}` : ''}
                </div>
            </div>
        `;
    } catch(e) { body.innerHTML = `<p style="color:#f64e60">Error: ${e.message}</p>`; }
}

// ── GLOBAL OVERLAYS & HELPERS ──────────────────────────────
function closeCustIntelDrawer() {
    document.getElementById("cust-intel-drawer").style.display = "none";
}

// Ensure first page load works
showPage('dashboard');
