const BLOCKED = [
  "fuck",
  "shit",
  "bitch",
  "asshole",
  "bastard",
  "cunt",
  "dick",
  "piss",
  "slut",
  "whore",
  "nigger",
  "faggot",
  "retard",
];

export function normalizeText(value) {
  return String(value || "")
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function isRejectedInput(value) {
  const text = normalizeText(value);
  if (text.length < 2) return true;
  if (/^(.)\1{3,}$/.test(text.replace(/\s/g, ""))) return true;
  if (/^(asdf|qwer|zxcv|hjkl|qwerty|testtest)$/.test(text)) return true;
  return BLOCKED.some((word) => text.split(" ").includes(word));
}
