// Ported from the job-portals "Quick Paste & Auto-Analyze Hiring Post" workflow.
// Pure client-side heuristics: extracts contacts/links, matches skills, guesses the
// role and prepares an application email + DM pitch. No API key needed.

export interface CandidateFacts {
  fullName?: string;
  email?: string;
  phone?: string;
  experienceYears?: number;
  currentCity?: string;
  noticePeriod?: string;
  currentCtc?: string;
  expectedCtc?: string;
  linkedin?: string;
  portfolio?: string;
}

export interface HiringPostAnalysis {
  emails: string[];
  urls: string[];
  primaryEmail: string;
  primaryUrl: string;
  firstName: string;
  company: string;
  matchedSkills: string[];
  roleGuess: string;
  highExpWarning: boolean;
  minExp: number | null;
  isDuplicate: boolean;
  htmlEmail: string;
  plainEmail: string;
  dmPitch: string;
  subject: string;
  asksDetails: boolean;
  locationNote: string;
}

const SKILL_LIST = [
  "React",
  "Next.js",
  "TypeScript",
  "JavaScript",
  "Redux",
  "Redux Toolkit",
  "TanStack Query",
  "GraphQL",
  "WebSockets",
  "Tailwind",
  "Node.js",
  "Jest",
  "REST APIs",
  "Material UI",
];

const DEFAULT_CANDIDATE: Required<CandidateFacts> = {
  fullName: "Abhishek Anand",
  email: "abhishek.anand.7601@gmail.com",
  phone: "+91-8839617601",
  experienceYears: 3.5,
  currentCity: "Patna",
  noticePeriod: "0 days (Immediate)",
  currentCtc: "7 LPA",
  expectedCtc: "12 LPA (Negotiable)",
  linkedin: "",
  portfolio: "",
};

export const canonicalUrl = (url: string) => {
  if (!url) return "";
  const li = url.match(/linkedin\.com\/(?:comm\/)?jobs\/view\/(\d+)/);
  if (li) return `https://www.linkedin.com/jobs/view/${li[1]}/`;
  const ind = url.match(/indeed\.com\/.*[?&]jk=([a-zA-Z0-9]+)/);
  if (ind) return `https://in.indeed.com/viewjob?jk=${ind[1]}`;
  return url.split("?")[0].replace(/\/+$/, "");
};

export const buildGmailComposeUrl = (to: string, subject: string, body: string) =>
  `https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(to)}&su=${encodeURIComponent(
    subject
  )}&body=${encodeURIComponent(body)}`;

function candidateFacts(candidate?: CandidateFacts): Required<CandidateFacts> {
  return { ...DEFAULT_CANDIDATE, ...(candidate || {}) };
}

function extractCompanyAndName(text: string, email: string) {
  let firstName = "Hiring Team";
  let company = "";

  if (email) {
    const [local, domain] = email.split("@");
    const genericLocals =
      /^(hr|jobs|careers|career|talent|recruitment|recruiting|techrecruiter|info|hello|contact|apply|admin|support|team)$/i;
    const cleanLocal = local.split(/[._-]/)[0];
    if (cleanLocal && !genericLocals.test(cleanLocal) && cleanLocal.length >= 2) {
      firstName = cleanLocal.charAt(0).toUpperCase() + cleanLocal.slice(1).toLowerCase();
    }
    const freeDomains = /^(gmail|yahoo|outlook|hotmail|icloud|protonmail|rediffmail)\./i;
    if (domain && !freeDomains.test(domain)) {
      const baseDomain = domain.split(".")[0];
      company = baseDomain.charAt(0).toUpperCase() + baseDomain.slice(1);
    }
  }

  const atMatch = text.match(/(?:at|@|company\s*[:|-])\s*([A-Z][A-Za-z0-9&.\s]{2,32})/i);
  if (atMatch && !atMatch[1].includes(".com")) {
    const cand = atMatch[1].split(/[,\n|•(]/)[0].trim();
    if (cand.length >= 2 && cand.length <= 35 && !/^(react|next|frontend|india|remote)/i.test(cand)) {
      company = cand;
    }
  }

  return { firstName, company: company || "your team" };
}

function extractCleanRole(text: string) {
  const roleRegex =
    /(?:Senior\s+|Jr\.?\s+|Lead\s+)?(?:React\.?js|Next\.?js|Frontend|Front-End|Front End|Full[- ]?Stack|MERN|UI)\s+(?:Developer|Engineer|Architect|Specialist)/i;
  const m = text.match(roleRegex);
  if (m) return m[0].trim();
  const firstLine =
    text.split(/\r?\n/).map((l) => l.trim()).find(Boolean) || "React.js / Frontend Developer";
  const cleaned = firstLine.replace(/^(we are hiring|hiring|urgent requirement|looking for)[:\s-]*/i, "").trim();
  return cleaned.length > 60 ? cleaned.slice(0, 60) + "..." : cleaned;
}

export function analyzeHiringPost(
  raw: string,
  existingUrls: Set<string> = new Set(),
  candidate?: CandidateFacts
): HiringPostAnalysis | null {
  const text = raw.trim();
  if (!text) return null;
  const facts = candidateFacts(candidate);

  const emails = Array.from(
    new Set(
      (text.match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/g) || []).filter(
        (e) => !/noreply|no-reply|unsubscribe|example\.com/i.test(e)
      )
    )
  );
  const urls = Array.from(
    new Set((text.match(/https?:\/\/[^\s<>"')\]]+/g) || []).map((u) => u.replace(/[.,;!?]+$/, "")))
  );

  const matchedSkills = SKILL_LIST.filter((s) =>
    new RegExp(s.replace(".", "\\."), "i").test(text)
  );
  const roleGuess = extractCleanRole(text);

  const expMatch = text.match(/(\d+)\s*\+?\s*(?:years|yrs)/i);
  const minExp = expMatch ? parseInt(expMatch[1], 10) : null;
  const highExpWarning = minExp !== null && minExp >= Math.ceil(facts.experienceYears + 2);

  const primaryUrl = urls[0] || "";
  const primaryEmail = emails[0] || "";
  const isDuplicate = primaryUrl ? existingUrls.has(canonicalUrl(primaryUrl)) : false;

  const { firstName, company } = extractCompanyAndName(text, primaryEmail);
  const asksDetails =
    /(total\s*exp|relevant\s*exp|current\s*city|current\s*location|notice\s*period|ctc|preferred\s*location)/i.test(text);
  const stackText = matchedSkills.length > 0 ? matchedSkills.join(", ") : "React.js, Next.js, TypeScript";

  const highlights: string[] = [];
  if (/perf|cwv|core web vitals|lighthouse|optimi|speed|latency|bundle/i.test(text)) {
    highlights.push("cut redundant API calls by 60% with query caching and improved Core Web Vitals from Poor to Good");
  }
  if (/websocket|real[- ]?time|live|stream|dashboard|iot|chart/i.test(text)) {
    highlights.push("built real-time WebSocket dashboards (500+ live devices) reducing load time by 32%");
  }
  if (/grid|table|excel|dataset|handsontable/i.test(text)) {
    highlights.push("engineered a 10,000+ cell Excel-like React data grid with debounced state and multi-user sync");
  }
  if (/storybook|design system|component librar|reusable|ui librar/i.test(text)) {
    highlights.push("created a 35+ component Storybook library adopted across 3 teams, speeding up delivery by 28%");
  }
  if (/next\.?js|ssr|ssg|app router|seo/i.test(text)) {
    highlights.push(`shipped production Next.js (App Router, SSR/SSG) and React apps serving 10,000+ MAUs`);
  }
  if (/graphql|apollo|rbac|multi[- ]?tenant/i.test(text)) {
    highlights.push("implemented schema-first GraphQL/REST integrations and multi-tenant RBAC for 1,000+ live projects");
  }
  if (/test|jest|playwright|qa|ci\/cd|quality/i.test(text)) {
    highlights.push("reduced UI defects by 20% with Jest & React Testing Library and cut PR bug rates by 40%");
  }
  if (highlights.length === 0) {
    highlights.push("shipped production React.js/Next.js SaaS applications serving 10,000+ MAUs with clean, scalable architecture");
  }
  const tailoredProof = highlights.slice(0, 2).join(" and ");

  const locMatch = text.match(/\b(remote|bengaluru|bangalore|pune|hyderabad|noida|gurgaon|gurugram|delhi\s*ncr|mumbai)\b/i);
  const locationNote = locMatch ? ` and am ready for ${locMatch[1]}` : "";

  const detailsPlain = asksDetails
    ? `\n\nCandidate Details:\n• Total Experience: ${facts.experienceYears}+ years\n• Relevant React.js / Next.js Experience: ${facts.experienceYears}+ years\n• Current City: ${facts.currentCity} (Open to Remote / Relocate)\n• Notice Period: ${facts.noticePeriod}\n• Current CTC: ${facts.currentCtc} | Expected CTC: ${facts.expectedCtc}`
    : "";
  const detailsHtml = asksDetails
    ? `<p><strong>Candidate Details:</strong><br>• Total Experience: ${facts.experienceYears}+ years<br>• Relevant React.js / Next.js Experience: ${facts.experienceYears}+ years<br>• Current City: ${facts.currentCity} (Open to Remote / Relocate)<br>• Notice Period: ${facts.noticePeriod}<br>• Current CTC: ${facts.currentCtc} | Expected CTC: ${facts.expectedCtc}</p>`
    : "";

  const signatureHtml = `<strong>${facts.fullName}</strong><br>
${facts.phone} | <a href="mailto:${facts.email}">${facts.email}</a>${facts.portfolio ? `<br>Portfolio: <a href="${facts.portfolio}">${facts.portfolio}</a>` : ""}${facts.linkedin ? `<br>LinkedIn: <a href="${facts.linkedin}">${facts.linkedin}</a>` : ""}`;
  const signaturePlain = `${facts.fullName}\n${facts.phone} | ${facts.email}${facts.portfolio ? `\nPortfolio: ${facts.portfolio}` : ""}${facts.linkedin ? `\nLinkedIn: ${facts.linkedin}` : ""}`;

  const htmlEmail = `<p>Hi ${firstName},</p>
<p>I saw your hiring post for <strong>${roleGuess}</strong>${company !== "your team" ? ` at ${company}` : ""}. With <strong>${facts.experienceYears}+ years of production experience</strong> in ${stackText}, I recently ${tailoredProof}.</p>
<p>I am available <strong>immediately (${facts.noticePeriod})</strong>${locationNote}. My resume is attached below—would love to connect and discuss how I can contribute to your team!</p>${detailsHtml}
<p>Best regards,<br>${signatureHtml}</p>`;

  const plainEmail = `Hi ${firstName},\n\nI saw your hiring post for ${roleGuess}${company !== "your team" ? ` at ${company}` : ""}. With ${facts.experienceYears}+ years of production experience in ${stackText}, I recently ${tailoredProof}.\n\nI am available immediately (${facts.noticePeriod})${locationNote}. My resume is attached below—would love to connect and discuss how I can contribute to your team!${detailsPlain}\n\nBest regards,\n${signaturePlain}`;

  const dmPitch = `Hi ${firstName === "Hiring Team" ? "there" : firstName}, saw your ${roleGuess.slice(0, 32)} post${company !== "your team" ? ` at ${company}` : ""}. ${facts.experienceYears}+ yrs in ${stackText.slice(0, 35)} with ${facts.noticePeriod.toLowerCase()}. Let's connect!`.slice(0, 200);

  const subject = `Application for ${roleGuess} | Immediate Joiner (${facts.experienceYears}+ Yrs React/Next.js)`;

  return {
    emails,
    urls,
    primaryEmail,
    primaryUrl,
    firstName,
    company,
    matchedSkills,
    roleGuess,
    highExpWarning,
    minExp,
    isDuplicate,
    htmlEmail,
    plainEmail,
    dmPitch,
    subject,
    asksDetails,
    locationNote,
  };
}
