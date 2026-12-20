const BRANCHES = [
  { angle: -78, side: -1 },
  { angle: -52, side: -1 },
  { angle: -28, side: -1 },
  { angle: 0, side: 1 },
  { angle: 28, side: 1 },
  { angle: 52, side: 1 },
  { angle: 78, side: 1 },
];

function leafCount(points) {
  if (points <= 0) return 0;
  if (points < 25) return 2;
  if (points < 50) return 4;
  if (points < 75) return 7;
  return 10;
}

export function renderTree(target, { points = 0, branches = [], streak = 0, compact = false } = {}) {
  const growth = Math.min(1, points / 700);
  const trunk = 28 + growth * (compact ? 46 : 92);
  const canopy = 10 + growth * (compact ? 18 : 34);
  const glow = points >= 600;
  const roots = points >= 450;
  const wilt = branches.map((branch) => (branch?.points || 0) < 20);
  const height = compact ? 120 : 280;
  const width = compact ? 110 : 240;
  const baseY = compact ? 104 : 248;
  const cx = width / 2;

  const branchMarkup = BRANCHES.map((branch, index) => {
    const answer = branches[index];
    const score = answer?.points || 0;
    const length = (compact ? 16 : 28) + (score / 100) * (compact ? 18 : 42);
    const rad = ((branch.angle - 90) * Math.PI) / 180;
    const startY = baseY - trunk * (0.42 + index * 0.06);
    const x2 = cx + Math.cos(rad) * length * (branch.side < 0 ? 1 : 1);
    const y2 = startY + Math.sin(rad) * length;
    const leaves = leafCount(score);
    const leafMarkup = Array.from({ length: leaves }, (_, leafIndex) => {
      const t = (leafIndex + 1) / (leaves + 1);
      const lx = cx + (x2 - cx) * t + (leafIndex % 2 === 0 ? -4 : 4);
      const ly = startY + (y2 - startY) * t;
      const fill = wilt[index] ? "#8A6A32" : leafIndex % 3 === 0 ? "#B6F36A" : "#2ECC71";
      return `<ellipse class="leaf" cx="${lx.toFixed(1)}" cy="${ly.toFixed(1)}" rx="${compact ? 2.2 : 3.4}" ry="${compact ? 1.4 : 2.2}" fill="${fill}" />`;
    }).join("");
    const stroke = !answer ? "#1E8E5A" : score < 20 ? "#8A6A32" : "#2E8B57";
    return `<path class="branch" d="M ${cx} ${startY.toFixed(1)} Q ${(cx + x2) / 2} ${(startY + y2) / 2 - 8} ${x2.toFixed(1)} ${y2.toFixed(1)}" stroke="${stroke}" stroke-width="${compact ? 2 : 3.2}" fill="none" stroke-linecap="round" />${leafMarkup}`;
  }).join("");

  const rings = Array.from({ length: Math.min(streak, 8) }, (_, index) => {
    const y = baseY - 8 - index * (compact ? 4 : 7);
    return `<path d="M ${cx - 7} ${y} Q ${cx} ${y + 2} ${cx + 7} ${y}" stroke="#0F3D2A" stroke-width="1" fill="none" opacity="0.7" />`;
  }).join("");

  const rootMarkup = roots
    ? `<path d="M ${cx} ${baseY} Q ${cx - 18} ${baseY + 10} ${cx - 28} ${baseY + 16}" stroke="#8B5E34" stroke-width="2" fill="none"/>
       <path d="M ${cx} ${baseY} Q ${cx + 16} ${baseY + 12} ${cx + 30} ${baseY + 14}" stroke="#8B5E34" stroke-width="2" fill="none"/>`
    : "";

  target.innerHTML = `
    <svg class="tree-svg ${glow ? "is-glowing" : ""}" viewBox="0 0 ${width} ${height}" role="img" aria-label="Tree grown from ${points} points">
      <ellipse cx="${cx}" cy="${baseY + 8}" rx="${compact ? 28 : 54}" ry="${compact ? 6 : 10}" fill="#0F3D2A" />
      ${rootMarkup}
      <path d="M ${cx - (compact ? 4 : 7)} ${baseY} C ${cx - 6} ${baseY - trunk * 0.5}, ${cx - 4} ${baseY - trunk}, ${cx} ${baseY - trunk - 4}
               C ${cx + 4} ${baseY - trunk}, ${cx + 6} ${baseY - trunk * 0.5}, ${cx + (compact ? 4 : 7)} ${baseY} Z" fill="#8B5E34" />
      ${rings}
      ${branchMarkup}
      <circle cx="${cx}" cy="${baseY - trunk - canopy * 0.2}" r="${canopy}" fill="#1E8E5A" opacity="${0.25 + growth * 0.45}" />
      <circle cx="${cx - canopy * 0.45}" cy="${baseY - trunk + 4}" r="${canopy * 0.7}" fill="#2ECC71" opacity="${0.2 + growth * 0.5}" />
      <circle cx="${cx + canopy * 0.4}" cy="${baseY - trunk + 2}" r="${canopy * 0.62}" fill="#B6F36A" opacity="${0.15 + growth * 0.4}" />
    </svg>
  `;
}
