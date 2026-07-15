/**
 * api.js — Backend API Integration Layer
 * IDBI AI Wealth Companion — Frontend
 *
 * Connects to the FastAPI backend at http://localhost:8000
 * All API calls return consistent { status, data, error } envelopes.
 */

// Auto-detect backend URL:
//   - On Vercel: same origin (the FastAPI app is served at root)
//   - On localhost: the uvicorn dev server at :8000
const isVercel = window.location.hostname !== 'localhost' && !window.location.hostname.startsWith('127.');
const API_BASE = window.API_BASE || (isVercel ? '' : 'http://localhost:8000');

// ── State ─────────────────────────────────────────────────────────────────

const AppState = {
  currentProfile: null,
  conversationContext: null,
  apiOnline: false,
};

// ── API Client ────────────────────────────────────────────────────────────

async function apiCall(endpoint, method = 'GET', body = null) {
  try {
    const options = {
      method,
      headers: { 'Content-Type': 'application/json' },
    };
    if (body) options.body = JSON.stringify(body);

    const response = await fetch(`${API_BASE}${endpoint}`, options);
    const json = await response.json();

    if (!response.ok) {
      return {
        status: 'error',
        data: null,
        error: json.detail || `HTTP ${response.status}: ${response.statusText}`,
      };
    }

    return json;
  } catch (err) {
    console.error(`API error [${endpoint}]:`, err);
    return {
      status: 'error',
      data: null,
      error: `Network error: ${err.message}. Is the backend running at ${API_BASE}?`,
    };
  }
}

// ── Health Check ──────────────────────────────────────────────────────────

async function checkHealth() {
  const result = await apiCall('/health');
  AppState.apiOnline = result.status === 'ok' || result.companion_ready === true;
  return result;
}

// ── AI Companion Endpoints ────────────────────────────────────────────────

/**
 * POST /process — Get initial AI message for a financial profile.
 * @param {Object} profile - FinancialProfilePayload
 * @returns {Object} AIResponse { message, quickReplies, recommendationAvailable, ... }
 */
async function processProfile(profile) {
  return apiCall('/process', 'POST', { profile });
}

/**
 * POST /reply — Send customer quick reply, get next AI message.
 * @param {Object} profile - FinancialProfilePayload
 * @param {Object} context - ConversationContextPayload
 * @param {string} customerReply - The quick reply text
 * @returns {Object} AIResponse
 */
async function sendReply(profile, context, customerReply) {
  return apiCall('/reply', 'POST', { profile, context, customer_reply: customerReply });
}

/**
 * POST /analyze — Silent financial analysis for dashboard.
 * @param {Object} profile - FinancialProfilePayload
 * @returns {Object} AnalysisResult { customer, detected_events, top_recommendations, ... }
 */
async function analyzeProfile(profile) {
  return apiCall('/analyze', 'POST', { profile });
}

/**
 * POST /recommendation — Get direct product recommendations.
 * @param {Object} profile - FinancialProfilePayload
 * @param {string} event - Event code (e.g., 'salary_credited')
 * @param {boolean} includeExplanation - Whether to include personalised explanation
 */
async function getRecommendation(profile, event, includeExplanation = true) {
  return apiCall('/recommendation', 'POST', {
    profile,
    event,
    include_explanation: includeExplanation,
  });
}

/**
 * POST /explanation — Get full structured explanation for a product.
 * @param {Object} profile - FinancialProfilePayload
 * @param {string} productId - Product ID (e.g., 'RD_001')
 * @param {string} event - Triggering event code
 */
async function getExplanation(profile, productId, event) {
  return apiCall('/explanation', 'POST', { profile, product_id: productId, event });
}

/**
 * POST /intelligence/process — Process raw transactions to financial profile.
 * @param {Object} intelligenceRequest - { customerId, name, age, transactions }
 */
async function processTransactions(intelligenceRequest) {
  return apiCall('/intelligence/process', 'POST', intelligenceRequest);
}

// ── Utility: Format Currency ──────────────────────────────────────────────

function formatINR(amount) {
  if (amount === null || amount === undefined) return '—';
  if (amount >= 10000000) return `₹${(amount / 10000000).toFixed(2)} Cr`;
  if (amount >= 100000) return `₹${(amount / 100000).toFixed(2)} L`;
  if (amount >= 1000) return `₹${(amount / 1000).toFixed(1)}K`;
  return `₹${Math.round(amount).toLocaleString('en-IN')}`;
}

function formatINRFull(amount) {
  if (amount === null || amount === undefined) return '—';
  return `₹${Math.round(amount).toLocaleString('en-IN')}`;
}

// ── Utility: Health Tier ──────────────────────────────────────────────────

function getHealthTier(score) {
  if (score >= 80) return { label: 'Excellent', cls: 'excellent', color: '#00D97E' };
  if (score >= 60) return { label: 'Good', cls: 'good', color: '#00C4B4' };
  if (score >= 40) return { label: 'Fair', cls: 'fair', color: '#FFB800' };
  return { label: 'Poor', cls: 'poor', color: '#FF4560' };
}

// ── Utility: Toast Notifications ──────────────────────────────────────────

function showToast(message, type = 'info', duration = 3500) {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const icons = { success: '✅', error: '❌', info: 'ℹ️', warning: '⚠️' };
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span>${icons[type] || 'ℹ️'}</span><span>${message}</span>`;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.animation = 'toastIn 0.3s ease-out reverse';
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

// ── Utility: Render Health Score Ring ─────────────────────────────────────

function renderHealthRing(score, containerId) {
  const container = document.getElementById(containerId);
  if (!container) return;

  const tier = getHealthTier(score);
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - score / 100);

  container.innerHTML = `
    <div class="health-ring-wrapper">
      <svg class="health-ring-svg" width="130" height="130" viewBox="0 0 130 130">
        <circle class="health-ring-track" cx="65" cy="65" r="${radius}" />
        <circle
          class="health-ring-fill"
          cx="65" cy="65" r="${radius}"
          style="stroke: ${tier.color}; stroke-dasharray: ${circumference}; stroke-dashoffset: ${circumference};"
          id="${containerId}-ring-fill"
        />
      </svg>
      <div class="health-ring-center">
        <div class="health-score-number" style="color: ${tier.color}">${score}</div>
        <div class="health-score-label">/ 100</div>
      </div>
    </div>
  `;

  // Animate the ring
  requestAnimationFrame(() => {
    setTimeout(() => {
      const fill = document.getElementById(`${containerId}-ring-fill`);
      if (fill) fill.style.strokeDashoffset = dashOffset;
    }, 100);
  });
}

// ── Utility: Render Recommendation Card ──────────────────────────────────

function renderRecommendationCard(rec, onStartNow, onKnowWhy) {
  const confidencePct = Math.round(rec.confidence_score * 100);
  const riskColors = { Low: '#00D97E', Medium: '#FFB800', High: '#FF4560' };
  const riskColor = riskColors[rec.risk_level] || '#8896B3';

  const card = document.createElement('div');
  card.className = 'recommendation-card';
  card.innerHTML = `
    <div class="rec-header">
      <div>
        <div class="rec-product-name">${rec.product_name}</div>
        <span class="rec-category badge badge-info">${rec.category}</span>
      </div>
      <div class="text-right">
        <div class="fw-bold text-gold font-display" style="font-size:18px">${confidencePct}%</div>
        <div style="font-size:10px;color:var(--text-muted)">${rec.confidence_label || 'Confidence'}</div>
      </div>
    </div>

    <div class="confidence-bar">
      <div class="confidence-fill" style="width: 0%" data-target="${confidencePct}%"></div>
    </div>

    <p style="font-size:13px;color:var(--text-secondary);margin:12px 0;">${rec.why_recommended}</p>

    <div class="rec-metrics">
      <div>
        <div class="rec-metric-label">Suggested</div>
        <div class="rec-metric-value text-gold">${formatINR(rec.suggested_amount)}</div>
      </div>
      <div>
        <div class="rec-metric-label">Return</div>
        <div class="rec-metric-value">${rec.estimated_return_pct > 0 ? rec.estimated_return_pct + '%' : 'N/A'} p.a.</div>
      </div>
      <div>
        <div class="rec-metric-label">Risk</div>
        <div class="rec-metric-value" style="color:${riskColor}">${rec.risk_level}</div>
      </div>
    </div>

    ${rec.benefits && rec.benefits.length > 0 ? `
    <div style="margin-top:12px">
      ${rec.benefits.slice(0,3).map(b => `
        <div style="display:flex;align-items:center;gap:6px;font-size:12px;color:var(--text-secondary);margin-bottom:4px;">
          <span style="color:var(--success);font-size:14px">✓</span>${b}
        </div>
      `).join('')}
    </div>` : ''}

    <div style="display:flex;gap:8px;margin-top:16px">
      <button class="btn btn-primary" style="flex:1" id="start-${rec.product_id}">Start Now</button>
      <button class="btn btn-secondary" style="padding:10px 14px" id="whybtn-${rec.product_id}" title="Know Why">💡 Know Why</button>
    </div>
  `;

  // Animate confidence bar
  requestAnimationFrame(() => {
    setTimeout(() => {
      const fill = card.querySelector('.confidence-fill');
      if (fill) fill.style.width = fill.dataset.target;
    }, 200);
  });

  card.querySelector(`#start-${rec.product_id}`)?.addEventListener('click', () => {
    onStartNow && onStartNow(rec);
  });
  card.querySelector(`#whybtn-${rec.product_id}`)?.addEventListener('click', () => {
    onKnowWhy && onKnowWhy(rec);
  });

  return card;
}

// ── Expose API Globally ───────────────────────────────────────────────────

window.IDBI = {
  api: {
    checkHealth,
    processProfile,
    sendReply,
    analyzeProfile,
    getRecommendation,
    getExplanation,
    processTransactions,
  },
  utils: {
    formatINR,
    formatINRFull,
    getHealthTier,
    showToast,
    renderHealthRing,
    renderRecommendationCard,
  },
  state: AppState,
};

console.log('🏦 IDBI AI Wealth Companion API client loaded. Backend:', API_BASE);
