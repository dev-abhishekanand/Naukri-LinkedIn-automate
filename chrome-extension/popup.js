const API = 'http://localhost:8585';
const msgEl = document.getElementById('msg');
const compEl = document.getElementById('company');
const roleEl = document.getElementById('role');

let pageData = { url: '', text: '' };

async function init() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id) return;
  pageData.url = tab.url || '';
  try {
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => ({
        title: document.title || '',
        text: (document.body.innerText || '').slice(0, 4000),
      }),
    });
    pageData.text = result?.text || '';
    const parts = (result?.title || '').split(/[-|–]/).map((s) => s.trim()).filter(Boolean);
    roleEl.value = parts[0] || '';
    compEl.value = parts[1] || '';
  } catch (e) {
    msgEl.textContent = 'Open a standard job page to capture.';
  }
}

document.getElementById('captureBtn').addEventListener('click', async () => {
  msgEl.textContent = 'Saving...';
  try {
    const res = await fetch(`${API}/api/crm/add`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        company: compEl.value || 'Unknown',
        title: roleEl.value || 'Frontend Engineer',
        portal: 'Direct',
        url: pageData.url,
        stage: 'Applied',
      }),
    }).then((r) => r.json());
    msgEl.textContent = res.ok ? 'Saved to Pipeline CRM!' : 'Failed to save.';
  } catch {
    msgEl.textContent = 'Start dashboard.py on localhost:8585 first.';
  }
});

document.getElementById('pitchBtn').addEventListener('click', async () => {
  msgEl.textContent = 'Analyzing JD...';
  try {
    const res = await fetch(`${API}/api/jobpitch/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        jd_text: `Role: ${roleEl.value}\nCompany: ${compEl.value}\nLink: ${pageData.url}\n\n${pageData.text}`,
      }),
    }).then((r) => r.json());
    if (res.ok) {
      const r = res.result;
      msgEl.textContent = `ATS: ${r.ats_score}% | Ghost: ${r.ghost_risk} | Action: ${r.recommended_action}\nSaved in JobPitch History!`;
    } else {
      msgEl.textContent = res.error || 'Analysis failed.';
    }
  } catch {
    msgEl.textContent = 'Start dashboard.py on localhost:8585 first.';
  }
});

document.getElementById('autofillBtn').addEventListener('click', async () => {
  msgEl.textContent = 'Fetching profile...';
  try {
    const st = await fetch(`${API}/api/status`).then((r) => r.json());
    const p = st.profile || {};
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id) return;
    await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      args: [p],
      func: (prof) => {
        const inputs = Array.from(document.querySelectorAll('input, textarea'));
        for (const el of inputs) {
          const hint = `${el.name || ''} ${el.id || ''} ${el.placeholder || ''} ${el.getAttribute('aria-label') || ''}`.toLowerCase();
          if (hint.includes('linkedin') && prof.linkedin_url) el.value = prof.linkedin_url;
          else if (hint.includes('github') && prof.github_url) el.value = prof.github_url;
          else if ((hint.includes('portfolio') || hint.includes('website')) && prof.portfolio_url) el.value = prof.portfolio_url;
          else if (hint.includes('resume') && el.type !== 'file' && prof.resume_link) el.value = prof.resume_link;
          el.dispatchEvent(new Event('input', { bubbles: true }));
        }
      },
    });
    msgEl.textContent = 'Autofilled matching link fields on page!';
  } catch {
    msgEl.textContent = 'Start dashboard.py on localhost:8585 first.';
  }
});

init();
