import { CATEGORIES } from "./config.js";
import { formatKg, tileFor } from "./scoring.js";

export function buildShareText({ diveNumber, tierName, score, kg, answers, siteUrl }) {
  const lines = [
    `Footprint Dive #${diveNumber}  ${tierName}  ${score}/700`,
    `Budget: ${formatKg(kg)} / 10 kg`,
  ];
  answers.forEach((answer, index) => {
    const category = CATEGORIES[index]?.label || "Prompt";
    const tile = tileFor(answer.points, answer.matched);
    const extra = answer.points >= 75 ? tile : "";
    lines.push(`${tile}${extra}  ${category}`.trimEnd());
  });
  if (siteUrl) lines.push(siteUrl);
  return lines.join("\n");
}

export async function shareResult(text) {
  if (navigator.share) {
    try {
      await navigator.share({ text, title: "Footprint Dive" });
      return "shared";
    } catch (error) {
      if (error?.name === "AbortError") return "cancelled";
    }
  }
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return "copied";
  }
  const area = document.createElement("textarea");
  area.value = text;
  document.body.appendChild(area);
  area.select();
  document.execCommand("copy");
  area.remove();
  return "copied";
}
